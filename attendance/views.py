"""
attendance/views.py
===================
Views for the student attendance tracking, teaching days management,
daily attendance recording, Red List (<75%) generation, and periodic reports.
"""

import csv
import datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, F, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import role_required
from accounts.models import Department, User
from students.models import StudentProfile
from .forms import (
    AttendanceAdjustmentForm,
    AttendanceImportForm,
    AttendanceReportFilterForm,
    TeachingDayForm,
)
from .models import AttendanceRecord, DailyAttendance, TeachingDay
from .utils import parse_attendance_file


# ---------------------------------------------------------------------------
# 1. Attendance Overview Hub (All Three Faculty Members: Mentor, Class Teacher, HOD)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD, User.Role.CLASS_TEACHER, User.Role.MENTOR)
def attendance_overview(request):
    """
    Main overview hub for the Attendance module.
    Accessible to all three faculty members: Mentor, Class Teacher, and HOD.
    Displays metrics: enrolled students, department/class average, red list count (<75%),
    and full attendance roster with search and section filters.
    """
    user = request.user
    staff_profile = getattr(user, 'staff_profile', None)
    dept = staff_profile.department if staff_profile and staff_profile.department else None

    # Base querysets scoped by role
    student_qs = StudentProfile.objects.all()
    if dept:
        student_qs = student_qs.filter(department=dept)

    page_heading = "Department Student Attendance & Teaching Days"
    if user.role == User.Role.MENTOR:
        student_qs = student_qs.filter(mentor=user)
        page_heading = "Mentored Students Attendance Standing"
    elif user.role == User.Role.CLASS_TEACHER:
        student_qs = student_qs.filter(class_teacher=user)
        page_heading = "Class Attendance & Student Roster"

    # Search & Section Filters
    section_filter = request.GET.get('section', '').strip()
    if section_filter:
        student_qs = student_qs.filter(section=section_filter)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        student_qs = student_qs.filter(
            Q(roll_number__icontains=search_query) |
            Q(user__first_name__icontains=search_query) |
            Q(user__last_name__icontains=search_query)
        )

    records = AttendanceRecord.objects.filter(student__in=student_qs).select_related(
        'student__user', 'student__department', 'student__mentor', 'student__class_teacher'
    ).order_by('student__roll_number')

    total_students = records.count()
    all_records = list(records)
    red_list_records = [r for r in all_records if r.is_low_attendance]
    red_list_count = len(red_list_records)

    avg_percentage = round(
        sum(r.percentage for r in all_records) / total_students, 1
    ) if total_students > 0 else 0.0

    teaching_days_count = TeachingDay.objects.count()

    # Recent daily attendance entries
    recent_entries = DailyAttendance.objects.filter(
        student__in=student_qs
    ).select_related('student__user', 'recorded_by').order_by('-date', '-created_at')[:10]

    sections = StudentProfile.objects.values_list('section', flat=True).distinct().order_by('section')

    context = {
        'total_students': total_students,
        'red_list_count': red_list_count,
        'avg_percentage': avg_percentage,
        'teaching_days_count': teaching_days_count,
        'records': all_records,
        'recent_entries': recent_entries,
        'page_heading': page_heading,
        'section_filter': section_filter,
        'search_query': search_query,
        'sections': sections,
        'can_import': user.role in [User.Role.HOD, User.Role.CLASS_TEACHER],
        'can_record': user.role in [User.Role.HOD, User.Role.CLASS_TEACHER],
        'can_manage_teaching': user.role == User.Role.HOD,
        'active_section': 'attendance_overview',
    }
    return render(request, 'attendance/overview.html', context)


