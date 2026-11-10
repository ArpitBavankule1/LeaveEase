import datetime
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from accounts.models import Department, User
from students.models import StudentProfile
from attendance.models import AttendanceRecord, DailyAttendance, TeachingDay


TEST_DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=TEST_DATABASES)
class AttendanceRecordModelTest(TestCase):
    """
    Unit tests for AttendanceRecord calculations and constraints:
    Formula: Attendance Percentage = (Present Days / Teaching Days) * 100
    Identifies low attendance (< 75%) and Red List eligibility.
    """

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
            batch='2026-2028',
            section='A',
            roll_number='263101',
            whatsapp_number='+919876543210',
        )

    def test_attendance_percentage_and_low_warning(self):
        """Attendance percentage correctly computed via (Present Days / Teaching Days) * 100."""
        record = AttendanceRecord.objects.create(
            student=self.profile,
            teaching_days=100,
            present_days=80,
        )
        self.assertEqual(record.percentage, 80.0)
        self.assertFalse(record.is_low_attendance)
        self.assertFalse(record.is_red_list)
        self.assertEqual(record.deficit_days, 0)

        # Drop to 70% -> triggers low attendance (< 75%)
        record.present_days = 70
        record.save()
        self.assertEqual(record.percentage, 70.0)
        self.assertTrue(record.is_low_attendance)
        self.assertTrue(record.is_red_list)
        # Needs 75 days to reach 75%, so deficit is 75 - 70 = 5 days
        self.assertEqual(record.deficit_days, 5)

    def test_legacy_aliases_compatibility(self):
        """total_classes and attended_classes synchronize automatically with teaching_days and present_days."""
        record = AttendanceRecord.objects.create(
            student=self.profile,
            total_classes=100,
            attended_classes=80,
        )
        self.assertEqual(record.teaching_days, 100)
        self.assertEqual(record.present_days, 80)
        self.assertEqual(record.percentage, 80.0)

        record.attended_classes = 70
        record.save()
        self.assertEqual(record.present_days, 70)
        self.assertEqual(record.percentage, 70.0)
        self.assertTrue(record.is_low_attendance)

    def test_attended_cannot_exceed_total_classes(self):
        """Validation error when present days exceed teaching days."""
        record = AttendanceRecord(
            student=self.profile,
            teaching_days=50,
            present_days=60,
        )
        with self.assertRaises(ValidationError):
            record.full_clean()


