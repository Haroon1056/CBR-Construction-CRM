from django.urls import path
from . import views

urlpatterns = [
    path('', views.collection, name='contracts-collection'),
    path('options/', views.options, name='contracts-options'),
    path('sign/<str:token>/', views.public_sign, name='contracts-public-sign'),
    path('<uuid:contract_id>/', views.detail, name='contracts-detail'),
    path('<uuid:contract_id>/status/', views.status, name='contracts-status'),
    path('<uuid:contract_id>/signing-link/', views.generate_signing_link, name='contracts-signing-link'),
    path('<uuid:contract_id>/contractor-sign/', views.contractor_sign, name='contracts-contractor-sign'),
    path('<uuid:contract_id>/contract.pdf', views.pdf, name='contracts-pdf'),
    path('<uuid:contract_id>/attachments/', views.attachments, name='contracts-attachments'),
    path('<uuid:contract_id>/attachments/<uuid:attachment_id>/', views.attachment_detail, name='contracts-attachment-detail'),
]
