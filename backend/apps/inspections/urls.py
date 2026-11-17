from django.urls import path
from . import views
urlpatterns = [
    path('',views.collection),
    path('options/',views.options),
    path('<uuid:inspection_id>/',views.detail),
    path('<uuid:inspection_id>/photos/',views.upload_photo),
    path('<uuid:inspection_id>/photos/<uuid:photo_id>/',views.photo),
    path('<uuid:inspection_id>/report.pdf',views.report_pdf),
]