# ---------------------------------------------------------------------------
# 1B. Import Attendance Records (Class Teacher & HOD)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD, User.Role.CLASS_TEACHER)
def import_attendance(request):
    """
    Interface for Class Teachers and HOD to import student attendance records
    from an uploaded CSV or Excel spreadsheet (.xlsx).
    """
    user = request.user
    form = AttendanceImportForm(request.POST or None, request.FILES or None)

    imported_records = []
    skipped_records = []
    red_list_new = 0

    if request.method == 'POST' and form.is_valid():
        uploaded_file = form.cleaned_data['file']
        default_teaching = form.cleaned_data.get('default_teaching_days') or 100

        parsed_rows, parse_errors = parse_attendance_file(
            uploaded_file, default_teaching_days=default_teaching
        )

        for err in parse_errors:
            skipped_records.append({
                'row_num': '-',
                'roll': '-',
                'reason': err,
            })

        if parsed_rows:
            with transaction.atomic():
                for row_data in parsed_rows:
                    row_num = row_data['row_num']
                    roll = row_data['roll_number']
                    teaching_days = row_data['teaching_days']
                    present_days = row_data['present_days']

                    # Match student by roll number or username
                    student = StudentProfile.objects.filter(
                        Q(roll_number__iexact=roll) | Q(user__username__iexact=roll)
                    ).select_related('user', 'class_teacher', 'mentor', 'department').first()

                    if not student:
                        skipped_records.append({
                            'row_num': row_num,
                            'roll': roll,
                            'reason': f"No enrolled student found with Roll Number '{roll}'.",
                        })
                        continue

                    # If Class Teacher, verify student is in their class or unassigned
                    if user.role == User.Role.CLASS_TEACHER:
                        if student.class_teacher and student.class_teacher != user:
                            teacher_name = student.class_teacher.get_full_name()
                            skipped_records.append({
                                'row_num': row_num,
                                'roll': roll,
                                'reason': f"Student {roll} is assigned to Class Teacher {teacher_name}.",
                            })
                            continue
                        elif not student.class_teacher:
                            student.class_teacher = user
                            student.save(update_fields=['class_teacher'])

                    # Update or create AttendanceRecord
                    rec, _ = AttendanceRecord.objects.get_or_create(student=student)
                    rec.teaching_days = teaching_days
                    rec.present_days = present_days
                    rec.save()

                    if rec.is_low_attendance:
                        red_list_new += 1

                    imported_records.append({
                        'student': student,
                        'teaching_days': teaching_days,
                        'present_days': present_days,
                        'percentage': rec.percentage,
                        'is_low_attendance': rec.is_low_attendance,
                        'deficit_days': rec.deficit_days,
                    })

            if imported_records:
                messages.success(
                    request,
                    f"Successfully imported attendance records for {len(imported_records)} student(s)."
                )
            if skipped_records:
                messages.warning(
                    request,
                    f"{len(skipped_records)} row(s) could not be imported. Review the error details below."
                )

    context = {
        'form': form,
        'imported_records': imported_records,
        'skipped_records': skipped_records,
        'imported_count': len(imported_records),
        'skipped_count': len(skipped_records),
        'red_list_new': red_list_new,
        'active_section': 'import_attendance',
    }
    return render(request, 'attendance/import_attendance.html', context)


@login_required
@role_required(User.Role.HOD, User.Role.CLASS_TEACHER)
def download_attendance_template(request):
    """
    Generates and downloads a sample CSV template pre-populated with
    the teacher's enrolled student roll numbers and names.
    """
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="LeaveEase_Attendance_Template.csv"'

    writer = csv.writer(response)
    writer.writerow(['Roll Number', 'Student Name', 'Section', 'Teaching Days', 'Present Days'])

    if request.user.role == User.Role.CLASS_TEACHER:
        students = StudentProfile.objects.filter(
            Q(class_teacher=request.user) | Q(class_teacher__isnull=True)
        ).select_related('user', 'attendance_record').order_by('roll_number')
    else:
        students = StudentProfile.objects.all().select_related('user', 'attendance_record').order_by('roll_number')

    for s in students:
        rec = getattr(s, 'attendance_record', None)
        teaching = rec.teaching_days if rec else 100
        present = rec.present_days if rec else ''
        writer.writerow([s.roll_number, s.user.get_full_name(), s.section, teaching, present])

    return response


