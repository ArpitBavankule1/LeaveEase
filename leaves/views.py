"""
leaves/views.py
===============
Views for Leave Applications, Document Downloads, and the 3-Tier Approval Workflow.

Workflow Stages:
1. Student applies -> Status: PENDING_MENTOR
2. Mentor reviews -> APPROVED -> PENDING_CLASS_TEACHER | REJECTED -> REJECTED
3. Class Teacher reviews -> APPROVED -> PENDING_HOD | REJECTED -> REJECTED
4. HOD reviews -> APPROVED -> APPROVED | REJECTED -> REJECTED
"""

import os
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import role_required
from accounts.models import User, StudentProfile
from .forms import LeaveApplicationForm, ApprovalActionForm
from .models import LeaveApplication, LeaveDocument, ApprovalStep


# ---------------------------------------------------------------------------
# Student Views
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.STUDENT)
def apply_leave(request):
    """
    Form view for students to submit a new leave application.
    Pre-populates and displays read-only academic details from StudentProfile.
    """
    try:
        profile = request.user.student_profile
    except StudentProfile.DoesNotExist:
        messages.error(request, 'Please complete your student profile before applying for leave.')
        return redirect('accounts:profile')

    if not profile.mentor or not profile.class_teacher:
        messages.warning(
            request,
            'You do not have an assigned Mentor or Class Teacher. '
            'Please contact your department administrator.'
        )

    form = LeaveApplicationForm(request.POST or None, request.FILES or None)

    if request.method == 'POST' and form.is_valid():
        leave = form.save(commit=False)
        leave.student = request.user
        leave.status = LeaveApplication.Status.PENDING_MENTOR
        leave.save()

        # Handle multiple uploaded files
        uploaded_files = request.FILES.getlist('proof_documents')
        for f in uploaded_files:
            LeaveDocument.objects.create(
                application=leave,
                file=f,
                file_name=f.name,
                file_size=f.size,
            )

        messages.success(
            request,
            f'Leave application #{leave.id} submitted successfully and forwarded to your Mentor.'
        )
        return redirect('leaves:application_detail', pk=leave.pk)

    context = {
        'form': form,
        'profile': profile,
    }
    return render(request, 'leaves/apply_leave.html', context)


@login_required
@role_required(User.Role.STUDENT)
def my_applications(request):
    """
    List view of all leave applications submitted by the logged-in student.
    Supports filtering by status (all, pending, approved, rejected).
    """
    status_filter = request.GET.get('status', 'all')
    leaves = LeaveApplication.objects.filter(student=request.user)

    total_count = leaves.count()
    pending_count = leaves.filter(status__in=[
        LeaveApplication.Status.PENDING_MENTOR,
        LeaveApplication.Status.PENDING_CLASS_TEACHER,
        LeaveApplication.Status.PENDING_HOD,
    ]).count()
    approved_count = leaves.filter(status=LeaveApplication.Status.APPROVED).count()
    rejected_count = leaves.filter(status=LeaveApplication.Status.REJECTED).count()

    if status_filter == 'pending':
        leaves = leaves.filter(status__in=[
            LeaveApplication.Status.PENDING_MENTOR,
            LeaveApplication.Status.PENDING_CLASS_TEACHER,
            LeaveApplication.Status.PENDING_HOD,
        ])
    elif status_filter == 'approved':
        leaves = leaves.filter(status=LeaveApplication.Status.APPROVED)
    elif status_filter == 'rejected':
        leaves = leaves.filter(status=LeaveApplication.Status.REJECTED)

    context = {
        'leaves': leaves,
        'status_filter': status_filter,
        'total_count': total_count,
        'pending_count': pending_count,
        'approved_count': approved_count,
        'rejected_count': rejected_count,
    }
    return render(request, 'leaves/my_applications.html', context)


# ---------------------------------------------------------------------------
# Shared Details & Tracking View (With Object-Level Access Control)
# ---------------------------------------------------------------------------

def _can_user_access_application(user, application):
    """
    Determine if a user has object-level read access to an application.
    """
    if user.is_superuser:
        return True

    # 1. The student who owns it
    if user.is_student and application.student_id == user.id:
        return True

    student_profile = getattr(application.student, 'student_profile', None)

    # 2. The assigned mentor
    if user.is_mentor and student_profile and student_profile.mentor_id == user.id:
        return True

    # 3. The assigned class teacher
    if user.is_class_teacher and student_profile and student_profile.class_teacher_id == user.id:
        return True

    # 4. HOD of the department (or any HOD)
    if user.is_hod:
        staff_profile = getattr(user, 'staff_profile', None)
        if staff_profile and student_profile:
            return staff_profile.department_id == student_profile.department_id
        return True

    # 5. Reviewer in audit trail
    if application.approval_steps.filter(reviewer=user).exists():
        return True

    return False