@override_settings(DATABASES=TEST_DATABASES)
class TeachingDayAndDailyAttendanceTest(TestCase):
    """
    Tests for TeachingDay and DailyAttendance models:
    - HOD manages teaching days.
    - HOD records student attendance.
    - Prevents duplicate attendance entries for the same student and date.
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
        self.student_user = User.objects.create_user(
            username='student1',
            password='Password@123',
            role=User.Role.STUDENT,
            first_name='Alice',
            last_name='Student',
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user,
            department=self.dept,
            batch='2026-2028',
            section='A',
            roll_number='263101',
            whatsapp_number='9876543210',
        )

    def test_hod_manages_teaching_days(self):
        """HOD can declare and manage official teaching days."""
        today = datetime.date.today()
        day = TeachingDay.objects.create(
            date=today,
            department=self.dept,
            batch='2026-2028',
            section='A',
            description='Advanced Algorithms Lecture',
            declared_by=self.hod_user,
        )
        self.assertIn('Teaching Day', str(day))
        self.assertEqual(day.declared_by, self.hod_user)

    def test_prevent_duplicate_daily_attendance_entries(self):
        """Prevent duplicate attendance entries for the same student and date at database level."""
        today = datetime.date.today()

        # 1st entry
        DailyAttendance.objects.create(
            student=self.student,
            date=today,
            status=DailyAttendance.Status.PRESENT,
            recorded_by=self.hod_user,
        )

        # 2nd entry on same student and date must raise IntegrityError
        with self.assertRaises(IntegrityError):
            DailyAttendance.objects.create(
                student=self.student,
                date=today,
                status=DailyAttendance.Status.ABSENT,
                recorded_by=self.hod_user,
            )


@override_settings(DATABASES=TEST_DATABASES)
class AttendanceModuleViewsTest(TestCase):
    """
    Exhaustive tests for the Attendance views:
    - Overview
    - Record Daily Attendance (duplicate-safe)
    - Manage Teaching Days
    - Red List (<75%)
    - Periodic Reports (Monthly, 3-Month, 6-Month)
    - Student Attendance Detail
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
        self.mentor_user = User.objects.create_user(
            username='mentor_user',
            password='Password@123',
            role=User.Role.MENTOR,
            first_name='Prof. Faculty',
            last_name='Mentor',
        )
        self.teacher_user = User.objects.create_user(
            username='teacher_user',
            password='Password@123',
            role=User.Role.CLASS_TEACHER,
            first_name='Prof. Class',
            last_name='Teacher',
        )
        # Student 1 (Normal Attendance: 85%)
        self.st1_user = User.objects.create_user(username='st1', password='Password@123', role=User.Role.STUDENT, first_name='Good', last_name='Student')
        self.st1 = StudentProfile.objects.create(
            user=self.st1_user, department=self.dept, batch='2026-2028', section='A', roll_number='263101', whatsapp_number='9876543210',
            mentor=self.mentor_user, class_teacher=self.teacher_user,
        )
        self.rec1 = AttendanceRecord.objects.create(student=self.st1, teaching_days=100, present_days=85)

        # Student 2 (Low Attendance: 65% -> Red List)
        self.st2_user = User.objects.create_user(username='st2', password='Password@123', role=User.Role.STUDENT, first_name='Low', last_name='Student')
        self.st2 = StudentProfile.objects.create(
            user=self.st2_user, department=self.dept, batch='2026-2028', section='A', roll_number='263102', whatsapp_number='9876543211',
            mentor=self.mentor_user, class_teacher=self.teacher_user,
        )
        self.rec2 = AttendanceRecord.objects.create(student=self.st2, teaching_days=100, present_days=65)

    def test_attendance_overview_view(self):
        """Attendance overview shows department stats, average, and red list count."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/attendance/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'attendance/overview.html')
        self.assertEqual(response.context['total_students'], 2)
        self.assertEqual(response.context['red_list_count'], 1)
        self.assertEqual(response.context['avg_percentage'], 75.0)

    def test_record_attendance_post_prevents_duplicates(self):
        """Class Teacher records daily attendance; re-posting updates existing record without creating duplicates."""
        self.client.login(username='teacher_user', password='Password@123')
        today_str = datetime.date.today().strftime('%Y-%m-%d')

        # 1st POST
        post_response = self.client.post('/attendance/record/', {
            'action': 'save_attendance',
            'date': today_str,
            f'status_{self.st1.id}': 'PRESENT',
            f'remarks_{self.st1.id}': 'On time',
            f'status_{self.st2.id}': 'ABSENT',
            f'remarks_{self.st2.id}': 'Unexcused',
        }, follow=True)
        self.assertEqual(post_response.status_code, 200)
        self.assertContains(post_response, 'recorded successfully')

        self.assertEqual(DailyAttendance.objects.filter(date=today_str).count(), 2)
        entry1 = DailyAttendance.objects.get(student=self.st1, date=today_str)
        self.assertEqual(entry1.status, DailyAttendance.Status.PRESENT)

        # 2nd POST on same date (Update existing entry, e.g. student 2 came late -> marked HALF_DAY)
        update_response = self.client.post('/attendance/record/', {
            'action': 'save_attendance',
            'date': today_str,
            f'status_{self.st1.id}': 'PRESENT',
            f'remarks_{self.st1.id}': 'On time',
            f'status_{self.st2.id}': 'HALF_DAY',
            f'remarks_{self.st2.id}': 'Reported after lunch',
        }, follow=True)
        self.assertEqual(update_response.status_code, 200)

        # Must still be strictly 2 entries (no duplicates!)
        self.assertEqual(DailyAttendance.objects.filter(date=today_str).count(), 2)
        entry2 = DailyAttendance.objects.get(student=self.st2, date=today_str)
        self.assertEqual(entry2.status, DailyAttendance.Status.HALF_DAY)
        self.assertEqual(entry2.remarks, 'Reported after lunch')

    def test_manage_teaching_days_view(self):
        """HOD can view and add teaching days."""
        self.client.login(username='hod_user', password='Password@123')
        today_str = datetime.date.today().strftime('%Y-%m-%d')

        response = self.client.post('/attendance/teaching-days/', {
            'date': today_str,
            'department': self.dept.pk,
            'batch': '2026-2028',
            'section': 'A',
            'description': 'Database Lab Session',
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'registered successfully')
        self.assertTrue(TeachingDay.objects.filter(date=today_str).exists())

    def test_red_list_identifies_students_below_75(self):
        """Red list view displays only students with attendance < 75% along with their deficit days."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/attendance/red-list/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'attendance/red_list.html')

        # Student 2 (65%) MUST be in Red List
        self.assertContains(response, '263102')
        self.assertContains(response, 'Low Student')
        self.assertContains(response, '65.0%')
        self.assertContains(response, '+10 day(s) needed')

        # Student 1 (85%) MUST NOT appear in red list table rows
        self.assertEqual(response.context['total_red_count'], 1)
        self.assertEqual(response.context['red_list_students'][0].student, self.st2)

    def test_periodic_attendance_reports(self):
        """Supports Monthly, 3-Month, and 6-Month attendance reports."""
        self.client.login(username='hod_user', password='Password@123')

        # 1. Monthly Report
        res_month = self.client.get('/attendance/reports/?period=1_MONTH')
        self.assertEqual(res_month.status_code, 200)
        self.assertContains(res_month, 'Monthly Attendance Report')
        self.assertContains(res_month, '263101')
        self.assertContains(res_month, '263102')

        # 2. 3-Month Report
        res_3m = self.client.get('/attendance/reports/?period=3_MONTH')
        self.assertEqual(res_3m.status_code, 200)
        self.assertContains(res_3m, '3-Month Attendance Report')

        # 3. 6-Month Report
        res_6m = self.client.get('/attendance/reports/?period=6_MONTH')
        self.assertEqual(res_6m.status_code, 200)
        self.assertContains(res_6m, '6-Month Attendance Report')

    def test_student_attendance_detail_view(self):
        """View individual student attendance history."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get(f'/attendance/student/{self.st2.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'attendance/student_detail.html')
        self.assertContains(response, '65.0%')
        self.assertContains(response, '263102')

    def test_display_attendance_to_all_three_faculty_members(self):
        """Attendance records are accessible and scoped to all 3 faculty members (Mentor, Class Teacher, HOD)."""
        # 1. Mentor access
        self.client.login(username='mentor_user', password='Password@123')
        res_mentor = self.client.get('/attendance/')
        self.assertEqual(res_mentor.status_code, 200)
        self.assertContains(res_mentor, '263101')
        self.assertContains(res_mentor, '263102')
        self.assertContains(res_mentor, '85.0%')
        self.assertContains(res_mentor, '65.0%')
        self.client.logout()

        # 2. Class Teacher access
        self.client.login(username='teacher_user', password='Password@123')
        res_teacher = self.client.get('/attendance/')
        self.assertEqual(res_teacher.status_code, 200)
        self.assertContains(res_teacher, 'Class Attendance &amp; Student Roster')
        self.assertContains(res_teacher, 'Import Attendance')
        self.assertContains(res_teacher, '263101')
        self.assertContains(res_teacher, '263102')
        self.client.logout()

        # 3. HOD access
        self.client.login(username='hod_user', password='Password@123')
        res_hod = self.client.get('/attendance/')
        self.assertEqual(res_hod.status_code, 200)
        self.assertContains(res_hod, 'Department Student Attendance &amp; Teaching Days')
        self.assertContains(res_hod, '263101')
        self.assertContains(res_hod, '263102')
        # HOD must NOT see import or record daily attendance action cards
        self.assertNotContains(res_hod, 'Import Attendance (CSV / Excel)')
        self.assertNotContains(res_hod, 'Record Daily Attendance')
        self.client.logout()

    def test_class_teacher_import_attendance_csv(self):
        """Class Teacher imports attendance records from a CSV file; database is updated accurately."""
        self.client.login(username='teacher_user', password='Password@123')

        csv_content = (
            "Roll Number,Student Name,Section,Teaching Days,Present Days\n"
            "263101,Good Student,A,120,110\n"
            "263102,Low Student,A,120,70\n"
        ).encode('utf-8')
        csv_file = SimpleUploadedFile("attendance_batch.csv", csv_content, content_type="text/csv")

        response = self.client.post('/attendance/import/', {
            'file': csv_file,
            'default_teaching_days': 120,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Successfully imported attendance records for 2 student(s)')

        # Verify DB updates
        self.rec1.refresh_from_db()
        self.assertEqual(self.rec1.teaching_days, 120)
        self.assertEqual(self.rec1.present_days, 110)
        self.assertEqual(self.rec1.percentage, 91.7)
        self.assertFalse(self.rec1.is_low_attendance)

        self.rec2.refresh_from_db()
        self.assertEqual(self.rec2.teaching_days, 120)
        self.assertEqual(self.rec2.present_days, 70)
        self.assertEqual(self.rec2.percentage, 58.3)
        self.assertTrue(self.rec2.is_low_attendance)

    def test_class_teacher_import_attendance_validation_errors(self):
        """Validation skips and reports rows where present days > teaching days or unknown roll numbers."""
        self.client.login(username='teacher_user', password='Password@123')

        csv_content = (
            "Roll Number,Student Name,Section,Teaching Days,Present Days\n"
            "263101,Good Student,A,100,115\n"   # Invalid: present > teaching
            "999999,Unknown Student,A,100,80\n" # Invalid: student not found
        ).encode('utf-8')
        csv_file = SimpleUploadedFile("invalid_attendance.csv", csv_content, content_type="text/csv")

        response = self.client.post('/attendance/import/', {
            'file': csv_file,
            'default_teaching_days': 100,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'cannot exceed Teaching Days')
        self.assertContains(response, 'No enrolled student found with Roll Number')
        self.assertContains(response, '999999')

    def test_download_attendance_template(self):
        """Class Teacher downloads CSV template pre-filled with class roll numbers."""
        self.client.login(username='teacher_user', password='Password@123')
        response = self.client.get('/attendance/import/template/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn('LeaveEase_Attendance_Template.csv', response['Content-Disposition'])
        self.assertContains(response, '263101')
        self.assertContains(response, '263102')

    def test_import_role_permission_restrictions(self):
        """Students, Mentors, and HOD are blocked from import and record attendance endpoints (403)."""
        # Student -> 403
        self.client.login(username='st1', password='Password@123')
        res_st = self.client.get('/attendance/import/')
        self.assertEqual(res_st.status_code, 403)
        self.client.logout()

        # Mentor -> 403
        self.client.login(username='mentor_user', password='Password@123')
        res_mentor = self.client.get('/attendance/import/')
        self.assertEqual(res_mentor.status_code, 403)
        self.client.logout()

        # HOD -> 403 (Record and Import are strictly Class Teacher responsibilities)
        self.client.login(username='hod_user', password='Password@123')
        res_hod_import = self.client.get('/attendance/import/')
        self.assertEqual(res_hod_import.status_code, 403)
        res_hod_record = self.client.get('/attendance/record/')
        self.assertEqual(res_hod_record.status_code, 403)
        res_hod_template = self.client.get('/attendance/import/template/')
        self.assertEqual(res_hod_template.status_code, 403)
        self.client.logout()

    def test_hod_dashboard_does_not_contain_record_or_import_attendance(self):
        """HOD dashboard sidebar does not include Import Attendance or Record Daily Attendance."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/staff/hod/')
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, '/attendance/import/')
        self.assertNotContains(response, '/attendance/record/')

    def test_teacher_dashboard_contains_record_and_import_attendance(self):
        """Class Teacher dashboard prominently features Record Daily Attendance and Import Attendance."""
        self.client.login(username='teacher_user', password='Password@123')
        response = self.client.get('/staff/teacher/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '/attendance/import/')
        self.assertContains(response, '/attendance/record/')
        self.assertContains(response, 'Daily Attendance Operations')
