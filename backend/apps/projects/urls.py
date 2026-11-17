from django.urls import path
from . import views
urlpatterns=[
    path('',views.collection,name='projects-collection'),
    path('options/',views.options,name='projects-options'),
    path('<uuid:project_id>/',views.detail,name='projects-detail'),
    path('<uuid:project_id>/status/',views.status,name='projects-status'),
    path('<uuid:project_id>/tasks/',views.tasks,name='projects-tasks'),
    path('<uuid:project_id>/tasks/<uuid:item_id>/',views.task_detail,name='projects-task-detail'),
    path('<uuid:project_id>/expenses/',views.expenses,name='projects-expenses'),
    path('<uuid:project_id>/expenses/<uuid:item_id>/',views.expense_detail,name='projects-expense-detail'),
    path('<uuid:project_id>/materials/',views.materials,name='projects-materials'),
    path('<uuid:project_id>/materials/<uuid:item_id>/',views.material_detail,name='projects-material-detail'),
    path('<uuid:project_id>/crew/',views.crew,name='projects-crew'),
    path('<uuid:project_id>/updates/',views.updates,name='projects-updates'),
    path('<uuid:project_id>/documents/',views.documents,name='projects-documents'),
    path('<uuid:project_id>/documents/<uuid:item_id>/',views.document_detail,name='projects-document-detail'),
    path('<uuid:project_id>/photos/',views.photos,name='projects-photos'),
    path('<uuid:project_id>/photos/<uuid:item_id>/',views.photo_detail,name='projects-photo-detail'),
]
