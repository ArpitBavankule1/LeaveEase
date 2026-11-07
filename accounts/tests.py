"""
accounts/tests.py
=================
Tests for the accounts app: models, forms, views, and decorators.

Uses Django's test framework with an in-memory SQLite database
so that tests run without requiring a live MySQL server.
"""

from django.test import TestCase, RequestFactory, override_settings
from django.contrib.auth import get_user_model

from .decorators import role_required
from .forms import LoginForm, StudentRegistrationForm
from .models import Department, StudentProfile, StaffProfile

User = get_user_model()


# We use SQLite for tests so they run in the sandbox without MySQL
TEST_DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}


@override_settings(DATABASES=TEST_DATABASES)
class UserModelTests(TestCase):
    """Tests for the custom User model."""

    def test_create_user_default_role(self):
        """New users should default to STUDENT role."""
        user = User.objects.create_user(username='testuser', password='testpass123')
        self.assertEqual(user.role, User.Role.STUDENT)

    def test_role_properties(self):
        """Role convenience properties should return correct booleans."""
        student = User(role=User.Role.STUDENT)
        self.assertTrue(student.is_student)
        self.assertFalse(student.is_mentor)

        mentor = User(role=User.Role.MENTOR)
        self.assertTrue(mentor.is_mentor)
        self.assertFalse(mentor.is_student)

        ct = User(role=User.Role.CLASS_TEACHER)
        self.assertTrue(ct.is_class_teacher)

        hod = User(role=User.Role.HOD)
        self.assertTrue(hod.is_hod)

    def test_str_representation(self):
        """__str__ should include name and role."""
        user = User(username='john', first_name='John', last_name='Doe', role=User.Role.STUDENT)
        self.assertIn('John Doe', str(user))
        self.assertIn('Student', str(user))


@override_settings(DATABASES=TEST_DATABASES)
class DepartmentModelTests(TestCase):
    """Tests for the Department model."""

    def test_create_department(self):
        dept = Department.objects.create(name='Computer Science', code='CSE')
        self.assertEqual(str(dept), 'Computer Science (CSE)')

    def test_unique_code(self):
        """Department codes must be unique."""
        Department.objects.create(name='Computer Science', code='CSE')
        with self.assertRaises(Exception):
            Department.objects.create(name='Computer Science 2', code='CSE')


@override_settings(DATABASES=TEST_DATABASES)
class StudentProfileTests(TestCase):
    """Tests for the StudentProfile model."""

    def setUp(self):
        self.dept = Department.objects.create(name='Computer Science', code='CSE')
        self.student_user = User.objects.create_user(
            username='student1', password='pass123456',
            first_name='Test', last_name='Student',
            role=User.Role.STUDENT,
        )
        self.mentor = User.objects.create_user(
            username='mentor1', password='pass123456',
            role=User.Role.MENTOR,
        )
        self.ct = User.objects.create_user(
            username='ct1', password='pass123456',
            role=User.Role.CLASS_TEACHER,
        )

    def test_create_student_profile(self):
        profile = StudentProfile.objects.create(
            user=self.student_user,
            department=self.dept,
            batch='2023-2027',
            section='A',
            roll_number='CSE001',
            whatsapp_number='9876543210',
            mentor=self.mentor,
            class_teacher=self.ct,
        )
        self.assertEqual(profile.user, self.student_user)
        self.assertIn('CSE001', str(profile))

    def test_unique_roll_number(self):
        """Roll numbers must be unique."""
        StudentProfile.objects.create(
            user=self.student_user, department=self.dept,
            batch='2023-2027', section='A', roll_number='CSE001',
            whatsapp_number='9876543210',
        )
        user2 = User.objects.create_user(username='student2', password='pass123456', role=User.Role.STUDENT)
        with self.assertRaises(Exception):
            StudentProfile.objects.create(
                user=user2, department=self.dept,
                batch='2023-2027', section='A', roll_number='CSE001',
                whatsapp_number='9876543211',
            )


@override_settings(DATABASES=TEST_DATABASES)
class StaffProfileTests(TestCase):
    """Tests for the StaffProfile model."""

    def test_create_staff_profile(self):
        dept = Department.objects.create(name='Electronics', code='ECE')
        mentor_user = User.objects.create_user(
            username='mentor2', password='pass123456',
            first_name='Staff', last_name='Member',
            role=User.Role.MENTOR,
        )
        profile = StaffProfile.objects.create(
            user=mentor_user, department=dept,
            designation='Assistant Professor',
        )
        self.assertIn('ECE', str(profile))


