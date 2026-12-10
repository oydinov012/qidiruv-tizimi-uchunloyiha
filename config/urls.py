"""Asosiy URL'lar: hujjatlar va qidiruv ilovalari shu yerda ulanadi."""
from django.urls import include, path

urlpatterns = [
    path("", include("search.urls")),
    path("hujjatlar/", include("documents.urls")),
]
