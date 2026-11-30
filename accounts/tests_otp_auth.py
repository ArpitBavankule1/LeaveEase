"""
accounts/tests_otp_auth.py
==========================
Comprehensive Automated Test Suite for Brevo Email OTP Authentication in LeaveEase.
Workflow:
- Login remains standard username + password for existing users.
- Email OTP is exclusively used during Registration.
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
    # TEST 2: Student enters an incorrect OTP during registration verification
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_02_incorrect_otp_rejected_with_safe_error(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)

        # Set session as if step 1 was completed
        session = self.client.session
        session["reg_email"] = self.student_email
        session.save()

        response = self.client.post(
            reverse("accounts:verify_otp"),
            {"otp": "000000"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "attempt")
        self.assertFalse(self.client.session.get("reg_otp_verified", False))

    # -----------------------------------------------------------------------
    # TEST 3: Student enters an expired OTP
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_03_expired_otp_rejected(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        _, _, otp_record = create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)

        # Force record to be expired
        otp_record.expires_at = timezone.now() - datetime.timedelta(minutes=1)
        otp_record.save(update_fields=["expires_at"])

        session = self.client.session
        session["reg_email"] = self.student_email
        session.save()

        sent_otp = mock_send_email.call_args[0][1]
        response = self.client.post(
            reverse("accounts:verify_otp"),
            {"otp": sent_otp},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "expired")
        self.assertFalse(self.client.session.get("reg_otp_verified", False))

    # -----------------------------------------------------------------------
    # TEST 4: Student enters the correct OTP -> Redirects to Complete Registration
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_04_correct_otp_redirects_to_complete_registration(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]

        session = self.client.session
        session["reg_email"] = self.student_email
        session.save()

        response = self.client.post(
            reverse("accounts:verify_otp"),
            {"otp": sent_otp},
            follow=False,
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:complete_registration"), response.url)
        self.assertTrue(self.client.session.get("reg_otp_verified"))

    # -----------------------------------------------------------------------
    # TEST 5: Complete registration requires OTP verification first
    # -----------------------------------------------------------------------
    def test_05_complete_registration_blocks_unverified_access(self):
        # Access complete registration without session verification
        response = self.client.get(reverse("accounts:complete_registration"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:register"), response.url)

    # -----------------------------------------------------------------------
    # TEST 6: Student enters password shorter than 8 characters -> Validation error
    # -----------------------------------------------------------------------
    def test_06_password_length_validation(self):
        session = self.client.session
        session["reg_email"] = self.student_email
        session["reg_otp_verified"] = True
        session["reg_role"] = User.Role.STUDENT
        session.save()

        response = self.client.post(
            reverse("accounts:complete_registration"),
            {
                "username": "student_short",
                "first_name": "Test",
                "last_name": "Student",
                "password": "Short1",
                "confirm_password": "Short1",
                "department": self.dept.id,
                "batch": "2026-2028",
                "section": "A",
                "roll_number": "261099",
                "whatsapp_number": "+919876543210",
                "mentor": self.mentor_user.id,
                "class_teacher": self.ct_user.id,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="student_short").exists())

    # -----------------------------------------------------------------------
    # TEST 7: Student enters two different passwords -> Validation error
    # -----------------------------------------------------------------------
    def test_07_password_mismatch_validation(self):
        session = self.client.session
        session["reg_email"] = self.student_email
        session["reg_otp_verified"] = True
        session["reg_role"] = User.Role.STUDENT
        session.save()

        response = self.client.post(
            reverse("accounts:complete_registration"),
            {
                "username": "student_mismatch",
                "first_name": "Test",
                "last_name": "Student",
                "password": "PasswordA@123",
                "confirm_password": "PasswordB@456",
                "department": self.dept.id,
                "batch": "2026-2028",
                "section": "A",
                "roll_number": "261098",
                "whatsapp_number": "+919876543210",
                "mentor": self.mentor_user.id,
                "class_teacher": self.ct_user.id,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="student_mismatch").exists())

    # -----------------------------------------------------------------------
    # TEST 8: Successful complete registration creates account and logs in
    # -----------------------------------------------------------------------
    def test_08_successful_complete_registration(self):
        session = self.client.session
        session["reg_email"] = self.student_email
        session["reg_otp_verified"] = True
        session["reg_role"] = User.Role.STUDENT
        session.save()

        response = self.client.post(
            reverse("accounts:complete_registration"),
            {
                "username": "student_success",
                "first_name": "Rohit",
                "last_name": "Sharma",
                "password": "ValidPassword@2026",
                "confirm_password": "ValidPassword@2026",
                "department": self.dept.id,
                "batch": "2026-2028",
                "section": "A",
                "roll_number": "261001",
                "whatsapp_number": "+919876543210",
                "mentor": self.mentor_user.id,
                "class_teacher": self.ct_user.id,
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)

        created_user = User.objects.filter(username="student_success").first()
        self.assertIsNotNone(created_user)
        self.assertTrue(created_user.is_active)
        self.assertTrue(created_user.is_student)
        self.assertTrue(created_user.check_password("ValidPassword@2026"))
        self.assertTrue(hasattr(created_user, "student_profile"))

    # -----------------------------------------------------------------------
    # TEST 9: Standard Login with permanent password works without OTP
    # -----------------------------------------------------------------------
    def test_09_login_with_permanent_password_succeeds_without_otp(self):
        User.objects.create_user(
            username="registered_student",
            email="reg.student@asmedu.org",
            password="PermanentPassword@2026",
            role=User.Role.STUDENT,
            is_password_set=True,
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "registered_student",
                "password": "PermanentPassword@2026",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.wsgi_request.user.is_authenticated)
        self.assertEqual(response.wsgi_request.user.username, "registered_student")

    # -----------------------------------------------------------------------
    # TEST 10: Mentor logs in via standard login -> Mentor Dashboard
    # -----------------------------------------------------------------------
    def test_10_mentor_login_redirects_to_mentor_dashboard(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "mentor_user",
                "password": "MentorPassword@2026",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("/staff/mentor/", response.request["PATH_INFO"])

    # -----------------------------------------------------------------------
    # TEST 11: Class Teacher logs in via standard login -> Class Teacher Dashboard
    # -----------------------------------------------------------------------
    def test_11_class_teacher_login_redirects_to_class_teacher_dashboard(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "teacher_user",
                "password": "TeacherPassword@2026",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("/staff/teacher/", response.request["PATH_INFO"])

    # -----------------------------------------------------------------------
    # TEST 12: HOD logs in via standard login -> HOD Dashboard
    # -----------------------------------------------------------------------
    def test_12_hod_login_redirects_to_hod_dashboard(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "hod_user",
                "password": "HodPassword@2026",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("/staff/hod/", response.request["PATH_INFO"])

    # -----------------------------------------------------------------------
    # TEST 13: Student attempts to access staff dashboard -> 403 Forbidden
    # -----------------------------------------------------------------------
    def test_13_unauthorized_dashboard_access_blocked(self):
        student = User.objects.create_user(
            username="student_user",
            email="student@asmedu.org",
            password="StudentPassword@2026",
            role=User.Role.STUDENT,
        )
        self.client.force_login(student)

        # Attempt to access HOD dashboard
        response = self.client.get(reverse("accounts:hod_dashboard"))
        self.assertEqual(response.status_code, 403)

    # -----------------------------------------------------------------------
    # TEST 14: User attempts to reuse an OTP -> Reuse rejected
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_14_otp_reuse_is_rejected(self, mock_send_email):
        mock_send_email.return_value = (True, "")
        create_and_send_otp(self.student_email, purpose=EmailOTP.Purpose.REGISTRATION)
        sent_otp = mock_send_email.call_args[0][1]

        # First verification succeeds
        is_valid1, _, _ = verify_otp(self.student_email, sent_otp, purpose=EmailOTP.Purpose.REGISTRATION)
        self.assertTrue(is_valid1)

        # Second verification with exact same OTP MUST fail
        is_valid2, msg2, _ = verify_otp(self.student_email, sent_otp, purpose=EmailOTP.Purpose.REGISTRATION)
        self.assertFalse(is_valid2)
        self.assertIn("already been used", msg2.lower())

    # -----------------------------------------------------------------------
    # TEST 15: User repeatedly requests OTPs -> Rate limit and 60-second cooldown enforced
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_15_rate_limiting_and_cooldown_enforced(self, mock_send_email):
        mock_send_email.return_value = (True, "")

        # 1st request succeeds
        success1, _, _ = create_and_send_otp(self.student_email)
        self.assertTrue(success1)

        # Immediate 2nd request rejected by 60s cooldown
        success2, msg2, _ = create_and_send_otp(self.student_email)
        self.assertFalse(success2)
        self.assertIn("wait", msg2.lower())

    # -----------------------------------------------------------------------
    # TEST 16: Brevo API is unavailable -> Safe failure message; no account falsely created
    # -----------------------------------------------------------------------
    @patch("accounts.services.otp_service.send_otp_email")
    def test_16_brevo_failure_handled_gracefully(self, mock_send_email):
        # Simulate Brevo network timeout
        mock_send_email.return_value = (False, "Brevo service connection timed out")

        response = self.client.post(
            reverse("accounts:register"),
            {"email": "unreachable@asmedu.org"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "connection timed out")
        # Ensure no orphan unverified user was created
        self.assertFalse(User.objects.filter(email="unreachable@asmedu.org").exists())
