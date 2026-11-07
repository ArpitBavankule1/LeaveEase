from django.core.exceptions import ValidationError
from django.test import TestCase
from accounts.models import Department, User
from staff.models import StaffProfile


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

