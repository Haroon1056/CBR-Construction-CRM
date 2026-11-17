from django.urls import path
from . import views
urlpatterns = [
 path('overview/',views.overview),path('options/',views.options),
 path('invoices/',views.invoices),path('invoices/<uuid:pk>/',views.invoice_detail),
 path('invoices/<uuid:pk>/status/',views.invoice_status),path('invoices/<uuid:pk>/pdf/',views.pdf),
 path('payments/',views.payments),path('payments/<uuid:pk>/reverse/',views.payment_reverse),
 path('payment-files/',views.payment_files),path('payment-files/<uuid:pk>/',views.payment_file_download),
]
