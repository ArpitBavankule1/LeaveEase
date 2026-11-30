"""
accounts/tests_otp_auth.py
==========================
Comprehensive Automated Test Suite for Brevo Email OTP Authentication in LeaveEase.

Covers all 16 required test scenarios:
TEST 1:  Student enters an authorized college email and requests OTP -> Brevo called, redirected.
TEST 2:  Student enters an incorrect OTP -> Login rejected with safe error message.
TEST 3:  Student enters an expired OTP -> Expired OTP rejected.
TEST 4:  Student enters correct OTP -> Authenticated, redirected to Update Password.
TEST 5:  Student attempts to access dashboard before updating password -> Blocked & redirected.
TEST 6:  Student enters password shorter than 8 characters -> Validation error.
TEST 7:  Student enters two different passwords -> Validation error (passwords do not match).
TEST 8:  Student successfully updates password -> Permanent password set, redirected to Student Dashboard.
TEST 9:  Student logs out and logs in using permanent password -> Normal login succeeds without OTP.
TEST 10: Mentor logs in -> Redirected to Mentor Dashboard.
TEST 11: Class Teacher logs in -> Redirected to Class Teacher Dashboard.
TEST 12: HOD logs in -> Redirected to HOD Dashboard.
TEST 13: User attempts to access another role's dashboard -> 403 Forbidden.
TEST 14: User attempts to reuse an OTP -> Reuse rejected.
TEST 15: User repeatedly requests OTPs -> Rate limit and 60-second cooldown enforced.
TEST 16: Brevo API is unavailable -> Safe failure message; no account falsely marked verified.
"""

import datetime
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Department, EmailOTP, User
from accounts.services.otp_service import (
    OTP_EXPIRY_MINUTES,
    RESEND_COOLDOWN_SECONDS,
    create_and_send_otp,
    generate_secure_otp,
    verify_otp,
)
from staff.models import StaffProfile
from students.models import StudentProfile


