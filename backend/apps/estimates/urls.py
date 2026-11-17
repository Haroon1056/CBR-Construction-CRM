from django.urls import path
from . import views
urlpatterns = [
    path('',views.collection,name='estimates-list'),
    path('options/',views.options,name='estimates-options'),
    path('<uuid:estimate_id>/',views.detail,name='estimates-detail'),
    path('<uuid:estimate_id>/status/',views.change_status,name='estimates-status'),
    path('<uuid:estimate_id>/proposal.pdf',views.pdf,name='estimates-pdf'),
]
