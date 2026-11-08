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
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.models import User
from leave_management.models import LeaveApplication, LeaveDocument, Approval
from staff.forms import MentorReviewForm, ClassTeacherReviewForm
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

    context = {
        'staff_profile': staff_profile,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'students_count': students_count,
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
                # 1. Record Mentor Approval entry
                Approval.objects.create(
                    application=application,
                    level=Approval.Level.MENTOR,
                    authority=request.user,
                    decision=decision,
                    remark=remark,
                )

                if decision == Approval.Decision.APPROVED:
                    # Advance to Stage 2: Class Teacher
                    application.status = LeaveApplication.Status.PENDING_TEACHER
                    application.save()
                    teacher_name = application.student.class_teacher.get_full_name() if application.student.class_teacher else 'Assigned Class Teacher'
                    messages.success(
                        request,
                        f'Leave application #{application.id} approved successfully and forwarded to Class Teacher ({teacher_name}).'
                    )
                else:
                    # Halt workflow: REJECTED at Stage 1
                    application.status = LeaveApplication.Status.REJECTED
                    application.rejection_stage = 'MENTOR'
                    application.save()
                    messages.warning(
                        request,
                        f'Leave application #{application.id} has been rejected with official remarks saved.'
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

    context = {
        'staff_profile': staff_profile,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
        'students_count': students_count,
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
                Approval.objects.create(
                    application=application,
                    level=Approval.Level.CLASS_TEACHER,
                    authority=request.user,
                    decision=decision,
                    remark=remark,
                )

                if decision == Approval.Decision.APPROVED:
                    # Advance to Stage 3: HOD
                    application.status = LeaveApplication.Status.PENDING_HOD
                    application.save()
                    messages.success(
                        request,
                        f'Leave application #{application.id} approved successfully and forwarded to the HOD dashboard.'
                    )
                else:
                    # Halt workflow: REJECTED at Stage 2
                    application.status = LeaveApplication.Status.REJECTED
                    application.rejection_stage = 'CLASS_TEACHER'
                    application.save()
                    messages.warning(
                        request,
                        f'Leave application #{application.id} has been rejected with official remarks saved.'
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

