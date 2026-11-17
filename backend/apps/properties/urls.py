from django.urls import path
from . import views

urlpatterns = [
    path('', views.directory, name='properties-directory'),
    path('<uuid:property_id>/roof-trace/', views.roof_trace, name='property-roof-trace'),
    path('<uuid:property_id>/roof-trace/image/', views.roof_trace_image, name='property-roof-trace-image'),
    path('<uuid:property_id>/roof-asset/', views.roof_asset, name='property-roof-asset'),
    path('<uuid:property_id>/measurements/', views.measurements, name='property-measurements'),
    path('<uuid:property_id>/', views.detail, name='properties-detail'),
]
