"""
Week 11：事件上傳 API（存入 Neon PostgreSQL）
- POST /api/track/     頁面瀏覽、前景停留時間、主要操作事件（前端用 sendBeacon 批次送出）
- POST /api/reaction/  按讚／倒讚（同一頁面一人一票，可改票或取消）
- POST /api/feedback/  意見表單（文字回饋）
/api/reaction/、/api/feedback/ 有 CSRF 保護（前端從 <meta name="csrf-token"> 取得 token）。
/api/track/ 改用「同源檢查」：登入／登出時 Django 會換新 CSRF token，
離開頁面那一刻送出的停留時間會帶到舊 token 而被擋掉；訪客本來就能匿名送事件，CSRF 在這裡沒有額外保護效果。
"""
import json
from urllib.parse import urlparse

from django.contrib import messages
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Feedback, PageView, Reaction, UserEvent
from .tracking import (
    CLIENT_EVENTS, MAX_DWELL_MS, MAX_EVENTS_PER_REQUEST,
    clean_detail, clean_path, clean_text, clean_uuid, clean_visitor, page_type,
)


def _payload(request):
    """支援兩種格式：fetch 送 JSON body；sendBeacon 送 FormData 的 payload 欄位"""
    if request.content_type == "application/json":
        raw = request.body
    else:
        raw = request.POST.get("payload", "")
    try:
        data = json.loads(raw or "{}")
    except (ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def _visitor(request, data):
    return clean_visitor(request.COOKIES.get("ptt_vid")) or clean_visitor(data.get("vid"))


def _user(request):
    return request.user if request.user.is_authenticated else None


def _int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _same_origin(request):
    """瀏覽器跨站送出的請求一定帶 Origin 或 Sec-Fetch-Site，用來擋掉別的網站偽造事件"""
    if request.headers.get("Sec-Fetch-Site") == "cross-site":
        return False
    origin = request.headers.get("Origin")
    return not origin or urlparse(origin).netloc == request.get_host()


@csrf_exempt
@require_POST
def track(request):
    if not _same_origin(request):
        return JsonResponse({"ok": False, "error": "cross-origin"}, status=403)
    data = _payload(request)
    vid = _visitor(request, data)
    events = data.get("events")
    if not vid or not isinstance(events, list):
        return JsonResponse({"ok": False, "error": "bad payload"}, status=400)

    sid = clean_text(data.get("sid"), 40)
    user = _user(request)
    saved = skipped = 0
    for ev in events[:MAX_EVENTS_PER_REQUEST]:
        if not isinstance(ev, dict):
            skipped += 1
            continue
        etype = ev.get("type")
        pv_id = clean_uuid(ev.get("pv"))
        path = clean_path(ev.get("path"))

        if etype == "page_view":
            if not pv_id or not path:
                skipped += 1
                continue
            _, created = PageView.objects.get_or_create(id=pv_id, defaults={
                "visitor_id": vid, "session_id": sid, "user": user, "path": path,
                "page_type": page_type(path), "referrer": clean_text(ev.get("ref"), 255),
                "viewport_w": _int(ev.get("w"), None) if ev.get("w") else None,
            })
            saved += created

        elif etype == "page_dwell":
            ms = min(max(_int(ev.get("ms")), 0), MAX_DWELL_MS)
            if not pv_id:
                skipped += 1
                continue
            # 停留時間是「累計值」：只會往上更新，重送或亂序都不會算錯
            n = PageView.objects.filter(id=pv_id, visitor_id=vid, dwell_ms__lt=ms).update(dwell_ms=ms)
            if not n and path and not PageView.objects.filter(id=pv_id).exists():
                PageView.objects.create(id=pv_id, visitor_id=vid, session_id=sid, user=user, path=path,
                                        page_type=page_type(path), dwell_ms=ms)
            saved += 1

        elif etype in CLIENT_EVENTS and path:
            UserEvent.objects.create(
                event_type=etype, visitor_id=vid, session_id=sid, page_view_id=pv_id, user=user,
                path=path, page_type=page_type(path), target=clean_text(ev.get("target"), 120),
                detail=clean_detail(ev.get("detail")),
            )
            saved += 1
        else:
            skipped += 1
    return JsonResponse({"ok": True, "saved": saved, "skipped": skipped})


def reaction_summary(path, visitor_id=""):
    counts = Reaction.objects.filter(path=path).aggregate(
        up=Count("id", filter=Q(value="up")), down=Count("id", filter=Q(value="down")))
    mine = ""
    if visitor_id:
        mine = Reaction.objects.filter(path=path, visitor_id=visitor_id).values_list("value", flat=True).first() or ""
    return {"up": counts["up"], "down": counts["down"], "mine": mine}


@require_POST
def reaction(request):
    data = _payload(request)
    vid = _visitor(request, data)
    path = clean_path(data.get("path"))
    value = data.get("value")
    if not vid or not path or value not in ("up", "down"):
        return JsonResponse({"ok": False, "error": "bad payload"}, status=400)

    existing = Reaction.objects.filter(visitor_id=vid, path=path).first()
    if existing and existing.value == value:
        existing.delete()  # 再按一次同一個 → 取消
        action = "cancel"
    elif existing:
        existing.value, existing.user = value, _user(request) or existing.user
        existing.save(update_fields=["value", "user", "updated_at"])
        action = "change"
    else:
        Reaction.objects.create(visitor_id=vid, user=_user(request), path=path, page_type=page_type(path), value=value)
        action = "new"

    UserEvent.objects.create(
        event_type="feedback_vote", visitor_id=vid, session_id=clean_text(data.get("sid"), 40),
        page_view_id=clean_uuid(data.get("pv")), user=_user(request), path=path, page_type=page_type(path),
        target=value, detail={"action": action},
    )
    return JsonResponse({"ok": True, **reaction_summary(path, vid)})


@require_POST
def feedback(request):
    """意見表單：有 JS 時用 fetch 送 JSON；沒有 JS 時一般表單送出後導回原頁"""
    is_json = request.content_type == "application/json"
    data = _payload(request) if is_json else request.POST
    vid = _visitor(request, data)
    path = clean_path(data.get("path"))
    message = clean_text(data.get("message"), 1000)
    category = data.get("category") if data.get("category") in dict(Feedback.CATEGORY_CHOICES) else "other"
    rating = _int(data.get("rating"), None)
    rating = rating if rating in range(1, 6) else None

    if len(message) < 2:
        if is_json:
            return JsonResponse({"ok": False, "error": "請至少輸入 2 個字的意見"}, status=400)
        messages.error(request, "請至少輸入 2 個字的意見")
        return _back(request, path)

    fb = Feedback.objects.create(
        visitor_id=vid, user=_user(request), path=path, page_type=page_type(path) if path else "",
        category=category, rating=rating, message=message, nickname=clean_text(data.get("nickname"), 30),
    )
    if vid:
        UserEvent.objects.create(
            event_type="feedback_submit", visitor_id=vid, session_id=clean_text(data.get("sid"), 40),
            page_view_id=clean_uuid(data.get("pv")), user=_user(request), path=path or "/",
            page_type=page_type(path), target=category, detail={"rating": rating, "length": len(message)},
        )
    if is_json:
        return JsonResponse({"ok": True, "id": fb.id})
    messages.success(request, "感謝你的回饋！我們會參考你的意見改善網站。")
    return _back(request, path)


def _back(request, path):
    if path and url_has_allowed_host_and_scheme(path, allowed_hosts={request.get_host()}):
        return redirect(path)
    return redirect("home")
