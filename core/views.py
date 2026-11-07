"""
core/views.py
=============
Views for Landing Page, Academic Calendar, Attendance Management,
Leave Analytics Reports, and Staff / Student Administrative Oversight.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from accounts.models import Department, StaffProfile, StudentProfile, User
from leaves.models import LeaveApplication
from .forms import AcademicEventForm, AttendanceRecordForm, StudentAssignmentForm
from .models import AcademicEvent, AttendanceRecord


def home(request):
    """
    Public landing page.
    Redirects authenticated users straight to their dashboard.
    """
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    return render(request, 'core/home.html')


# ---------------------------------------------------------------------------
# Academic Calendar Management
# ---------------------------------------------------------------------------

@login_required
def academic_calendar_view(request):
    """
    Calendar view displaying academic milestones, exams, and holidays.
    Students and staff can view; HOD can add new events.
    """
    events = AcademicEvent.objects.all().order_by('start_date')
    form = AcademicEventForm() if request.user.is_hod else None

    context = {
        'events': events,
        'form': form,
    }
    return render(request, 'core/academic_calendar.html', context)


@login_required
@role_required(User.Role.HOD)
def add_calendar_event(request):
    """HOD endpoint to add a calendar event."""
    if request.method == 'POST':
        form = AcademicEventForm(request.POST)
        if form.is_valid():
            event = form.save(commit=False)
            event.created_by = request.user
            event.save()
            messages.success(request, f"Event '{event.title}' added to Academic Calendar.")
        else:
            messages.error(request, 'Please correct the errors in the event form.')
    return redirect('core:academic_calendar')


@login_required
@role_required(User.Role.HOD)
def delete_calendar_event(request, pk):
    """HOD endpoint to delete a calendar event."""
    if request.method == 'POST':
        event = get_object_or_404(AcademicEvent, pk=pk)
        title = event.title
        event.delete()
        messages.success(request, f"Event '{title}' removed from Academic Calendar.")
    return redirect('core:academic_calendar')


# ---------------------------------------------------------------------------
# Attendance Management
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD, User.Role.CLASS_TEACHER, User.Role.MENTOR)
def attendance_management_view(request):
    """
    Overview of student attendance percentages and low attendance warnings (<75%).
    """
    user = request.user
    if user.is_hod:
        staff_profile = getattr(user, 'staff_profile', None)
        if staff_profile and staff_profile.department:
            students = StudentProfile.objects.filter(department=staff_profile.department).select_related('user', 'department', 'attendance_record', 'mentor', 'class_teacher')
        else:
            students = StudentProfile.objects.all().select_related('user', 'department', 'attendance_record', 'mentor', 'class_teacher')
    elif user.is_class_teacher:
        students = StudentProfile.objects.filter(class_teacher=user).select_related('user', 'department', 'attendance_record')
    else:
        students = StudentProfile.objects.filter(mentor=user).select_related('user', 'department', 'attendance_record')

    # Ensure each student has an attendance record
    for s in students:
        if not hasattr(s, 'attendance_record'):
            AttendanceRecord.objects.create(student=s, total_classes=100, attended_classes=85)

    low_attendance_count = sum(1 for s in students if hasattr(s, 'attendance_record') and s.attendance_record.is_low_attendance)

    context = {
        'students': students,
        'total_students': students.count(),
        'low_attendance_count': low_attendance_count,
    }
    return render(request, 'core/attendance_management.html', context)


@login_required
@role_required(User.Role.HOD)
def update_student_attendance(request, student_id):
    """HOD endpoint to update attendance classes count for a student."""
    profile = get_object_or_404(StudentProfile, id=student_id)
    record, _ = AttendanceRecord.objects.get_or_create(student=profile)

    if request.method == 'POST':
        form = AttendanceRecordForm(request.POST, instance=record)
        if form.is_valid():
            form.save()
            messages.success(request, f"Attendance updated for {profile.roll_number} ({record.percentage}%).")
        else:
            messages.error(request, 'Invalid attendance input.')

    return redirect('core:attendance_management')


# ---------------------------------------------------------------------------
# Reports & Analytics (HOD)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD)
def hod_reports_view(request):
    """
    Comprehensive leave statistics, summary counts, and breakdown reports for HOD.
    """
    staff_profile = getattr(request.user, 'staff_profile', None)
    if staff_profile and staff_profile.department:
        leaves = LeaveApplication.objects.filter(student__student_profile__department=staff_profile.department)
    else:
        leaves = LeaveApplication.objects.all()

    total_applications = leaves.count()
    approved_count = leaves.filter(status=LeaveApplication.Status.APPROVED).count()
    rejected_count = leaves.filter(status=LeaveApplication.Status.REJECTED).count()
    pending_count = total_applications - approved_count - rejected_count

    full_day_count = leaves.filter(leave_type=LeaveApplication.LeaveType.FULL_DAY).count()
    half_day_count = leaves.filter(leave_type=LeaveApplication.LeaveType.HALF_DAY).count()

    rejection_by_mentor = leaves.filter(rejection_stage=LeaveApplication.Stage.MENTOR).count()
    rejection_by_ct = leaves.filter(rejection_stage=LeaveApplication.Stage.CLASS_TEACHER).count()
    rejection_by_hod = leaves.filter(rejection_stage=LeaveApplication.Stage.HOD).count()

    # Batch breakdown
    batch_stats = leaves.values('student__student_profile__batch').annotate(count=Count('id')).order_by('-count')

    # Approval rate
    approval_rate = round((approved_count / total_applications * 100), 1) if total_applications > 0 else 0.0

    context = {
        'total_applications': total_applications,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'pending_count': pending_count,
        'full_day_count': full_day_count,
        'half_day_count': half_day_count,
        'rejection_by_mentor': rejection_by_mentor,
        'rejection_by_ct': rejection_by_ct,
        'rejection_by_hod': rejection_by_hod,
        'batch_stats': batch_stats,
        'approval_rate': approval_rate,
    }
    return render(request, 'core/reports.html', context)


# ---------------------------------------------------------------------------
# Staff & Student Management (HOD)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD)
def staff_student_management_view(request):
    """
    HOD directory to oversee department faculty (Mentors, Class Teachers)
    and students, with the ability to assign/reassign reviewers.
    """
    staff_profile = getattr(request.user, 'staff_profile', None)
    dept = staff_profile.department if staff_profile else None

    if dept:
        staff_members = StaffProfile.objects.filter(department=dept).select_related('user', 'department')
        students = StudentProfile.objects.filter(department=dept).select_related('user', 'department', 'mentor', 'class_teacher')
    else:
        staff_members = StaffProfile.objects.all().select_related('user', 'department')
        students = StudentProfile.objects.all().select_related('user', 'department', 'mentor', 'class_teacher')

    mentors = User.objects.filter(role=User.Role.MENTOR, is_active=True)
    class_teachers = User.objects.filter(role=User.Role.CLASS_TEACHER, is_active=True)

    context = {
        'staff_members': staff_members,
        'students': students,
        'mentors': mentors,
        'class_teachers': class_teachers,
    }
    return render(request, 'core/staff_student_management.html', context)


@login_required
@role_required(User.Role.HOD)
def assign_student_reviewers(request, student_id):
    """
    HOD endpoint to update assigned Mentor and Class Teacher for a student.
    """
    profile = get_object_or_404(StudentProfile, id=student_id)
    if request.method == 'POST':
        mentor_id = request.POST.get('mentor')
        ct_id = request.POST.get('class_teacher')

        profile.mentor_id = mentor_id if mentor_id else None
        profile.class_teacher_id = ct_id if ct_id else None
        profile.save()

        messages.success(request, f"Reviewers updated for {profile.user.get_full_name()} ({profile.roll_number}).")

    return redirect('core:staff_student_management')
