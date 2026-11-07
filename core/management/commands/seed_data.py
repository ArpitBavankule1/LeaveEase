"""
core/management/commands/seed_data.py
=====================================
Management command to populate initial master data for development and demonstration.

Creates:
- Departments: CSE, ECE, MECH
- Accounts:
    * admin (Superuser)
    * hod_cse (HOD of CSE)
    * mentor_cse (Mentor)
    * ct_cse (Class Teacher)
    * student1 (Student assigned to mentor_cse & ct_cse)
    * student2 (Student assigned to mentor_cse & ct_cse)

Password for all seeded accounts: LeaveEase@123
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import Department, User, StudentProfile, StaffProfile
from core.models import AcademicEvent, AttendanceRecord
import datetime


class Command(BaseCommand):
    help = 'Seeds initial departments, staff, and student accounts for LeaveEase.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Starting LeaveEase database seeding...'))

        with transaction.atomic():
            # 1. Departments
            cse, _ = Department.objects.get_or_create(code='CSE', defaults={'name': 'Computer Science & Engineering'})
            ece, _ = Department.objects.get_or_create(code='ECE', defaults={'name': 'Electronics & Communication Engineering'})
            mech, _ = Department.objects.get_or_create(code='MECH', defaults={'name': 'Mechanical Engineering'})

            default_pass = 'LeaveEase@123'

            # 2. Superuser
            if not User.objects.filter(username='admin').exists():
                admin = User.objects.create_superuser('admin', 'admin@leaveease.edu', default_pass, first_name='System', last_name='Administrator', role=User.Role.HOD)
                StaffProfile.objects.get_or_create(user=admin, department=cse, designation='System Administrator')
                self.stdout.write(self.style.SUCCESS('Created superuser: admin'))

            # 3. HOD
            if not User.objects.filter(username='hod_cse').exists():
                hod = User.objects.create_user('hod_cse', 'hod.cse@leaveease.edu', default_pass, first_name='Dr. Ramesh', last_name='Sharma', role=User.Role.HOD)
                StaffProfile.objects.get_or_create(user=hod, department=cse, designation='Professor & HOD')
                self.stdout.write(self.style.SUCCESS('Created HOD: hod_cse'))
            else:
                hod = User.objects.get(username='hod_cse')

            # 4. Mentor
            if not User.objects.filter(username='mentor_cse').exists():
                mentor = User.objects.create_user('mentor_cse', 'mentor.cse@leaveease.edu', default_pass, first_name='Prof. Priya', last_name='Nair', role=User.Role.MENTOR)
                StaffProfile.objects.get_or_create(user=mentor, department=cse, designation='Assistant Professor')
                self.stdout.write(self.style.SUCCESS('Created Mentor: mentor_cse'))
            else:
                mentor = User.objects.get(username='mentor_cse')

            # 5. Class Teacher
            if not User.objects.filter(username='ct_cse').exists():
                ct = User.objects.create_user('ct_cse', 'ct.cse@leaveease.edu', default_pass, first_name='Prof. Suresh', last_name='Kumar', role=User.Role.CLASS_TEACHER)
                StaffProfile.objects.get_or_create(user=ct, department=cse, designation='Associate Professor')
                self.stdout.write(self.style.SUCCESS('Created Class Teacher: ct_cse'))
            else:
                ct = User.objects.get(username='ct_cse')

            # 6. Students
            if not User.objects.filter(username='student1').exists():
                s1_user = User.objects.create_user('student1', 'student1@leaveease.edu', default_pass, first_name='Aarav', last_name='Patel', role=User.Role.STUDENT)
                s1_profile = StudentProfile.objects.create(
                    user=s1_user,
                    department=cse,
                    batch='2023-2027',
                    section='A',
                    roll_number='23CSE001',
                    whatsapp_number='9876543210',
                    mentor=mentor,
                    class_teacher=ct,
                )
                AttendanceRecord.objects.get_or_create(student=s1_profile, defaults={'total_classes': 100, 'attended_classes': 88})
                self.stdout.write(self.style.SUCCESS('Created Student: student1 (23CSE001)'))

            if not User.objects.filter(username='student2').exists():
                s2_user = User.objects.create_user('student2', 'student2@leaveease.edu', default_pass, first_name='Diya', last_name='Menon', role=User.Role.STUDENT)
                s2_profile = StudentProfile.objects.create(
                    user=s2_user,
                    department=cse,
                    batch='2023-2027',
                    section='A',
                    roll_number='23CSE002',
                    whatsapp_number='9876543211',
                    mentor=mentor,
                    class_teacher=ct,
                )
                AttendanceRecord.objects.get_or_create(student=s2_profile, defaults={'total_classes': 100, 'attended_classes': 72})
                self.stdout.write(self.style.SUCCESS('Created Student: student2 (23CSE002 - Low Attendance alert)'))

            # 7. Academic Calendar Events
            today = datetime.date.today()
            AcademicEvent.objects.get_or_create(
                title='Semester Mid-Term Examinations',
                start_date=today + datetime.timedelta(days=14),
                end_date=today + datetime.timedelta(days=20),
                defaults={
                    'event_type': AcademicEvent.EventType.EXAM,
                    'department': cse,
                    'description': 'Continuous Internal Assessment 1 for all batches.',
                    'created_by': hod,
                }
            )
            AcademicEvent.objects.get_or_create(
                title='College Cultural & Sports Fest',
                start_date=today + datetime.timedelta(days=30),
                end_date=today + datetime.timedelta(days=32),
                defaults={
                    'event_type': AcademicEvent.EventType.COLLEGE_EVENT,
                    'description': 'Annual inter-collegiate cultural fest.',
                    'created_by': hod,
                }
            )

        self.stdout.write(self.style.SUCCESS('Successfully completed database seeding!'))
        self.stdout.write(self.style.NOTICE('----------------------------------------------------'))
        self.stdout.write(self.style.NOTICE('Credentials for all accounts: password = LeaveEase@123'))
        self.stdout.write(self.style.NOTICE('HOD:          hod_cse'))
        self.stdout.write(self.style.NOTICE('Mentor:       mentor_cse'))
        self.stdout.write(self.style.NOTICE('Class Teacher: ct_cse'))
        self.stdout.write(self.style.NOTICE('Students:     student1, student2'))
        self.stdout.write(self.style.NOTICE('Superuser:    admin'))
        self.stdout.write(self.style.NOTICE('----------------------------------------------------'))

