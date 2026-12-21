from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def validate_jpg_png_image(file):
    """驗證本機上傳圖片：僅支援 .jpg / .jpeg / .png，且檔案大小不超過 5 MB"""
    ext = Path(getattr(file, "name", "")).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError("僅支援上傳 JPG 或 PNG 格式的圖片（.jpg / .jpeg / .png）。")
    if file.size > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("圖片檔案大小不可超過 5 MB。")
    pos = file.tell()
    try:
        file.seek(0)
        header = file.read(8)
    finally:
        file.seek(pos)
    is_jpeg = header.startswith(b"\xff\xd8\xff")
    is_png = header.startswith(b"\x89PNG\r\n\x1a\n")
    if not (is_jpeg or is_png):
        raise ValidationError("檔案內容不是有效的 JPG 或 PNG 圖片。")


class Category(models.Model):
    """看板分類標籤（科技、娛樂、生活…）— 對應 Bad UI 問題 2"""
    name = models.CharField("分類名稱", max_length=20, unique=True)
    slug = models.SlugField("代稱", max_length=30, unique=True)
    icon = models.CharField("圖示文字", max_length=4, default="#")
    color = models.CharField("標籤顏色", max_length=7, default="#3B6FE0")
    order = models.PositiveIntegerField("排序", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "看板分類"
        verbose_name_plural = "看板分類"

    def __str__(self):
        return self.name


class Board(models.Model):
    """看板：英文名稱 + 強制中文說明"""
    name = models.CharField("看板英文名稱", max_length=30, unique=True)
    zh_name = models.CharField("中文名稱", max_length=30)
    description = models.CharField("看板說明", max_length=200, blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="boards", verbose_name="分類")
    is_active = models.BooleanField("開放中", default=True)
    created_at = models.DateTimeField("建立時間", auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "看板"
        verbose_name_plural = "看板"

    def __str__(self):
        return f"{self.name}（{self.zh_name}）"

    def get_absolute_url(self):
        return reverse("board_detail", args=[self.name])


class PostQuerySet(models.QuerySet):
    def with_stats(self):
        return self.annotate(
            push_total=Count("comments", filter=Q(comments__kind="push"), distinct=True),
            boo_total=Count("comments", filter=Q(comments__kind="boo"), distinct=True),
            comment_total=Count("comments", distinct=True),
        ).annotate(score=models.F("push_total") - models.F("boo_total"))


class Post(models.Model):
    PREFIX_CHOICES = [
        ("討論", "討論"), ("問卦", "問卦"), ("請益", "請益"), ("心得", "心得"),
        ("分享", "分享"), ("新聞", "新聞"), ("情報", "情報"), ("閒聊", "閒聊"),
        ("問題", "問題"), ("選購", "選購"),
    ]
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name="posts", verbose_name="看板")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="posts", verbose_name="作者")
    prefix = models.CharField("分類前綴", max_length=4, choices=PREFIX_CHOICES, default="討論")
    title = models.CharField("標題", max_length=80)
    content = models.TextField("內文", help_text="貼上圖片網址或 YouTube 連結會自動顯示預覽")
    image = models.FileField(
        "上傳圖片（JPG／PNG）",
        upload_to="posts/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_jpg_png_image],
        help_text="支援本機上傳 .jpg / .jpeg / .png（上限 5 MB）",
    )
    image_url = models.URLField("封面圖片網址", blank=True)
    views = models.PositiveIntegerField("瀏覽數", default=0)
    created_at = models.DateTimeField("發文時間", default=timezone.now)

    objects = PostQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "文章"
        verbose_name_plural = "文章"

    def __str__(self):
        return f"[{self.prefix}] {self.title}"

    def get_absolute_url(self):
        return reverse("post_detail", args=[self.pk])

    @property
    def cover_src(self):
        return self.image.url if self.image else self.image_url


class Comment(models.Model):
    """推文：推 / 噓 / →"""
    KIND_CHOICES = [("push", "推"), ("boo", "噓"), ("arrow", "→")]
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments", verbose_name="文章")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comments", verbose_name="推文者")
    kind = models.CharField("類型", max_length=5, choices=KIND_CHOICES, default="push")
    content = models.CharField("推文內容", max_length=100, blank=True)
    image = models.FileField(
        "附圖（JPG／PNG）",
        upload_to="comments/%Y/%m/",
        blank=True,
        null=True,
        validators=[validate_jpg_png_image],
    )
    created_at = models.DateTimeField("推文時間", default=timezone.now)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "推文"
        verbose_name_plural = "推文"

    def __str__(self):
        return f"{self.get_kind_display()} {self.author}: {self.content[:20]}"


class Favorite(models.Model):
    """我的收藏看板 — 對應 Persona C"""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites", verbose_name="會員")
    board = models.ForeignKey(Board, on_delete=models.CASCADE, related_name="favorited_by", verbose_name="看板")
    created_at = models.DateTimeField("收藏時間", auto_now_add=True)

    class Meta:
        unique_together = ("user", "board")
        ordering = ["created_at"]
        verbose_name = "收藏看板"
        verbose_name_plural = "收藏看板"

    def __str__(self):
        return f"{self.user} ♥ {self.board.name}"


