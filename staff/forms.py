"""
staff/forms.py
==============
Forms for faculty reviews, mentor decisions, and remarks.
"""

from django import forms
from leave_management.models import Approval


class MentorReviewForm(forms.Form):
    """
    Form for assigned Mentors to record their review decision and remarks.
    """

    decision = forms.ChoiceField(
        choices=[
            (Approval.Decision.APPROVED, 'Approve'),
            (Approval.Decision.REJECTED, 'Reject'),
        ],
        widget=forms.HiddenInput(),
    )
    remark = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'class': 'form-textarea',
            'placeholder': 'Enter official mentor remarks or justification...',
        }),
        required=False,
        help_text='Remarks are optional for approval, but mandatory for rejection.',
    )

    def clean(self):
        cleaned_data = super().clean()
        decision = cleaned_data.get('decision')
        remark = (cleaned_data.get('remark') or '').strip()

        if decision == Approval.Decision.REJECTED and not remark:
            self.add_error('remark', 'Remarks are mandatory when rejecting a leave application.')

        return cleaned_data
