from django.contrib import admin

from .models import (
    Board, BrowseHistory, Category, Comment, Favorite, Feedback, PageView, Post, Reaction, UserEvent,
)
from .tracking import EVENT_LABELS, PAGE_LABELS


class BoardInline(admin.TabularInline):
    model = Board
    extra = 0
    fields = ("name", "zh_name", "is_active")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "icon", "color", "order", "board_count")
    list_editable = ("order",)
    prepopulated_fields = {"slug": ("name",)}
    inlines = [BoardInline]

    @admin.display(description="看板數")
    def board_count(self, obj):
        return obj.boards.count()


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    list_display = ("name", "zh_name", "category", "post_count", "is_active", "created_at")
    list_filter = ("category", "is_active")
    search_fields = ("name", "zh_name", "description")
    list_editable = ("is_active",)

    @admin.display(description="文章數")
    def post_count(self, obj):
        return obj.posts.count()


class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    fields = ("kind", "author", "content", "created_at")
    raw_id_fields = ("author",)


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("title", "prefix", "board", "author", "views", "comment_count", "created_at")
    list_filter = ("board__category", "board", "prefix", "created_at")
    search_fields = ("title", "content", "author__username")
    date_hierarchy = "created_at"
    raw_id_fields = ("author",)
    inlines = [CommentInline]

    @admin.display(description="推文數")
    def comment_count(self, obj):
        return obj.comments.count()


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("kind", "content", "author", "post", "created_at")
    list_filter = ("kind", "post__board")
    search_fields = ("content", "author__username", "post__title")
    raw_id_fields = ("author", "post")


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "board", "created_at")
    list_filter = ("board",)
    search_fields = ("user__username", "board__name")


@admin.register(BrowseHistory)
class BrowseHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "post", "viewed_at")
    search_fields = ("user__username", "post__title")
    raw_id_fields = ("post",)


# ===== Week 10、11：使用者回饋與行為紀錄（唯讀，資料由網站前台自動寫入） =====

class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(PageView)
class PageViewAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "page_label", "path", "dwell_seconds_col", "user", "visitor_short", "viewport_w")
    list_filter = ("page_type", "created_at")
    search_fields = ("path", "visitor_id", "user__username")
    date_hierarchy = "created_at"

    @admin.display(description="頁面", ordering="page_type")
    def page_label(self, obj):
        return PAGE_LABELS.get(obj.page_type, obj.page_type)

    @admin.display(description="前景停留（秒）", ordering="dwell_ms")
    def dwell_seconds_col(self, obj):
        return obj.dwell_seconds

    @admin.display(description="訪客")
    def visitor_short(self, obj):
        return obj.visitor_id[:8]


@admin.register(UserEvent)
class UserEventAdmin(ReadOnlyAdmin):
    list_display = ("created_at", "event_label", "page_label", "target", "detail", "user", "visitor_short")
    list_filter = ("event_type", "page_type", "created_at")
    search_fields = ("target", "path", "visitor_id", "user__username")
    date_hierarchy = "created_at"

    @admin.display(description="事件", ordering="event_type")
    def event_label(self, obj):
        return EVENT_LABELS.get(obj.event_type, obj.event_type)

    @admin.display(description="頁面", ordering="page_type")
    def page_label(self, obj):
        return PAGE_LABELS.get(obj.page_type, obj.page_type)

    @admin.display(description="訪客")
    def visitor_short(self, obj):
        return obj.visitor_id[:8]


@admin.register(Reaction)
class ReactionAdmin(ReadOnlyAdmin):
    list_display = ("updated_at", "value", "path", "page_type", "user")
    list_filter = ("value", "page_type")
    search_fields = ("path", "user__username")


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("created_at", "category", "rating", "message", "nickname", "path", "user")
    list_filter = ("category", "rating", "created_at")
    search_fields = ("message", "nickname", "path", "user__username")
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False
