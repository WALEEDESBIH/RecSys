from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),

    # UI
    path("recommend", views.recommend_ui, name="recommend_ui"),
    path("recommend/", views.recommend_ui, name="recommend_ui_slash"),

    # APIs
    path("api/recommend", views.recommend_api, name="recommend_api"),
    path("api/recommend/", views.recommend_api, name="recommend_api_slash"),

    path("api/chat", views.chat_api, name="chat_api"),
    path("api/chat/", views.chat_api, name="chat_api_slash"),

    path("api/reset", views.reset_api, name="reset_api"),
    path("api/reset/", views.reset_api, name="reset_api_slash"),
]
