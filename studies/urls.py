from django.urls import path

from . import views

app_name = "studies"

# 앱 주소록
urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("studies/", views.study_list, name="study_list"),
    path("studies/<int:pk>/", views.study_detail, name="study_detail"),
    path("studies/<int:pk>/posts/new/", views.post_create, name="post_create"),
    path("posts/<int:pk>/", views.post_detail, name="post_detail"),
    path("posts/<int:pk>/edit/", views.post_edit, name="post_edit"),
    path("posts/<int:pk>/delete/", views.post_delete, name="post_delete"),
    path(
        "posts/<int:pk>/comments/new/", views.comment_create, name="comment_create"
    ),
]
