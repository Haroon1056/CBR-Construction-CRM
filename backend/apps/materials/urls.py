from django.urls import path
from . import views
urlpatterns=[
    path('overview/',views.overview),
    path('suppliers/',views.suppliers),path('suppliers/<uuid:pk>/',views.supplier_detail),
    path('materials/',views.materials),path('materials/<uuid:pk>/',views.material_detail),
    path('movements/',views.movements),path('stock/opening/',views.opening_stock),
    path('stock/adjust/',views.adjust_stock),path('stock/issue/',views.issue_project),
    path('orders/<uuid:pk>/pdf/',views.order_pdf_download),
    path('orders/',views.orders),path('orders/<uuid:pk>/',views.order_detail),
    path('orders/<uuid:pk>/status/',views.order_status),path('orders/<uuid:pk>/receive/',views.order_receive),
    path('projects/',views.projects),path('files/',views.files),path('files/<uuid:pk>/',views.file_detail),
]
