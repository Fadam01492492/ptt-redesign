from django.urls import path

from . import api, stats, views

urlpatterns = [
    path("", views.home, name="home"),
    path("boards/", views.board_list, name="board_list"),
    path("bbs/<str:name>/", views.board_detail, name="board_detail"),
    path("bbs/<str:name>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("post/<int:pk>/", views.post_detail, name="post_detail"),
    path("post/<int:pk>/edit/", views.post_edit, name="post_edit"),
    path("post/new/", views.post_create, name="post_create"),
    path("search/", views.search, name="search"),
    path("me/", views.my_favorites, name="my_favorites"),
    path("signup/", views.signup, name="signup"),
    # Week 10、11：使用者回饋與行為紀錄
    path("api/track/", api.track, name="api_track"),
    path("api/reaction/", api.reaction, name="api_reaction"),
    path("api/feedback/", api.feedback, name="api_feedback"),
    path("stats/", stats.stats, name="stats"),
    path("stats/export/<str:kind>.csv", stats.export_csv, name="stats_export"),
]
