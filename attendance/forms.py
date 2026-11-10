"""
attendance/forms.py
===================
Forms for managing teaching days, recording student daily attendance,
adjusting cumulative attendance records, and generating attendance reports.
"""

from django import forms
from .models import AttendanceRecord, TeachingDay, DailyAttendance


class TeachingDayForm(forms.ModelForm):
    """
    Form for HOD to declare and manage institutional teaching days.
    """

    class Meta:
        model = TeachingDay
        fields = ['date', 'department', 'batch', 'section', 'description']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'department': forms.Select(attrs={'class': 'form-select'}),
            'batch': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'e.g. 2026-2028'}),
            'section': forms.Select(attrs={'class': 'form-select'}, choices=[
                ('', 'All Sections (A & B)'),
                ('A', 'Section A'),
                ('B', 'Section B'),
            ]),
            'description': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'e.g. Theory & Lab Session, Regular Instruction',
            }),
        }


class AttendanceAdjustmentForm(forms.ModelForm):
    """
    Form for HOD to manually adjust a student's present days and teaching days.
    """

    class Meta:
        model = AttendanceRecord
        fields = ['present_days', 'teaching_days']
        widgets = {
            'present_days': forms.NumberInput(attrs={'class': 'form-input', 'min': 0}),
            'teaching_days': forms.NumberInput(attrs={'class': 'form-input', 'min': 1}),
        }

    def clean(self):
        cleaned_data = super().clean()
        present = cleaned_data.get('present_days')
        teaching = cleaned_data.get('teaching_days')

        if present is not None and teaching is not None:
            if present > teaching:
                self.add_error('present_days', 'Present days cannot exceed total teaching days.')

        return cleaned_data


class SingleAttendanceForm(forms.ModelForm):
    """
    Form for recording/updating an individual student's attendance on a date.
    """

    class Meta:
        model = DailyAttendance
        fields = ['student', 'date', 'status', 'remarks']
        widgets = {
            'student': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'remarks': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Optional notes...'}),
        }


class AttendanceReportFilterForm(forms.Form):
    """
    Filter form for periodic attendance reports (Monthly, 3-Month, 6-Month).
    """

    PERIOD_CHOICES = [
        ('1_MONTH', 'Monthly Report (Last 30 Days / Current Month)'),
        ('3_MONTH', '3-Month Report (Quarterly / Mid-Term)'),
        ('6_MONTH', '6-Month Report (Semester-Long)'),
        ('CUSTOM', 'Custom Date Range'),
    ]

    period = forms.ChoiceField(
        choices=PERIOD_CHOICES,
        initial='1_MONTH',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
    )
    batch = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'All Batches'}),
    )
    section = forms.ChoiceField(
        choices=[('', 'All Sections'), ('A', 'Section A'), ('B', 'Section B')],
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