# ---------------------------------------------------------------------------
# 2. Record Daily Student Attendance
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD, User.Role.CLASS_TEACHER)
def record_attendance(request):
    """
    Interface for HOD and Class Teachers to record student attendance for a specific date.
    
    Prevents duplicate attendance entries for the same student and date by using
    update_or_create inside a database transaction.
    Recalculates cumulative present days and teaching days for affected students.
    """
    # Selected date (defaults to today)
    date_str = request.GET.get('date') or request.POST.get('date')
    if date_str:
        try:
            target_date = datetime.datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            target_date = datetime.date.today()
    else:
        target_date = datetime.date.today()

    section_filter = request.GET.get('section', '').strip()
    batch_filter = request.GET.get('batch', '').strip()

    students = StudentProfile.objects.select_related('user', 'department', 'attendance_record')
    if section_filter:
        students = students.filter(section=section_filter)
    if batch_filter:
        students = students.filter(batch=batch_filter)
    students = students.order_by('roll_number')

    # Existing attendance records for this date
    existing_attendance = {
        att.student_id: att
        for att in DailyAttendance.objects.filter(date=target_date, student__in=students)
    }

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'save_attendance':
            recorded_count = 0
            with transaction.atomic():
                # Ensure teaching day exists for this date if marked by HOD
                if request.user.role == User.Role.HOD:
                    TeachingDay.objects.get_or_create(
                        date=target_date,
                        batch=batch_filter or '2026-2028',
                        section=section_filter or '',
                        defaults={
                            'declared_by': request.user,
                            'description': f'Regular session on {target_date}',
                        }
                    )

                for st in students:
                    status_val = request.POST.get(f'status_{st.id}', DailyAttendance.Status.PRESENT)
                    remarks_val = request.POST.get(f'remarks_{st.id}', '').strip()

                    # Enforce unique constraint prevention: update existing or create new
                    DailyAttendance.objects.update_or_create(
                        student=st,
                        date=target_date,
                        defaults={
                            'status': status_val,
                            'recorded_by': request.user,
                            'remarks': remarks_val,
                        }
                    )
                    recorded_count += 1

                    # Recompute cumulative present days and teaching days from DailyAttendance records
                    st_logs = DailyAttendance.objects.filter(student=st)
                    total_days_logged = st_logs.count()
                    present_days_logged = st_logs.filter(
                        status__in=[DailyAttendance.Status.PRESENT, DailyAttendance.Status.HALF_DAY]
                    ).count()

                    record, _ = AttendanceRecord.objects.get_or_create(student=st)
                    # If daily logs exceed baseline, update cumulative counts
                    if total_days_logged > 0:
                        record.teaching_days = max(record.teaching_days, total_days_logged)
                        # Sync present count appropriately
                        record.present_days = min(record.teaching_days, max(record.present_days, present_days_logged))
                    record.save()

            messages.success(
                request,
                f'Daily attendance for {recorded_count} student(s) on {target_date.strftime("%d %b %Y")} recorded successfully.'
            )
            return redirect(f"{request.path}?date={target_date}&section={section_filter}&batch={batch_filter}")

    # Build student attendance rows
    student_rows = []
    for st in students:
        att = existing_attendance.get(st.id)
        current_status = att.status if att else DailyAttendance.Status.PRESENT
        remarks = att.remarks if att else ''
        student_rows.append({
            'student': st,
            'status': current_status,
            'remarks': remarks,
            'existing_entry': att,
        })

    sections = StudentProfile.objects.values_list('section', flat=True).distinct().order_by('section')

    context = {
        'target_date': target_date.strftime('%Y-%m-%d'),
        'target_date_obj': target_date,
        'student_rows': student_rows,
        'total_count': len(student_rows),
        'section_filter': section_filter,
        'batch_filter': batch_filter,
        'sections': sections,
        'active_section': 'record_attendance',
    }
    return render(request, 'attendance/record_attendance.html', context)


# ---------------------------------------------------------------------------
# 3. Manage Teaching Days (HOD Authority)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD)
def manage_teaching_days(request):
    """
    Interface for HOD to declare, review, and manage institutional teaching days.
    """
    teaching_days = TeachingDay.objects.select_related('declared_by', 'department').order_by('-date')

    form = TeachingDayForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            day = form.save(commit=False)
            day.declared_by = request.user
            day.save()

            # Automatically increment or synchronize cumulative teaching days across active students
            student_qs = StudentProfile.objects.all()
            if day.department:
                student_qs = student_qs.filter(department=day.department)
            if day.batch:
                student_qs = student_qs.filter(batch=day.batch)
            if day.section:
                student_qs = student_qs.filter(section=day.section)

            for st in student_qs:
                rec, _ = AttendanceRecord.objects.get_or_create(student=st)
                # Ensure teaching_days counts accurately
                total_declared = TeachingDay.objects.filter(
                    Q(department=day.department) | Q(department__isnull=True),
                    Q(batch=st.batch) | Q(batch=''),
                    Q(section=st.section) | Q(section=''),
                ).count()
                if total_declared > rec.teaching_days:
                    rec.teaching_days = total_declared
                    rec.save()

            messages.success(
                request,
                f'Official teaching day on {day.date.strftime("%d %b %Y")} registered successfully.'
            )
            return redirect('attendance:manage_teaching_days')
        else:
            messages.error(request, 'Please correct the errors in the teaching day form.')

    context = {
        'teaching_days': teaching_days,
        'total_count': teaching_days.count(),
        'form': form,
        'active_section': 'teaching_days',
    }
    return render(request, 'attendance/teaching_days.html', context)


