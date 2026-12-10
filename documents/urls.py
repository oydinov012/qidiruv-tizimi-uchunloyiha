from django.urls import path

from . import views

app_name = "documents"

urlpatterns = [
    path("", views.document_list, name="list"),
    path("yuklash/", views.upload, name="upload"),
    path("<int:pk>/ochirish/", views.delete, name="delete"),
    path("<int:pk>/pdf/", views.view_pdf, name="pdf"),
    path("holat/", views.status, name="status"),
]
