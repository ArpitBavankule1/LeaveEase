import datetime
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from accounts.models import Department, User
from attendance.models import AttendanceRecord
from leave_management.models import LeaveApplication, LeaveDocument, Approval
from staff.models import StaffProfile
from students.models import StudentProfile


TEST_DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=TEST_DATABASES)
class StaffProfileModelTest(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name='Computer Science and Engineering', code='CSE')
        self.mentor_user = User.objects.create_user(
            username='mentor1',
            email='mentor1@college.edu',
            password='password123',
            role=User.Role.MENTOR,
            first_name='Mentor',
            last_name='User'
        )

    def test_create_staff_profile(self):
        staff = StaffProfile.objects.create(
            user=self.mentor_user,
            department=self.dept,
            designation='Assistant Professor',
            staff_id='CSE-FAC-01',
        )
        self.assertIn('Mentor User', str(staff))
        self.assertIn('CSE', str(staff))

    def test_staff_profile_role_validation(self):
        student_user = User.objects.create_user(
            username='student1',
            email='student1@college.edu',
            password='password123',
            role=User.Role.STUDENT,
        )
        staff = StaffProfile(
            user=student_user,
            department=self.dept,
            designation='Lecturer',
            staff_id='FAC-INVALID',
        )
        with self.assertRaises(ValidationError):
            staff.full_clean()


