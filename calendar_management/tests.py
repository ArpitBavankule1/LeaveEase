import datetime
from django.core.exceptions import ValidationError
from django.test import TestCase
from accounts.models import Department, User
from calendar_management.models import AcademicCalendar


class AcademicCalendarModelTest(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name='Computer Science and Engineering', code='CSE')
        self.hod_user = User.objects.create_user(
            username='hod_user',
            email='hod@college.edu',
            password='password123',
            role=User.Role.HOD,
            first_name='Head',
            last_name='Department'
        )

    def test_create_academic_calendar_entry(self):
        start = datetime.date(2026, 8, 1)
        end = datetime.date(2026, 8, 5)
        event = AcademicCalendar.objects.create(
            title='Mid-Semester Exam',
            event_type=AcademicCalendar.EventType.EXAM,
            department=self.dept,
            start_date=start,
            end_date=end,
            maintained_by=self.hod_user,
        )
        self.assertIn('Mid-Semester Exam', str(event))
        self.assertIn('Examination', str(event))

    def test_end_date_before_start_date_invalid(self):
        event = AcademicCalendar(
            title='Invalid Schedule',
            event_type=AcademicCalendar.EventType.HOLIDAY,
            department=self.dept,
            start_date=datetime.date(2026, 8, 10),
            end_date=datetime.date(2026, 8, 5),
            maintained_by=self.hod_user,
        )
        with self.assertRaises(ValidationError):
            event.full_clean()

    def test_maintained_by_must_be_hod(self):
        student_user = User.objects.create_user(
            username='student1',
            email='student1@college.edu',
            password='password123',
            role=User.Role.STUDENT,
        )
        event = AcademicCalendar(
            title='Student Event',
            event_type=AcademicCalendar.EventType.COLLEGE_EVENT,
            department=self.dept,
            start_date=datetime.date(2026, 8, 1),
            end_date=datetime.date(2026, 8, 2),
            maintained_by=student_user,
        )
        with self.assertRaises(ValidationError):
            event.full_clean()

