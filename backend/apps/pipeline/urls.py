from django.urls import path
from . import views

urlpatterns = [
    path('board/', views.board, name='pipeline-board'),
    path('<uuid:lead_id>/move/', views.move, name='pipeline-move'),
    path('<uuid:lead_id>/details/', views.details, name='pipeline-details'),
]
