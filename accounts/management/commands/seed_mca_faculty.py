"""
accounts/management/commands/seed_mca_faculty.py
=================================================
Seeds the MCA Department along with the 14 verified Class Teachers
and Mentors from the college Excel roster.

Usage:
    python manage.py seed_mca_faculty
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from accounts.models import Department, User
from staff.models import StaffProfile


class Command(BaseCommand):
    help = 'Seeds MCA Department and official Class Teachers & Mentors from the roster'

    FACULTY_DATA = [
        # --- Class Teachers (also serve as Mentors) ---
        {
            'username': 'shivani.dhabadge',
            'first_name': 'Prof. Shivani',
            'last_name': 'Dhabadge',
            'email': 'shivani.dhabadge@leaveease.edu',
            'role': User.Role.CLASS_TEACHER,
            'designation': 'Assistant Professor & Class Teacher (Section A)',
            'staff_id': 'MCA-FAC-01',
        },
        {
            'username': 'sanjana.pawle',
            'first_name': 'Prof. Sanjana',
            'last_name': 'Pawle',
            'email': 'sanjana.pawle@leaveease.edu',
            'role': User.Role.CLASS_TEACHER,
            'designation': 'Assistant Professor & Class Teacher (Section B)',
            'staff_id': 'MCA-FAC-02',
        },
        {
            'username': 'sakshi.kulkarni',
            'first_name': 'Prof. Sakshi',
            'last_name': 'Kulkarni',
            'email': 'sakshi.kulkarni@leaveease.edu',
            'role': User.Role.CLASS_TEACHER,
            'designation': 'Assistant Professor & Class Teacher (Section C)',
            'staff_id': 'MCA-FAC-03',
        },
        # --- Mentors ---
        {
            'username': 'mrunali.koli',
            'first_name': 'Prof. Mrunali',
            'last_name': 'Koli',
            'email': 'mrunali.koli@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-04',
        },
        {
            'username': 'vijaya.jadhav',
            'first_name': 'Prof. Vijaya',
            'last_name': 'Jadhav',
            'email': 'vijaya.jadhav@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-05',
        },
        {
            'username': 'prasad.mahamuni',
            'first_name': 'Prof. Prasad',
            'last_name': 'Mahamuni',
            'email': 'prasad.mahamuni@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-06',
        },
        {
            'username': 'sudhir.sitamagre',
            'first_name': 'Prof. Sudhir',
            'last_name': 'Sitamagre',
            'email': 'sudhir.sitamagre@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-07',
        },
        {
            'username': 'milind.deshkar',
            'first_name': 'Prof. Milind',
            'last_name': 'Deshkar',
            'email': 'milind.deshkar@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-08',
        },
        {
            'username': 'prashant.kori',
            'first_name': 'Prof. Prashant',
            'last_name': 'Kori',
            'email': 'prashant.kori@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-09',
        },
        {
            'username': 'leena.patil',
            'first_name': 'Prof. Leena',
            'last_name': 'Patil',
            'email': 'leena.patil@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-10',
        },
        {
            'username': 'ranjeeta.mondol',
            'first_name': 'Prof. Ranjeeta',
            'last_name': 'Mondol',
            'email': 'ranjeeta.mondol@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-11',
        },
        {
            'username': 'nandini.umap',
            'first_name': 'Prof. Nandini',
            'last_name': 'Umap',
            'email': 'nandini.umap@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-12',
        },
        {
            'username': 'anjali.yeldi',
            'first_name': 'Prof. Anjali',
            'last_name': 'Yeldi',
            'email': 'anjali.yeldi@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-13',
        },
        {
            'username': 'swati.sagar',
            'first_name': 'Prof. Swati',
            'last_name': 'Sagar',
            'email': 'swati.sagar@leaveease.edu',
            'role': User.Role.MENTOR,
            'designation': 'Assistant Professor & Mentor',
            'staff_id': 'MCA-FAC-14',
        },
    ]

    def handle(self, *args, **options):
        with transaction.atomic():
            # 1. Ensure MCA Department exists
            dept, created = Department.objects.get_or_create(
                code='MCA',
                defaults={'name': 'Master of Computer Applications'}
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Created Department: {dept.name} ({dept.code})"))
            else:
                self.stdout.write(f"Department already exists: {dept.name} ({dept.code})")

            # 2. Create or update each faculty member
            created_count = 0
            updated_count = 0
            for item in self.FACULTY_DATA:
                user, u_created = User.objects.get_or_create(
                    username=item['username'],
                    defaults={
                        'first_name': item['first_name'],
                        'last_name': item['last_name'],
                        'email': item['email'],
                        'role': item['role'],
                        'is_staff': True,
                        'is_active': True,
                    }
                )
                if u_created:
                    user.set_password('Faculty@LeaveEase2026')
                    user.save()
                    created_count += 1
                else:
                    user.first_name = item['first_name']
                    user.last_name = item['last_name']
                    user.email = item['email']
                    user.role = item['role']
                    user.is_staff = True
                    user.is_active = True
                    user.save()
                    updated_count += 1

                # Link StaffProfile
                StaffProfile.objects.update_or_create(
                    user=user,
                    defaults={
                        'department': dept,
                        'designation': item['designation'],
                        'staff_id': item['staff_id'],
                    }
                )

            self.stdout.write(
                self.style.SUCCESS(
                    f"Successfully processed {len(self.FACULTY_DATA)} MCA faculty members: "
                    f"{created_count} created, {updated_count} updated."
                )
            )

