"""
leaves/forms.py
===============
Forms for leave submission, document upload validation, and review approvals.
"""

import os
from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import LeaveApplication, LeaveDocument, ApprovalStep


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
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
    Form for students to submit leave requests.
    Validates dates and multiple optional proof documents.
    """

    proof_documents = MultipleFileField(
        required=False,
        help_text='Optional proof files (.pdf, .jpg, .jpeg, .png). Maximum 5MB per file.',
    )

    class Meta:
        model = LeaveApplication
        fields = ['leave_type', 'half_day_session', 'from_date', 'to_date', 'reason']
        widgets = {
            'from_date': forms.DateInput(attrs={'type': 'date'}),
            'to_date': forms.DateInput(attrs={'type': 'date'}),
            'reason': forms.Textarea(attrs={'rows': 4, 'placeholder': 'State the reason for leave clearly...'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        from_date = cleaned_data.get('from_date')
        to_date = cleaned_data.get('to_date')
        leave_type = cleaned_data.get('leave_type')
        half_day_session = cleaned_data.get('half_day_session')

        if from_date and to_date:
            if to_date < from_date:
                self.add_error('to_date', 'To Date cannot be earlier than From Date.')

            if leave_type == LeaveApplication.LeaveType.HALF_DAY:
                if from_date != to_date:
                    self.add_error('to_date', 'Half-day leave must be on a single date (From Date = To Date).')
                if half_day_session == LeaveApplication.HalfDaySession.NOT_APPLICABLE:
                    self.add_error('half_day_session', 'Please select either Forenoon or Afternoon for half-day leave.')

        # Validate uploaded files
        proof_files = cleaned_data.get('proof_documents') or []
        allowed_extensions = getattr(settings, 'ALLOWED_DOCUMENT_EXTENSIONS', ['.pdf', '.jpg', '.jpeg', '.png'])
        max_size_bytes = getattr(settings, 'MAX_DOCUMENT_SIZE_MB', 5) * 1024 * 1024

        for uploaded_file in proof_files:
            if not uploaded_file:
                continue
            ext = os.path.splitext(uploaded_file.name)[1].lower()
            if ext not in allowed_extensions:
                raise ValidationError(
                    f"Unsupported file format '{ext}'. Allowed formats: {', '.join(allowed_extensions)}"
                )
            if uploaded_file.size > max_size_bytes:
                max_mb = max_size_bytes // (1024 * 1024)
                raise ValidationError(
                    f"File '{uploaded_file.name}' exceeds the maximum allowed size of {max_mb}MB."
                )

        return cleaned_data


class ApprovalActionForm(forms.Form):
    """
    Form for Mentor, Class Teacher, and HOD to record their decision.
    """

    action = forms.ChoiceField(
        choices=ApprovalStep.Action.choices,
        widget=forms.RadioSelect(attrs={'class': 'action-radio'}),
        help_text='Select whether to approve or reject this application.',
    )
    remarks = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': 'Enter remarks or justification for your decision...',
        }),
        required=False,
    )

    def clean(self):
        cleaned_data = super().clean()
        action = cleaned_data.get('action')
        remarks = (cleaned_data.get('remarks') or '').strip()

        # Rejections must have a remark
        if action == ApprovalStep.Action.REJECTED and not remarks:
            self.add_error('remarks', 'Remarks are required when rejecting an application.')

        return cleaned_data