class BrowseHistory(models.Model):
    """最近瀏覽紀錄"""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="history", verbose_name="會員")
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="+", verbose_name="文章")
    viewed_at = models.DateTimeField("瀏覽時間", default=timezone.now)

    class Meta:
        unique_together = ("user", "post")
        ordering = ["-viewed_at"]
        verbose_name = "瀏覽紀錄"
        verbose_name_plural = "瀏覽紀錄"

    def __str__(self):
        return f"{self.user} → {self.post.title}"


# ===== Week 10、11：使用者回饋與行為紀錄 =====

class PageView(models.Model):
    """一次頁面瀏覽＋前景停留時間（id 由前端產生，停留時間會隨離開頁面時更新）"""
    id = models.UUIDField("瀏覽 ID", primary_key=True)
    visitor_id = models.CharField("訪客 ID", max_length=40, db_index=True)
    session_id = models.CharField("工作階段 ID", max_length=40, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="page_views", verbose_name="會員")
    path = models.CharField("網址路徑", max_length=255)
    page_type = models.CharField("頁面類型", max_length=20, db_index=True)
    referrer = models.CharField("來源頁", max_length=255, blank=True)
    viewport_w = models.PositiveIntegerField("視窗寬度", null=True, blank=True)
    dwell_ms = models.PositiveIntegerField("前景停留（毫秒）", default=0)
    created_at = models.DateTimeField("進入時間", default=timezone.now, db_index=True)
    updated_at = models.DateTimeField("最後更新", auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "頁面瀏覽／停留"
        verbose_name_plural = "頁面瀏覽／停留"

    def __str__(self):
        return f"{self.path}（{self.dwell_ms / 1000:.1f} 秒）"

    @property
    def dwell_seconds(self):
        return round(self.dwell_ms / 1000, 1)


class UserEvent(models.Model):
    """主要操作事件：搜尋、篩選、點文章、收藏、推文、發文…"""
    event_type = models.CharField("事件類型", max_length=30, db_index=True)
    visitor_id = models.CharField("訪客 ID", max_length=40, db_index=True)
    session_id = models.CharField("工作階段 ID", max_length=40, blank=True)
    page_view_id = models.UUIDField("所屬瀏覽 ID", null=True, blank=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="events", verbose_name="會員")
    path = models.CharField("網址路徑", max_length=255)
    page_type = models.CharField("頁面類型", max_length=20, db_index=True)
    target = models.CharField("操作目標", max_length=120, blank=True)
    detail = models.JSONField("細節", default=dict, blank=True)
    created_at = models.DateTimeField("時間", default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "操作事件"
        verbose_name_plural = "操作事件"

    def __str__(self):
        return f"{self.event_type} @ {self.path}"


class Reaction(models.Model):
    """按讚／倒讚：每位訪客對每個頁面一票，可改票或取消"""
    VALUE_CHOICES = [("up", "👍 讚"), ("down", "👎 倒讚")]
    visitor_id = models.CharField("訪客 ID", max_length=40)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="reactions", verbose_name="會員")
    path = models.CharField("網址路徑", max_length=255)
    page_type = models.CharField("頁面類型", max_length=20, db_index=True)
    value = models.CharField("評價", max_length=4, choices=VALUE_CHOICES)
    created_at = models.DateTimeField("建立時間", default=timezone.now)
    updated_at = models.DateTimeField("最後更新", auto_now=True)

    class Meta:
        unique_together = ("visitor_id", "path")
        ordering = ["-updated_at"]
        verbose_name = "按讚／倒讚"
        verbose_name_plural = "按讚／倒讚"

    def __str__(self):
        return f"{self.get_value_display()} {self.path}"


class Feedback(models.Model):
    """意見表單（文字回饋）"""
    CATEGORY_CHOICES = [
        ("ui", "介面設計"), ("feature", "功能建議"), ("bug", "錯誤回報"),
        ("content", "內容／看板"), ("other", "其他"),
    ]
    RATING_CHOICES = [(i, f"{i} 分") for i in range(1, 6)]
    visitor_id = models.CharField("訪客 ID", max_length=40, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="feedbacks", verbose_name="會員")
    path = models.CharField("填寫頁面", max_length=255, blank=True)
    page_type = models.CharField("頁面類型", max_length=20, blank=True)
    category = models.CharField("回饋類型", max_length=10, choices=CATEGORY_CHOICES, default="other")
    rating = models.PositiveSmallIntegerField("整體滿意度", choices=RATING_CHOICES, null=True, blank=True)
    message = models.TextField("意見內容", max_length=1000)
    nickname = models.CharField("暱稱", max_length=30, blank=True)
    created_at = models.DateTimeField("填寫時間", default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "意見回饋"
        verbose_name_plural = "意見回饋"

    def __str__(self):
        return f"[{self.get_category_display()}] {self.message[:30]}"
