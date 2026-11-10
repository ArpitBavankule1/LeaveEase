import datetime
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from accounts.models import Department, User
from attendance.models import AttendanceRecord
from calendar_management.models import AcademicCalendar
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


@override_settings(DATABASES=TEST_DATABASES)
class ClassTeacherDashboardTests(TestCase):
    """
    Exhaustive tests for the LeaveEase Class Teacher Dashboard:
    1. Scope: Class Teacher sees only applications assigned to them AND approved by the Mentor.
    2. Guard: Never permit Class Teacher to approve/access an application still pending Mentor approval.
    3. Sections: Overview, Pending, Approved, Rejected, Student Profiles.
    4. Review Interface: Student profile, original application, attached proof documents,
       Mentor's decision, Mentor's remarks, submission date, status.
    5. Approval flow: records Teacher identity/decision/date/remark, updates status to PENDING_HOD,
       forwards to HOD dashboard.
    6. Rejection flow: mandatory remarks, updates status to REJECTED, sets rejection_stage='CLASS_TEACHER',
       stops workflow, notifies student.
    7. Security: blocks cross-teacher access, blocks student/mentor unauthorized access,
       blocks duplicate decisions.
    """

    def setUp(self):
        self.dept = Department.objects.create(name='Master of Computer Applications', code='MCA')

        # 1. Mentor
        self.mentor_user = User.objects.create_user(
            username='mentor_user',
            password='Password@123',
            role=User.Role.MENTOR,
            first_name='Prof. Mrunali',
            last_name='Koli',
            is_staff=True,
        )
        self.mentor_profile = StaffProfile.objects.create(
            user=self.mentor_user,
            department=self.dept,
            designation='Assistant Professor & Mentor',
            staff_id='MCA-MEN-01',
        )

        # 2. Class Teacher A (Section A)
        self.teacher_a_user = User.objects.create_user(
            username='teacher_a',
            password='Password@123',
            role=User.Role.CLASS_TEACHER,
            first_name='Prof. Shivani',
            last_name='Dhabadge',
            is_staff=True,
        )
        self.teacher_a_profile = StaffProfile.objects.create(
            user=self.teacher_a_user,
            department=self.dept,
            designation='Assistant Professor & Class Teacher (Sec A)',
            staff_id='MCA-CT-01',
        )

        # 3. Class Teacher B (Section B)
        self.teacher_b_user = User.objects.create_user(
            username='teacher_b',
            password='Password@123',
            role=User.Role.CLASS_TEACHER,
            first_name='Prof. Sanjana',
            last_name='Pawle',
            is_staff=True,
        )
        self.teacher_b_profile = StaffProfile.objects.create(
            user=self.teacher_b_user,
            department=self.dept,
            designation='Assistant Professor & Class Teacher (Sec B)',
            staff_id='MCA-CT-02',
        )

        # 4. Student A (under Teacher A)
        self.student_a_user = User.objects.create_user(
            username='student_a',
            password='Password@123',
            role=User.Role.STUDENT,
            first_name='Aarav',
            last_name='Sharma',
        )
        self.student_a_profile = StudentProfile.objects.create(
            user=self.student_a_user,
            department=self.dept,
            batch='2026-2028',
            section='A',
            roll_number='263101',
            whatsapp_number='+919876543210',
            mentor=self.mentor_user,
            class_teacher=self.teacher_a_user,
        )
        self.attendance_a = AttendanceRecord.objects.create(
            student=self.student_a_profile,
            total_classes=100,
            attended_classes=70,  # 70% -> triggers low attendance warning < 75%
        )

        # 5. Student B (under Teacher B)
        self.student_b_user = User.objects.create_user(
            username='student_b',
            password='Password@123',
            role=User.Role.STUDENT,
            first_name='Bhavna',
            last_name='Patil',
        )
        self.student_b_profile = StudentProfile.objects.create(
            user=self.student_b_user,
            department=self.dept,
            batch='2026-2028',
            section='B',
            roll_number='263201',
            whatsapp_number='+919876543211',
            mentor=self.mentor_user,
            class_teacher=self.teacher_b_user,
        )

        today = datetime.date.today()

        # Leave 1: Student A, Mentor APPROVED -> Status: PENDING_TEACHER
        self.leave_a_approved_by_mentor = LeaveApplication.objects.create(
            student=self.student_a_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today + datetime.timedelta(days=2),
            to_date=today + datetime.timedelta(days=4),
            reason='Attending cousin wedding in hometown with family.',
            status=LeaveApplication.Status.PENDING_TEACHER,
        )
        self.mentor_approval_record = Approval.objects.create(
            application=self.leave_a_approved_by_mentor,
            level=Approval.Level.MENTOR,
            authority=self.mentor_user,
            decision=Approval.Decision.APPROVED,
            remark='Student is sincere and informed well in advance. Approved.',
        )
        self.doc_a = LeaveDocument.objects.create(
            application=self.leave_a_approved_by_mentor,
            file=SimpleUploadedFile('invitation.pdf', b'%PDF-1.4 wedding card test bytes'),
            file_name='invitation.pdf',
            file_size=32,
        )

        # Leave 2: Student A, still PENDING_MENTOR (Not yet approved by Mentor!)
        self.leave_a_pending_mentor = LeaveApplication.objects.create(
            student=self.student_a_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today + datetime.timedelta(days=10),
            to_date=today + datetime.timedelta(days=12),
            reason='Fever and medical checkup.',
            status=LeaveApplication.Status.PENDING_MENTOR,
        )

        # Leave 3: Student B, Mentor APPROVED -> belongs to Teacher B!
        self.leave_b_approved_by_mentor = LeaveApplication.objects.create(
            student=self.student_b_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today + datetime.timedelta(days=5),
            to_date=today + datetime.timedelta(days=6),
            reason='Sports tournament representation.',
            status=LeaveApplication.Status.PENDING_TEACHER,
        )
        Approval.objects.create(
            application=self.leave_b_approved_by_mentor,
            level=Approval.Level.MENTOR,
            authority=self.mentor_user,
            decision=Approval.Decision.APPROVED,
            remark='Selected for university tournament. Recommended.',
        )

    # --- 1. Scope & Visibility Tests ---

    def test_class_teacher_sees_only_assigned_and_mentor_approved_applications(self):
        """Class Teacher A sees only their assigned students that are APPROVED by Mentor."""
        self.client.login(username='teacher_a', password='Password@123')
        response = self.client.get('/staff/teacher/pending/')
        self.assertEqual(response.status_code, 200)

        # Must see Leave 1 (Student A, Mentor Approved)
        self.assertContains(response, f'#{self.leave_a_approved_by_mentor.id}')
        self.assertContains(response, 'Aarav Sharma')
        self.assertContains(response, '263101')
        self.assertContains(response, 'Student is sincere and informed well in advance.')

        # Must NOT see Leave 2 (Student A, still pending mentor)
        self.assertNotContains(response, f'#{self.leave_a_pending_mentor.id}')

        # Must NOT see Leave 3 (Student B, assigned to Teacher B)
        self.assertNotContains(response, f'#{self.leave_b_approved_by_mentor.id}')
        self.assertNotContains(response, 'Bhavna Patil')

    def test_class_teacher_overview_metrics(self):
        """Overview metrics display correct counts for assigned students and reviews."""
        self.client.login(username='teacher_a', password='Password@123')
        response = self.client.get('/staff/teacher/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['pending_count'], 1)  # Only leave_a_approved_by_mentor
        self.assertEqual(response.context['approved_count'], 0)
        self.assertEqual(response.context['rejected_count'], 0)
        self.assertEqual(response.context['students_count'], 1)  # student_a

    # --- 2. Strict Rule: Never Permit Class Teacher to Approve Application Pending Mentor ---

    def test_class_teacher_cannot_access_or_approve_application_pending_mentor(self):
        """Direct GET or POST on an application still in PENDING_MENTOR is forbidden (403)."""
        self.client.login(username='teacher_a', password='Password@123')

        # 1. Direct GET
        get_response = self.client.get(f'/staff/teacher/application/{self.leave_a_pending_mentor.pk}/')
        self.assertEqual(get_response.status_code, 403)

        # 2. Direct POST attempt to approve
        post_response = self.client.post(f'/staff/teacher/application/{self.leave_a_pending_mentor.pk}/', {
            'decision': 'APPROVED',
            'remark': 'Attempting early approval',
        })
        self.assertEqual(post_response.status_code, 403)

        # Verify application status remains untouched in PENDING_MENTOR
        self.leave_a_pending_mentor.refresh_from_db()
        self.assertEqual(self.leave_a_pending_mentor.status, LeaveApplication.Status.PENDING_MENTOR)
        self.assertFalse(Approval.objects.filter(application=self.leave_a_pending_mentor, level=Approval.Level.CLASS_TEACHER).exists())

    # --- 3. Application Detail View Content ---

    def test_class_teacher_application_detail_view_content(self):
        """Detail review screen displays student profile, original leave, proof docs, and mentor remarks."""
        self.client.login(username='teacher_a', password='Password@123')
        response = self.client.get(f'/staff/teacher/application/{self.leave_a_approved_by_mentor.pk}/')
        self.assertEqual(response.status_code, 200)

        # Student Profile
        self.assertContains(response, 'Aarav Sharma')
        self.assertContains(response, '263101')
        self.assertContains(response, 'Section A')
        self.assertContains(response, '+919876543210')
        self.assertContains(response, f'{self.attendance_a.percentage}%')  # Attendance percentage
        self.assertContains(response, 'Low Attendance Alert')  # < 75% warning

        # Original Application
        self.assertContains(response, 'Attending cousin wedding in hometown with family.')
        self.assertContains(response, 'Full Day')
        self.assertContains(response, '3 day(s)')

        # Proof Documents
        self.assertContains(response, 'invitation.pdf')
        self.assertContains(response, 'View / Download')

        # Mentor's Decision & Remarks
        self.assertContains(response, 'Stage 1: Mentor Verification')
        self.assertContains(response, 'Prof. Mrunali Koli')
        self.assertContains(response, 'Student is sincere and informed well in advance. Approved.')

        # Action Form
        self.assertContains(response, 'Approve &amp; Forward to HOD')
        self.assertContains(response, 'Reject Application')

    # --- 4. Approval Workflow: Advances to PENDING_HOD ---

    def test_class_teacher_approves_and_forwards_to_hod(self):
        """Approving records Teacher decision and advances status to PENDING_HOD."""
        self.client.login(username='teacher_a', password='Password@123')
        response = self.client.post(f'/staff/teacher/application/{self.leave_a_approved_by_mentor.pk}/', {
            'decision': 'APPROVED',
            'remark': 'Verified with parent via phone. Recommended for HOD approval.',
        }, follow=True)

        self.assertRedirects(response, '/staff/teacher/pending/')
        self.assertContains(response, 'forwarded to the HOD dashboard')

        # Verify application status advanced to PENDING_HOD
        self.leave_a_approved_by_mentor.refresh_from_db()
        self.assertEqual(self.leave_a_approved_by_mentor.status, LeaveApplication.Status.PENDING_HOD)

        # Verify Approval record
        approval = Approval.objects.get(
            application=self.leave_a_approved_by_mentor,
            level=Approval.Level.CLASS_TEACHER,
        )
        self.assertEqual(approval.authority, self.teacher_a_user)
        self.assertEqual(approval.decision, Approval.Decision.APPROVED)
        self.assertEqual(approval.remark, 'Verified with parent via phone. Recommended for HOD approval.')
        self.assertIsNotNone(approval.decision_date)

    # --- 5. Rejection Workflow: Mandatory Remarks & Halts Workflow ---

    def test_class_teacher_rejection_requires_mandatory_remarks(self):
        """Rejecting without remarks fails form validation and leaves status unchanged."""
        self.client.login(username='teacher_a', password='Password@123')
        response = self.client.post(f'/staff/teacher/application/{self.leave_a_approved_by_mentor.pk}/', {
            'decision': 'REJECTED',
            'remark': '   ',  # Empty remarks
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Remarks are mandatory when rejecting')

        # Verify status did NOT change
        self.leave_a_approved_by_mentor.refresh_from_db()
        self.assertEqual(self.leave_a_approved_by_mentor.status, LeaveApplication.Status.PENDING_TEACHER)
        self.assertFalse(Approval.objects.filter(application=self.leave_a_approved_by_mentor, level=Approval.Level.CLASS_TEACHER).exists())

    def test_class_teacher_rejects_application_with_remarks(self):
        """Rejecting with remarks sets status to REJECTED, rejection_stage='CLASS_TEACHER', and stops workflow."""
        self.client.login(username='teacher_a', password='Password@123')
        response = self.client.post(f'/staff/teacher/application/{self.leave_a_approved_by_mentor.pk}/', {
            'decision': 'REJECTED',
            'remark': 'Attendance is only 70% and mid-semester exams are starting next week.',
        }, follow=True)

        self.assertRedirects(response, '/staff/teacher/pending/')
        self.assertContains(response, 'has been rejected with official remarks saved')

        # Verify database update
        self.leave_a_approved_by_mentor.refresh_from_db()
        self.assertEqual(self.leave_a_approved_by_mentor.status, LeaveApplication.Status.REJECTED)
        self.assertEqual(self.leave_a_approved_by_mentor.rejection_stage, 'CLASS_TEACHER')

        approval = Approval.objects.get(
            application=self.leave_a_approved_by_mentor,
            level=Approval.Level.CLASS_TEACHER,
        )
        self.assertEqual(approval.decision, Approval.Decision.REJECTED)
        self.assertEqual(approval.remark, 'Attendance is only 70% and mid-semester exams are starting next week.')

    # --- 6. Security & Object-Level Access Control ---

    def test_class_teacher_cannot_access_other_teachers_applications(self):
        """Teacher A cannot view or decide on Teacher B's student applications (403)."""
        self.client.login(username='teacher_a', password='Password@123')

        # GET request
        response = self.client.get(f'/staff/teacher/application/{self.leave_b_approved_by_mentor.pk}/')
        self.assertEqual(response.status_code, 403)

        # POST review request
        post_response = self.client.post(f'/staff/teacher/application/{self.leave_b_approved_by_mentor.pk}/', {
            'decision': 'APPROVED',
            'remark': 'Attempting unauthorized decision',
        })
        self.assertEqual(post_response.status_code, 403)

    def test_class_teacher_cannot_access_other_teachers_student_profile(self):
        """Teacher A cannot access Student B's academic profile (403)."""
        self.client.login(username='teacher_a', password='Password@123')
        response = self.client.get(f'/staff/teacher/students/{self.student_b_profile.pk}/')
        self.assertEqual(response.status_code, 403)

    def test_student_and_mentor_cannot_access_teacher_dashboard(self):
        """Students and pure Mentors receive 403 on Class Teacher routes."""
        # Test as Student
        self.client.login(username='student_a', password='Password@123')
        response = self.client.get('/staff/teacher/')
        self.assertEqual(response.status_code, 403)

        # Test as Mentor
        self.client.login(username='mentor_user', password='Password@123')
        response = self.client.get('/staff/teacher/')
        self.assertEqual(response.status_code, 403)

    def test_prevent_duplicate_class_teacher_decisions(self):
        """Once decided, Class Teacher cannot submit a second decision on the same application."""
        self.client.login(username='teacher_a', password='Password@123')

        # 1st approval
        self.client.post(f'/staff/teacher/application/{self.leave_a_approved_by_mentor.pk}/', {
            'decision': 'APPROVED',
            'remark': 'First decision',
        }, follow=True)

        # 2nd approval attempt
        response = self.client.post(f'/staff/teacher/application/{self.leave_a_approved_by_mentor.pk}/', {
            'decision': 'REJECTED',
            'remark': 'Attempting second decision',
        }, follow=True)
        self.assertContains(response, 'not awaiting Class Teacher review or has already been decided')

        # Verify only 1 CLASS_TEACHER approval record exists
        self.assertEqual(
            Approval.objects.filter(
                application=self.leave_a_approved_by_mentor,
                level=Approval.Level.CLASS_TEACHER
            ).count(),
            1
        )

    def test_class_teacher_dual_role_mentor_access_and_workflow(self):
        """
        Class Teacher who is also designated as a Mentor for a student group:
        1. Accesses Class Teacher Overview and sees the Dual Responsibility Mentee card and switcher.
        2. Accesses Mentor Dashboard (/staff/mentor/) directly without needing a separate login.
        3. Reviews their mentee's leave at Stage 1 (Mentor approval).
        4. Switches back to Class Teacher Dashboard and reviews the same leave at Stage 2.
        5. Successfully advances leave to PENDING_HOD with both approval audit records saved.
        """
        # Assign student A to teacher_a_user as BOTH Mentor and Class Teacher
        self.student_a_profile.mentor = self.teacher_a_user
        self.student_a_profile.save()

        today = datetime.date.today()
        dual_leave = LeaveApplication.objects.create(
            student=self.student_a_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today + datetime.timedelta(days=7),
            to_date=today + datetime.timedelta(days=8),
            reason='Attending technical conference as student delegate.',
            status=LeaveApplication.Status.PENDING_MENTOR,
        )

        self.client.login(username='teacher_a', password='Password@123')

        # 1. Class Teacher Overview displays Mentee Group Responsibility
        res_overview = self.client.get('/staff/teacher/')
        self.assertEqual(res_overview.status_code, 200)
        self.assertContains(res_overview, 'Dual Responsibility: Assigned Mentee Batch')
        self.assertContains(res_overview, 'Switch to Mentor View')

        # 2. Seamlessly accesses Mentor Overview and Pending requests
        res_mentor = self.client.get('/staff/mentor/pending/')
        self.assertEqual(res_mentor.status_code, 200)
        self.assertContains(res_mentor, f'#{dual_leave.id}')
        self.assertContains(res_mentor, 'Switch to Class Teacher View')

        # 3. Stage 1: Approves as Mentor
        res_mentor_appr = self.client.post(f'/staff/mentor/application/{dual_leave.id}/', {
            'decision': Approval.Decision.APPROVED,
            'remark': 'Approved as student mentor after verification.',
        }, follow=True)
        self.assertEqual(res_mentor_appr.status_code, 200)

        dual_leave.refresh_from_db()
        self.assertEqual(dual_leave.status, LeaveApplication.Status.PENDING_TEACHER)

        # 4. Stage 2: Switches to Class Teacher and approves as Class Teacher
        res_ct_pending = self.client.get('/staff/teacher/pending/')
        self.assertEqual(res_ct_pending.status_code, 200)
        self.assertContains(res_ct_pending, f'#{dual_leave.id}')

        res_ct_appr = self.client.post(f'/staff/teacher/application/{dual_leave.id}/', {
            'decision': Approval.Decision.APPROVED,
            'remark': 'Approved as Class Teacher; classes notified.',
        }, follow=True)
        self.assertEqual(res_ct_appr.status_code, 200)

        dual_leave.refresh_from_db()
        self.assertEqual(dual_leave.status, LeaveApplication.Status.PENDING_HOD)

        # Both approvals are recorded in DB audit log
        approvals = Approval.objects.filter(application=dual_leave).order_by('level')
        self.assertEqual(approvals.count(), 2)
        self.assertEqual(approvals.filter(level=Approval.Level.MENTOR).first().authority, self.teacher_a_user)
        self.assertEqual(approvals.filter(level=Approval.Level.CLASS_TEACHER).first().authority, self.teacher_a_user)


@override_settings(DATABASES=TEST_DATABASES)
class HODDashboardTests(TestCase):
    """
    Exhaustive tests for the LeaveEase HOD Dashboard (Final Authority & Administration):
    1. Overview metrics and statistics.
    2. Pending final approvals strictly shows applications with status=PENDING_HOD.
    3. Approved applications list.
    4. Rejected applications list with stage filtering.
    5. Application review view displays full student profile, leave details,
       documents, Mentor approval & remarks, Class Teacher approval & remarks,
       and application history.
    6. Final Approval flow (status -> APPROVED, HOD approval record, notification).
    7. Final Rejection flow (status -> REJECTED, rejection_stage='HOD', mandatory remarks).
    8. Student management directory and individual student detail.
    9. Staff management directory showing faculty with assigned student counts.
    10. Academic calendar management (create, list, delete).
    11. Attendance management (directory, low attendance alert, adjustment form).
    12. Reports & analytics view.
    13. Role-based protection: only users with role=HOD can access HOD routes.
    """

    def setUp(self):
        self.dept = Department.objects.create(name='Master of Computer Applications', code='MCA')

        # 1. HOD User
        self.hod_user = User.objects.create_user(
            username='hod_user',
            password='Password@123',
            role=User.Role.HOD,
            first_name='Dr. Head',
            last_name='Department',
            is_staff=True,
        )
        self.hod_profile = StaffProfile.objects.create(
            user=self.hod_user,
            department=self.dept,
            designation='Professor & HOD',
            staff_id='MCA-HOD-01',
        )

        # 2. Mentor User
        self.mentor_user = User.objects.create_user(
            username='mentor_user',
            password='Password@123',
            role=User.Role.MENTOR,
            first_name='Prof. Mentor',
            last_name='Faculty',
            is_staff=True,
        )
        self.mentor_profile = StaffProfile.objects.create(
            user=self.mentor_user,
            department=self.dept,
            designation='Assistant Professor',
            staff_id='MCA-MEN-01',
        )

        # 3. Class Teacher User
        self.teacher_user = User.objects.create_user(
            username='teacher_user',
            password='Password@123',
            role=User.Role.CLASS_TEACHER,
            first_name='Prof. Class',
            last_name='Teacher',
            is_staff=True,
        )
        self.teacher_profile = StaffProfile.objects.create(
            user=self.teacher_user,
            department=self.dept,
            designation='Associate Professor & Class Teacher',
            staff_id='MCA-CT-01',
        )

        # 4. Student User & Profile
        self.student_user = User.objects.create_user(
            username='student_user',
            password='Password@123',
            role=User.Role.STUDENT,
            first_name='Alice',
            last_name='Student',
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student_user,
            department=self.dept,
            batch='2026-2028',
            section='A',
            roll_number='263101',
            whatsapp_number='9876543210',
            mentor=self.mentor_user,
            class_teacher=self.teacher_user,
        )
        self.attendance = AttendanceRecord.objects.create(
            student=self.student_profile,
            total_classes=100,
            attended_classes=70,  # 70% -> Low attendance (< 75%)
        )

        # 5. Leave Applications in various workflow states
        today = datetime.date.today()

        # Application 1: PENDING_HOD (Stage 1 & 2 completed, awaiting HOD final decision)
        self.app_pending_hod = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today + datetime.timedelta(days=1),
            to_date=today + datetime.timedelta(days=2),
            reason='Attending international academic conference.',
            status=LeaveApplication.Status.PENDING_HOD,
        )
        # Stage 1 Mentor Approval
        Approval.objects.create(
            application=self.app_pending_hod,
            level=Approval.Level.MENTOR,
            authority=self.mentor_user,
            decision=Approval.Decision.APPROVED,
            remark='Approved. Strong academic participation.',
        )
        # Stage 2 Class Teacher Approval
        Approval.objects.create(
            application=self.app_pending_hod,
            level=Approval.Level.CLASS_TEACHER,
            authority=self.teacher_user,
            decision=Approval.Decision.APPROVED,
            remark='Recommended. Syllabus coverage managed.',
        )

        # Application 2: Still PENDING_MENTOR (Stage 1)
        self.app_pending_mentor = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today + datetime.timedelta(days=5),
            to_date=today + datetime.timedelta(days=6),
            reason='Family event.',
            status=LeaveApplication.Status.PENDING_MENTOR,
        )

        # Application 3: PENDING_TEACHER (Stage 2)
        self.app_pending_teacher = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today + datetime.timedelta(days=10),
            to_date=today + datetime.timedelta(days=11),
            reason='Medical appointment.',
            status=LeaveApplication.Status.PENDING_TEACHER,
        )
        Approval.objects.create(
            application=self.app_pending_teacher,
            level=Approval.Level.MENTOR,
            authority=self.mentor_user,
            decision=Approval.Decision.APPROVED,
            remark='Mentor approved.',
        )

        # Application 4: APPROVED (Stage 3 finalized)
        self.app_approved = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today - datetime.timedelta(days=10),
            to_date=today - datetime.timedelta(days=9),
            reason='Attended regional hackathon.',
            status=LeaveApplication.Status.APPROVED,
        )
        Approval.objects.create(
            application=self.app_approved,
            level=Approval.Level.HOD,
            authority=self.hod_user,
            decision=Approval.Decision.APPROVED,
            remark='Final approval granted by HOD.',
        )

        # Application 5: REJECTED by HOD
        self.app_rejected = LeaveApplication.objects.create(
            student=self.student_profile,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today - datetime.timedelta(days=20),
            to_date=today - datetime.timedelta(days=18),
            reason='Casual leave.',
            status=LeaveApplication.Status.REJECTED,
            rejection_stage='HOD',
        )
        Approval.objects.create(
            application=self.app_rejected,
            level=Approval.Level.HOD,
            authority=self.hod_user,
            decision=Approval.Decision.REJECTED,
            remark='Rejected due to low attendance and lack of justification.',
        )

    # --- 1. Overview ---

    def test_hod_overview_dashboard(self):
        """HOD overview renders 200 and displays department metrics and recent pending."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/staff/hod/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/hod/overview.html')
        self.assertEqual(response.context['pending_final_count'], 1)
        self.assertEqual(response.context['approved_count'], 1)
        self.assertEqual(response.context['rejected_count'], 1)
        self.assertEqual(response.context['total_students'], 1)
        self.assertEqual(response.context['total_staff'], 2)
        self.assertEqual(response.context['low_attendance_count'], 1)
        self.assertContains(response, '263101')
        self.assertContains(response, 'Attending international academic conference.')

    # --- 2. Pending Final Approvals (Strict Filtering) ---

    def test_hod_pending_requests_strictly_shows_pending_hod(self):
        """Only applications with status=PENDING_HOD appear in the pending final approvals list."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/staff/hod/pending/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/hod/pending_requests.html')

        # app_pending_hod MUST be present
        self.assertContains(response, f'#{self.app_pending_hod.id}')
        self.assertContains(response, 'Attending international academic conference.')

        # Non-PENDING_HOD applications MUST NOT appear
        self.assertNotContains(response, f'#{self.app_pending_mentor.id}')
        self.assertNotContains(response, f'#{self.app_pending_teacher.id}')
        self.assertNotContains(response, f'#{self.app_approved.id}')
        self.assertNotContains(response, f'#{self.app_rejected.id}')

    # --- 3. Approved & Rejected Lists ---

    def test_hod_approved_requests_view(self):
        """Approved applications page displays finalized approved leaves."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/staff/hod/approved/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/hod/approved_requests.html')
        self.assertContains(response, f'#{self.app_approved.id}')
        self.assertContains(response, 'Attended regional hackathon.')

    def test_hod_rejected_requests_view(self):
        """Rejected applications page displays rejected leaves and supports stage filtering."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/staff/hod/rejected/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/hod/rejected_requests.html')
        self.assertContains(response, f'#{self.app_rejected.id}')
        self.assertContains(response, 'Casual leave.')

    # --- 4. Application Detail & Review View ---

    def test_hod_application_detail_screen_elements(self):
        """Detail screen shows student profile, original application, mentor remarks, teacher remarks, duration, and history."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get(f'/staff/hod/application/{self.app_pending_hod.pk}/')
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'staff/hod/application_detail.html')

        # Student info
        self.assertContains(response, 'Alice Student')
        self.assertContains(response, '263101')
        self.assertContains(response, '70.0%')  # Low attendance warning
        self.assertContains(response, 'Low Attendance Alert')

        # Application details
        self.assertContains(response, 'Attending international academic conference.')
        self.assertContains(response, '2 day(s)')

        # Stage 1: Mentor remarks
        self.assertContains(response, 'Approved. Strong academic participation.')

        # Stage 2: Class Teacher remarks
        self.assertContains(response, 'Recommended. Syllabus coverage managed.')

        # Prior leave history
        self.assertContains(response, 'Prior Leave Application History')

    # --- 5. Final Approval Workflow ---

    def test_hod_final_approval_workflow(self):
        """HOD final approval changes status to APPROVED, records HOD approval with remarks, and notifies student."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.post(f'/staff/hod/application/{self.app_pending_hod.pk}/', {
            'decision': 'APPROVED',
            'remark': 'Final approval granted. Have a productive conference.',
        }, follow=True)

        self.assertRedirects(response, '/staff/hod/pending/')
        self.assertContains(response, 'has been granted FINAL APPROVAL')

        self.app_pending_hod.refresh_from_db()
        self.assertEqual(self.app_pending_hod.status, LeaveApplication.Status.APPROVED)

        # Check Approval record
        hod_approval = Approval.objects.filter(
            application=self.app_pending_hod,
            level=Approval.Level.HOD
        ).first()
        self.assertIsNotNone(hod_approval)
        self.assertEqual(hod_approval.authority, self.hod_user)
        self.assertEqual(hod_approval.decision, Approval.Decision.APPROVED)
        self.assertEqual(hod_approval.remark, 'Final approval granted. Have a productive conference.')

    # --- 6. Final Rejection Workflow ---

    def test_hod_final_rejection_workflow(self):
        """HOD rejection changes status to REJECTED, rejection_stage to HOD, and saves mandatory remarks."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.post(f'/staff/hod/application/{self.app_pending_hod.pk}/', {
            'decision': 'REJECTED',
            'remark': 'Rejected due to clash with mandatory internal evaluation.',
        }, follow=True)

        self.assertRedirects(response, '/staff/hod/pending/')
        self.assertContains(response, 'has been REJECTED at final stage')

        self.app_pending_hod.refresh_from_db()
        self.assertEqual(self.app_pending_hod.status, LeaveApplication.Status.REJECTED)
        self.assertEqual(self.app_pending_hod.rejection_stage, 'HOD')

        # Check Approval record
        hod_approval = Approval.objects.filter(
            application=self.app_pending_hod,
            level=Approval.Level.HOD
        ).first()
        self.assertIsNotNone(hod_approval)
        self.assertEqual(hod_approval.authority, self.hod_user)
        self.assertEqual(hod_approval.decision, Approval.Decision.REJECTED)
        self.assertEqual(hod_approval.remark, 'Rejected due to clash with mandatory internal evaluation.')

    def test_hod_rejection_requires_mandatory_remarks(self):
        """HOD rejection fails validation if remark is empty."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.post(f'/staff/hod/application/{self.app_pending_hod.pk}/', {
            'decision': 'REJECTED',
            'remark': '   ',  # Whitespace only
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Remarks are mandatory when rejecting a leave application.')

        # Application state must remain unchanged
        self.app_pending_hod.refresh_from_db()
        self.assertEqual(self.app_pending_hod.status, LeaveApplication.Status.PENDING_HOD)
        self.assertFalse(Approval.objects.filter(application=self.app_pending_hod, level=Approval.Level.HOD).exists())

    def test_hod_cannot_review_already_decided_or_non_pending_hod(self):
        """Applications not in PENDING_HOD cannot be reviewed by HOD."""
        self.client.login(username='hod_user', password='Password@123')

        # Attempt review on already approved
        response = self.client.post(f'/staff/hod/application/{self.app_approved.pk}/', {
            'decision': 'APPROVED',
            'remark': 'Attempting second approval',
        }, follow=True)
        self.assertContains(response, 'not awaiting HOD final review or has already been decided')

    # --- 7. Student Management ---

    def test_hod_student_management_and_detail(self):
        """HOD can view student directory and individual student profile with leave history."""
        self.client.login(username='hod_user', password='Password@123')

        # Directory
        response = self.client.get('/staff/hod/students/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '263101')
        self.assertContains(response, 'Alice Student')

        # Detail
        detail_response = self.client.get(f'/staff/hod/students/{self.student_profile.pk}/')
        self.assertEqual(detail_response.status_code, 200)
        self.assertContains(detail_response, 'Alice Student')
        self.assertContains(detail_response, '70.0%')
        self.assertContains(detail_response, 'Attending international academic conference.')

    # --- 8. Staff Management ---

    def test_hod_staff_management_view(self):
        """HOD can view faculty staff directory with assigned student counts."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/staff/hod/staff/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Prof. Mentor Faculty')
        self.assertContains(response, 'Prof. Class Teacher')
        self.assertContains(response, 'MCA-MEN-01')

    # --- 9. Academic Calendar Management ---

    def test_hod_academic_calendar_crud(self):
        """HOD can publish and delete academic calendar events."""
        self.client.login(username='hod_user', password='Password@123')

        # Publish new milestone
        today = datetime.date.today()
        post_response = self.client.post('/staff/hod/calendar/', {
            'title': 'Mid-Semester Examinations',
            'event_type': 'EXAM',
            'department': self.dept.pk,
            'start_date': (today + datetime.timedelta(days=15)).strftime('%Y-%m-%d'),
            'end_date': (today + datetime.timedelta(days=20)).strftime('%Y-%m-%d'),
            'description': 'Units 1-3 evaluation.',
        }, follow=True)

        self.assertContains(post_response, 'published successfully')
        event = AcademicCalendar.objects.filter(title='Mid-Semester Examinations').first()
        self.assertIsNotNone(event)
        self.assertEqual(event.maintained_by, self.hod_user)

        # Delete milestone
        del_response = self.client.post(f'/staff/hod/calendar/{event.pk}/delete/', follow=True)
        self.assertContains(del_response, 'deleted from academic calendar')
        self.assertFalse(AcademicCalendar.objects.filter(pk=event.pk).exists())

    # --- 10. Attendance Management ---

    def test_hod_attendance_management_and_adjustment(self):
        """HOD can monitor attendance, view low attendance filter, and adjust figures."""
        self.client.login(username='hod_user', password='Password@123')

        # List with low attendance filter
        response = self.client.get('/staff/hod/attendance/?low_only=1')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '263101')
        self.assertContains(response, 'Low Attendance (&lt;75%)')

        # Edit attendance
        edit_response = self.client.post(f'/staff/hod/attendance/{self.attendance.pk}/edit/', {
            'total_classes': 100,
            'attended_classes': 80,  # Adjusted to 80% (now >= 75%)
        }, follow=True)

        self.assertContains(edit_response, 'updated successfully (80.0%)')
        self.attendance.refresh_from_db()
        self.assertEqual(self.attendance.attended_classes, 80)
        self.assertFalse(self.attendance.is_low_attendance)

    # --- 11. Reports & Analytics ---

    def test_hod_reports_view(self):
        """HOD reports renders analytics, status breakdown, and section stats."""
        self.client.login(username='hod_user', password='Password@123')
        response = self.client.get('/staff/hod/reports/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Application Status Pipeline')
        self.assertContains(response, 'Leave Type Distribution')
        self.assertContains(response, 'Rejection Stage Breakdown')
        self.assertContains(response, 'Section A')

    # --- 12. Security & Role Permissions ---

    def test_non_hod_users_cannot_access_hod_dashboard(self):
        """Students, Mentors, and Class Teachers receive 403 on HOD routes."""
        for username in ['student_user', 'mentor_user', 'teacher_user']:
            self.client.login(username=username, password='Password@123')

            res_overview = self.client.get('/staff/hod/')
            self.assertEqual(res_overview.status_code, 403, f"{username} should be blocked from /staff/hod/")

            res_pending = self.client.get('/staff/hod/pending/')
            self.assertEqual(res_pending.status_code, 403, f"{username} should be blocked from /staff/hod/pending/")

            res_students = self.client.get('/staff/hod/students/')
            self.assertEqual(res_students.status_code, 403, f"{username} should be blocked from /staff/hod/students/")

            res_calendar = self.client.get('/staff/hod/calendar/')
            self.assertEqual(res_calendar.status_code, 403, f"{username} should be blocked from /staff/hod/calendar/")

            res_reports = self.client.get('/staff/hod/reports/')
            self.assertEqual(res_reports.status_code, 403, f"{username} should be blocked from /staff/hod/reports/")



