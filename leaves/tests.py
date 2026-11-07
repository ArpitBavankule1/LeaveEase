"""
leaves/tests.py
===============
Automated tests for the LeaveEase sequential approval workflow,
object-level security, date validation, and document access controls.
"""

import datetime
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Department, StudentProfile, StaffProfile, User
from leaves.forms import LeaveApplicationForm, ApprovalActionForm
from leaves.models import LeaveApplication, LeaveDocument, ApprovalStep

TEST_DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=TEST_DATABASES)
class LeaveWorkflowTestCase(TestCase):
    """
    Test suite covering models, validation, and the mandatory
    Student -> Mentor -> Class Teacher -> HOD workflow.
    """

    def setUp(self):
        # Create department
        self.dept = Department.objects.create(name='Computer Science and Engineering', code='CSE')

        # Create Mentor, Class Teacher, HOD
        self.mentor = User.objects.create_user(
            username='prof_mentor',
            password='Password123!',
            first_name='Mentor',
            last_name='Staff',
            role=User.Role.MENTOR,
        )
        StaffProfile.objects.create(user=self.mentor, department=self.dept, designation='Assistant Professor')

        self.class_teacher = User.objects.create_user(
            username='prof_ct',
            password='Password123!',
            first_name='Class',
            last_name='Teacher',
            role=User.Role.CLASS_TEACHER,
        )
        StaffProfile.objects.create(user=self.class_teacher, department=self.dept, designation='Associate Professor')

        self.hod = User.objects.create_user(
            username='dr_hod',
            password='Password123!',
            first_name='HOD',
            last_name='Admin',
            role=User.Role.HOD,
        )
        StaffProfile.objects.create(user=self.hod, department=self.dept, designation='Professor & Head')

        # Create another mentor who is NOT assigned to this student
        self.other_mentor = User.objects.create_user(
            username='other_mentor',
            password='Password123!',
            role=User.Role.MENTOR,
        )
        StaffProfile.objects.create(user=self.other_mentor, department=self.dept)

        # Create Student 1
        self.student = User.objects.create_user(
            username='student1',
            password='Password123!',
            first_name='Alex',
            last_name='Mercer',
            role=User.Role.STUDENT,
        )
        self.student_profile = StudentProfile.objects.create(
            user=self.student,
            department=self.dept,
            batch='2023-2027',
            section='A',
            roll_number='23CSE101',
            whatsapp_number='9876543210',
            mentor=self.mentor,
            class_teacher=self.class_teacher,
        )

        # Create Student 2 (unrelated)
        self.student2 = User.objects.create_user(
            username='student2',
            password='Password123!',
            first_name='Bob',
            last_name='Smith',
            role=User.Role.STUDENT,
        )
        StudentProfile.objects.create(
            user=self.student2,
            department=self.dept,
            batch='2023-2027',
            section='B',
            roll_number='23CSE102',
            whatsapp_number='9876543211',
            mentor=self.other_mentor,
            class_teacher=self.class_teacher,
        )

    def test_leave_application_creation_and_days_calculation(self):
        """Verify leave creation defaults to PENDING_MENTOR and calculates days accurately."""
        today = datetime.date.today()
        three_days_later = today + datetime.timedelta(days=2)

        leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=three_days_later,
            reason='Attending national tech symposium.',
        )

        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_MENTOR)
        self.assertEqual(leave.total_days, 3)

        # Half-day test
        half_day_leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.HALF_DAY,
            half_day_session=LeaveApplication.HalfDaySession.FORENOON,
            from_date=today,
            to_date=today,
            reason='Doctor appointment in morning.',
        )
        self.assertEqual(half_day_leave.total_days, 0.5)

    def test_leave_date_validation(self):
        """To Date cannot be earlier than From Date."""
        today = datetime.date.today()
        yesterday = today - datetime.timedelta(days=1)

        leave = LeaveApplication(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=yesterday,
            reason='Invalid dates',
        )
        with self.assertRaises(ValidationError):
            leave.clean()

    def test_half_day_date_validation(self):
        """Half day leave must have from_date == to_date."""
        today = datetime.date.today()
        tomorrow = today + datetime.timedelta(days=1)

        leave = LeaveApplication(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.HALF_DAY,
            from_date=today,
            to_date=tomorrow,
            reason='Invalid multi-day half-day',
        )
        with self.assertRaises(ValidationError):
            leave.clean()

    def test_full_sequential_approval_workflow(self):
        """
        Step-by-step verification:
        1. Student submits -> PENDING_MENTOR
        2. Mentor approves -> PENDING_CLASS_TEACHER
        3. Class Teacher approves -> PENDING_HOD
        4. HOD approves -> APPROVED
        Every step logs an ApprovalStep audit entry.
        """
        today = datetime.date.today()
        leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today + datetime.timedelta(days=1),
            reason='Family emergency',
        )
        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_MENTOR)

        # Stage 1: Mentor approves
        self.client.login(username='prof_mentor', password='Password123!')
        url = reverse('leaves:review_application', args=[leave.id])
        response = self.client.post(url, {
            'action': 'APPROVED',
            'remarks': 'Approved by Mentor. Genuine reason.',
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_CLASS_TEACHER)
        self.assertEqual(leave.approval_steps.count(), 1)
        step1 = leave.approval_steps.first()
        self.assertEqual(step1.stage, 'MENTOR')
        self.assertEqual(step1.reviewer, self.mentor)
        self.assertEqual(step1.action, 'APPROVED')
        self.client.logout()

        # Stage 2: Class Teacher approves
        self.client.login(username='prof_ct', password='Password123!')
        response = self.client.post(url, {
            'action': 'APPROVED',
            'remarks': 'Class Teacher approved. Syllabus covered.',
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_HOD)
        self.assertEqual(leave.approval_steps.count(), 2)
        step2 = leave.approval_steps.order_by('created_at')[1]
        self.assertEqual(step2.stage, 'CLASS_TEACHER')
        self.assertEqual(step2.reviewer, self.class_teacher)
        self.client.logout()

        # Stage 3: HOD approves (Final Approval)
        self.client.login(username='dr_hod', password='Password123!')
        response = self.client.post(url, {
            'action': 'APPROVED',
            'remarks': 'Final Approval Granted.',
        }, follow=True)
        self.assertEqual(response.status_code, 200)

        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveApplication.Status.APPROVED)
        self.assertEqual(leave.approval_steps.count(), 3)
        step3 = leave.approval_steps.order_by('created_at')[2]
        self.assertEqual(step3.stage, 'HOD')
        self.assertEqual(step3.action, 'APPROVED')

    def test_out_of_order_approval_prevention(self):
        """
        Class Teacher or HOD cannot approve an application that is still
        in PENDING_MENTOR stage.
        """
        today = datetime.date.today()
        leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today,
            reason='Testing bypass prevention',
        )

        # Class teacher attempts to approve before Mentor
        self.client.login(username='prof_ct', password='Password123!')
        url = reverse('leaves:review_application', args=[leave.id])
        self.client.post(url, {'action': 'APPROVED', 'remarks': 'Bypassing mentor'})
        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_MENTOR)
        self.assertEqual(leave.approval_steps.count(), 0)
        self.client.logout()

        # HOD attempts to approve before Mentor & Class Teacher
        self.client.login(username='dr_hod', password='Password123!')
        self.client.post(url, {'action': 'APPROVED', 'remarks': 'Bypassing both'})
        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_MENTOR)
        self.assertEqual(leave.approval_steps.count(), 0)

    def test_unassigned_mentor_cannot_review(self):
        """A mentor not assigned to this student cannot review their leave."""
        today = datetime.date.today()
        leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today,
            reason='Assigned mentor check',
        )

        self.client.login(username='other_mentor', password='Password123!')
        url = reverse('leaves:review_application', args=[leave.id])
        self.client.post(url, {'action': 'APPROVED', 'remarks': 'Not my student'})
        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_MENTOR)
        self.assertEqual(leave.approval_steps.count(), 0)

    def test_mentor_rejection_halts_workflow(self):
        """Rejection at Mentor stage immediately sets status to REJECTED."""
        today = datetime.date.today()
        leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today,
            reason='Insufficient attendance',
        )

        self.client.login(username='prof_mentor', password='Password123!')
        url = reverse('leaves:review_application', args=[leave.id])
        self.client.post(url, {
            'action': 'REJECTED',
            'remarks': 'Attendance is below 75%. Cannot approve.',
        })
        leave.refresh_from_db()
        self.assertEqual(leave.status, LeaveApplication.Status.REJECTED)
        self.assertEqual(leave.rejection_stage, LeaveApplication.Stage.MENTOR)
        self.assertEqual(leave.approval_steps.count(), 1)
        self.assertEqual(leave.approval_steps.first().action, 'REJECTED')

    def test_rejection_requires_remarks(self):
        """Reviewers must provide remarks when rejecting."""
        form = ApprovalActionForm(data={'action': 'REJECTED', 'remarks': ''})
        self.assertFalse(form.is_valid())
        self.assertIn('remarks', form.errors)

        form_with_remarks = ApprovalActionForm(data={'action': 'REJECTED', 'remarks': 'Invalid proof'})
        self.assertTrue(form_with_remarks.is_valid())

    def test_object_level_access_control(self):
        """
        Student 2 cannot view Student 1's leave application.
        Returns 403 Forbidden.
        """
        today = datetime.date.today()
        leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today,
            reason='Confidential reason',
        )

        # Student 2 tries to view Student 1's leave
        self.client.login(username='student2', password='Password123!')
        url = reverse('leaves:application_detail', args=[leave.id])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 403)
        self.client.logout()

        # Student 1 can view their own leave
        self.client.login(username='student1', password='Password123!')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_student_apply_leave_view(self):
        """Student can submit a leave application via POST with proof files."""
        self.client.login(username='student1', password='Password123!')
        url = reverse('leaves:apply_leave')

        dummy_file = SimpleUploadedFile("proof.pdf", b"%PDF-1.4 test document content", content_type="application/pdf")

        today = datetime.date.today() + datetime.timedelta(days=1)
        to_date = today + datetime.timedelta(days=2)

        response = self.client.post(url, {
            'leave_type': 'FULL_DAY',
            'half_day_session': 'NOT_APPLICABLE',
            'from_date': today.strftime('%Y-%m-%d'),
            'to_date': to_date.strftime('%Y-%m-%d'),
            'reason': 'Attending hackathon finals.',
            'proof_documents': [dummy_file],
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(LeaveApplication.objects.filter(student=self.student).count(), 1)
        leave = LeaveApplication.objects.filter(student=self.student).first()
        self.assertEqual(leave.status, LeaveApplication.Status.PENDING_MENTOR)
        self.assertEqual(leave.documents.count(), 1)
        self.assertEqual(leave.documents.first().file_name, 'proof.pdf')

    def test_document_security_and_permission_checks(self):
        """Unauthorized users cannot download or view documents."""
        today = datetime.date.today()
        leave = LeaveApplication.objects.create(
            student=self.student,
            leave_type=LeaveApplication.LeaveType.FULL_DAY,
            from_date=today,
            to_date=today,
            reason='Medical certificate proof test',
        )
        doc = LeaveDocument.objects.create(
            application=leave,
            file=SimpleUploadedFile("cert.pdf", b"test content", content_type="application/pdf"),
            file_name="cert.pdf",
            file_size=12,
        )

        doc_url = reverse('leaves:view_document', args=[doc.id])

        # Student 2 is unauthorized -> 403
        self.client.login(username='student2', password='Password123!')
        response = self.client.get(doc_url)
        self.assertEqual(response.status_code, 403)
        self.client.logout()

        # Assigned mentor is authorized -> 200 (or file response)
        self.client.login(username='prof_mentor', password='Password123!')
        response = self.client.get(doc_url)
        self.assertEqual(response.status_code, 200)
        self.client.logout()

        # Owner student is authorized -> 200
        self.client.login(username='student1', password='Password123!')
        response = self.client.get(doc_url)
        self.assertEqual(response.status_code, 200)
