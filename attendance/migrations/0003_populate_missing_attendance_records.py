# Generated data migration to ensure all enrolled students have baseline AttendanceRecords

from django.db import migrations


def populate_missing_attendance_records(apps, schema_editor):
    StudentProfile = apps.get_model('students', 'StudentProfile')
    AttendanceRecord = apps.get_model('attendance', 'AttendanceRecord')

    for student in StudentProfile.objects.all():
        if not AttendanceRecord.objects.filter(student=student).exists():
            AttendanceRecord.objects.create(
                student=student,
                teaching_days=100,
                present_days=85,
                total_classes=100,
                attended_classes=85,
            )


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0002_attendancerecord_present_days_and_more'),
        ('students', '0002_alter_studentprofile_mentor'),
    ]

    operations = [
        migrations.RunPython(populate_missing_attendance_records, reverse_code=noop),
    ]

