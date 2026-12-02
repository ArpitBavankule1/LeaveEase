"""
accounts/services/lifecycle_service.py
======================================
Secure, retention-compliant account lifecycle operations for Student and Staff accounts:
- Deactivate (soft suspension; preserves all historical records)
- Restore (reactivates soft-deactivated accounts)
- Permanent Delete / Anonymize (enforces superuser/self-protection, retains
  leaves/approvals/attendance/mentoring history, scrubs PII, and writes
  AccountLifecycleAudit trail)
"""

import uuid

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import AccountLifecycleAudit, User


def _build_dependent_snapshot(target_user) -> dict:
    """Computes a snapshot of historical records tied to target_user."""
    snapshot = {
        'leave_applications': 0,
        'approvals_recorded': 0,
        'daily_attendance_rows': 0,
        'mentoring_meetings_as_mentor': 0,
        'mentoring_meetings_as_student': 0,
        'academic_performance_rows': 0,
    }
    student_profile = getattr(target_user, 'student_profile', None)
    if student_profile:
        snapshot['leave_applications'] = student_profile.leave_applications.count()
        snapshot['daily_attendance_rows'] = (
            student_profile.daily_attendances.count()
            if hasattr(student_profile, 'daily_attendances') else 0
        )
        snapshot['mentoring_meetings_as_student'] = student_profile.meeting_logs.count()
        snapshot['academic_performance_rows'] = student_profile.academic_performances.count()

    snapshot['approvals_recorded'] = target_user.recorded_approvals.count()
    snapshot['mentoring_meetings_as_mentor'] = target_user.conducted_mentoring_meetings.count()
    return snapshot


def _assert_can_manage_target(actor, target_user, require_superuser_for_superuser=True):
    """Enforces privilege, self-protection, and last-admin protection."""
    if not actor or not (actor.is_superuser or actor.role == User.Role.HOD):
        raise PermissionDenied('Only HOD or superuser administrators can perform account lifecycle actions.')

    if target_user.pk == actor.pk:
        raise ValidationError('Self-protection rule: you cannot deactivate or delete your own account.')

    if require_superuser_for_superuser and target_user.is_superuser and not actor.is_superuser:
        raise PermissionDenied('Only a superuser can deactivate or remove another superuser account.')

    if target_user.is_superuser:
        other_superusers = User.objects.filter(
            is_superuser=True,
            is_active=True,
            is_deleted=False,
        ).exclude(pk=target_user.pk).exists()
        if not other_superusers:
            raise ValidationError(
                'Cannot deactivate or delete the last active superuser administrator account.'
            )


@transaction.atomic
def deactivate_user_account(actor, target_user, reason: str = '') -> AccountLifecycleAudit:
    """Soft-deactivates an account without deleting any historical records."""
    _assert_can_manage_target(actor, target_user)
    if target_user.is_deleted:
        raise ValidationError('This account has already been permanently removed/anonymized and cannot be deactivated again.')
    if not target_user.is_active:
        raise ValidationError('This account is already inactive.')

    now = timezone.now()
    clean_reason = (reason or '').strip() or 'Deactivated by administrator'
    snapshot = _build_dependent_snapshot(target_user)

    audit = AccountLifecycleAudit.objects.create(
        target_user=target_user,
        target_username_snapshot=target_user.username,
        target_email_snapshot=target_user.email or '',
        target_role=target_user.role,
        action=AccountLifecycleAudit.Action.DEACTIVATE,
        performed_by=actor,
        reason=clean_reason,
        dependent_records_snapshot=snapshot,
    )

    target_user.is_active = False
    target_user.deactivated_at = now
    target_user.deactivation_reason = clean_reason
    target_user.save(update_fields=['is_active', 'deactivated_at', 'deactivation_reason'])
    return audit


@transaction.atomic
def restore_user_account(actor, target_user, reason: str = '') -> AccountLifecycleAudit:
    """Restores a previously soft-deactivated account."""
    _assert_can_manage_target(actor, target_user, require_superuser_for_superuser=False)
    if target_user.is_deleted:
        raise ValidationError('Permanently removed/anonymized accounts cannot be restored.')
    if target_user.is_active:
        raise ValidationError('This account is already active.')

    clean_reason = (reason or '').strip() or 'Restored by administrator'
    snapshot = _build_dependent_snapshot(target_user)

    target_user.is_active = True
    target_user.deactivated_at = None
    target_user.deactivation_reason = ''
    target_user.save(update_fields=['is_active', 'deactivated_at', 'deactivation_reason'])

    return AccountLifecycleAudit.objects.create(
        target_user=target_user,
        target_username_snapshot=target_user.username,
        target_email_snapshot=target_user.email or '',
        target_role=target_user.role,
        action=AccountLifecycleAudit.Action.RESTORE,
        performed_by=actor,
        reason=clean_reason,
        dependent_records_snapshot=snapshot,
    )


@transaction.atomic
def permanently_delete_or_anonymize_account(actor, target_user, reason: str = '') -> AccountLifecycleAudit:
    """
    Retention-compliant permanent removal:
    - Enforces self-protection and last-superuser protection.
    - Never cascade-deletes leaves, approvals, attendance, or mentoring records.
    - Marks is_deleted=True, is_active=False, scrubs direct PII on User/Profile,
      disables login password, and records an immutable AccountLifecycleAudit entry.
    """
    _assert_can_manage_target(actor, target_user)
    if target_user.is_deleted:
        raise ValidationError('This account has already been permanently deleted/anonymized.')

    clean_reason = (reason or '').strip() or 'Permanent retention-compliant removal by administrator'
    snapshot = _build_dependent_snapshot(target_user)

    # Record original username & email before scrubbing PII
    audit = AccountLifecycleAudit.objects.create(
        target_user=target_user,
        target_username_snapshot=target_user.username,
        target_email_snapshot=target_user.email or '',
        target_role=target_user.role,
        action=AccountLifecycleAudit.Action.PERMANENT_DELETE,
        performed_by=actor,
        reason=clean_reason,
        dependent_records_snapshot=snapshot,
    )

    now = timezone.now()
    token = uuid.uuid4().hex[:8]
    target_user.is_active = False
    target_user.is_deleted = True
    target_user.deleted_at = now
    if not target_user.deactivated_at:
        target_user.deactivated_at = now
    target_user.deactivation_reason = clean_reason
    target_user.is_password_set = False
    target_user.first_name = 'Removed'
    target_user.last_name = 'Account'
    target_user.email = f'removed_{target_user.pk}_{token}@anonymized.invalid'
    target_user.username = f'removed_{target_user.pk}_{token}'
    target_user.set_unusable_password()
    target_user.save()

    # Scrub direct contact/address PII from student/staff profile while keeping structural/audit links
    student_profile = getattr(target_user, 'student_profile', None)
    if student_profile:
        student_profile.whatsapp_number = '0000000000'
        student_profile.alternate_mobile_number = ''
        student_profile.parent_contact_number = ''
        student_profile.permanent_address = ''
        student_profile.local_guardian = ''
        student_profile.save(update_fields=[
            'whatsapp_number',
            'alternate_mobile_number',
            'parent_contact_number',
            'permanent_address',
            'local_guardian',
        ])

    staff_profile = getattr(target_user, 'staff_profile', None)
    if staff_profile:
        staff_profile.mobile_number = ''
        staff_profile.save(update_fields=['mobile_number'])

    return audit
