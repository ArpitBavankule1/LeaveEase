"""
accounts/services/otp_service.py
================================
Secure One-Time Password (OTP) Generation, Hashing, and Verification Service.

Security Guarantees:
- Cryptographically strong 6-digit numeric OTP generation via Python's secrets module.
- PBKDF2 with SHA-256 salted hashing for storage (never stores raw plaintext OTPs).
- Strict 5-minute time-to-live (TTL).
- Single-use consumption (invalidated immediately upon first successful verification).
- 5-attempt brute-force protection (invalidated permanently upon 5 failed tries).
- 60-second resend cooldown timer.
- Sliding-window rate limiting to prevent spam and denial-of-service.
- Automatic invalidation of previous pending OTPs upon new issuance.
- Strict isolation from logs and user-facing error messages.
"""

import datetime
import logging
import secrets
from typing import Optional, Tuple

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from accounts.models import EmailOTP, User
from accounts.services.brevo_email import send_otp_email
from accounts.services.roster_service import normalize_email

logger = logging.getLogger(__name__)

# Security Constants
OTP_EXPIRY_MINUTES = 5
RESEND_COOLDOWN_SECONDS = 60
MAX_ATTEMPTS_PER_OTP = 5
MAX_REQUESTS_IN_WINDOW = 5
RATE_LIMIT_WINDOW_MINUTES = 15


def generate_secure_otp() -> str:
    """
    Generates a cryptographically secure 6-digit numeric OTP string (100000 - 999999).
    """
    rng = secrets.SystemRandom()
    return f"{rng.randint(100000, 999999)}"


def check_rate_limits(
    email: str,
    ip_address: Optional[str] = None,
    purpose: Optional[str] = None,
) -> Tuple[bool, str]:
    """
    Enforces cooldown and volume rate limits for OTP generation.

    Returns:
        (is_allowed: bool, rejection_reason: str)
    """
    normalized = normalize_email(email)
    now = timezone.now()

    base_qs = EmailOTP.objects.filter(email=normalized)
    if purpose:
        base_qs = base_qs.filter(purpose=purpose)

    # 1. Check 60-second resend cooldown
    cooldown_threshold = now - datetime.timedelta(seconds=RESEND_COOLDOWN_SECONDS)
    recent_otp = (
        base_qs.filter(created_at__gte=cooldown_threshold)
        .order_by("-created_at")
        .first()
    )

    if recent_otp:
        elapsed = int((now - recent_otp.created_at).total_seconds())
        remaining = max(1, RESEND_COOLDOWN_SECONDS - elapsed)
        return False, f"Please wait {remaining} seconds before requesting another verification code."

    # 2. Check rolling window volume limit (max 5 requests per 15 minutes)
    window_threshold = now - datetime.timedelta(minutes=RATE_LIMIT_WINDOW_MINUTES)
    recent_requests_count = base_qs.filter(created_at__gte=window_threshold).count()

    if recent_requests_count >= MAX_REQUESTS_IN_WINDOW:
        return (
            False,
            f"Too many OTP requests for this email. Please try again after {RATE_LIMIT_WINDOW_MINUTES} minutes.",
        )

    return True, ""


