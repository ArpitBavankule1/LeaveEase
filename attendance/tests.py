from django.core.exceptions import ValidationError
from django.test import TestCase
from accounts.models import Department, User
from students.models import StudentProfile
from attendance.models import AttendanceRecord


class AttendanceRecordModelTest(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name='Computer Science and Engineering', code='CSE')
        self.student_user = User.objects.create_user(
            username='student1',
            email='student1@college.edu',
            password='password123',
            role=User.Role.STUDENT,
            first_name='Bob',
            last_name='Jones'
        )
        self.profile = StudentProfile.objects.create(
            user=self.student_user,
            department=self.dept,
            batch='2023-2027',
            section='A',
            roll_number='23CS005',
            whatsapp_number='+919876543210',
        )

    def test_attendance_percentage_and_low_warning(self):
        record = AttendanceRecord.objects.create(
            student=self.profile,
            total_classes=100,
            attended_classes=80,
        )
        self.assertEqual(record.percentage, 80.0)
        self.assertFalse(record.is_low_attendance)

        record.attended_classes = 70
        record.save()
        self.assertEqual(record.percentage, 70.0)
        self.assertTrue(record.is_low_attendance)

    def test_attended_cannot_exceed_total_classes(self):
        record = AttendanceRecord(
            student=self.profile,
            total_classes=50,
            attended_classes=60,
        )
        with self.assertRaises(ValidationError):
            record.full_clean()

