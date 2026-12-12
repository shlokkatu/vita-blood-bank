from django import forms
from .models import CustomerSupportTicket

class CreateTicketForm(forms.ModelForm):
    class Meta:
        model = CustomerSupportTicket
        fields = ['subject', 'category', 'related_request_ref', 'message']
        widgets = {
            'subject': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Brief summary of your query'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'related_request_ref': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional: e.g. VBR-123456'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 5, 'placeholder': 'Explain your issue or question in detail...'}),
        }

class AdminTicketResponseForm(forms.ModelForm):
    class Meta:
        model = CustomerSupportTicket
        fields = ['admin_response', 'status']
        widgets = {
            'admin_response': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Write support team response here...'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
        }
