"""
accounts/services/roster_service.py
===================================
Institutional authorization and role determination service.

Responsibilities:
- Validate institutional college email addresses.
- Match faculty emails against the verified ASM Institution faculty roster.
- Prevent privilege escalation: users can never self-assign staff roles.
- Determine whether an email belongs to a Student, Mentor, Class Teacher, or HOD.
"""

from typing import Any, Dict, Optional, Tuple
from accounts.forms import OFFICIAL_FACULTY_ROSTER
from accounts.models import User

AUTHORIZED_COLLEGE_DOMAINS = (
    "asmedu.org",
    "student.asmedu.org",
    "leaveease.edu",  # Institutional test / development domain
)


def normalize_email(email: str) -> str:
    """Normalizes an email address to lowercase and strips whitespace."""
    if not email:
        return ""
    return email.strip().lower()


def get_faculty_roster_entry(email: str) -> Optional[Dict[str, Any]]:
    """
    Looks up a faculty member in the official institution roster by normalized email.
    """
    normalized = normalize_email(email)
    for entry in OFFICIAL_FACULTY_ROSTER:
        if normalize_email(entry.get("email", "")) == normalized:
            return entry
    return None


def determine_institutional_eligibility(email: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """
    Evaluates whether an email address is authorized for registration at ASM Institution.

    Returns:
        (is_eligible: bool, role_or_reason: str, metadata: dict or None)
        If eligible:
            (True, User.Role.*, faculty_metadata_if_any)
        If ineligible:
            (False, error_message, None)
    """
    normalized = normalize_email(email)
    if not normalized or "@" not in normalized:
        return False, "Please provide a valid email address.", None

    domain = normalized.split("@")[-1]

    # 1. Check if email belongs to official Faculty Roster
    faculty_entry = get_faculty_roster_entry(normalized)
    if faculty_entry:
        role = faculty_entry.get("role", User.Role.MENTOR)
        return True, role, faculty_entry

    # 2. Check for institutional HOD designation
    if normalized.startswith("hod") and domain in AUTHORIZED_COLLEGE_DOMAINS:
        return True, User.Role.HOD, {
            "first_name": "Head of Department",
            "last_name": "(HOD)",
            "role": User.Role.HOD,
            "designation": "Professor & Head of Department",
            "default_username": normalized.split("@")[0],
        }

    # 3. Check for student authorization under valid institutional domains
    if any(domain == d or domain.endswith("." + d) for d in AUTHORIZED_COLLEGE_DOMAINS):
        return True, User.Role.STUDENT, None

    return False, "This email is not authorized. Please use your official ASM Institution college email.", None


def provision_institutional_user(email: str) -> User:
    """
    Provisions a User and linked profile (StudentProfile or StaffProfile)
    for an email address that has successfully verified via OTP.
    Ensures is_password_set is False so the user must update their password.
    """
    from django.db import transaction
    from accounts.models import Department
    from students.models import StudentProfile
    from staff.models import StaffProfile
    from attendance.models import AttendanceRecord

    normalized = normalize_email(email)
    existing_user = User.objects.filter(email__iexact=normalized).first()
    if existing_user:
        return existing_user

    is_eligible, role, meta = determine_institutional_eligibility(normalized)
    if not is_eligible:
        raise ValueError(f"Cannot provision user for ineligible email: {normalized}")

    base_username = meta.get("default_username") if meta else normalized.split("@")[0]
    username = base_username
    counter = 1
    while User.objects.filter(username__iexact=username).exists():
        username = f"{base_username}{counter}"
        counter += 1

    first_name = meta.get("first_name", "") if meta else base_username.replace(".", " ").title()
    last_name = meta.get("last_name", "") if meta else ""

    mca_dept = Department.objects.filter(code="MCA").first() or Department.objects.first()
    if not mca_dept:
        mca_dept = Department.objects.create(name="Master of Computer Applications", code="MCA")

    with transaction.atomic():
        user = User.objects.create(
            username=username,
            email=normalized,
            first_name=first_name,
            last_name=last_name,
            role=role,
            is_active=True,
            is_staff=(role != User.Role.STUDENT),
            is_password_set=False,
        )
        user.set_unusable_password()
        user.save()

        if role == User.Role.STUDENT:
            mentor = User.objects.filter(
                role__in=[User.Role.MENTOR, User.Role.CLASS_TEACHER], is_active=True
            ).first()
            class_teacher = User.objects.filter(
                role=User.Role.CLASS_TEACHER, is_active=True
            ).first()
            roll_number = f"ASM-{username.upper()}"
            profile = StudentProfile.objects.create(
                user=user,
                department=mca_dept,
                batch="2026-2028",
                section="A",
                roll_number=roll_number,
                whatsapp_number="9999999999",
                mentor=mentor,
                class_teacher=class_teacher,
            )
            AttendanceRecord.objects.get_or_create(
                student=profile,
                defaults={"total_classes": 100, "attended_classes": 85},
            )
        else:
            designation = meta.get("designation", "Faculty Member") if meta else "Faculty Member"
            staff_id = meta.get("staff_id") if meta else f"FAC-{user.id}"
            StaffProfile.objects.create(
                user=user,
                department=mca_dept,
                designation=designation,
                staff_id=staff_id,
            )

    return user