@login_required
@role_required(User.Role.HOD)
def delete_teaching_day(request, pk):
    """
    Deletes an official teaching day entry.
    """
    teaching_day = get_object_or_404(TeachingDay, pk=pk)
    if request.method == 'POST':
        date_display = teaching_day.date.strftime("%d %b %Y")
        teaching_day.delete()
        messages.success(request, f'Teaching day on {date_display} removed.')
    return redirect('attendance:manage_teaching_days')


# ---------------------------------------------------------------------------
# 4. Generate Red List of Students Below 75%
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD, User.Role.CLASS_TEACHER, User.Role.MENTOR)
def red_list(request):
    """
    Generates the official institutional Red List of students whose
    cumulative attendance percentage is strictly below the mandatory 75% threshold.
    
    Formula: Attendance Percentage = (Present Days / Teaching Days) * 100
    Computes required deficit days to regain 75% standing.
    """
    records = AttendanceRecord.objects.select_related(
        'student__user', 'student__department', 'student__mentor', 'student__class_teacher'
    )

    # Scoping for mentors / class teachers
    if request.user.role == User.Role.MENTOR:
        records = records.filter(student__mentor=request.user)
    elif request.user.role == User.Role.CLASS_TEACHER:
        records = records.filter(student__class_teacher=request.user)

    section_filter = request.GET.get('section', '').strip()
    if section_filter:
        records = records.filter(student__section=section_filter)

    search_query = request.GET.get('q', '').strip()
    if search_query:
        records = records.filter(
            Q(student__roll_number__icontains=search_query) |
            Q(student__user__first_name__icontains=search_query) |
            Q(student__user__last_name__icontains=search_query)
        )

    # Filter strictly students below 75%
    all_records = list(records.order_by('student__roll_number'))
    red_list_students = [r for r in all_records if r.is_low_attendance]

    # Sort by lowest percentage first to highlight most critical cases
    red_list_students.sort(key=lambda r: r.percentage)

    sections = StudentProfile.objects.values_list('section', flat=True).distinct().order_by('section')

    context = {
        'red_list_students': red_list_students,
        'total_red_count': len(red_list_students),
        'total_evaluated': len(all_records),
        'section_filter': section_filter,
        'search_query': search_query,
        'sections': sections,
        'active_section': 'red_list',
    }
    return render(request, 'attendance/red_list.html', context)


# ---------------------------------------------------------------------------
# 5. Periodic Attendance Reports (Monthly, 3-Month, 6-Month)
# ---------------------------------------------------------------------------

