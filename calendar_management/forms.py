"""
calendar_management/forms.py
============================
Forms for academic calendar date and schedule management.
"""

from django import forms
from .models import AcademicCalendar


class AcademicCalendarDateForm(forms.ModelForm):
    """
    Form for HOD to create or edit academic calendar dates, day types,
    holiday information, and teaching day specifications.
    """

    class Meta:
        model = AcademicCalendar
        fields = [
            'calendar_date',
            'day_type',
            'description',
            'is_holiday',
            'holiday_info',
            'is_teaching_day',
            'teaching_day_info',
            'department',
        ]
        widgets = {
            'calendar_date': forms.DateInput(attrs={'type': 'date', 'class': 'form-input'}),
            'day_type': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={
                'rows': 3,
                'class': 'form-textarea',
                'placeholder': 'Schedule notes, agenda, examination units, or institutional notice...',
            }),
            'is_holiday': forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
            'holiday_info': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'e.g. Independence Day, Diwali Vacation, New Year',
            }),
            'is_teaching_day': forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
            'teaching_day_info': forms.TextInput(attrs={
                'class': 'form-input',
                'placeholder': 'e.g. Full Day Instruction, Mid-Semester Review',
            }),
            'department': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        day_type = cleaned_data.get('day_type')
        is_holiday = cleaned_data.get('is_holiday')
        is_teaching_day = cleaned_data.get('is_teaching_day')

        if day_type == AcademicCalendar.DayType.HOLIDAY:
            cleaned_data['is_holiday'] = True
            cleaned_data['is_teaching_day'] = False
        elif day_type == AcademicCalendar.DayType.TEACHING_DAY:
            cleaned_data['is_teaching_day'] = True
            cleaned_data['is_holiday'] = False

        return cleaned_data

