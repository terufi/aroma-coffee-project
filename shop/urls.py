from django.urls import path
from . import views
from .reports import report_view, report_download 

app_name = 'shop'

urlpatterns = [
    path('', views.product_list, name='product_list'),
    path('product/<slug:slug>/', views.product_detail, name='product_detail'),
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:product_id>/', views.cart_add, name='cart_add'),
    path('cart/remove/<int:product_id>/', views.cart_remove, name='cart_remove'),
    path('checkout/', views.checkout, name='checkout'),
    
    # Маршруты для отчётов (добавь их, если их нет)
    path('reports/', report_view, name='report'),
    path('reports/download/', report_download, name='report_download'),
]