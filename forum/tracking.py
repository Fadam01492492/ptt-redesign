"""
使用者行為紀錄（Week 10、11）：頁面分類、事件白名單與資料清理
前端埋點在 static/js/track.js，後端 API 在 forum/api.py
"""
import re
import uuid

# 網址 → 頁面類型（統計時用來分組）
PAGE_TYPES = [
    (re.compile(r"^/$"), "home"),
    (re.compile(r"^/boards/$"), "board_list"),
    (re.compile(r"^/bbs/[^/]+/$"), "board"),
    (re.compile(r"^/post/new/$"), "post_new"),
    (re.compile(r"^/post/\d+/edit/$"), "post_edit"),
    (re.compile(r"^/post/\d+/$"), "post"),
    (re.compile(r"^/search/$"), "search"),
    (re.compile(r"^/me/$"), "my"),
    (re.compile(r"^/accounts/login/$"), "login"),
    (re.compile(r"^/signup/$"), "signup"),
]

PAGE_LABELS = {
    "home": "首頁",
    "board_list": "分類看板",
    "board": "看板文章列表",
    "post": "文章內文",
    "post_new": "發表文章",
    "post_edit": "編輯文章",
    "search": "搜尋結果",
    "my": "我的收藏",
    "login": "登入",
    "signup": "註冊",
    "other": "其他頁面",
}

# 主要操作事件（白名單）：不在這裡的事件類型一律不收
EVENT_LABELS = {
    # 搜尋與篩選
    "search_global": "頂欄全站搜尋",
    "search_hero": "首頁搜尋框",
    "hot_keyword": "點熱門關鍵字",
    "search_filter": "搜尋頁套用篩選",
    "search_clear": "清除搜尋條件",
    "category_filter": "看板分類篩選",
    "board_filter": "找看板／排序",
    "board_tab": "最新／熱門切換",
    "board_search": "板內搜尋／前綴篩選",
    "filter_clear": "清除篩選",
    # 瀏覽
    "board_open": "進入看板",
    "post_open": "點開文章",
    "paginate": "翻頁",
    "nav_click": "側邊導覽",
    "link_click": "其他連結點擊",
    # 會員互動
    "favorite_toggle": "收藏／取消收藏看板",
    "comment_fab": "點推文按鈕",
    "comment_submit": "送出推文",
    "post_new_click": "點發文按鈕",
    "post_submit": "送出文章",
    "post_edit_click": "點編輯文章按鈕",
    "post_edit_submit": "送出編輯文章",
    "theme_toggle": "切換深淺模式",
    "font_size_change": "調整字級大小",
    "copy_link": "複製文章連結",
    "auth_prompt": "點登入／註冊入口",
    "login_submit": "送出登入",
    "signup_submit": "送出註冊",
    "logout": "登出",
    # 回饋（由回饋 API 在後端寫入）
    "feedback_open": "打開意見表單",
    "feedback_vote": "按讚／倒讚",
    "feedback_submit": "送出文字回饋",
}

# 前端可以直接送的事件（回饋相關由後端 API 自行記錄，避免重複）
CLIENT_EVENTS = set(EVENT_LABELS) - {"feedback_vote", "feedback_submit"}

MAX_EVENTS_PER_REQUEST = 30
MAX_DWELL_MS = 6 * 60 * 60 * 1000  # 單一頁面最多記 6 小時，避免異常值
_VID_RE = re.compile(r"^[0-9a-fA-F-]{8,40}$")


def page_type(path):
    for pattern, name in PAGE_TYPES:
        if pattern.match(path or ""):
            return name
    return "other"


def clean_uuid(value):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None


def clean_visitor(value):
    value = str(value or "")
    return value if _VID_RE.match(value) else ""


def clean_text(value, limit):
    return str(value or "").strip()[:limit]


def clean_path(value):
    path = clean_text(value, 255)
    return path if path.startswith("/") else ""


def clean_detail(value):
    """只保留簡單的 key/value，字串截斷，避免存進大量或敏感資料"""
    if not isinstance(value, dict):
        return {}
    out = {}
    for k, v in list(value.items())[:12]:
        key = clean_text(k, 30)
        if not key:
            continue
        if isinstance(v, bool) or isinstance(v, (int, float)) or v is None:
            out[key] = v
        else:
            out[key] = clean_text(v, 120)
    return out
