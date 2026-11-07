"""
core/tests.py
=============
Automated test suite for Academic Calendar, Attendance Management,
HOD Reports, and Staff / Student Administrative Assignment.
"""

import datetime
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Department, StaffProfile, StudentProfile, User
from core.models import AcademicEvent, AttendanceRecord
from leaves.models import LeaveApplication, ApprovalStep

TEST_DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=TEST_DATABASES)
class CoreModuleTestCase(TestCase):
    """Test suite covering Academic Calendar, Attendance, and HOD Administration."""

    def setUp(self):
        self.dept = Department.objects.create(name='Mechanical Engineering', code='MECH')

        # HOD
        self.hod = User.objects.create_user(
            username='hod_mech',
            password='Password123!',
            first_name='Dr. Head',
            last_name='MECH',
            role=User.Role.HOD,
        )
        StaffProfile.objects.create(user=self.hod, department=self.dept, designation='HOD')

        # Mentor
        self.mentor = User.objects.create_user(
            username='mentor_mech',
            password='Password123!',
            first_name='Mentor',
            last_name='MECH',
            role=User.Role.MENTOR,
        )
        StaffProfile.objects.create(user=self.mentor, department=self.dept)

        # Class Teacher
        self.class_teacher = User.objects.create_user(
            username='ct_mech',
            password='Password123!',
            first_name='CT',
            last_name='MECH',
            role=User.Role.CLASS_TEACHER,
        )
        StaffProfile.objects.create(user=self.class_teacher, department=self.dept)

        # Student
        self.student_user = User.objects.create_user(
            username='student_mech',
            password='Password123!',
            first_name='John',
            last_name='Doe',
            role=User.Role.STUDENT,
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user,
            department=self.dept,
            batch='2024-2028',
            section='A',
            roll_number='24MECH01',
            whatsapp_number='9876543210',
            mentor=self.mentor,
            class_teacher=self.class_teacher,
        )

    def test_academic_calendar_creation_and_view(self):
        """Authenticated users can view calendar; HOD can add events."""
        today = datetime.date.today()
        event = AcademicEvent.objects.create(
            title='Mid-Semester Examinations',
            event_type=AcademicEvent.EventType.EXAM,
            start_date=today,
            end_date=today + datetime.timedelta(days=5),
            department=self.dept,
            created_by=self.hod,
        )
        self.assertIn('Mid-Semester', str(event))

        # Student can view
        self.client.login(username='student_mech', password='Password123!')
        response = self.client.get(reverse('core:academic_calendar'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Mid-Semester Examinations')
        self.client.logout()

        # Non-HOD cannot add event
        self.client.login(username='student_mech', password='Password123!')
        add_url = reverse('core:add_calendar_event')
        response = self.client.post(add_url, {
            'title': 'Hackathon',
            'event_type': 'COLLEGE_EVENT',
            'start_date': today.strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d'),
        })
        self.assertEqual(response.status_code, 403)
        self.client.logout()

        # HOD can add event
        self.client.login(username='hod_mech', password='Password123!')
        response = self.client.post(add_url, {
            'title': 'Hackathon 2026',
            'event_type': 'COLLEGE_EVENT',
            'start_date': today.strftime('%Y-%m-%d'),
            'end_date': today.strftime('%Y-%m-%d'),
            'description': 'Annual tech competition',
        }, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(AcademicEvent.objects.filter(title='Hackathon 2026').exists())

        # HOD can delete event
        del_url = reverse('core:delete_calendar_event', args=[event.id])
        response = self.client.post(del_url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AcademicEvent.objects.filter(id=event.id).exists())

    def test_attendance_model_and_threshold_warnings(self):
        """Attendance percentage and is_low_attendance threshold (<75%)."""
        record = AttendanceRecord.objects.create(
            student=self.student_profile,
            total_classes=100,
            attended_classes=70,  # 70% -> below 75%
        )
        self.assertEqual(record.percentage, 70.0)
        self.assertTrue(record.is_low_attendance)

        # Update to eligible (>75%)
        record.attended_classes = 80
        record.save()
        self.assertEqual(record.percentage, 80.0)
        self.assertFalse(record.is_low_attendance)

    def test_hod_attendance_update_view(self):
        """HOD can update student attendance records."""
        self.client.login(username='hod_mech', password='Password123!')
        update_url = reverse('core:update_student_attendance', args=[self.student_profile.id])

        response = self.client.post(update_url, {
            'total_classes': 120,
            'attended_classes': 100,
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        record = AttendanceRecord.objects.get(student=self.student_profile)
        self.assertEqual(record.total_classes, 120)
        self.assertEqual(record.attended_classes, 100)

    def test_hod_reports_view_and_aggregation(self):
        """HOD reports calculate leave statistics accurately."""
        today = datetime.date.today()
        # Create full day approved leave
        l1 = LeaveApplication.objects.create(
            student=self.student_user,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today + datetime.timedelta(days=1),
            reason='Conference',
            status=LeaveApplication.Status.APPROVED,
        )
        # Create half day rejected leave
        l2 = LeaveApplication.objects.create(
            student=self.student_user,
            leave_type=LeaveApplication.LeaveType.HALF_DAY,
            from_date=today,
            to_date=today,
            reason='Personal',
            status=LeaveApplication.Status.REJECTED,
            rejection_stage=LeaveApplication.Stage.MENTOR,
        )

        self.client.login(username='hod_mech', password='Password123!')
        reports_url = reverse('core:hod_reports')
        response = self.client.get(reports_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_applications'], 2)
        self.assertEqual(response.context['approved_count'], 1)
        self.assertEqual(response.context['rejected_count'], 1)
        self.assertEqual(response.context['rejection_by_mentor'], 1)
        self.assertEqual(response.context['full_day_count'], 1)
        self.assertEqual(response.context['half_day_count'], 1)

    def test_hod_staff_and_student_reviewer_assignment(self):
        """HOD can assign or reassign Mentors and Class Teachers."""
        new_mentor = User.objects.create_user(
            username='new_mentor',
            password='Password123!',
            role=User.Role.MENTOR,
        )
        StaffProfile.objects.create(user=new_mentor, department=self.dept)

        self.client.login(username='hod_mech', password='Password123!')
        assign_url = reverse('core:assign_student_reviewers', args=[self.student_profile.id])

        response = self.client.post(assign_url, {
            'mentor': new_mentor.id,
            'class_teacher': self.class_teacher.id,
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        self.student_profile.refresh_from_db()
        self.assertEqual(self.student_profile.mentor, new_mentor)
