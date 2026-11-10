"""
attendance/utils.py
===================
Utility functions for parsing attendance import spreadsheets (.csv and .xlsx)
and generating downloadable sample templates.
"""

import csv
import io
import os
import zipfile
import xml.etree.ElementTree as ET


def parse_attendance_file(file_obj, default_teaching_days=100):
    """
    Parses an uploaded CSV or Excel (.xlsx) file into structured attendance data rows.

    Parameters:
        file_obj: UploadedFile or file-like object.
        default_teaching_days (int): Fallback teaching days if column is missing or blank.

    Returns:
        tuple (parsed_rows, parse_errors)
        - parsed_rows: list of dicts:
            {
                'row_num': int,
                'roll_number': str,
                'teaching_days': int,
                'present_days': int,
                'student_name': str,
                'section': str,
            }
        - parse_errors: list of error message strings for skipped/invalid rows.
    """
    filename = getattr(file_obj, 'name', '')
    ext = os.path.splitext(filename)[1].lower()

    raw_rows = []
    parse_errors = []

    # Reset cursor
    if hasattr(file_obj, 'seek'):
        file_obj.seek(0)

    try:
        if ext == '.csv' or not ext:
            # Parse CSV
            content = file_obj.read()
            if isinstance(content, bytes):
                # Try UTF-8-sig (handles BOM from Excel), then UTF-8, then Latin-1
                for encoding in ['utf-8-sig', 'utf-8', 'latin-1']:
                    try:
                        decoded = content.decode(encoding)
                        break
                    except UnicodeDecodeError:
                        continue
                else:
                    decoded = content.decode('utf-8', errors='replace')
            else:
                decoded = content

            reader = csv.reader(io.StringIO(decoded))
            raw_rows = [list(r) for r in reader]

        elif ext == '.xlsx':
            # Parse Excel OpenXML (.xlsx) without third-party dependencies
            with zipfile.ZipFile(file_obj) as z:
                # 1. Read shared strings
                shared_strings = []
                if 'xl/sharedStrings.xml' in z.namelist():
                    root = ET.fromstring(z.read('xl/sharedStrings.xml'))
                    for si in root.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}si'):
                        text_parts = [
                            t.text for t in si.iter('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t')
                            if t.text
                        ]
                        shared_strings.append(''.join(text_parts))

                # 2. Locate first worksheet
                sheet_target = None
                for name in z.namelist():
                    if name.startswith('xl/worksheets/sheet') and name.endswith('.xml'):
                        sheet_target = name
                        break

                if not sheet_target:
                    return [], ["Invalid Excel file: No worksheet found inside workbook."]

                sheet_root = ET.fromstring(z.read(sheet_target))
                for r in sheet_root.iter('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}row'):
                    row_data = []
                    for c in r.findall('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c'):
                        cell_type = c.get('t')
                        v = c.find('{http://schemas.openxmlformats.org/spreadsheetml/2006/main}v')
                        val = v.text if v is not None and v.text is not None else ''

                        if cell_type == 's' and val.isdigit() and int(val) < len(shared_strings):
                            val = shared_strings[int(val)]
                        elif cell_type == 'inlineStr':
                            t_elem = c.find('.//{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t')
                            if t_elem is not None and t_elem.text:
                                val = t_elem.text

                        row_data.append(val.strip() if isinstance(val, str) else str(val))

                    if any(row_data):
                        raw_rows.append(row_data)
        else:
            return [], [f"Unsupported file format '{ext}'. Please upload a .csv or .xlsx file."]

    except Exception as e:
        return [], [f"Failed to read file: {str(e)}"]

    # Filter out empty rows
    cleaned_rows = []
    for r in raw_rows:
        stripped = [str(cell).strip() for cell in r]
        if any(stripped):
            cleaned_rows.append(stripped)

    if not cleaned_rows:
        return [], ["Uploaded file is empty."]

    # Locate Header Row
    header_idx = -1
    for idx, r in enumerate(cleaned_rows[:10]):
        row_lower = [c.lower() for c in r]
        if any('roll' in c for c in row_lower):
            header_idx = idx
            break

    roll_col = -1
    teaching_col = -1
    present_col = -1
    name_col = -1
    section_col = -1

    if header_idx != -1:
        headers = [c.lower() for c in cleaned_rows[header_idx]]
        for i, h in enumerate(headers):
            if 'roll' in h:
                roll_col = i
            elif 'present' in h or 'attend' in h:
                # distinguish between attended and teaching/total
                if 'total' not in h and 'teach' not in h:
                    present_col = i
            elif 'teach' in h or 'total' in h:
                teaching_col = i
            elif 'name' in h and 'roll' not in h:
                name_col = i
            elif 'sec' in h:
                section_col = i

        data_rows = cleaned_rows[header_idx + 1:]
    else:
        # Fallback if no header row found
        data_rows = cleaned_rows
        roll_col = 0
        if len(data_rows[0]) >= 3:
            teaching_col = 1
            present_col = 2
        elif len(data_rows[0]) == 2:
            present_col = 1

    if roll_col == -1:
        return [], ["Could not identify 'Roll Number' column in the uploaded spreadsheet."]

    parsed_rows = []
    for row_num, row in enumerate(data_rows, start=header_idx + 2 if header_idx != -1 else 1):
        if not row or roll_col >= len(row):
            continue

        raw_roll = str(row[roll_col]).strip()
        if not raw_roll or raw_roll.lower() in ['roll', 'roll no', 'roll no.', 'roll number']:
            continue

        # Clean Excel float artifacts like '263101.0'
        if raw_roll.endswith('.0'):
            raw_roll = raw_roll[:-2]

        # Extract student name & section if present
        student_name = str(row[name_col]).strip() if name_col != -1 and name_col < len(row) else ''
        section = str(row[section_col]).strip() if section_col != -1 and section_col < len(row) else ''

        # Extract teaching days
        teaching_days = default_teaching_days or 100
        if teaching_col != -1 and teaching_col < len(row):
            t_str = str(row[teaching_col]).strip()
            if t_str:
                try:
                    teaching_days = int(float(t_str))
                except ValueError:
                    parse_errors.append(f"Row {row_num} (Roll {raw_roll}): Invalid Teaching Days '{t_str}'.")
                    continue

        # Extract present days
        if present_col != -1 and present_col < len(row):
            p_str = str(row[present_col]).strip()
            if not p_str:
                parse_errors.append(f"Row {row_num} (Roll {raw_roll}): Missing Present Days.")
                continue
            try:
                present_days = int(float(p_str))
            except ValueError:
                parse_errors.append(f"Row {row_num} (Roll {raw_roll}): Invalid Present Days '{p_str}'.")
                continue
        else:
            parse_errors.append(f"Row {row_num} (Roll {raw_roll}): Could not locate Present Days column.")
            continue

        # Sanity validation
        if teaching_days < 1:
            parse_errors.append(f"Row {row_num} (Roll {raw_roll}): Teaching Days must be at least 1.")
            continue
        if present_days < 0:
            parse_errors.append(f"Row {row_num} (Roll {raw_roll}): Present Days cannot be negative.")
            continue
        if present_days > teaching_days:
            parse_errors.append(
                f"Row {row_num} (Roll {raw_roll}): Present Days ({present_days}) cannot exceed Teaching Days ({teaching_days})."
            )
            continue

        parsed_rows.append({
            'row_num': row_num,
            'roll_number': raw_roll,
            'teaching_days': teaching_days,
            'present_days': present_days,
            'student_name': student_name,
            'section': section,
        })

    return parsed_rows, parse_errors

