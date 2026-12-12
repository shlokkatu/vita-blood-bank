from django import forms
from django.core.exceptions import ValidationError
from .models import (
    BloodRequest, BloodInventory, BLOOD_GROUP_CHOICES
)

class BloodRequestForm(forms.ModelForm):
    prescription_acknowledged = forms.BooleanField(
        required=True,
        label="Doctor Prescription Acknowledgment",
        help_text="I confirm that I possess the original physical doctor prescription for blood transfusion and will present it at the blood bank counter during collection.",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

    class Meta:
        model = BloodRequest
        fields = [
            'requester_name', 'contact_number', 'patient_name',
            'relationship_to_patient', 'blood_group', 'units_requested',
            'hospital_name', 'city_location', 'urgency', 'message',
            'prescription_acknowledged'
        ]
        widgets = {
            'requester_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name of requester'}),
            'contact_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '10-digit mobile number'}),
            'patient_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Full name of patient admitted'}),
            'relationship_to_patient': forms.Select(attrs={'class': 'form-select'}),
            'blood_group': forms.Select(attrs={'class': 'form-select'}),
            'units_requested': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 10}),
            'hospital_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. City Civil Hospital, Room/Ward 4'}),
            'city_location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Pune, Maharashtra'}),
            'urgency': forms.Select(attrs={'class': 'form-select'}),
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Optional: Case history, required date/time'}),
        }

    def clean_units_requested(self):
        units = self.cleaned_data.get('units_requested')
        if not units or units < 1:
            raise ValidationError("Please request at least 1 unit.")
        if units > 10:
            raise ValidationError("Maximum 10 units can be reserved in a single online request. For bulk hospital emergency supplies, contact administration directly.")
        return units

    def clean_prescription_acknowledged(self):
        acknowledged = self.cleaned_data.get('prescription_acknowledged')
        if not acknowledged:
            raise ValidationError("You must acknowledge the requirement of the original physical doctor prescription.")
        return acknowledged


class AdminStockUpdateForm(forms.Form):
    blood_group = forms.ChoiceField(choices=BLOOD_GROUP_CHOICES, widget=forms.Select(attrs={'class': 'form-select'}))
    physical_units = forms.IntegerField(min_value=0, widget=forms.NumberInput(attrs={'class': 'form-control'}))
    configured_capacity = forms.IntegerField(min_value=1, widget=forms.NumberInput(attrs={'class': 'form-control'}))
    reason = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Reason for adjustment (e.g. Donation drive, stock recount)'})
    )


class TokenVerificationForm(forms.Form):
    token = forms.CharField(
        max_length=30,
        label="Reservation Token",
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg text-uppercase font-monospace text-center',
            'placeholder': 'VB-XXXX-XXXX',
            'autofocus': True
        })
    )


class BloodIssueConfirmationForm(forms.Form):
    prescription_verified = forms.BooleanField(
        required=True,
        initial=True,
        label="Original Doctor's Prescription Verified",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    id_proof_verified = forms.BooleanField(
        required=True,
        initial=True,
        label="Government Photo ID of Requester Verified",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    compatibility_checked = forms.BooleanField(
        required=True,
        initial=True,
        label="Cross-Match & Authorized Compatibility Testing Completed",
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )
    notes = forms.CharField(
        required=False,
        label="Blood Bag Serial Numbers & Staff Notes",
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'e.g. Blood Bag Batch #BB-90241, Cross-match verified by Dr. Kulkarni'})
    )
