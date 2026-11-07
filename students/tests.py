from django.core.exceptions import ValidationError
from django.test import TestCase
from accounts.models import Department, User
from students.models import StudentProfile


class StudentProfileModelTest(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(name='Computer Science and Engineering', code='CSE')
        self.mentor_user = User.objects.create_user(
            username='mentor1',
            email='mentor1@college.edu',
            password='password123',
            role=User.Role.MENTOR,
            first_name='Mentor',
            last_name='One'
        )
        self.teacher_user = User.objects.create_user(
            username='teacher1',
            email='teacher1@college.edu',
            password='password123',
            role=User.Role.CLASS_TEACHER,
            first_name='Teacher',
            last_name='One'
        )
        self.student_user = User.objects.create_user(
            username='student1',
            email='student1@college.edu',
            password='password123',
            role=User.Role.STUDENT,
            first_name='Alice',
            last_name='Smith'
        )

    def test_create_student_profile(self):
        profile = StudentProfile.objects.create(
            user=self.student_user,
            department=self.dept,
            batch='2023-2027',
            section='A',
            roll_number='23CS001',
            whatsapp_number='+919876543210',
            mentor=self.mentor_user,
            class_teacher=self.teacher_user,
        )
        self.assertEqual(str(profile), '23CS001 - Alice Smith')
        self.assertEqual(profile.mentor, self.mentor_user)
        self.assertEqual(profile.class_teacher, self.teacher_user)

    def test_student_profile_mentor_role_validation(self):
        invalid_mentor = User.objects.create_user(
            username='notmentor',
            email='notmentor@college.edu',
            password='password123',
            role=User.Role.STUDENT,
        )
        profile = StudentProfile(
            user=self.student_user,
            department=self.dept,
            batch='2023-2027',
            section='A',
            roll_number='23CS002',
            whatsapp_number='+919876543210',
            mentor=invalid_mentor,
        )
        with self.assertRaises(ValidationError):
            profile.full_clean()

