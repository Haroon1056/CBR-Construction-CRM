from django.urls import path
from .views import dashboard, export_csv

urlpatterns = [
    path('overview/', dashboard, name='m14-overview'),
    path('export/', export_csv, name='m14-export'),
]