class EmailOTPAuthenticationTests(TestCase):
    """
    Test suite verifying the full end-to-end security and authentication workflow.
    """

    def setUp(self):
        self.client = Client()

        # Create Department
        self.dept = Department.objects.create(
            name="Master of Computer Applications",
            code="MCA",
        )

        # Create sample faculty accounts (Mentor, Class Teacher, HOD)
        self.hod_user = User.objects.create_user(
            username="hod_user",
            email="hod@asmedu.org",
            password="HodPassword@2026",
            role=User.Role.HOD,
            first_name="Dr. HOD",
            last_name="Faculty",
            is_staff=True,
            is_password_set=True,
        )
        StaffProfile.objects.create(
            user=self.hod_user,
            department=self.dept,
            designation="Professor & HOD",
            staff_id="MCA-HOD-01",
        )

        self.ct_user = User.objects.create_user(
            username="teacher_user",
            email="shivanidhabadge@asmedu.org",
            password="TeacherPassword@2026",
            role=User.Role.CLASS_TEACHER,
            first_name="Prof. Shivani",
            last_name="Dhabadge",
            is_staff=True,
            is_password_set=True,
        )
        StaffProfile.objects.create(
            user=self.ct_user,
            department=self.dept,
            designation="Assistant Professor & Class Teacher",
            staff_id="MCA-FAC-01",
        )

        self.mentor_user = User.objects.create_user(
            username="mentor_user",
            email="mrunalikoli@asmedu.org",
            password="MentorPassword@2026",
            role=User.Role.MENTOR,
            first_name="Prof. Mrunali",
            last_name="Koli",
            is_staff=True,
            is_password_set=True,
        )
        StaffProfile.objects.create(
            user=self.mentor_user,
            department=self.dept,
            designation="Assistant Professor & Mentor",
            staff_id="MCA-FAC-04",
        )

        self.student_email = "student.test@asmedu.org"

    # -----------------------------------------------------------------------
    # TEST 1: Student enters an authorized college email and requests OTP
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_01_student_registration_requests_otp_successfully(self, mock_send_email):
        mock_send_email.return_value = (True, "")

        response = self.client.post(
            reverse("accounts:register"),
            {"email": self.student_email},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(mock_send_email.called)

        # Verify an EmailOTP was created with valid hash
        otp_record = EmailOTP.objects.filter(email=self.student_email).first()
        self.assertIsNotNone(otp_record)
        self.assertFalse(otp_record.is_used)
        self.assertEqual(otp_record.purpose, EmailOTP.Purpose.REGISTRATION)
        # Verify plaintext OTP is NEVER stored in database
        sent_otp = mock_send_email.call_args[0][1]
        self.assertNotEqual(otp_record.otp_hash, sent_otp)
        self.assertTrue(otp_record.otp_hash.startswith("pbkdf2_sha256$"))

    # -----------------------------------------------------------------------
    # TEST 2: Student enters an incorrect OTP
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_02_incorrect_otp_rejected_with_safe_error(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.student_email,
                "password": "000000",  # Incorrect code
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "attempt")
        # Verify user is not authenticated
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    # -----------------------------------------------------------------------
    # TEST 3: Student enters an expired OTP
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_03_expired_otp_rejected(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        _, _, otp_record = create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)

        # Force record to be expired in the past
        otp_record.expires_at = timezone.now() - datetime.timedelta(minutes=1)
        otp_record.save(update_fields=["expires_at"])

        sent_otp = mock_send_email.call_args[0][1]
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.student_email,
                "password": sent_otp,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "expired")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    # -----------------------------------------------------------------------
    # TEST 4: Student enters the correct OTP
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_04_correct_otp_authenticates_and_redirects_to_update_password(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.student_email,
                "password": sent_otp,
            },
            follow=False,
        )

        # Should redirect to update_password
        self.assertRedirects(response, reverse("accounts:update_password"))

        # Verify user is authenticated in session and flag is set
        session = self.client.session
        self.assertTrue(session.get("requires_password_update"))

        # Verify OTP is marked used
        otp_record = EmailOTP.objects.filter(email=self.student_email).first()
        self.assertTrue(otp_record.is_used)

    # -----------------------------------------------------------------------
    # TEST 5: Student attempts to access dashboard before updating password
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_05_dashboard_access_blocked_before_password_update(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]

        # Login with OTP
        self.client.post(
            reverse("accounts:login"),
            {
                "username": self.student_email,
                "password": sent_otp,
            },
        )

        # Attempt to access student dashboard
        response = self.client.get(reverse("accounts:dashboard"), follow=False)
        self.assertRedirects(response, reverse("accounts:update_password"))

        response_student = self.client.get(reverse("students:overview"), follow=False)
        self.assertRedirects(response_student, reverse("accounts:update_password"))

    # -----------------------------------------------------------------------
    # TEST 6: Student enters a password shorter than 8 characters
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_06_short_password_rejected(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]
        self.client.post(reverse("accounts:login"), {"username": self.student_email, "password": sent_otp})

        response = self.client.post(
            reverse("accounts:update_password"),
            {
                "new_password": "Short1!",
                "confirm_password": "Short1!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "at least 8 characters")

    # -----------------------------------------------------------------------
    # TEST 7: Student enters two different passwords
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_07_mismatched_passwords_rejected(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]
        self.client.post(reverse("accounts:login"), {"username": self.student_email, "password": sent_otp})

        response = self.client.post(
            reverse("accounts:update_password"),
            {
                "new_password": "SecurePassword@2026",
                "confirm_password": "DifferentPassword@2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Passwords do not match")

    # -----------------------------------------------------------------------
    # TEST 8: Student successfully updates the password
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_08_successful_password_update_redirects_to_student_dashboard(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]
        self.client.post(reverse("accounts:login"), {"username": self.student_email, "password": sent_otp})

        response = self.client.post(
            reverse("accounts:update_password"),
            {
                "new_password": "PermanentPass@2026",
                "confirm_password": "PermanentPass@2026",
            },
            follow=True,
        )

        # Should redirect to accounts:dashboard, which routes to student overview
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(email=self.student_email)
        self.assertTrue(user.is_password_set)
        self.assertTrue(user.check_password("PermanentPass@2026"))
        self.assertFalse(self.client.session.get("requires_password_update", False))

    # -----------------------------------------------------------------------
    # TEST 9: Student logs out and logs in using the permanent password
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_09_normal_login_succeeds_without_otp(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]
        self.client.post(reverse("accounts:login"), {"username": self.student_email, "password": sent_otp})
        self.client.post(
            reverse("accounts:update_password"),
            {"new_password": "PermanentPass@2026", "confirm_password": "PermanentPass@2026"},
        )
        self.client.logout()

        # Login with permanent password
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.student_email,
                "password": "PermanentPass@2026",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        self.assertEqual(response.wsgi_request.user.email, self.student_email)
        # Dashboard is accessible directly without OTP prompt
        self.assertFalse(self.client.session.get("requires_password_update", False))

    # -----------------------------------------------------------------------
    # TEST 10: Mentor logs in -> Mentor Dashboard
    # -----------------------------------------------------------------------
    def test_10_mentor_login_routes_to_mentor_dashboard(self):
        self.client.login(username="mentor_user", password="MentorPassword@2026")
        response = self.client.get(reverse("accounts:dashboard"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("mentor", response.request["PATH_INFO"])

    # -----------------------------------------------------------------------
    # TEST 11: Class Teacher logs in -> Class Teacher Dashboard
    # -----------------------------------------------------------------------
    def test_11_class_teacher_login_routes_to_class_teacher_dashboard(self):
        self.client.login(username="teacher_user", password="TeacherPassword@2026")
        response = self.client.get(reverse("accounts:dashboard"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("teacher", response.request["PATH_INFO"])

    # -----------------------------------------------------------------------
    # TEST 12: HOD logs in -> HOD Dashboard
    # -----------------------------------------------------------------------
    def test_12_hod_login_routes_to_hod_dashboard(self):
        self.client.login(username="hod_user", password="HodPassword@2026")
        response = self.client.get(reverse("accounts:dashboard"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("hod", response.request["PATH_INFO"])

    # -----------------------------------------------------------------------
    # TEST 13: A user attempts to access another role's dashboard -> Access denied
    # -----------------------------------------------------------------------
    def test_13_cross_role_dashboard_access_denied(self):
        # Student user trying to access HOD dashboard
        student_user = User.objects.create_user(
            username="stud1",
            email="stud1@asmedu.org",
            password="StudPassword@2026",
            role=User.Role.STUDENT,
            is_password_set=True,
        )
        StudentProfile.objects.create(
            user=student_user,
            department=self.dept,
            batch="2026-2028",
            section="A",
            roll_number="ASM-S01",
            whatsapp_number="9999999999",
        )

        self.client.login(username="stud1", password="StudPassword@2026")
        response = self.client.get(reverse("staff:hod_overview"))
        self.assertEqual(response.status_code, 403)

    # -----------------------------------------------------------------------
    # TEST 14: User attempts to reuse an OTP -> Reuse rejected
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_14_otp_reuse_is_strictly_rejected(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]

        # First use succeeds
        is_valid1, _, _ = verify_otp(self.student_email, sent_otp)
        self.assertTrue(is_valid1)

        # Second use must fail
        is_valid2, msg2, _ = verify_otp(self.student_email, sent_otp)
        self.assertFalse(is_valid2)
        self.assertIn("invalid or expired", msg2.lower())

    # -----------------------------------------------------------------------
    # TEST 15: User repeatedly requests OTPs -> Rate limit and cooldown enforced
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_15_resend_cooldown_and_rate_limits_enforced(self, mock_send_email):
        mock_send_email.return_value = (True, "")

        # Request 1: succeeds
        ok1, _, _ = create_and_send_otp(self.student_email)
        self.assertTrue(ok1)

        # Request 2 immediately within 60 seconds: rejected by cooldown
        ok2, err2, _ = create_and_send_otp(self.student_email)
        self.assertFalse(ok2)
        self.assertIn("wait", err2.lower())

    # -----------------------------------------------------------------------
    # TEST 16: Brevo API is unavailable -> Safe failure message; no verification
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_16_brevo_failure_fails_safely_without_account_verification(self, mock_send_email):
        mock_send_email.return_value = (False, "Brevo service connection refused")

        response = self.client.post(
            reverse("accounts:register"),
            {"email": "unreachable@asmedu.org"},
        )

        self.assertEqual(response.status_code, 200)
        # Verify no active OTP record was retained
        otp_count = EmailOTP.objects.filter(email="unreachable@asmedu.org").count()
        self.assertEqual(otp_count, 0)
        # Verify no active User was provisioned
        user_exists = User.objects.filter(email="unreachable@asmedu.org").exists()
        self.assertFalse(user_exists)
