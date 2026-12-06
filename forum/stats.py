"""
行為紀錄讀回與統計（僅限管理員）：
- /stats/                     統計總覽：各頁面操作次數、各功能使用次數、各頁面平均停留時間、回饋統計、最新紀錄
- /stats/export/<kind>.csv    匯出原始資料（events / pageviews / reactions / feedback），給 Week 13 做圖表用
"""
import csv
import json
from datetime import datetime, timedelta
from statistics import median

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Avg, Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from .models import Feedback, PageView, Reaction, UserEvent
from .tracking import EVENT_LABELS, PAGE_LABELS

PERIODS = {"1": 1, "7": 7, "30": 30}


def _filters(request):
    period = request.GET.get("days", "all")
    since = timezone.now() - timedelta(days=PERIODS[period]) if period in PERIODS else None
    no_staff = request.GET.get("no_staff") == "1"
    return period, since, no_staff


def _scope(qs, since, no_staff, time_field="created_at"):
    if since:
        qs = qs.filter(**{f"{time_field}__gte": since})
    if no_staff:
        qs = qs.filter(Q(user__isnull=True) | Q(user__is_staff=False))
    return qs


def _bar(rows, key):
    top = max((r[key] or 0 for r in rows), default=0) or 1
    for r in rows:
        r["pct"] = round((r[key] or 0) * 100 / top)
    return rows


@staff_member_required
def stats(request):
    period, since, no_staff = _filters(request)
    pv = _scope(PageView.objects.all(), since, no_staff)
    ev = _scope(UserEvent.objects.all(), since, no_staff)
    reactions = _scope(Reaction.objects.all(), since, no_staff, "updated_at")
    feedbacks = _scope(Feedback.objects.all(), since, no_staff)

    # 1. 各頁面操作次數（＋瀏覽次數）
    views_by_page = {r["page_type"]: r for r in pv.values("page_type").annotate(
        views=Count("id"),
        measured=Count("id", filter=Q(dwell_ms__gt=0)),
        avg_ms=Avg("dwell_ms", filter=Q(dwell_ms__gt=0)),
    )}
    ops_by_page = dict(ev.values_list("page_type").annotate(n=Count("id")))
    dwell_lists = {}
    for ptype, ms in pv.filter(dwell_ms__gt=0).values_list("page_type", "dwell_ms"):
        dwell_lists.setdefault(ptype, []).append(ms)

    pages = []
    for ptype in sorted(set(views_by_page) | set(ops_by_page), key=lambda p: -(ops_by_page.get(p, 0))):
        v = views_by_page.get(ptype, {})
        pages.append({
            "page_type": ptype, "label": PAGE_LABELS.get(ptype, ptype),
            "ops": ops_by_page.get(ptype, 0), "views": v.get("views", 0),
            "measured": v.get("measured", 0),
            "avg_s": round((v.get("avg_ms") or 0) / 1000, 1),
            "median_s": round(median(dwell_lists[ptype]) / 1000, 1) if dwell_lists.get(ptype) else 0,
        })
    _bar(pages, "ops")
    dwell_rows = _bar(sorted([dict(p) for p in pages if p["measured"]], key=lambda p: -p["avg_s"]), "avg_s")

    # 2. 各功能使用次數
    features = _bar([
        {"event_type": r["event_type"], "label": EVENT_LABELS.get(r["event_type"], r["event_type"]), "n": r["n"]}
        for r in ev.values("event_type").annotate(n=Count("id")).order_by("-n")
    ], "n")

    # 4. 使用者回饋統計
    vote_rows = [
        {**r, "label": PAGE_LABELS.get(r["page_type"], r["page_type"])}
        for r in reactions.values("page_type").annotate(
            up=Count("id", filter=Q(value="up")), down=Count("id", filter=Q(value="down"))
        ).order_by("-up")
    ]
    votes = reactions.aggregate(up=Count("id", filter=Q(value="up")), down=Count("id", filter=Q(value="down")))
    vote_total = (votes["up"] or 0) + (votes["down"] or 0)
    cat_labels = dict(Feedback.CATEGORY_CHOICES)
    fb_by_cat = _bar([
        {"label": cat_labels.get(r["category"], r["category"]), "n": r["n"]}
        for r in feedbacks.values("category").annotate(n=Count("id")).order_by("-n")
    ], "n")

    totals = {
        "views": pv.count(),
        "visitors": pv.values("visitor_id").distinct().count(),
        "events": ev.count(),
        "avg_dwell": round((pv.filter(dwell_ms__gt=0).aggregate(a=Avg("dwell_ms"))["a"] or 0) / 1000, 1),
        "up": votes["up"] or 0, "down": votes["down"] or 0,
        "up_pct": round((votes["up"] or 0) * 100 / vote_total) if vote_total else 0,
        "feedback": feedbacks.count(),
        "avg_rating": round(feedbacks.aggregate(a=Avg("rating"))["a"] or 0, 1),
    }

    return render(request, "forum/stats.html", {
        "period": period, "no_staff": no_staff, "totals": totals,
        "pages": pages, "dwell_rows": dwell_rows, "features": features,
        "vote_rows": vote_rows, "fb_by_cat": fb_by_cat,
        "recent_feedback": feedbacks.select_related("user")[:20],
        "recent_events": ev.select_related("user")[:30],
        "recent_views": pv.select_related("user")[:30],
        "event_labels": EVENT_LABELS, "page_labels": PAGE_LABELS,
        "crumbs": [("首頁", "/"), ("行為紀錄統計", None)],
    })


EXPORTS = {
    "events": (UserEvent, ["created_at", "event_type", "page_type", "path", "target", "detail",
                           "visitor_id", "session_id", "page_view_id", "user__username"]),
    "pageviews": (PageView, ["created_at", "page_type", "path", "dwell_ms", "referrer", "viewport_w",
                             "visitor_id", "session_id", "id", "user__username"]),
    "reactions": (Reaction, ["updated_at", "value", "page_type", "path", "visitor_id", "user__username"]),
    "feedback": (Feedback, ["created_at", "category", "rating", "message", "nickname", "page_type", "path",
                            "visitor_id", "user__username"]),
}


@staff_member_required
def export_csv(request, kind):
    if kind not in EXPORTS:
        raise Http404
    model, fields = EXPORTS[kind]
    _, since, no_staff = _filters(request)
    time_field = "updated_at" if kind == "reactions" else "created_at"
    qs = _scope(model.objects.all(), since, no_staff, time_field).order_by(time_field)

    stamp = timezone.localtime().strftime("%Y%m%d-%H%M")
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="ptt14-{kind}-{stamp}.csv"'
    resp.write("﻿")  # BOM：讓 Excel 正確顯示中文
    writer = csv.writer(resp)
    writer.writerow([f.replace("user__username", "username") for f in fields])
    for row in qs.values_list(*fields):
        writer.writerow([_cell(v) for v in row])
    return resp


def _cell(value):
    if isinstance(value, datetime):
        return timezone.localtime(value).strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return "" if value is None else value
