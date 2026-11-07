"""
core/forms.py
=============
Forms for Academic Calendar, Attendance Management, and Student Assignments.
"""

from django import forms
from .models import AcademicEvent, AttendanceRecord
from accounts.models import StudentProfile, User


class AcademicEventForm(forms.ModelForm):
    """Form to create or update an Academic Calendar event."""

    class Meta:
        model = AcademicEvent
        fields = ['title', 'event_type', 'department', 'start_date', 'end_date', 'description']
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Optional description or notes...'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start = cleaned_data.get('start_date')
        end = cleaned_data.get('end_date')
        if start and end and end < start:
            self.add_error('end_date', 'End Date cannot be earlier than Start Date.')
        return cleaned_data


class AttendanceRecordForm(forms.ModelForm):
    """Form to update attendance counts for a student."""

    class Meta:
        model = AttendanceRecord
        fields = ['total_classes', 'attended_classes']

    def clean(self):
        cleaned_data = super().clean()
        total = cleaned_data.get('total_classes', 0)
        attended = cleaned_data.get('attended_classes', 0)
        if attended > total:
            self.add_error('attended_classes', 'Attended classes cannot exceed total classes.')
        return cleaned_data


class StudentAssignmentForm(forms.ModelForm):
    """Form for HOD to assign/reassign mentor and class teacher."""

    class Meta:
        model = StudentProfile
        fields = ['mentor', 'class_teacher']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['mentor'].queryset = User.objects.filter(role=User.Role.MENTOR, is_active=True)
        self.fields['class_teacher'].queryset = User.objects.filter(role=User.Role.CLASS_TEACHER, is_active=True)