@override_settings(DATABASES=TEST_DATABASES)
class DecoratorTests(TestCase):
    """Tests for role_required decorator."""

    def setUp(self):
        self.factory = RequestFactory()
        self.student = User.objects.create_user(
            username='dec_student', password='pass123456',
            role=User.Role.STUDENT,
        )
        self.mentor = User.objects.create_user(
            username='dec_mentor', password='pass123456',
            role=User.Role.MENTOR,
        )

    def test_allowed_role(self):
        """Users with an allowed role should pass through."""
        @role_required(User.Role.STUDENT)
        def view(request):
            from django.http import HttpResponse
            return HttpResponse('OK')

        request = self.factory.get('/test/')
        request.user = self.student
        response = view(request)
        self.assertEqual(response.status_code, 200)

    def test_disallowed_role(self):
        """Users with a disallowed role should get 403."""
        @role_required(User.Role.HOD)
        def view(request):
            from django.http import HttpResponse
            return HttpResponse('OK')

        request = self.factory.get('/test/')
        request.user = self.student
        response = view(request)
        self.assertEqual(response.status_code, 403)


@override_settings(DATABASES=TEST_DATABASES)
class LoginFormTests(TestCase):
    """Tests for the LoginForm."""

    def setUp(self):
        self.user = User.objects.create_user(
            username='loginuser', password='securepass123',
        )

    def test_valid_login(self):
        form = LoginForm(data={'username': 'loginuser', 'password': 'securepass123'})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['user'], self.user)

    def test_invalid_password(self):
        form = LoginForm(data={'username': 'loginuser', 'password': 'wrongpass'})
        self.assertFalse(form.is_valid())

    def test_nonexistent_user(self):
        form = LoginForm(data={'username': 'nobody', 'password': 'pass123'})
        self.assertFalse(form.is_valid())


@override_settings(DATABASES=TEST_DATABASES)
class ViewTests(TestCase):
    """Tests for accounts views."""

    def setUp(self):
        self.dept = Department.objects.create(name='CSE', code='CSE')
        self.student = User.objects.create_user(
            username='viewstudent', password='securepass123',
            role=User.Role.STUDENT,
        )
        StudentProfile.objects.create(
            user=self.student, department=self.dept,
            batch='2023', section='A', roll_number='V001',
            whatsapp_number='1234567890',
        )
        self.hod = User.objects.create_user(
            username='viewhod', password='securepass123',
            role=User.Role.HOD,
        )

    def test_login_page_loads(self):
        response = self.client.get('/accounts/login/')
        self.assertEqual(response.status_code, 200)

    def test_register_page_loads(self):
        response = self.client.get('/accounts/register/')
        self.assertEqual(response.status_code, 200)

    def test_dashboard_requires_login(self):
        response = self.client.get('/accounts/dashboard/')
        self.assertEqual(response.status_code, 302)  # redirect to login

    def test_student_dashboard_loads(self):
        self.client.login(username='viewstudent', password='securepass123')
        response = self.client.get('/accounts/dashboard/', follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'My Leave Applications')

    def test_hod_dashboard_loads(self):
        self.client.login(username='viewhod', password='securepass123')
        response = self.client.get('/accounts/dashboard/', follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Head of Department')

    def test_staff_registration_requires_hod(self):
        """Non-HOD users should get 403 on staff registration."""
        self.client.login(username='viewstudent', password='securepass123')
        response = self.client.get('/accounts/register/staff/')
        self.assertEqual(response.status_code, 403)

    def test_staff_registration_accessible_to_hod(self):
        self.client.login(username='viewhod', password='securepass123')
        response = self.client.get('/accounts/register/staff/')
        self.assertEqual(response.status_code, 200)

    def test_logout(self):
        self.client.login(username='viewstudent', password='securepass123')
        response = self.client.get('/accounts/logout/')
        self.assertEqual(response.status_code, 302)

    def test_profile_loads(self):
        self.client.login(username='viewstudent', password='securepass123')
        response = self.client.get('/accounts/profile/')
        self.assertEqual(response.status_code, 200)
