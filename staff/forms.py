"""
staff/forms.py
==============
Forms for faculty reviews, mentor decisions, class teacher approvals,
HOD final reviews, academic calendar management, and attendance updates.
"""

from django import forms
from attendance.models import AttendanceRecord
from calendar_management.models import AcademicCalendar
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


class ClassTeacherReviewForm(forms.Form):
    """
    Form for assigned Class Teachers to record their Stage 2 review decision and remarks.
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
            'placeholder': 'Enter official Class Teacher remarks, observations, or feedback...',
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


class HODReviewForm(forms.Form):
    """
    Form for Head of Department (HOD) to record final approval or rejection decision and remarks.
    """

    decision = forms.ChoiceField(
        choices=[
            (Approval.Decision.APPROVED, 'Final Approve'),
            (Approval.Decision.REJECTED, 'Final Reject'),
        ],
        widget=forms.HiddenInput(),
    )
    remark = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'class': 'form-textarea',
            'placeholder': 'Enter official HOD final remarks, observations, or directives...',
        }),
        required=False,
        help_text='Remarks are optional for final approval, but mandatory for rejection.',
    )

    def clean(self):
        cleaned_data = super().clean()
        decision = cleaned_data.get('decision')
        remark = (cleaned_data.get('remark') or '').strip()

        if decision == Approval.Decision.REJECTED and not remark:
            self.add_error('remark', 'Remarks are mandatory when rejecting a leave application.')

        return cleaned_data


class AcademicCalendarForm(forms.ModelForm):
    """
    Form for HOD to create and update institutional calendar milestones and events.
    """

    class Meta:
        model = AcademicCalendar
        fields = ['title', 'event_type', 'department', 'start_date', 'end_date', 'description']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'e.g. Mid-Term Examinations, Deepavali Break, Sports Day',
            }),
            'event_type': forms.Select(attrs={'class': 'form-select'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'start_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'end_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'description': forms.Textarea(attrs={
                'rows': 3,
                'class': 'form-textarea',
                'placeholder': 'Optional details, affected batches, or examination scope...',
            }),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get('start_date')
        end_date = cleaned_data.get('end_date')

        if start_date and end_date and end_date < start_date:
            self.add_error('end_date', 'End Date cannot be earlier than Start Date.')

        return cleaned_data


class AttendanceRecordForm(forms.ModelForm):
    """
    Form for HOD to manually adjust student attendance numbers.
    """

    class Meta:
        model = AttendanceRecord
        fields = ['total_classes', 'attended_classes']
        widgets = {
            'total_classes': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
            'attended_classes': forms.NumberInput(attrs={'class': 'form-input', 'min': 0}),
        }

    def clean(self):
        cleaned_data = super().clean()
        total = cleaned_data.get('total_classes')
        attended = cleaned_data.get('attended_classes')

        if total is not None and attended is not None and attended > total:
            self.add_error('attended_classes', 'Attended classes cannot exceed total scheduled classes.')

        return cleaned_data
