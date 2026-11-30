"""
staff/views.py
==============
Views for faculty authorities (Mentor, Class Teacher, HOD).

Implements the complete Mentor Dashboard:
1. Overview
2. Pending Requests
3. Approved Requests
4. Rejected Requests
5. Student Profiles
6. Application Review & Decision processing (Approve / Reject with audit trail)
7. Individual Student Profile Details
"""

import mimetypes
import os
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.models import User
from attendance.models import AttendanceRecord
from calendar_management.models import AcademicCalendar
from leave_management.models import LeaveApplication, LeaveDocument, Approval
from staff.forms import (
    MentorReviewForm,
    ClassTeacherReviewForm,
    HODReviewForm,
    AcademicCalendarForm,
    AttendanceRecordForm,
)
from staff.models import StaffProfile
from students.models import StudentProfile


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _get_mentor_profile(user):
    """Returns the staff profile for the faculty member."""
    return getattr(user, 'staff_profile', None)


# ---------------------------------------------------------------------------
# 1. Mentor Overview
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_overview(request):
    """
    Section 1: Mentor Dashboard Overview.
    Displays metrics for assigned students, pending review counts, and recent requests.
    """
    staff_profile = _get_mentor_profile(request.user)
    mentored_students = StudentProfile.objects.filter(mentor=request.user)
    applications = LeaveApplication.objects.filter(student__mentor=request.user)

    pending_count = applications.filter(status=LeaveApplication.Status.PENDING_MENTOR).count()
    approved_count = applications.filter(
        approvals__level=Approval.Level.MENTOR,
        approvals__decision=Approval.Decision.APPROVED,
    ).distinct().count()
    rejected_count = applications.filter(
        status=LeaveApplication.Status.REJECTED,
        rejection_stage='MENTOR',
    ).distinct().count()
    students_count = mentored_students.count()

    recent_pending = applications.filter(
        status=LeaveApplication.Status.PENDING_MENTOR
    ).select_related('student__user', 'student__department').prefetch_related('documents').order_by('-created_at')[:5]

    mentored_students_count = StudentProfile.objects.filter(mentor=request.user).count()
    pending_mentor_count = LeaveApplication.objects.filter(
        student__mentor=request.user,
        status=LeaveApplication.Status.PENDING_MENTOR,
    ).count()

    context = {
        'staff_profile': staff_profile,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'students_count': students_count,
        'mentored_students_count': mentored_students_count,
        'pending_mentor_count': pending_mentor_count,
        'recent_pending': recent_pending,
        'active_section': 'overview',
    }
    return render(request, 'staff/mentor/overview.html', context)


# ---------------------------------------------------------------------------
# 2. Pending Requests
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_pending_requests(request):
    """
    Section 2: Pending leave requests awaiting Stage 1 (Mentor) decision.
    Strictly limited to students assigned to this mentor.
    """
    applications = LeaveApplication.objects.filter(
        student__mentor=request.user,
        status=LeaveApplication.Status.PENDING_MENTOR,
    ).select_related('student__user', 'student__department').prefetch_related('documents').order_by('-created_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'page_heading': 'Pending Review Requests (Stage 1: Mentor)',
        'active_section': 'pending',
    }
    return render(request, 'staff/mentor/pending_requests.html', context)


# ---------------------------------------------------------------------------
# 3. Approved Requests
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_approved_requests(request):
    """
    Section 3: Applications of assigned students that this mentor approved.
    """
    applications = LeaveApplication.objects.filter(
        student__mentor=request.user,
        approvals__level=Approval.Level.MENTOR,
        approvals__decision=Approval.Decision.APPROVED,
    ).select_related('student__user', 'student__department').prefetch_related('approvals').distinct().order_by('-updated_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'page_heading': 'Approved Requests (Mentor Verified)',
        'active_section': 'approved',
    }
    return render(request, 'staff/mentor/approved_requests.html', context)


# ---------------------------------------------------------------------------
# 4. Rejected Requests
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_rejected_requests(request):
    """
    Section 4: Applications rejected at the Mentor stage.
    """
    applications = LeaveApplication.objects.filter(
        student__mentor=request.user,
        status=LeaveApplication.Status.REJECTED,
        rejection_stage='MENTOR',
    ).select_related('student__user', 'student__department').prefetch_related('approvals').distinct().order_by('-updated_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'page_heading': 'Rejected Requests (Stage 1)',
        'active_section': 'rejected',
    }
    return render(request, 'staff/mentor/rejected_requests.html', context)


# ---------------------------------------------------------------------------
# 5. Student Profiles
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_student_profiles(request):
    """
    Section 5: Complete list of all students assigned to this mentor.
    """
    students = StudentProfile.objects.filter(
        mentor=request.user
    ).select_related('user', 'department', 'class_teacher', 'attendance_record').prefetch_related('leave_applications').order_by('roll_number')

    context = {
        'students': students,
        'total_count': students.count(),
        'page_heading': 'My Mentored Students',
        'active_section': 'students',
    }
    return render(request, 'staff/mentor/student_profiles.html', context)


