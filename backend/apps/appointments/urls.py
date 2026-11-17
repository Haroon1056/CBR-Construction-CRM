from django.urls import path
from . import views
urlpatterns = [
    path('', views.collection),
    path('options/', views.options),
    path('summary/', views.summary),
    path('<uuid:appointment_id>/', views.detail),
    path('<uuid:appointment_id>/status/', views.status_change),
]
