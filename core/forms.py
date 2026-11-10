"""
core/forms.py
=============
Forms for the public LeaveEase website.
"""

from django import forms
from .models import ContactMessage


class ContactForm(forms.ModelForm):
    """
    Public Contact Us message form.
    Validates required fields, email format, and handles sanitization.
    """

    class Meta:
        model = ContactMessage
        fields = ['full_name', 'email', 'subject', 'message']
        widgets = {
            'full_name': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'Enter your full name',
                'required': 'required',
                'id': 'id_full_name',
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-input',
                'placeholder': 'Enter your official email',
                'required': 'required',
                'id': 'id_email',
            }),
            'subject': forms.Select(attrs={
                'class': 'form-select',
                'required': 'required',
                'id': 'id_subject',
            }),
            'message': forms.Textarea(attrs={
                'class': 'form-textarea',
                'placeholder': 'Type your message or inquiry here...',
                'rows': 5,
                'required': 'required',
                'id': 'id_message',
            }),
        }
        labels = {
            'full_name': 'Full Name',
            'email': 'Email Address',
            'subject': 'Subject',
            'message': 'Message',
        }

    def clean_full_name(self):
        name = self.cleaned_data.get('full_name', '').strip()
        if len(name) < 2:
            raise forms.ValidationError('Please enter a valid full name (at least 2 characters).')
        return name

    def clean_message(self):
        msg = self.cleaned_data.get('message', '').strip()
        if len(msg) < 10:
            raise forms.ValidationError('Message is too short. Please provide at least 10 characters.')
        return msg

