"""
leave_management/tests.py
=========================
Unit tests for the 8 LeaveEase core database models and relationships.
"""

import datetime
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase, override_settings

from accounts.models import Department, User
from students.models import StudentProfile
from staff.models import StaffProfile
from leave_management.models import LeaveApplication, LeaveDocument, Approval
from attendance.models import AttendanceRecord
from calendar_management.models import AcademicCalendar

TEST_DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=TEST_DATABASES)
class DatabaseModelsTestCase(TestCase):
    """Verifies all 8 models, validation rules, constraints, and relationships."""

    def setUp(self):
        # Department
        self.dept = Department.objects.create(name='Computer Science & Engineering', code='CSE')

        # Staff Users
        self.mentor_user = User.objects.create_user(
            username='mentor1', password='Password@123',
            first_name='Prof. Mentor', last_name='User', role=User.Role.MENTOR,
        )
        self.mentor_profile = StaffProfile.objects.create(
            user=self.mentor_user, department=self.dept, designation='Assistant Professor', staff_id='STF001',
        )

        self.ct_user = User.objects.create_user(
            username='ct1', password='Password@123',
            first_name='Prof. CT', last_name='User', role=User.Role.CLASS_TEACHER,
        )
        self.ct_profile = StaffProfile.objects.create(
            user=self.ct_user, department=self.dept, designation='Associate Professor', staff_id='STF002',
        )

        self.hod_user = User.objects.create_user(
            username='hod1', password='Password@123',
            first_name='Dr. HOD', last_name='Admin', role=User.Role.HOD,
        )
        self.hod_profile = StaffProfile.objects.create(
            user=self.hod_user, department=self.dept, designation='Professor & HOD', staff_id='STF003',
        )

        # Student User & Profile
        self.student_user = User.objects.create_user(
            username='student1', password='Password@123',
            first_name='Alex', last_name='Mercer', role=User.Role.STUDENT,
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user,
            department=self.dept,
            batch='2023-2027',
            section='A',
            roll_number='23CSE001',
            whatsapp_number='9876543210',
            mentor=self.mentor_user,
            class_teacher=self.ct_user,
        )

    def test_custom_user_roles_and_properties(self):
        """User model correctly stores roles and provides boolean helpers."""
        self.assertTrue(self.student_user.is_student)
        self.assertFalse(self.student_user.is_mentor)
        self.assertTrue(self.mentor_user.is_mentor)
        self.assertTrue(self.ct_user.is_class_teacher)
        self.assertTrue(self.hod_user.is_hod)

    def test_student_and_staff_profiles(self):
        """OneToOne relationships and string representations."""
        self.assertEqual(self.student_profile.user, self.student_user)
        self.assertEqual(self.student_profile.mentor, self.mentor_user)
        self.assertEqual(self.student_profile.class_teacher, self.ct_user)
        self.assertEqual(self.mentor_profile.user, self.mentor_user)

    def test_leave_application_dates_and_validation(self):
        """Leave duration and validation logic."""
        today = datetime.date.today()
        # Invalid: To date before From date
        invalid_app = LeaveApplication(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today - datetime.timedelta(days=1),
            reason='Invalid dates',
        )
        with self.assertRaises(ValidationError):
            invalid_app.clean()

        # Valid 3-day leave
        valid_app = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today + datetime.timedelta(days=2),
            reason='Family event',
        )
        self.assertEqual(valid_app.total_days, 3)
        self.assertEqual(valid_app.status, LeaveApplication.Status.PENDING_MENTOR)

    def test_leave_document_attachment(self):
        """Multiple documents can attach to one LeaveApplication."""
        today = datetime.date.today()
        app = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today,
            reason='Medical checkup',
        )
        doc1 = LeaveDocument.objects.create(
            application=app, file_name='prescription.pdf', file_size=1024,
        )
        doc2 = LeaveDocument.objects.create(
            application=app, file_name='lab_report.jpg', file_size=2048,
        )
        self.assertEqual(app.documents.count(), 2)

    def test_approval_unique_level_constraint(self):
        """Application cannot have duplicate Approval records for the same level."""
        today = datetime.date.today()
        app = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today,
            reason='Testing constraints',
        )

        # Stage 1 Mentor Approval
        Approval.objects.create(
            application=app,
            level=Approval.Level.MENTOR,
            authority=self.mentor_user,
            decision=Approval.Decision.APPROVED,
            remark='Approved by Mentor.',
        )

        # Attempting duplicate Approval record for MENTOR level must raise IntegrityError
        with self.assertRaises(IntegrityError):
            Approval.objects.create(
                application=app,
                level=Approval.Level.MENTOR,
                authority=self.mentor_user,
                decision=Approval.Decision.APPROVED,
                remark='Duplicate approval attempt.',
            )

    def test_attendance_record_and_low_attendance_flag(self):
        """Attendance percentage calculation and < 75% threshold flag."""
        record = AttendanceRecord.objects.create(
            student=self.student_profile,
            total_classes=100,
            attended_classes=70,  # 70% < 75%
        )
        self.assertEqual(record.percentage, 70.0)
        self.assertTrue(record.is_low_attendance)

        record.attended_classes = 88  # 88% >= 75%
        record.save()
        self.assertEqual(record.percentage, 88.0)
        self.assertFalse(record.is_low_attendance)

    def test_academic_calendar_maintained_by_hod(self):
        """Academic calendar events maintained by HOD."""
        today = datetime.date.today()
        event = AcademicCalendar.objects.create(
            title='Mid-Semester Examinations',
            event_type=AcademicCalendar.EventType.EXAM,
            department=self.dept,
            start_date=today + datetime.timedelta(days=7),
            end_date=today + datetime.timedelta(days=12),
            maintained_by=self.hod_user,
        )
        self.assertEqual(event.maintained_by, self.hod_user)
        self.assertIn('Mid-Semester', str(event))
