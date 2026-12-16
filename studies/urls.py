from django.urls import path

from . import views

app_name = "studies"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("studies/", views.study_list, name="study_list"),
]