def _can_user_review_now(user, application):
    """
    Determine if the user is authorized to perform the review action right now.
    """
    student_profile = getattr(application.student, 'student_profile', None)

    if application.status == LeaveApplication.Status.PENDING_MENTOR:
        return (
            user.is_mentor
            and student_profile
            and student_profile.mentor_id == user.id
        )

    if application.status == LeaveApplication.Status.PENDING_CLASS_TEACHER:
        return (
            user.is_class_teacher
            and student_profile
            and student_profile.class_teacher_id == user.id
        )

    if application.status == LeaveApplication.Status.PENDING_HOD:
        if not user.is_hod:
            return False
        staff_profile = getattr(user, 'staff_profile', None)
        if staff_profile and student_profile:
            return staff_profile.department_id == student_profile.department_id
        return True

    return False


@login_required
def application_detail(request, pk):
    """
    Detailed view and tracking timeline of a leave application.
    Shows student details, application fields, proof documents, and approval steps.
    If the user is the current reviewer, also provides the decision form.
    """
    application = get_object_or_404(
        LeaveApplication.objects.select_related('student', 'student__student_profile__department'),
        pk=pk,
    )

    if not _can_user_access_application(request.user, application):
        return HttpResponseForbidden('You are not authorized to view this leave application.')

    can_review = _can_user_review_now(request.user, application)
    approval_form = ApprovalActionForm() if can_review else None

    context = {
        'application': application,
        'profile': getattr(application.student, 'student_profile', None),
        'documents': application.documents.all(),
        'steps': application.approval_steps.select_related('reviewer').order_by('created_at'),
        'can_review': can_review,
        'approval_form': approval_form,
    }
    return render(request, 'leaves/application_detail.html', context)


# ---------------------------------------------------------------------------
# Approval Action Processing (Transactional & Sequential Enforcement)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR, User.Role.CLASS_TEACHER, User.Role.HOD)
def review_application(request, pk):
    """
    Processes the approval or rejection decision.
    Runs inside a database transaction with select_for_update() to guarantee
    atomicity, prevent race conditions, and strictly enforce the approval pipeline.
    """
    if request.method != 'POST':
        return redirect('leaves:application_detail', pk=pk)

    form = ApprovalActionForm(request.POST)
    if not form.is_valid():
        messages.error(request, 'Please correct the errors in the review form.')
        return redirect('leaves:application_detail', pk=pk)

    action = form.cleaned_data['action']
    remarks = form.cleaned_data['remarks']

    with transaction.atomic():
        # Lock row for update
        application = get_object_or_404(
            LeaveApplication.objects.select_for_update(),
            pk=pk,
        )

        # Validate permission & stage
        if not _can_user_review_now(request.user, application):
            messages.error(request, 'You are not authorized to review this application at this stage.')
            return redirect('leaves:application_detail', pk=pk)

        # Apply sequential stage transitions
        if request.user.is_mentor:
            current_stage = LeaveApplication.Stage.MENTOR
            if action == ApprovalStep.Action.APPROVED:
                next_status = LeaveApplication.Status.PENDING_CLASS_TEACHER
                msg = f'Application #{application.id} approved and forwarded to Class Teacher.'
            else:
                next_status = LeaveApplication.Status.REJECTED
                application.rejection_stage = current_stage
                msg = f'Application #{application.id} rejected.'

        elif request.user.is_class_teacher:
            current_stage = LeaveApplication.Stage.CLASS_TEACHER
            if action == ApprovalStep.Action.APPROVED:
                next_status = LeaveApplication.Status.PENDING_HOD
                msg = f'Application #{application.id} approved and forwarded to HOD for final approval.'
            else:
                next_status = LeaveApplication.Status.REJECTED
                application.rejection_stage = current_stage
                msg = f'Application #{application.id} rejected.'

        elif request.user.is_hod:
            current_stage = LeaveApplication.Stage.HOD
            if action == ApprovalStep.Action.APPROVED:
                next_status = LeaveApplication.Status.APPROVED
                msg = f'Application #{application.id} has been granted final approval.'
            else:
                next_status = LeaveApplication.Status.REJECTED
                application.rejection_stage = current_stage
                msg = f'Application #{application.id} rejected by HOD.'

        # Update application status
        application.status = next_status
        application.save()

        # Record audit log
        ApprovalStep.objects.create(
            application=application,
            stage=current_stage,
            reviewer=request.user,
            action=action,
            remarks=remarks,
        )

    messages.success(request, msg)
    return redirect('leaves:application_detail', pk=pk)


# ---------------------------------------------------------------------------
# Secure Document Serving
# ---------------------------------------------------------------------------