# ---------------------------------------------------------------------------
# Student Detail View (from Student Profiles list)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_student_detail(request, pk):
    """
    Detailed academic and attendance profile of an assigned student.
    Strict object-level access control enforced.
    """
    student_profile = get_object_or_404(
        StudentProfile.objects.select_related('user', 'department', 'class_teacher', 'attendance_record'),
        pk=pk
    )

    if student_profile.mentor != request.user:
        raise PermissionDenied("Access denied. You are not the assigned Mentor for this student.")

    applications = student_profile.leave_applications.order_by('-created_at')

    context = {
        'student_profile': student_profile,
        'applications': applications,
        'attendance': getattr(student_profile, 'attendance_record', None),
        'active_section': 'students',
    }
    return render(request, 'staff/mentor/student_detail.html', context)


# ---------------------------------------------------------------------------
# Application Review & Decision Processing (Approve / Reject)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER)
def mentor_application_detail(request, pk):
    """
    Detailed review page for a specific leave application.
    Displays:
    - Complete student profile
    - Complete original leave application & dates
    - All attached proof documents
    - Review action form (Approve / Reject with remarks)

    Security:
    - Only the assigned Mentor can view or decide on this application.
    - Prevents duplicate decisions.
    - Uses database transactions.
    """
    application = get_object_or_404(
        LeaveApplication.objects.select_related(
            'student__user',
            'student__department',
            'student__class_teacher',
            'student__attendance_record',
        ).prefetch_related('documents', 'approvals__authority'),
        pk=pk
    )

    # Security: Only assigned mentor can access
    if application.student.mentor != request.user:
        raise PermissionDenied("Access denied. You are not the assigned Mentor for this student.")

    approvals = application.approvals.order_by('decision_date')
    documents = application.documents.all()
    mentor_approval = approvals.filter(level=Approval.Level.MENTOR).first()

    form = MentorReviewForm(request.POST or None)

    if request.method == 'POST':
        # Check if already reviewed at Mentor level
        if mentor_approval or application.status != LeaveApplication.Status.PENDING_MENTOR:
            messages.error(request, 'This leave application has already been reviewed at the Mentor stage.')
            return redirect('staff:mentor_application_detail', pk=pk)

        if form.is_valid():
            decision = form.cleaned_data['decision']
            remark = form.cleaned_data.get('remark', '').strip()

            with transaction.atomic():
                app_locked = LeaveApplication.objects.select_for_update().select_related('student__user', 'student__class_teacher').get(pk=pk)
                if app_locked.status != LeaveApplication.Status.PENDING_MENTOR or Approval.objects.filter(application=app_locked, level=Approval.Level.MENTOR).exists():
                    messages.error(request, 'This leave application has already been reviewed at the Mentor stage.')
                    return redirect('staff:mentor_application_detail', pk=pk)

                # 1. Record Mentor Approval entry
                Approval.objects.create(
                    application=app_locked,
                    level=Approval.Level.MENTOR,
                    authority=request.user,
                    decision=decision,
                    remark=remark,
                )

                if decision == Approval.Decision.APPROVED:
                    # Advance to Stage 2: Class Teacher
                    app_locked.status = LeaveApplication.Status.PENDING_TEACHER
                    app_locked.save()
                    teacher_name = app_locked.student.class_teacher.get_full_name() if app_locked.student.class_teacher else 'Assigned Class Teacher'
                    messages.success(
                        request,
                        f'Leave application #{app_locked.id} approved successfully and forwarded to Class Teacher ({teacher_name}).'
                    )
                else:
                    # Halt workflow: REJECTED at Stage 1
                    app_locked.status = LeaveApplication.Status.REJECTED
                    app_locked.rejection_stage = 'MENTOR'
                    app_locked.save()
                    messages.warning(
                        request,
                        f'Leave application #{app_locked.id} has been rejected with official remarks saved.'
                    )

            return redirect('staff:mentor_pending')

    context = {
        'application': application,
        'student': application.student,
        'attendance': getattr(application.student, 'attendance_record', None),
        'approvals': approvals,
        'documents': documents,
        'mentor_approval': mentor_approval,
        'form': form,
        'is_pending_mentor': application.status == LeaveApplication.Status.PENDING_MENTOR and not mentor_approval,
        'active_section': 'pending',
    }
    return render(request, 'staff/mentor/application_detail.html', context)


# ---------------------------------------------------------------------------
# Protected Document Download
# ---------------------------------------------------------------------------

@login_required
def download_document(request, pk):
    """
    Secure document download endpoint ensuring private files cannot be accessed
    by unauthorized parties.
    """
    document = get_object_or_404(LeaveDocument, pk=pk)
    student_profile = document.application.student

    # Verify authorization
    is_authorized = False
    if request.user.role == User.Role.STUDENT and student_profile.user == request.user:
        is_authorized = True
    elif request.user.role in [User.Role.MENTOR, User.Role.CLASS_TEACHER] and (
        student_profile.mentor == request.user or student_profile.class_teacher == request.user
    ):
        is_authorized = True
    elif request.user.role == User.Role.HOD:
        is_authorized = True

    if not is_authorized:
        return HttpResponseForbidden('You do not have permission to view or download this document.')

    if not document.file or not os.path.exists(document.file.path):
        raise Http404('The requested file was not found on the server.')

    mime_type, _ = mimetypes.guess_type(document.file.path)
    return FileResponse(
        open(document.file.path, 'rb'),
        content_type=mime_type or 'application/octet-stream',
        as_attachment=False,  # Can preview inline in browser
        filename=document.file_name or os.path.basename(document.file.name)
    )