@override_settings(DATABASES=TEST_DATABASES)
class MentorDashboardTests(TestCase):
    """
    Exhaustive tests for the LeaveEase Mentor Dashboard:
    1. Mentor sees only applications of assigned students.
    2. Sections: Overview, Pending, Approved, Rejected, Student Profiles.
    3. Pending request table columns.
    4. Opening application details (profile, leave info, proof documents).
    5. Approval flow: records Mentor identity/date/remark, updates status to PENDING_TEACHER.
    6. Rejection flow: mandatory remarks, updates status to REJECTED, halts approval.
    7. Security: only assigned mentor can review, blocks direct URL to other mentors' applications,
       prevents duplicate decisions, protected documents.
    """

    def setUp(self):
        self.dept = Department.objects.create(name='Master of Computer Applications', code='MCA')

        # 1. Mentor A
        self.mentor_a_user = User.objects.create_user(
            username='mentor_a',
            password='Password@123',
            role=User.Role.MENTOR,
            first_name='Prof. Mrunali',
            last_name='Koli',
            is_staff=True,
        )
        self.mentor_a_profile = StaffProfile.objects.create(
            user=self.mentor_a_user,
            department=self.dept,
            designation='Assistant Professor & Mentor',
            staff_id='MCA-MEN-01',
        )

        # 2. Mentor B (Different Mentor)
        self.mentor_b_user = User.objects.create_user(
            username='mentor_b',
            password='Password@123',
            role=User.Role.MENTOR,
            first_name='Prof. Vijaya',
            last_name='Jadhav',
            is_staff=True,
        )
        self.mentor_b_profile = StaffProfile.objects.create(
            user=self.mentor_b_user,
            department=self.dept,
            designation='Assistant Professor & Mentor',
            staff_id='MCA-MEN-02',
        )

        # 3. Class Teacher
        self.teacher_user = User.objects.create_user(
            username='teacher_a',
            password='Password@123',
            role=User.Role.CLASS_TEACHER,
            first_name='Prof. Shivani',
            last_name='Dhabadge',
            is_staff=True,
        )
        self.teacher_profile = StaffProfile.objects.create(
            user=self.teacher_user,
            department=self.dept,
            designation='Assistant Professor & Class Teacher',
            staff_id='MCA-CT-01',
        )

        # 4. Student assigned to Mentor A
        self.student_a_user = User.objects.create_user(
            username='student_a',
            password='Password@123',
            role=User.Role.STUDENT,
            first_name='Tanishka',
            last_name='Admuthe',
        )
        self.student_a_profile = StudentProfile.objects.create(
            user=self.student_a_user,
            department=self.dept,
            batch='2026-2028',
            section='A',
            roll_number='263101',
            whatsapp_number='+918788843080',
            mentor=self.mentor_a_user,
            class_teacher=self.teacher_user,
        )
        self.attendance_a = AttendanceRecord.objects.create(
            student=self.student_a_profile,
            total_classes=100,
            attended_classes=90,
        )

        # 5. Student assigned to Mentor B
        self.student_b_user = User.objects.create_user(
            username='student_b',
            password='Password@123',
            role=User.Role.STUDENT,
            first_name='Nikhil',
            last_name='Bhise',
        )
        self.student_b_profile = StudentProfile.objects.create(
            user=self.student_b_user,
            department=self.dept,
            batch='2026-2028',
            section='A',
            roll_number='263116',
            whatsapp_number='+919322393262',
            mentor=self.mentor_b_user,
            class_teacher=self.teacher_user,
        )

        # Leave application for Student A (Pending Mentor)
        self.leave_a = LeaveApplication.objects.create(
            student=self.student_a_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=datetime.date.today() + datetime.timedelta(days=1),
            to_date=datetime.date.today() + datetime.timedelta(days=2),
            reason='Attending cousin wedding in Pune.',
            status=LeaveApplication.Status.PENDING_MENTOR,
        )
        self.doc_a = LeaveDocument.objects.create(
            application=self.leave_a,
            file=SimpleUploadedFile('invitation.pdf', b'%PDF-1.4 sample content', content_type='application/pdf'),
            file_name='invitation.pdf',
            file_size=1024,
        )

        # Leave application for Student B (Pending Mentor)
        self.leave_b = LeaveApplication.objects.create(
            student=self.student_b_profile,
            leave_type=LeaveApplication.LeaveType.HALF_DAY,
            half_day_session=LeaveApplication.HalfDaySession.FORENOON,
            from_date=datetime.date.today() + datetime.timedelta(days=3),
            to_date=datetime.date.today() + datetime.timedelta(days=3),
            reason='Passport verification appointment.',
            status=LeaveApplication.Status.PENDING_MENTOR,
        )

    # --- 1. Mentor Scope Isolation ---

    def test_mentor_sees_only_assigned_students_applications(self):
        """Mentor A sees only Student A's application, never Student B's."""
        self.client.login(username='mentor_a', password='Password@123')
        response = self.client.get('/staff/mentor/pending/')
        self.assertEqual(response.status_code, 200)

        # Should contain Student A and their application
        self.assertContains(response, f'#{self.leave_a.id}')
        self.assertContains(response, 'Tanishka Admuthe')
        self.assertContains(response, '263101')

        # Must NOT contain Student B or their application
        self.assertNotContains(response, f'#{self.leave_b.id}')
        self.assertNotContains(response, 'Nikhil Bhise')
        self.assertNotContains(response, '263116')

    # --- 2. Dashboard Sections Rendering ---

    def test_mentor_overview_section(self):
        """Mentor overview renders metrics and assigned counts."""
        self.client.login(username='mentor_a', password='Password@123')
        response = self.client.get('/staff/mentor/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/mentor/overview.html')
        self.assertContains(response, 'Prof. Mrunali Koli')
        self.assertEqual(response.context['pending_count'], 1)
        self.assertEqual(response.context['students_count'], 1)

    def test_mentor_student_profiles_section(self):
        """Mentor student profiles lists only students assigned to this mentor."""
        self.client.login(username='mentor_a', password='Password@123')
        response = self.client.get('/staff/mentor/students/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/mentor/student_profiles.html')
        self.assertContains(response, '263101')
        self.assertContains(response, 'Tanishka Admuthe')
        self.assertNotContains(response, '263116')

    def test_mentor_student_detail_view(self):
        """Mentor can view detailed academic record of their assigned student."""
        self.client.login(username='mentor_a', password='Password@123')
        response = self.client.get(f'/staff/mentor/students/{self.student_a_profile.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/mentor/student_detail.html')
        self.assertContains(response, '90.0%')

    # --- 3. Opening Application Details ---

    def test_mentor_opens_application_detail(self):
        """Mentor can inspect complete student profile, application, dates, and proof documents."""
        self.client.login(username='mentor_a', password='Password@123')
        response = self.client.get(f'/staff/mentor/application/{self.leave_a.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/mentor/application_detail.html')
        self.assertContains(response, 'Tanishka Admuthe')
        self.assertContains(response, '263101')
        self.assertContains(response, 'Attending cousin wedding in Pune.')
        self.assertContains(response, 'invitation.pdf')
        self.assertContains(response, 'Approve Leave')
        self.assertContains(response, 'Reject Leave')

    # --- 4. Approval Flow ---

    def test_mentor_approves_application(self):
        """Mentor approves: records approval, updates status to PENDING_TEACHER, forwards to class teacher."""
        self.client.login(username='mentor_a', password='Password@123')
        post_data = {
            'decision': 'APPROVED',
            'remark': 'Verified with parent via phone. Recommended.',
        }
        response = self.client.post(f'/staff/mentor/application/{self.leave_a.pk}/', post_data, follow=True)
        self.assertEqual(response.status_code, 200)

        self.leave_a.refresh_from_db()
        # Status MUST advance to PENDING_TEACHER
        self.assertEqual(self.leave_a.status, LeaveApplication.Status.PENDING_TEACHER)

        # Approval record created with Mentor identity
        approval = Approval.objects.get(application=self.leave_a, level=Approval.Level.MENTOR)
        self.assertEqual(approval.authority, self.mentor_a_user)
        self.assertEqual(approval.decision, Approval.Decision.APPROVED)
        self.assertEqual(approval.remark, 'Verified with parent via phone. Recommended.')

        # Application now appears in Approved Requests section
        app_list_resp = self.client.get('/staff/mentor/approved/')
        self.assertContains(app_list_resp, f'#{self.leave_a.id}')

    # --- 5. Rejection Flow ---

    def test_mentor_rejection_requires_mandatory_remark(self):
        """Rejecting without remarks must be blocked by validation."""
        self.client.login(username='mentor_a', password='Password@123')
        post_data = {
            'decision': 'REJECTED',
            'remark': '',  # Empty remark
        }
        response = self.client.post(f'/staff/mentor/application/{self.leave_a.pk}/', post_data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Remarks are mandatory when rejecting a leave application.')

        # Status must remain unchanged
        self.leave_a.refresh_from_db()
        self.assertEqual(self.leave_a.status, LeaveApplication.Status.PENDING_MENTOR)

    def test_mentor_rejects_application_with_remarks(self):
        """Mentor rejects: records rejection, sets status REJECTED, sets rejection_stage MENTOR."""
        self.client.login(username='mentor_a', password='Password@123')
        post_data = {
            'decision': 'REJECTED',
            'remark': 'Continuous internal assessment scheduled on these dates. Leave denied.',
        }
        response = self.client.post(f'/staff/mentor/application/{self.leave_a.pk}/', post_data, follow=True)
        self.assertEqual(response.status_code, 200)

        self.leave_a.refresh_from_db()
        self.assertEqual(self.leave_a.status, LeaveApplication.Status.REJECTED)
        self.assertEqual(self.leave_a.rejection_stage, 'MENTOR')

        # Approval record
        approval = Approval.objects.get(application=self.leave_a, level=Approval.Level.MENTOR)
        self.assertEqual(approval.authority, self.mentor_a_user)
        self.assertEqual(approval.decision, Approval.Decision.REJECTED)

        # Appears in Rejected Requests section
        rej_list_resp = self.client.get('/staff/mentor/rejected/')
        self.assertContains(rej_list_resp, f'#{self.leave_a.id}')

    # --- 6. Security & Object-Level Protection ---

    def test_mentor_cannot_access_other_mentors_application(self):
        """Mentor A cannot access or review Student B's application directly via URL."""
        self.client.login(username='mentor_a', password='Password@123')
        # Attempt to access Mentor B's application #leave_b
        response = self.client.get(f'/staff/mentor/application/{self.leave_b.pk}/')
        self.assertEqual(response.status_code, 403)

        # Attempt to POST approval to Mentor B's application
        post_resp = self.client.post(f'/staff/mentor/application/{self.leave_b.pk}/', {
            'decision': 'APPROVED',
            'remark': 'Malicious cross-mentor approval attempt',
        })
        self.assertEqual(post_resp.status_code, 403)

    def test_mentor_cannot_access_other_mentors_student_detail(self):
        """Mentor A cannot view Student B's academic profile."""
        self.client.login(username='mentor_a', password='Password@123')
        response = self.client.get(f'/staff/mentor/students/{self.student_b_profile.pk}/')
        self.assertEqual(response.status_code, 403)

    def test_student_cannot_access_mentor_dashboard(self):
        """Students are strictly forbidden from accessing any mentor routes."""
        self.client.login(username='student_a', password='Password@123')
        urls = [
            '/staff/mentor/',
            '/staff/mentor/pending/',
            '/staff/mentor/approved/',
            '/staff/mentor/rejected/',
            '/staff/mentor/students/',
            f'/staff/mentor/application/{self.leave_a.pk}/',
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 403)

    def test_prevent_duplicate_decisions(self):
        """Once approved, application cannot be approved or rejected again by mentor."""
        self.client.login(username='mentor_a', password='Password@123')
        # 1st approval
        self.client.post(f'/staff/mentor/application/{self.leave_a.pk}/', {
            'decision': 'APPROVED',
            'remark': 'First decision',
        }, follow=True)

        # 2nd approval attempt
        response = self.client.post(f'/staff/mentor/application/{self.leave_a.pk}/', {
            'decision': 'REJECTED',
            'remark': 'Attempting second decision',
        }, follow=True)
        self.assertContains(response, 'already been reviewed')

        # Verify only 1 approval record exists
        self.assertEqual(Approval.objects.filter(application=self.leave_a).count(), 1)

