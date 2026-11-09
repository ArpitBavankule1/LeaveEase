"""
calendar_management/views.py
============================
Views for academic calendar date tracking, day types, holidays,
teaching days, and milestone management.
"""

import datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.models import Department, User
from .forms import AcademicCalendarDateForm
from .models import AcademicCalendar


@login_required
def calendar_overview(request):
    """
    Academic Calendar Hub.
    Displays scheduled dates, day types, holiday information,
    and teaching day specifications.
    """
    events = AcademicCalendar.objects.select_related('department', 'maintained_by')

    staff_profile = getattr(request.user, 'staff_profile', None)
    dept = staff_profile.department if staff_profile and staff_profile.department else None
    if dept:
        events = events.filter(Q(department=dept) | Q(department__isnull=True))

    day_type_filter = request.GET.get('day_type', '').strip()
    if day_type_filter:
        events = events.filter(Q(day_type=day_type_filter) | Q(event_type=day_type_filter))

    search_query = request.GET.get('q', '').strip()
    if search_query:
        events = events.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(holiday_info__icontains=search_query) |
            Q(teaching_day_info__icontains=search_query)
        )

    events = events.order_by('calendar_date', 'start_date')

    # Aggregates
    total_entries = events.count()
    teaching_days_count = events.filter(is_teaching_day=True).count()
    holidays_count = events.filter(is_holiday=True).count()
    exams_count = events.filter(Q(day_type=AcademicCalendar.DayType.EXAM) | Q(event_type='EXAM')).count()

    form = AcademicCalendarDateForm(request.POST or None)
    if request.method == 'POST':
        if not request.user.role == User.Role.HOD:
            raise PermissionDenied("Only HOD authorities can manage the academic calendar.")

        if form.is_valid():
            entry = form.save(commit=False)
            entry.maintained_by = request.user
            entry.save()
            messages.success(
                request,
                f'Academic calendar entry for {entry.calendar_date or entry.start_date} ({entry.get_day_type_display()}) registered successfully.'
            )
            return redirect('calendar_management:overview')
        else:
            messages.error(request, 'Please correct the errors in the calendar submission form.')

    context = {
        'events': events,
        'total_entries': total_entries,
        'teaching_days_count': teaching_days_count,
        'holidays_count': holidays_count,
        'exams_count': exams_count,
        'form': form,
        'day_type_filter': day_type_filter,
        'search_query': search_query,
        'active_section': 'calendar_overview',
    }
    return render(request, 'calendar_management/overview.html', context)


@login_required
@role_required(User.Role.HOD)
def create_calendar_date(request):
    """
    Dedicated view for HOD to declare a calendar date with Day Type,
    Holiday info, and Teaching Day specifications.
    """
    form = AcademicCalendarDateForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            entry = form.save(commit=False)
            entry.maintained_by = request.user
            entry.save()
            messages.success(
                request,
                f'Date {entry.calendar_date} ({entry.get_day_type_display()}) saved successfully.'
            )
            return redirect('calendar_management:overview')

    context = {
        'form': form,
        'page_heading': 'Add Academic Calendar Date',
        'active_section': 'calendar_add',
    }
    return render(request, 'calendar_management/create_date.html', context)


@login_required
def teaching_days_list(request):
    """
    Filtered view of all official teaching days in the academic calendar.
    """
    entries = AcademicCalendar.objects.filter(is_teaching_day=True).order_by('calendar_date', 'start_date')
    context = {
        'entries': entries,
        'total_count': entries.count(),
        'page_heading': 'Scheduled Teaching Days',
        'active_section': 'calendar_teaching_days',
    }
    return render(request, 'calendar_management/teaching_days.html', context)


@login_required
def holidays_list(request):
    """
    Filtered view of all official holidays in the academic calendar.
    """
    entries = AcademicCalendar.objects.filter(is_holiday=True).order_by('calendar_date', 'start_date')
    context = {
        'entries': entries,
        'total_count': entries.count(),
        'page_heading': 'Institutional Holidays',
        'active_section': 'calendar_holidays',
    }
    return render(request, 'calendar_management/holidays.html', context)


@login_required
@role_required(User.Role.HOD)
def delete_calendar_date(request, pk):
    """
    Deletes an academic calendar date entry.
    """
    entry = get_object_or_404(AcademicCalendar, pk=pk)
    if request.method == 'POST':
        title = entry.title or str(entry.calendar_date)
        entry.delete()
        messages.success(request, f'Academic calendar entry "{title}" deleted.')
    return redirect('calendar_management:overview')
