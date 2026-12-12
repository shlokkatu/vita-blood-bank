from django.shortcuts import render
from django.http import JsonResponse
from apps.blood_bank.models import BloodInventory
from apps.blood_bank.services import InventoryReservationService

def home_view(request):
    InventoryReservationService.ensure_blood_groups_exist()
    inventories = BloodInventory.objects.all().order_by('blood_group')
    return render(request, 'core/home.html', {
        'inventories': inventories,
        'title': 'Vita Blood Bank - Home'
    })

def about_view(request):
    return render(request, 'core/about.html', {'title': 'About Us - Vita Blood Bank'})

def services_view(request):
    return render(request, 'core/services.html', {'title': 'Our Services'})

def faq_view(request):
    return render(request, 'core/faq.html', {'title': 'Help & Frequently Asked Questions'})

def privacy_view(request):
    return render(request, 'core/privacy.html', {'title': 'Privacy Policy'})

def disclaimer_view(request):
    return render(request, 'core/disclaimer.html', {'title': 'Regulatory & Medical Disclaimer'})

def health_check_view(request):
    return JsonResponse({
        'status': 'healthy',
        'service': 'Vita Blood Bank',
        'version': '1.0.0'
    })
