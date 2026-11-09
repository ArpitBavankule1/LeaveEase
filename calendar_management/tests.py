import datetime
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from accounts.models import Department, User
from calendar_management.models import AcademicCalendar


TEST_DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=TEST_DATABASES)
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

    def test_day_type_and_holiday_teaching_day_flags(self):
        """Calendar date, day type, holiday info, and teaching day info are tracked and configured."""
        cal_date = datetime.date(2026, 10, 2)
        holiday_entry = AcademicCalendar.objects.create(
            calendar_date=cal_date,
            day_type=AcademicCalendar.DayType.HOLIDAY,
            description='National Holiday celebration',
            holiday_info='Gandhi Jayanti',
            maintained_by=self.hod_user,
            department=self.dept,
        )
        self.assertTrue(holiday_entry.is_holiday)
        self.assertFalse(holiday_entry.is_teaching_day)
        self.assertEqual(holiday_entry.holiday_info, 'Gandhi Jayanti')
        self.assertEqual(holiday_entry.start_date, cal_date)

        # Teaching Day
        teach_date = datetime.date(2026, 10, 5)
        teach_entry = AcademicCalendar.objects.create(
            calendar_date=teach_date,
            day_type=AcademicCalendar.DayType.TEACHING_DAY,
            description='Instruction and lab practicals',
            teaching_day_info='Regular Instruction Schedule',
            maintained_by=self.hod_user,
            department=self.dept,
        )
        self.assertTrue(teach_entry.is_teaching_day)
        self.assertFalse(teach_entry.is_holiday)
        self.assertEqual(teach_entry.teaching_day_info, 'Regular Instruction Schedule')


@override_settings(DATABASES=TEST_DATABASES)
class AcademicCalendarViewsTest(TestCase):
    """
    Tests for the Academic Calendar views:
    - Overview with filtering
    - Create Date (HOD)
    - Teaching Days List
    - Holidays List
    - Delete Date (HOD)
    """

    def setUp(self):
        self.dept = Department.objects.create(name='Master of Computer Applications', code='MCA')
        self.hod_user = User.objects.create_user(
            username='hod_user',
            password='Password@123',
            role=User.Role.HOD,
            first_name='Dr. Head',
            last_name='Department',
            is_staff=True,
        )
        today = datetime.date.today()
        self.holiday = AcademicCalendar.objects.create(
            calendar_date=today + datetime.timedelta(days=5),
            day_type=AcademicCalendar.DayType.HOLIDAY,
            holiday_info='Deepavali Festival',
            description='Festival of Lights',
            maintained_by=self.hod_user,
            department=self.dept,
        )
        self.teaching = AcademicCalendar.objects.create(
            calendar_date=today + datetime.timedelta(days=1),
            day_type=AcademicCalendar.DayType.TEACHING_DAY,
            teaching_day_info='Regular Theory Lectures',
            description='Unit 4 coverage',
            maintained_by=self.hod_user,
            department=self.dept,
        )

    def test_calendar_overview_view(self):
        """Calendar overview shows entries, day types, and filters."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/calendar/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'calendar_management/overview.html')
        self.assertContains(response, 'Deepavali Festival')
        self.assertContains(response, 'Regular Theory Lectures')

    def test_create_calendar_date_view(self):
        """HOD can declare calendar date with day type and holiday/teaching info."""
        self.client.login(username='hod_user', password='Password@123')
        new_date_str = (datetime.date.today() + datetime.timedelta(days=20)).strftime('%Y-%m-%d')
        response = self.client.post('/calendar/add/', {
            'calendar_date': new_date_str,
            'day_type': 'EXAM',
            'description': 'End-Semester Final Exams',
            'department': self.dept.pk,
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'saved successfully')
        self.assertTrue(AcademicCalendar.objects.filter(calendar_date=new_date_str, day_type='EXAM').exists())

    def test_teaching_days_and_holidays_filtered_views(self):
        """Dedicated views for teaching days and holidays list."""
        self.client.login(username='hod_user', password='Password@123')

        res_teach = self.client.get('/calendar/teaching-days/')
        self.assertEqual(res_teach.status_code, 200)
        self.assertContains(res_teach, 'Regular Theory Lectures')

        res_hol = self.client.get('/calendar/holidays/')
        self.assertEqual(res_hol.status_code, 200)
        self.assertContains(res_hol, 'Deepavali Festival')

    def test_delete_calendar_date(self):
        """HOD can delete calendar dates."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.post(f'/calendar/{self.holiday.pk}/delete/', follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AcademicCalendar.objects.filter(pk=self.holiday.pk).exists())
