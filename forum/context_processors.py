from django.db.models import Count

from .models import Board, Category


def sidebar(request):
    """每一頁左側導覽列需要的資料"""
    hot_boards = (
        Board.objects.filter(is_active=True)
        .annotate(n=Count("posts__comments"))
        .order_by("-n")[:6]
    )
    favorites = []
    if request.user.is_authenticated:
        favorites = [f.board for f in request.user.favorites.select_related("board")]
    return {
        "nav_categories": Category.objects.all(),
        "nav_hot_boards": hot_boards,
        "nav_favorites": favorites,
    }


def feedback(request):
    """頁尾「這個頁面有幫助嗎？👍 👎」需要的票數與自己的投票"""
    from .api import reaction_summary
    from .models import Feedback
    from .tracking import clean_visitor

    if request.path.startswith(("/admin/", "/api/", "/stats/")):
        return {}
    return {
        "page_reaction": reaction_summary(request.path, clean_visitor(request.COOKIES.get("ptt_vid"))),
        "feedback_categories": Feedback.CATEGORY_CHOICES,
    }