# ---------------------------------------------------------------------------
# Class Teacher Dashboard Views (Stage 2 Review Authority)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.CLASS_TEACHER)
def teacher_overview(request):
    """
    Class Teacher Section 1: Overview & Summary Metrics.
    Displays metrics for assigned students in their class, pending Stage 2 reviews,
    and recent mentor-approved leave requests.
    """
    staff_profile = _get_mentor_profile(request.user)
    assigned_students = StudentProfile.objects.filter(class_teacher=request.user)
    applications = LeaveApplication.objects.filter(student__class_teacher=request.user)

    # Must see only applications approved by Mentor and awaiting Class Teacher
    pending_count = applications.filter(status=LeaveApplication.Status.PENDING_TEACHER).count()
    approved_count = applications.filter(
        approvals__level=Approval.Level.CLASS_TEACHER,
        approvals__decision=Approval.Decision.APPROVED,
    ).distinct().count()
    rejected_count = applications.filter(
        status=LeaveApplication.Status.REJECTED,
        rejection_stage='CLASS_TEACHER',
    ).distinct().count()
    students_count = assigned_students.count()

    recent_pending = applications.filter(
        status=LeaveApplication.Status.PENDING_TEACHER
    ).select_related(
        'student__user', 'student__department', 'student__mentor'
    ).prefetch_related('documents', 'approvals__authority').order_by('-created_at')[:5]

    mentored_students_count = StudentProfile.objects.filter(mentor=request.user).count()
    pending_mentor_count = LeaveApplication.objects.filter(
        student__mentor=request.user,
        status=LeaveApplication.Status.PENDING_MENTOR,
    ).count()

    context = {
        'staff_profile': staff_profile,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'students_count': students_count,
        'mentored_students_count': mentored_students_count,
        'pending_mentor_count': pending_mentor_count,
        'recent_pending': recent_pending,
        'active_section': 'overview',
    }
    return render(request, 'staff/teacher/overview.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def teacher_pending_requests(request):
    """
    Class Teacher Section 2: Pending requests.
    The Class Teacher must see ONLY applications assigned to them AND approved by the Mentor (status=PENDING_TEACHER).
    """
    applications = LeaveApplication.objects.filter(
        student__class_teacher=request.user,
        status=LeaveApplication.Status.PENDING_TEACHER,
    ).select_related(
        'student__user', 'student__department', 'student__mentor'
    ).prefetch_related('documents', 'approvals__authority').order_by('-created_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'page_heading': 'Pending Review Requests (Mentor Approved)',
        'active_section': 'pending',
    }
    return render(request, 'staff/teacher/pending_requests.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def teacher_approved_requests(request):
    """
    Class Teacher Section 3: Applications approved by this Class Teacher (advanced to HOD or beyond).
    """
    applications = LeaveApplication.objects.filter(
        student__class_teacher=request.user,
        approvals__level=Approval.Level.CLASS_TEACHER,
        approvals__authority=request.user,
        approvals__decision=Approval.Decision.APPROVED,
    ).select_related(
        'student__user', 'student__department', 'student__mentor'
    ).prefetch_related('documents', 'approvals__authority').distinct().order_by('-updated_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'page_heading': 'Approved Leave Requests',
        'active_section': 'approved',
    }
    return render(request, 'staff/teacher/approved_requests.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def teacher_rejected_requests(request):
    """
    Class Teacher Section 4: Applications rejected at the Class Teacher stage.
    """
    applications = LeaveApplication.objects.filter(
        student__class_teacher=request.user,
        status=LeaveApplication.Status.REJECTED,
        rejection_stage='CLASS_TEACHER',
    ).select_related(
        'student__user', 'student__department', 'student__mentor'
    ).prefetch_related('documents', 'approvals__authority').distinct().order_by('-updated_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'page_heading': 'Rejected Leave Requests',
        'active_section': 'rejected',
    }
    return render(request, 'staff/teacher/rejected_requests.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def teacher_student_profiles(request):
    """
    Class Teacher Section 5: Student Roster for this Class Teacher's assigned section/class.
    """
    students = StudentProfile.objects.filter(
        class_teacher=request.user
    ).select_related('user', 'department', 'mentor', 'attendance_record').prefetch_related('leave_applications').order_by('roll_number')

    context = {
        'students': students,
        'total_count': students.count(),
        'page_heading': 'Class Student Roster',
        'active_section': 'students',
    }
    return render(request, 'staff/teacher/student_profiles.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def teacher_student_detail(request, pk):
    """
    Detailed academic and attendance profile of an assigned student.
    Strict object-level access control enforced: must be assigned to this Class Teacher.
    """
    student_profile = get_object_or_404(
        StudentProfile.objects.select_related('user', 'department', 'mentor', 'attendance_record'),
        pk=pk
    )

    if student_profile.class_teacher != request.user:
        raise PermissionDenied("Access denied. You are not the assigned Class Teacher for this student.")

    applications = student_profile.leave_applications.order_by('-created_at')

    context = {
        'student_profile': student_profile,
        'applications': applications,
        'attendance': getattr(student_profile, 'attendance_record', None),
        'active_section': 'students',
    }
    return render(request, 'staff/teacher/student_detail.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def teacher_application_detail(request, pk):
    """
    Class Teacher Application Review Interface.
    Shows:
    - Complete student profile (Name, Roll, Section, WhatsApp, Attendance % with <75% warning).
    - Complete original leave application (dates, duration, leave type, reason).
    - Attached proof documents with secure download options.
    - Mentor's decision and Mentor's remarks (from Stage 1 review).
    - Submission date and application status.
    - Class Teacher remarks and action buttons (Approve / Reject).

    Security:
    - Never permit the Class Teacher to approve or access an application that is still pending Mentor approval.
    - Only the assigned Class Teacher can access or decide on this application.
    - Prevent duplicate decisions.
    - Database transactions (transaction.atomic).
    """
    application = get_object_or_404(
        LeaveApplication.objects.select_related(
            'student__user',
            'student__department',
            'student__mentor',
            'student__class_teacher',
            'student__attendance_record',
        ).prefetch_related('documents', 'approvals__authority'),
        pk=pk
    )

    # 1. Security: Only assigned Class Teacher can access
    if application.student.class_teacher != request.user:
        raise PermissionDenied("Access denied. You are not the assigned Class Teacher for this student.")

    # 2. Security: Never permit Class Teacher to approve/access an application still pending Mentor approval
    if application.status == LeaveApplication.Status.PENDING_MENTOR:
        raise PermissionDenied("Access denied. This leave application is still pending Mentor approval and cannot be reviewed by the Class Teacher.")

    approvals = application.approvals.order_by('decision_date')
    documents = application.documents.all()
    mentor_approval = approvals.filter(level=Approval.Level.MENTOR).first()
    teacher_approval = approvals.filter(level=Approval.Level.CLASS_TEACHER).first()

    form = ClassTeacherReviewForm(request.POST or None)

    if request.method == 'POST':
        # Guard: Must be strictly in PENDING_TEACHER state
        if teacher_approval or application.status != LeaveApplication.Status.PENDING_TEACHER:
            messages.error(request, 'This leave application is not awaiting Class Teacher review or has already been decided.')
            return redirect('staff:teacher_application_detail', pk=pk)

        if form.is_valid():
            decision = form.cleaned_data['decision']
            remark = form.cleaned_data.get('remark', '').strip()

            with transaction.atomic():
                app_locked = LeaveApplication.objects.select_for_update().get(pk=pk)
                if app_locked.status != LeaveApplication.Status.PENDING_TEACHER or Approval.objects.filter(application=app_locked, level=Approval.Level.CLASS_TEACHER).exists():
                    messages.error(request, 'This leave application is not awaiting Class Teacher review or has already been decided.')
                    return redirect('staff:teacher_application_detail', pk=pk)

                Approval.objects.create(
                    application=app_locked,
                    level=Approval.Level.CLASS_TEACHER,
                    authority=request.user,
                    decision=decision,
                    remark=remark,
                )

                if decision == Approval.Decision.APPROVED:
                    # Advance to Stage 3: HOD
                    app_locked.status = LeaveApplication.Status.PENDING_HOD
                    app_locked.save()
                    messages.success(
                        request,
                        f'Leave application #{app_locked.id} approved successfully and forwarded to the HOD dashboard.'
                    )
                else:
                    # Halt workflow: REJECTED at Stage 2
                    app_locked.status = LeaveApplication.Status.REJECTED
                    app_locked.rejection_stage = 'CLASS_TEACHER'
                    app_locked.save()
                    messages.warning(
                        request,
                        f'Leave application #{app_locked.id} has been rejected with official remarks saved.'
                    )

            return redirect('staff:teacher_pending')

    context = {
        'application': application,
        'student': application.student,
        'attendance': getattr(application.student, 'attendance_record', None),
        'approvals': approvals,
        'documents': documents,
        'mentor_approval': mentor_approval,
        'teacher_approval': teacher_approval,
        'form': form,
        'is_pending_teacher': application.status == LeaveApplication.Status.PENDING_TEACHER and not teacher_approval,
        'active_section': 'pending',
    }
    return render(request, 'staff/teacher/application_detail.html', context)


# ===========================================================================
# Head of Department (HOD) Dashboard Views (Final Authority & Administration)
# ===========================================================================

@login_required
@role_required(User.Role.HOD)
def hod_overview(request):
    """
    HOD Section 1: Overview & Executive Summary.
    Displays metrics across the department:
    - Pending final approvals (status=PENDING_HOD)
    - Total approved leaves
    - Total rejected leaves (rejection_stage='HOD')
    - Total students enrolled
    - Total faculty staff
    - Upcoming calendar events
    - Low attendance alerts (< 75%)
    - Quick action table for recent PENDING_HOD requests
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    # Base querysets (scoped to department if present, or all)
    app_qs = LeaveApplication.objects.all()
    if dept:
        app_qs = app_qs.filter(student__department=dept)

    pending_final_count = app_qs.filter(status=LeaveApplication.Status.PENDING_HOD).count()
    approved_count = app_qs.filter(status=LeaveApplication.Status.APPROVED).count()
    rejected_count = app_qs.filter(status=LeaveApplication.Status.REJECTED, rejection_stage='HOD').count()

    student_qs = StudentProfile.objects.all()
    if dept:
        student_qs = student_qs.filter(department=dept)
    total_students = student_qs.count()

    staff_qs = User.objects.filter(role__in=[User.Role.MENTOR, User.Role.CLASS_TEACHER])
    if dept:
        staff_qs = staff_qs.filter(staff_profile__department=dept)
    total_staff = staff_qs.count()

    # Low attendance count (< 75%)
    att_qs = AttendanceRecord.objects.all()
    if dept:
        att_qs = att_qs.filter(student__department=dept)
    low_attendance_count = sum(1 for a in att_qs if a.is_low_attendance)

    # Academic calendar count
    calendar_qs = AcademicCalendar.objects.all()
    if dept:
        calendar_qs = calendar_qs.filter(Q(department=dept) | Q(department__isnull=True))
    calendar_events_count = calendar_qs.count()

    # Recent pending final reviews
    recent_pending = app_qs.filter(
        status=LeaveApplication.Status.PENDING_HOD
    ).select_related(
        'student__user', 'student__department', 'student__mentor', 'student__class_teacher'
    ).prefetch_related('documents', 'approvals__authority').order_by('-created_at')[:6]

    context = {
        'staff_profile': staff_profile,
        'department': dept,
        'pending_final_count': pending_final_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'total_students': total_students,
        'total_staff': total_staff,
        'low_attendance_count': low_attendance_count,
        'calendar_events_count': calendar_events_count,
        'recent_pending': recent_pending,
        'active_section': 'overview',
    }
    return render(request, 'staff/hod/overview.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_pending_requests(request):
    """
    HOD Section 2: Pending Final Approvals.
    Strictly applications with status = PENDING_HOD.
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    applications = LeaveApplication.objects.filter(
        status=LeaveApplication.Status.PENDING_HOD
    )
    if dept:
        applications = applications.filter(student__department=dept)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        applications = applications.filter(
            Q(student__roll_number__icontains=search_query) |
            Q(student__user__first_name__icontains=search_query) |
            Q(student__user__last_name__icontains=search_query)
        )

    section_filter = request.GET.get('section', '').strip()
    if section_filter:
        applications = applications.filter(student__section__iexact=section_filter)

    applications = applications.select_related(
        'student__user', 'student__department', 'student__mentor', 'student__class_teacher', 'student__attendance_record'
    ).prefetch_related('documents', 'approvals__authority').order_by('-created_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'search_query': search_query,
        'section_filter': section_filter,
        'page_heading': 'Pending Final Approvals (Stage 3)',
        'active_section': 'pending',
    }
    return render(request, 'staff/hod/pending_requests.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_approved_requests(request):
    """
    HOD Section 3: Approved Applications.
    Displays applications where final approval was granted (status=APPROVED).
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    applications = LeaveApplication.objects.filter(
        status=LeaveApplication.Status.APPROVED
    )
    if dept:
        applications = applications.filter(student__department=dept)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        applications = applications.filter(
            Q(student__roll_number__icontains=search_query) |
            Q(student__user__first_name__icontains=search_query) |
            Q(student__user__last_name__icontains=search_query)
        )

    applications = applications.select_related(
        'student__user', 'student__department', 'student__mentor', 'student__class_teacher'
    ).prefetch_related('documents', 'approvals__authority').order_by('-updated_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'search_query': search_query,
        'page_heading': 'Approved Leave Applications',
        'active_section': 'approved',
    }
    return render(request, 'staff/hod/approved_requests.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_rejected_requests(request):
    """
    HOD Section 4: Rejected Applications.
    Displays rejected applications with option to filter by rejection stage (HOD, Mentor, Class Teacher).
    Default shows HOD rejections or all rejections.
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    applications = LeaveApplication.objects.filter(
        status=LeaveApplication.Status.REJECTED
    )
    if dept:
        applications = applications.filter(student__department=dept)

    stage_filter = request.GET.get('stage', '').strip()
    if stage_filter in ['HOD', 'MENTOR', 'CLASS_TEACHER']:
        applications = applications.filter(rejection_stage=stage_filter)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        applications = applications.filter(
            Q(student__roll_number__icontains=search_query) |
            Q(student__user__first_name__icontains=search_query) |
            Q(student__user__last_name__icontains=search_query)
        )

    applications = applications.select_related(
        'student__user', 'student__department', 'student__mentor', 'student__class_teacher'
    ).prefetch_related('documents', 'approvals__authority').order_by('-updated_at')

    context = {
        'applications': applications,
        'total_count': applications.count(),
        'search_query': search_query,
        'stage_filter': stage_filter,
        'page_heading': 'Rejected Leave Applications',
        'active_section': 'rejected',
    }
    return render(request, 'staff/hod/rejected_requests.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_application_detail(request, pk):
    """
    HOD Application Review Interface (Stage 3 Final Authority).
    Shows:
    - Complete student profile (Name, Roll, Batch, Section, WhatsApp, Attendance % with <75% warning).
    - Complete original leave application (dates, duration, leave type, session, reason).
    - Attached proof documents with secure download options.
    - Stage 1 Mentor approval & remarks.
    - Stage 2 Class Teacher approval & remarks.
    - Total leave duration and historical leave records.
    - HOD decision form (Final Approve / Final Reject with remarks).

    Actions:
    - Final Approve: status -> APPROVED, save HOD approval record, notify student.
    - Final Reject: status -> REJECTED, rejection_stage='HOD', save HOD rejection record, notify student.
    """
    application = get_object_or_404(
        LeaveApplication.objects.select_related(
            'student__user',
            'student__department',
            'student__mentor',
            'student__class_teacher',
            'student__attendance_record',
        ).prefetch_related('documents', 'approvals__authority'),
        pk=pk
    )

    approvals = application.approvals.order_by('decision_date')
    documents = application.documents.all()
    mentor_approval = approvals.filter(level=Approval.Level.MENTOR).first()
    teacher_approval = approvals.filter(level=Approval.Level.CLASS_TEACHER).first()
    hod_approval = approvals.filter(level=Approval.Level.HOD).first()

    # Past leave history of this student (excluding current application)
    student_history = LeaveApplication.objects.filter(
        student=application.student
    ).exclude(pk=application.pk).order_by('-created_at')[:10]

    form = HODReviewForm(request.POST or None)

    if request.method == 'POST':
        # Guard: Must be strictly in PENDING_HOD state and no HOD approval yet
        if hod_approval or application.status != LeaveApplication.Status.PENDING_HOD:
            messages.error(request, 'This leave application is not awaiting HOD final review or has already been decided.')
            return redirect('staff:hod_application_detail', pk=pk)

        if form.is_valid():
            decision = form.cleaned_data['decision']
            remark = form.cleaned_data.get('remark', '').strip()

            with transaction.atomic():
                app_locked = LeaveApplication.objects.select_for_update().select_related('student').get(pk=pk)
                if app_locked.status != LeaveApplication.Status.PENDING_HOD or Approval.objects.filter(application=app_locked, level=Approval.Level.HOD).exists():
                    messages.error(request, 'This leave application is not awaiting HOD final review or has already been decided.')
                    return redirect('staff:hod_application_detail', pk=pk)

                Approval.objects.create(
                    application=app_locked,
                    level=Approval.Level.HOD,
                    authority=request.user,
                    decision=decision,
                    remark=remark,
                )

                if decision == Approval.Decision.APPROVED:
                    app_locked.status = LeaveApplication.Status.APPROVED
                    app_locked.save()
                    messages.success(
                        request,
                        f'Leave application #{app_locked.id} for student {app_locked.student.roll_number} has been granted FINAL APPROVAL.'
                    )
                else:
                    app_locked.status = LeaveApplication.Status.REJECTED
                    app_locked.rejection_stage = 'HOD'
                    app_locked.save()
                    messages.warning(
                        request,
                        f'Leave application #{app_locked.id} for student {app_locked.student.roll_number} has been REJECTED at final stage.'
                    )

            return redirect('staff:hod_pending')

    context = {
        'application': application,
        'student': application.student,
        'attendance': getattr(application.student, 'attendance_record', None),
        'approvals': approvals,
        'documents': documents,
        'mentor_approval': mentor_approval,
        'teacher_approval': teacher_approval,
        'hod_approval': hod_approval,
        'student_history': student_history,
        'form': form,
        'is_pending_hod': application.status == LeaveApplication.Status.PENDING_HOD and not hod_approval,
        'active_section': 'pending',
    }
    return render(request, 'staff/hod/application_detail.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_student_management(request):
    """
    HOD Section 5: Student Management.
    Complete student roster with filtering, search, attendance percentage, and leave history.
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    students = StudentProfile.objects.select_related(
        'user', 'department', 'mentor', 'class_teacher', 'attendance_record'
    ).prefetch_related('leave_applications')

    if dept:
        students = students.filter(department=dept)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        students = students.filter(
            Q(roll_number__icontains=search_query) |
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query)
        )

    batch_filter = request.GET.get('batch', '').strip()
    if batch_filter:
        students = students.filter(batch__iexact=batch_filter)

    section_filter = request.GET.get('section', '').strip()
    if section_filter:
        students = students.filter(section__iexact=section_filter)

    students = students.order_by('roll_number')

    batches = StudentProfile.objects.values_list('batch', flat=True).distinct().order_by('batch')
    sections = StudentProfile.objects.values_list('section', flat=True).distinct().order_by('section')

    context = {
        'students': students,
        'total_count': students.count(),
        'batches': batches,
        'sections': sections,
        'search_query': search_query,
        'batch_filter': batch_filter,
        'section_filter': section_filter,
        'page_heading': 'Student Management Directory',
        'active_section': 'students',
    }
    return render(request, 'staff/hod/students.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_student_detail(request, pk):
    """
    HOD view of an individual student's complete profile, attendance standing,
    and all submitted leave applications.
    """
    student_profile = get_object_or_404(
        StudentProfile.objects.select_related('user', 'department', 'mentor', 'class_teacher', 'attendance_record'),
        pk=pk
    )
    applications = student_profile.leave_applications.select_related('student__user').prefetch_related('documents', 'approvals__authority').order_by('-created_at')

    context = {
        'student_profile': student_profile,
        'applications': applications,
        'attendance': getattr(student_profile, 'attendance_record', None),
        'active_section': 'students',
    }
    return render(request, 'staff/hod/student_detail.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_staff_management(request):
    """
    HOD Section 6: Staff Management.
    Directory of faculty members (Mentors & Class Teachers) showing their designations,
    assigned mentees count, and assigned class students count.
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    faculty_users = User.objects.filter(
        role__in=[User.Role.MENTOR, User.Role.CLASS_TEACHER]
    ).select_related('staff_profile__department').annotate(
        mentee_count=Count('mentored_students', distinct=True),
        class_student_count=Count('class_students', distinct=True),
    )

    if dept:
        faculty_users = faculty_users.filter(staff_profile__department=dept)

    role_filter = request.GET.get('role', '').strip()
    if role_filter in [User.Role.MENTOR, User.Role.CLASS_TEACHER]:
        faculty_users = faculty_users.filter(role=role_filter)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        faculty_users = faculty_users.filter(
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query) |
            Q(username__icontains=search_query) |
            Q(email__icontains=search_query)
        )

    faculty_users = faculty_users.order_by('role', 'first_name', 'last_name')

    context = {
        'faculty_members': faculty_users,
        'total_count': faculty_users.count(),
        'role_filter': role_filter,
        'search_query': search_query,
        'page_heading': 'Faculty Staff Management',
        'active_section': 'staff',
    }
    return render(request, 'staff/hod/staff.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_create_staff(request):
    """
    HOD Action: Create new faculty staff member (Mentor, Class Teacher, HOD).
    Strict Security Rules:
    - Zero password input.
    - User account created in uninitialized state (is_password_set=False).
    - Activation OTP generated and dispatched via Brevo.
    """
    from accounts.forms import AdminStaffCreationForm
    from accounts.models import EmailOTP
    from accounts.services.otp_service import create_and_send_otp

    form = AdminStaffCreationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        ip_addr = request.META.get('REMOTE_ADDR')

        success, message, _ = create_and_send_otp(
            email=user.email,
            purpose=EmailOTP.Purpose.REGISTRATION,
            user=user,
            ip_address=ip_addr,
        )

        if success:
            messages.success(
                request,
                f"Faculty account for {user.get_full_name() or user.username} provisioned successfully! "
                f"An activation 6-digit OTP has been sent via Brevo to {user.email}."
            )
        else:
            messages.warning(
                request,
                f"Faculty account created, but email notification failed: {message}"
            )
        return redirect('staff:hod_staff')

    context = {
        'form': form,
        'page_heading': 'Create New Faculty Staff Account',
        'active_section': 'staff',
    }
    return render(request, 'staff/hod/create_staff.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_assign_staff(request):
    """
    HOD Action: Administrative Staff Responsibility Assignment.
    Assigns Mentors to student profiles/batches, or Class Teachers to divisions/courses.
    """
    from accounts.forms import StaffAssignmentForm

    form = StaffAssignmentForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        count, atype = form.execute_assignment()
        role_label = 'Mentor' if atype == 'MENTOR' else 'Class Teacher'
        messages.success(
            request,
            f"Successfully updated {role_label} assignments for {count} student profile(s)."
        )
        return redirect('staff:hod_staff')

    context = {
        'form': form,
        'page_heading': 'Assign Faculty Staff Responsibilities',
        'active_section': 'staff',
    }
    return render(request, 'staff/hod/assign_staff.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_calendar(request):
    """
    HOD Section 7: Academic Calendar Management.
    Displays institutional schedule milestones and provides form to publish new events.
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    events = AcademicCalendar.objects.select_related('department', 'maintained_by')
    if dept:
        events = events.filter(Q(department=dept) | Q(department__isnull=True))
    events = events.order_by('start_date')

    form = AcademicCalendarForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            event = form.save(commit=False)
            event.maintained_by = request.user
            event.save()
            messages.success(request, f'Academic calendar event "{event.title}" published successfully.')
            return redirect('staff:hod_calendar')
        else:
            messages.error(request, 'Please correct the errors in the event submission form.')

    context = {
        'events': events,
        'total_count': events.count(),
        'form': form,
        'page_heading': 'Academic Calendar Management',
        'active_section': 'calendar',
    }
    return render(request, 'staff/hod/calendar.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_calendar_delete(request, pk):
    """
    Deletes an academic calendar event maintained by HOD.
    """
    event = get_object_or_404(AcademicCalendar, pk=pk)
    if request.method == 'POST':
        title = event.title
        event.delete()
        messages.success(request, f'Event "{title}" deleted from academic calendar.')
    return redirect('staff:hod_calendar')


@login_required
@role_required(User.Role.HOD)
def hod_attendance(request):
    """
    HOD Section 8: Attendance Management.
    Department-wide attendance tracking with filter for low attendance (< 75%)
    and quick links to adjust student attendance figures.
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    records = AttendanceRecord.objects.select_related('student__user', 'student__department')
    if dept:
        records = records.filter(student__department=dept)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        records = records.filter(
            Q(student__roll_number__icontains=search_query) |
            Q(student__user__first_name__icontains=search_query) |
            Q(student__user__last_name__icontains=search_query)
        )

    low_only = request.GET.get('low_only') == '1'

    all_records = list(records.order_by('student__roll_number'))
    total_students = len(all_records)
    low_attendance_students = [r for r in all_records if r.is_low_attendance]
    low_count = len(low_attendance_students)

    avg_percentage = round(
        sum(r.percentage for r in all_records) / total_students, 1
    ) if total_students > 0 else 0.0

    display_records = low_attendance_students if low_only else all_records

    context = {
        'records': display_records,
        'total_count': len(display_records),
        'total_students': total_students,
        'low_count': low_count,
        'avg_percentage': avg_percentage,
        'low_only': low_only,
        'search_query': search_query,
        'page_heading': 'Attendance Management',
        'active_section': 'attendance',
    }
    return render(request, 'staff/hod/attendance.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_attendance_edit(request, pk):
    """
    Adjust / correct attendance metrics for an individual student.
    """
    record = get_object_or_404(
        AttendanceRecord.objects.select_related('student__user', 'student__department'),
        pk=pk
    )

    form = AttendanceRecordForm(request.POST or None, instance=record)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(
            request,
            f'Attendance record for {record.student.roll_number} updated successfully ({record.percentage}%).'
        )
        return redirect('staff:hod_attendance')

    context = {
        'record': record,
        'form': form,
        'student': record.student,
        'page_heading': f'Update Attendance: {record.student.roll_number}',
        'active_section': 'attendance',
    }
    return render(request, 'staff/hod/attendance_edit.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_reports(request):
    """
    HOD Section 9: Department Reports & Analytics.
    Statistical breakdown of leave applications:
    - Status distribution (Pending Mentor, Pending CT, Pending HOD, Approved, Rejected)
    - Leave type breakdown (Full Day vs Half Day)
    - Section-wise comparison (Section A vs Section B)
    - Rejection stage breakdown (Mentor vs Class Teacher vs HOD)
    - Low attendance correlation
    """
    staff_profile = _get_mentor_profile(request.user)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    app_qs = LeaveApplication.objects.all()
    if dept:
        app_qs = app_qs.filter(student__department=dept)

    total_apps = app_qs.count()
    pending_mentor = app_qs.filter(status=LeaveApplication.Status.PENDING_MENTOR).count()
    pending_teacher = app_qs.filter(status=LeaveApplication.Status.PENDING_TEACHER).count()
    pending_hod = app_qs.filter(status=LeaveApplication.Status.PENDING_HOD).count()
    approved_count = app_qs.filter(status=LeaveApplication.Status.APPROVED).count()
    rejected_count = app_qs.filter(status=LeaveApplication.Status.REJECTED).count()

    full_day_count = app_qs.filter(leave_type=LeaveApplication.LeaveType.FULL_DAY).count()
    half_day_count = app_qs.filter(leave_type=LeaveApplication.LeaveType.HALF_DAY).count()

    rej_mentor = app_qs.filter(rejection_stage='MENTOR').count()
    rej_teacher = app_qs.filter(rejection_stage='CLASS_TEACHER').count()
    rej_hod = app_qs.filter(rejection_stage='HOD').count()

    # Section-wise breakdown
    sections = ['A', 'B']
    section_stats = []
    for sec in sections:
        sec_apps = app_qs.filter(student__section=sec)
        sec_total = sec_apps.count()
        sec_approved = sec_apps.filter(status=LeaveApplication.Status.APPROVED).count()
        sec_rejected = sec_apps.filter(status=LeaveApplication.Status.REJECTED).count()
        sec_pending = sec_total - sec_approved - sec_rejected
        approval_rate = round((sec_approved / sec_total * 100), 1) if sec_total > 0 else 0.0
        section_stats.append({
            'section': sec,
            'total': sec_total,
            'approved': sec_approved,
            'rejected': sec_rejected,
            'pending': sec_pending,
            'approval_rate': approval_rate,
        })

    def pct(val, total):
        return round((val / total * 100), 1) if total > 0 else 0.0

    context = {
        'total_apps': total_apps,
        'pending_mentor': pending_mentor,
        'pending_teacher': pending_teacher,
        'pending_hod': pending_hod,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'full_day_count': full_day_count,
        'half_day_count': half_day_count,
        'rej_mentor': rej_mentor,
        'rej_teacher': rej_teacher,
        'rej_hod': rej_hod,
        'section_stats': section_stats,
        'pct_approved': pct(approved_count, total_apps),
        'pct_rejected': pct(rejected_count, total_apps),
        'pct_pending': pct((pending_mentor + pending_teacher + pending_hod), total_apps),
        'pct_full_day': pct(full_day_count, total_apps),
        'pct_half_day': pct(half_day_count, total_apps),
        'page_heading': 'Leave Reports & Analytics',
        'active_section': 'reports',
    }
    return render(request, 'staff/hod/reports.html', context)