def create_and_send_otp(
    email: str,
    purpose: str = EmailOTP.Purpose.REGISTRATION,
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> Tuple[bool, str, Optional[EmailOTP]]:
    """
    Generates, hashes, saves, and dispatches a secure 6-digit OTP to the recipient email.

    Parameters:
        email (str): Destination email address.
        purpose (str): Purpose of the OTP (REGISTRATION, FIRST_LOGIN, PASSWORD_RESET).
        user (User, optional): User account to link if already known.
        ip_address (str, optional): Client IP for audit logging.

    Returns:
        (success: bool, message: str, otp_record: EmailOTP or None)
    """
    normalized = normalize_email(email)
    if not normalized:
        return False, "A valid email address is required.", None

    # Check cooldown and rate limits
    allowed, rate_err = check_rate_limits(normalized, ip_address=ip_address, purpose=purpose)
    if not allowed:
        return False, rate_err, None

    # Invalidate any existing unused OTPs for this email and purpose
    now = timezone.now()
    EmailOTP.objects.filter(
        email=normalized,
        purpose=purpose,
        is_used=False,
    ).update(is_used=True, used_at=now)

    # Generate 6-digit OTP and secure salted hash
    raw_otp = generate_secure_otp()
    otp_hash = make_password(raw_otp)
    expires_at = now + datetime.timedelta(minutes=OTP_EXPIRY_MINUTES)

    # Create OTP record
    otp_record = EmailOTP.objects.create(
        email=normalized,
        user=user,
        otp_hash=otp_hash,
        purpose=purpose,
        max_attempts=MAX_ATTEMPTS_PER_OTP,
        expires_at=expires_at,
        ip_address=ip_address,
    )

    # Dispatch email via Brevo API
    sent_successfully, send_err = send_otp_email(normalized, raw_otp)

    if not sent_successfully:
        # If delivery failed, immediately purge or invalidate the OTP to prevent ghost records
        otp_record.delete()
        logger.warning(
            "Failed to dispatch OTP email to %s via Brevo: %s",
            normalized,
            send_err,
        )
        return False, send_err or "Failed to deliver OTP email. Please verify your address and try again.", None

    logger.info("Dispatched new OTP for %s [purpose: %s]", normalized, purpose)
    return True, "A 6-digit verification code has been sent to your email.", otp_record


def verify_otp(
    email: str,
    otp_input: str,
    purpose: Optional[str] = None,
) -> Tuple[bool, str, Optional[EmailOTP]]:
    """
    Verifies a user-supplied OTP against its cryptographic hash.

    Enforces:
    - 5-minute expiration.
    - Max 5 incorrect attempts.
    - Single-use consumption.
    - Constant-time password comparison.

    Returns:
        (is_valid: bool, message: str, otp_record: EmailOTP or None)
    """
    normalized = normalize_email(email)
    raw_otp = (otp_input or "").strip()

    if not normalized or not raw_otp:
        return False, "Email address and OTP code are both required.", None

    # Query active, unconsumed OTPs for this email (matching purpose if provided)
    query = EmailOTP.objects.filter(
        email=normalized,
        is_used=False,
    )
    if purpose:
        query = query.filter(purpose=purpose)

    otp_record = query.order_by("-created_at").first()

    if not otp_record:
        # Check if this OTP was already consumed
        recently_used = EmailOTP.objects.filter(email=normalized, is_used=True).order_by("-used_at").first()
        if recently_used and check_password(raw_otp, recently_used.otp_hash):
            return False, "This verification code has already been used. Please request a new code.", None
        return False, "Invalid or expired OTP. Please request a new verification code.", None

    # Check if attempts exceeded
    if otp_record.has_exceeded_attempts():
        otp_record.is_used = True
        otp_record.used_at = timezone.now()
        otp_record.save(update_fields=["is_used", "used_at"])
        return (
            False,
            "Maximum attempts exceeded. This verification code has been invalidated. Please request a new code.",
            None,
        )

    # Check expiration
    if otp_record.is_expired():
        otp_record.is_used = True
        otp_record.used_at = timezone.now()
        otp_record.save(update_fields=["is_used", "used_at"])
        return False, "This verification code has expired (valid for 5 minutes). Please request a new code.", None

    # Cryptographic verification
    is_match = check_password(raw_otp, otp_record.otp_hash)

    if not is_match:
        otp_record.attempts += 1
        if otp_record.attempts >= otp_record.max_attempts:
            otp_record.is_used = True
            otp_record.used_at = timezone.now()
            otp_record.save(update_fields=["attempts", "is_used", "used_at"])
            return (
                False,
                "Incorrect OTP. Maximum attempts exceeded. This code has been invalidated.",
                None,
            )
        else:
            otp_record.save(update_fields=["attempts"])
            remaining = otp_record.max_attempts - otp_record.attempts
            return (
                False,
                f"Incorrect verification code. {remaining} attempt{'s' if remaining != 1 else ''} remaining.",
                None,
            )

    # Success: Mark OTP as used immediately (single-use enforcement)
    now = timezone.now()
    otp_record.is_used = True
    otp_record.used_at = now
    otp_record.save(update_fields=["is_used", "used_at"])

    return True, "Verification successful.", otp_record
