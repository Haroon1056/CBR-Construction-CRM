from django.urls import path
from . import views
urlpatterns=[
    path('overview/',views.overview),
    path('crews/',views.crews),
    path('crews/<uuid:crew_id>/',views.crew_detail),
    path('assignments/',views.assignments),
    path('assignments/<uuid:item_id>/',views.assignment_detail),
    path('availability/',views.availability),
    path('availability/<uuid:item_id>/',views.availability_detail),
    path('time-entries/',views.time_entries),
    path('projects/',views.project_choices),
]
