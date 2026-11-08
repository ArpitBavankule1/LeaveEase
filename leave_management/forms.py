"""
leave_management/forms.py
=========================
Django forms for leave applications, multi-file proof uploads,
file type & size verification, and approval decision processing.
"""

import os
from django import forms
from django.core.exceptions import ValidationError
from .models import LeaveApplication, LeaveDocument, Approval


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """FileField that handles multiple file selections in a single input."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={'multiple': True, 'accept': '.pdf,.jpg,.jpeg,.png'}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            result = [single_file_clean(d, initial) for d in data]
        else:
            result = [single_file_clean(data, initial)] if data else []
        return result


class LeaveApplicationForm(forms.ModelForm):
    """
    Form for students to submit leave applications according to the
    college leave application format.
    """

    proof_documents = MultipleFileField(
        required=False,
        help_text='Optional supporting documents (.pdf, .jpg, .jpeg, .png). Maximum 5 files, 5MB each.',
    )

    class Meta:
        model = LeaveApplication
        fields = ['leave_type', 'half_day_session', 'from_date', 'to_date', 'reason']
        widgets = {
            'leave_type': forms.Select(attrs={'class': 'form-select'}),
            'half_day_session': forms.Select(attrs={'class': 'form-select'}),
            'from_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'to_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'reason': forms.Textarea(attrs={
                'rows': 4,
                'class': 'form-textarea',
                'placeholder': 'State the detailed reason for your leave request...',
            }),
        }

    def clean(self):
        cleaned_data = super().clean()
        from_date = cleaned_data.get('from_date')
        to_date = cleaned_data.get('to_date')
        leave_type = cleaned_data.get('leave_type')
        half_day_session = cleaned_data.get('half_day_session')

        # 1. Date Range Validation
        if from_date and to_date:
            if to_date < from_date:
                self.add_error('to_date', 'To Date cannot be earlier than From Date.')

            if leave_type == LeaveApplication.LeaveType.HALF_DAY:
                if from_date != to_date:
                    self.add_error('to_date', 'Half-day leave must be on a single date (From Date = To Date).')
                if half_day_session == LeaveApplication.HalfDaySession.NOT_APPLICABLE:
                    self.add_error('half_day_session', 'Please select Forenoon or Afternoon for half-day leave.')

        # 2. Document Upload Validation
        proof_files = cleaned_data.get('proof_documents') or []

        # Enforce maximum 5 documents
        if len(proof_files) > 5:
            raise ValidationError('You can upload a maximum of 5 supporting proof documents.')

        allowed_extensions = ['.pdf', '.jpg', '.jpeg', '.png']
        max_size_bytes = 5 * 1024 * 1024  # 5 MB

        for uploaded_file in proof_files:
            if not uploaded_file:
                continue

            # File size validation
            if uploaded_file.size > max_size_bytes:
                raise ValidationError(
                    f"File '{uploaded_file.name}' ({uploaded_file.size / (1024*1024):.1f}MB) exceeds the maximum limit of 5MB."
                )

            # Extension validation
            ext = os.path.splitext(uploaded_file.name)[1].lower()
            if ext not in allowed_extensions:
                raise ValidationError(
                    f"Unsupported file format '{ext}'. Allowed formats: {', '.join(allowed_extensions)}"
                )

            # Magic bytes / real file type inspection
            uploaded_file.seek(0)
            header = uploaded_file.read(16)
            uploaded_file.seek(0)

            is_valid_type = False
            if ext == '.pdf' and header.startswith(b'%PDF-'):
                is_valid_type = True
            elif ext in ['.jpg', '.jpeg'] and header.startswith(b'\xff\xd8\xff'):
                is_valid_type = True
            elif ext == '.png' and header.startswith(b'\x89PNG\r\n\x1a\n'):
                is_valid_type = True

            if not is_valid_type:
                raise ValidationError(
                    f"File '{uploaded_file.name}' has an invalid or corrupted file signature for extension '{ext}'."
                )

        return cleaned_data