@login_required
@role_required(User.Role.HOD, User.Role.CLASS_TEACHER)
def attendance_reports(request):
    """
    Generates comprehensive periodic attendance reports:
    - Monthly Report (Last 30 days / Current month)
    - 3-Month Report (Quarterly / Mid-term)
    - 6-Month Report (Semester-long)
    - Custom range support
    
    Formula: Attendance Percentage = (Present Days in Period / Teaching Days in Period) * 100
    Identifies students falling below 75% in the selected period.
    """
    form = AttendanceReportFilterForm(request.GET or None)

    period = request.GET.get('period', '1_MONTH')
    today = datetime.date.today()

    if period == '1_MONTH':
        start_date = today - datetime.timedelta(days=30)
        end_date = today
        period_title = 'Monthly Attendance Report (Past 30 Days)'
    elif period == '3_MONTH':
        start_date = today - datetime.timedelta(days=90)
        end_date = today
        period_title = '3-Month Attendance Report (Quarterly / Mid-Term)'
    elif period == '6_MONTH':
        start_date = today - datetime.timedelta(days=180)
        end_date = today
        period_title = '6-Month Attendance Report (Full Semester)'
    elif period == 'CUSTOM':
        try:
            start_date = datetime.datetime.strptime(request.GET.get('start_date', ''), '%Y-%m-%d').date()
            end_date = datetime.datetime.strptime(request.GET.get('end_date', ''), '%Y-%m-%d').date()
        except ValueError:
            start_date = today - datetime.timedelta(days=30)
            end_date = today
        period_title = f'Custom Range Report ({start_date.strftime("%d %b %Y")} to {end_date.strftime("%d %b %Y")})'
    else:
        start_date = today - datetime.timedelta(days=30)
        end_date = today
        period_title = 'Monthly Attendance Report'

    section_filter = request.GET.get('section', '').strip()
    batch_filter = request.GET.get('batch', '').strip()

    students = StudentProfile.objects.select_related('user', 'department', 'attendance_record')
    if section_filter:
        students = students.filter(section=section_filter)
    if batch_filter:
        students = students.filter(batch=batch_filter)
    students = students.order_by('roll_number')

    # Count declared teaching days in this period
    period_teaching_days = TeachingDay.objects.filter(
        date__gte=start_date, date__lte=end_date
    ).count()

    # Pre-fetch daily attendances in this window
    daily_attendances = DailyAttendance.objects.filter(
        date__gte=start_date, date__lte=end_date, student__in=students
    )
    present_counts_by_student = {}
    for att in daily_attendances:
        if att.status in [DailyAttendance.Status.PRESENT, DailyAttendance.Status.HALF_DAY]:
            present_counts_by_student[att.student_id] = present_counts_by_student.get(att.student_id, 0) + 1

    report_rows = []
    red_list_count_in_period = 0

    for st in students:
        rec = getattr(st, 'attendance_record', None)

        # If period teaching days are tracked via TeachingDay
        if period_teaching_days > 0:
            t_days = period_teaching_days
            p_days = present_counts_by_student.get(st.id, 0)
            pct = round((p_days / t_days) * 100.0, 1) if t_days > 0 else 100.0
        else:
            # Fallback to cumulative record
            t_days = rec.teaching_days if rec else 100
            p_days = rec.present_days if rec else 85
            pct = rec.percentage if rec else 85.0

        is_low = pct < 75.0
        if is_low:
            red_list_count_in_period += 1

        report_rows.append({
            'student': st,
            'present_days': p_days,
            'teaching_days': t_days,
            'percentage': pct,
            'is_low_attendance': is_low,
        })

    avg_pct = round(
        sum(r['percentage'] for r in report_rows) / len(report_rows), 1
    ) if report_rows else 0.0

    context = {
        'form': form,
        'period': period,
        'period_title': period_title,
        'start_date': start_date,
        'end_date': end_date,
        'report_rows': report_rows,
        'total_evaluated': len(report_rows),
        'red_list_count': red_list_count_in_period,
        'avg_percentage': avg_pct,
        'active_section': 'attendance_reports',
    }
    return render(request, 'attendance/reports.html', context)


# ---------------------------------------------------------------------------
# 6. Student Attendance History & Details
# ---------------------------------------------------------------------------

@login_required
def student_attendance_detail(request, pk):
    """
    Detailed attendance history for an individual student.
    Shows cumulative standing and calendar log of all daily attendances.
    """
    student_profile = get_object_or_404(
        StudentProfile.objects.select_related('user', 'department', 'attendance_record'),
        pk=pk
    )

    # Permission check: Student can view own; faculty can view assigned or HOD can view all
    is_authorized = False
    if request.user.role == User.Role.STUDENT and student_profile.user == request.user:
        is_authorized = True
    elif request.user.role == User.Role.HOD:
        is_authorized = True
    elif request.user.role in [User.Role.MENTOR, User.Role.CLASS_TEACHER] and (
        student_profile.mentor == request.user or student_profile.class_teacher == request.user
    ):
        is_authorized = True

    if not is_authorized:
        raise PermissionDenied("You do not have permission to view attendance history for this student.")

    attendance_logs = student_profile.daily_attendances.select_related('recorded_by').order_by('-date')
    record = getattr(student_profile, 'attendance_record', None)

    context = {
        'student': student_profile,
        'record': record,
        'attendance_logs': attendance_logs,
        'total_logs': attendance_logs.count(),
        'active_section': 'attendance',
    }
    return render(request, 'attendance/student_detail.html', context)
