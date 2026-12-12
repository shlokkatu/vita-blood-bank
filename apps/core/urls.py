from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('about/', views.about_view, name='about'),
    path('services/', views.services_view, name='services'),
    path('faq/', views.faq_view, name='faq'),
    path('privacy-policy/', views.privacy_view, name='privacy'),
    path('disclaimer/', views.disclaimer_view, name='disclaimer'),
    path('health/', views.health_check_view, name='health_check'),
]