@login_required
def view_document(request, doc_id):
    """
    Securely serves uploaded leave documents only to authorized users.
    Checks object-level permissions against the linked LeaveApplication.
    """
    doc = get_object_or_404(LeaveDocument.objects.select_related('application', 'application__student'), id=doc_id)

    if not _can_user_access_application(request.user, doc.application):
        return HttpResponseForbidden('You do not have permission to view or download this document.')

    if not doc.file or not os.path.exists(doc.file.path):
        raise Http404('The requested document file does not exist.')

    return FileResponse(open(doc.file.path, 'rb'), as_attachment=False, filename=doc.file_name or os.path.basename(doc.file.name))


# ---------------------------------------------------------------------------
# Reviewer Dashboards / Request Queues
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.MENTOR)
def mentor_dashboard_view(request):
    """
    Pending, approved, and rejected requests for the logged-in Mentor.
    Only shows students who have this user assigned as Mentor.
    """
    my_students = StudentProfile.objects.filter(mentor=request.user).values_list('user_id', flat=True)
    all_requests = LeaveApplication.objects.filter(student_id__in=my_students)

    pending_requests = all_requests.filter(status=LeaveApplication.Status.PENDING_MENTOR)
    approved_requests = all_requests.filter(
        approval_steps__reviewer=request.user,
        approval_steps__stage=LeaveApplication.Stage.MENTOR,
        approval_steps__action=ApprovalStep.Action.APPROVED,
    ).distinct()
    rejected_requests = all_requests.filter(
        approval_steps__reviewer=request.user,
        approval_steps__stage=LeaveApplication.Stage.MENTOR,
        approval_steps__action=ApprovalStep.Action.REJECTED,
    ).distinct()

    tab = request.GET.get('tab', 'pending')
    if tab == 'approved':
        display_list = approved_requests
    elif tab == 'rejected':
        display_list = rejected_requests
    else:
        display_list = pending_requests

    context = {
        'tab': tab,
        'display_list': display_list,
        'pending_count': pending_requests.count(),
        'approved_count': approved_requests.count(),
        'rejected_count': rejected_requests.count(),
    }
    return render(request, 'leaves/reviewer_dashboard.html', context)


@login_required
@role_required(User.Role.CLASS_TEACHER)
def class_teacher_dashboard_view(request):
    """
    Pending, approved, and rejected requests for the logged-in Class Teacher.
    Only shows mentor-approved requests for assigned students.
    """
    my_students = StudentProfile.objects.filter(class_teacher=request.user).values_list('user_id', flat=True)
    all_requests = LeaveApplication.objects.filter(student_id__in=my_students)

    pending_requests = all_requests.filter(status=LeaveApplication.Status.PENDING_CLASS_TEACHER)
    approved_requests = all_requests.filter(
        approval_steps__reviewer=request.user,
        approval_steps__stage=LeaveApplication.Stage.CLASS_TEACHER,
        approval_steps__action=ApprovalStep.Action.APPROVED,
    ).distinct()
    rejected_requests = all_requests.filter(
        approval_steps__reviewer=request.user,
        approval_steps__stage=LeaveApplication.Stage.CLASS_TEACHER,
        approval_steps__action=ApprovalStep.Action.REJECTED,
    ).distinct()

    tab = request.GET.get('tab', 'pending')
    if tab == 'approved':
        display_list = approved_requests
    elif tab == 'rejected':
        display_list = rejected_requests
    else:
        display_list = pending_requests

    context = {
        'tab': tab,
        'display_list': display_list,
        'pending_count': pending_requests.count(),
        'approved_count': approved_requests.count(),
        'rejected_count': rejected_requests.count(),
    }
    return render(request, 'leaves/reviewer_dashboard.html', context)


@login_required
@role_required(User.Role.HOD)
def hod_dashboard_view(request):
    """
    Pending, approved, and rejected requests for the HOD.
    Shows applications from students within the HOD's department.
    """
    staff_profile = getattr(request.user, 'staff_profile', None)
    if staff_profile and staff_profile.department:
        dept_students = StudentProfile.objects.filter(department=staff_profile.department).values_list('user_id', flat=True)
        all_requests = LeaveApplication.objects.filter(student_id__in=dept_students)
    else:
        all_requests = LeaveApplication.objects.all()

    pending_requests = all_requests.filter(status=LeaveApplication.Status.PENDING_HOD)
    approved_requests = all_requests.filter(status=LeaveApplication.Status.APPROVED)
    rejected_requests = all_requests.filter(status=LeaveApplication.Status.REJECTED)

    tab = request.GET.get('tab', 'pending')
    if tab == 'approved':
        display_list = approved_requests
    elif tab == 'rejected':
        display_list = rejected_requests
    elif tab == 'all':
        display_list = all_requests
    else:
        display_list = pending_requests

    context = {
        'tab': tab,
        'display_list': display_list,
        'pending_count': pending_requests.count(),
        'approved_count': approved_requests.count(),
        'rejected_count': rejected_requests.count(),
        'total_count': all_requests.count(),
    }
    return render(request, 'leaves/hod_dashboard.html', context)
