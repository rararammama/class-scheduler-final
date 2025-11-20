# filename: services.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch, cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from typing import List, Dict, Optional, Tuple
import os
from datetime import datetime
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import select, and_, or_

import models
import schemas
import crud
from db import get_db

class PDFService:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Setup custom styles for the PDF"""
        self.styles.add(ParagraphStyle(
            name='SchoolTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            spaceAfter=12,
            alignment=1  # Center
        ))
        
        self.styles.add(ParagraphStyle(
            name='SectionTitle',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceAfter=6
        ))
    
    def _get_all_schedules_detailed(self, db: Session, academic_year_id: int) -> List:
        """Get all schedules with proper joins to ensure all data is loaded"""
        stmt = select(models.Schedule).join(models.AcademicYear).where(
            models.Schedule.academic_year_id == academic_year_id
        ).options(
            joinedload(models.Schedule.section).joinedload(models.Section.level),
            joinedload(models.Schedule.subject).joinedload(models.Subject.semester),
            joinedload(models.Schedule.teacher),
            joinedload(models.Schedule.academic_year)
        )
        
        return db.execute(stmt).scalars().all()
    
    def _organize_schedules_by_section_and_time(self, schedules: List) -> Dict:
        """Organize schedules by section and time slot for better PDF display"""
        organized = {}
        
        for schedule in schedules:
            section_key = f"{schedule.section.level.name}-{schedule.section.name}"
            if section_key not in organized:
                organized[section_key] = {
                    'section': schedule.section,
                    'schedules': {}
                }
            
            day = schedule.day
            time_slot = f"{schedule.time_start.strftime('%H:%M')}-{schedule.time_end.strftime('%H:%M')}"
            
            if day not in organized[section_key]['schedules']:
                organized[section_key]['schedules'][day] = []
            
            organized[section_key]['schedules'][day].append({
                'time_slot': time_slot,
                'subject': schedule.subject.name,
                'teacher': schedule.teacher.name,
                'time_start': schedule.time_start,
                'time_end': schedule.time_end
            })
        
        return organized
    
    def generate_schedule_pdf(self, db: Session, schedule_filter: schemas.ScheduleFilter, 
                            school_name: str = "DWCB High School") -> str:
        """Generate PDF for schedules based on filter"""
        
        # Get schedules using detailed query
        schedules = self._get_all_schedules_detailed(db, schedule_filter.academic_year_id)
        
        # Apply filters
        if schedule_filter.section_id:
            schedules = [s for s in schedules if s.section_id == schedule_filter.section_id]
        if schedule_filter.teacher_id:
            schedules = [s for s in schedules if s.teacher_id == schedule_filter.teacher_id]
        if schedule_filter.subject_id:
            schedules = [s for s in schedules if s.subject_id == schedule_filter.subject_id]
        
        if not schedules:
            print("❌ No schedules found for the given filter")
            return None
        
        # Create PDF filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"schedule_export_{timestamp}.pdf"
        
        # Create PDF document
        doc = SimpleDocTemplate(filename, pagesize=A4)
        elements = []
        
        # Add school branding
        title_style = self.styles['SchoolTitle']
        elements.append(Paragraph(school_name, title_style))
        elements.append(Paragraph("Class Schedule", self.styles['Heading2']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Organize schedules by section
        organized_schedules = self._organize_schedules_by_section_and_time(schedules)
        
        # Create table for each section
        for section_key, section_data in organized_schedules.items():
            section = section_data['section']
            elements.append(Paragraph(f"{section.level.name} - {section.name}", self.styles['SectionTitle']))
            
            # Prepare table data - organize by day and time
            days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
            table_data = [['Time'] + days]
            
            # Get all unique time slots for this section
            all_time_slots = set()
            for day_schedules in section_data['schedules'].values():
                for schedule in day_schedules:
                    all_time_slots.add(schedule['time_slot'])
            
            # Sort time slots
            sorted_time_slots = sorted(all_time_slots, key=lambda x: x.split('-')[0])
            
            # Build table rows
            for time_slot in sorted_time_slots:
                row = [time_slot]
                for day in days:
                    day_schedules = section_data['schedules'].get(day, [])
                    subject_for_slot = ""
                    for schedule in day_schedules:
                        if schedule['time_slot'] == time_slot:
                            subject_for_slot = f"{schedule['subject']}\n({schedule['teacher']})"
                            break
                    row.append(subject_for_slot)
                table_data.append(row)
            
            # Create table
            table = Table(table_data, colWidths=[1.2*inch] + [1.5*inch] * len(days))
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C3E50')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 9),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ECF0F1')),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 8),
                ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#BDC3C7')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ]))
            
            elements.append(table)
            elements.append(Spacer(1, 0.3*inch))
        
        # Build PDF
        doc.build(elements)
        print(f"✅ PDF generated: {filename}")
        return filename
    
    def generate_teacher_schedule_pdf(self, db: Session, teacher_id: int, 
                                    academic_year_id: int, school_name: str = "DWCB High School") -> str:
        """Generate PDF for a specific teacher's schedule"""
        
        # Get teacher schedules using detailed query
        all_schedules = self._get_all_schedules_detailed(db, academic_year_id)
        schedules = [s for s in all_schedules if s.teacher_id == teacher_id]
        
        if not schedules:
            print(f"❌ No schedules found for teacher {teacher_id}")
            return None
        
        # Get teacher info
        teacher = crud.get_teacher(db, teacher_id)
        if not teacher:
            print(f"❌ Teacher {teacher_id} not found")
            return None
        
        # Create PDF filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"teacher_schedule_{teacher_id}_{timestamp}.pdf"
        
        # Create PDF document
        doc = SimpleDocTemplate(filename, pagesize=A4)
        elements = []
        
        # Add header
        elements.append(Paragraph(school_name, self.styles['SchoolTitle']))
        elements.append(Paragraph("Teacher Schedule", self.styles['Heading2']))
        elements.append(Paragraph(f"Teacher: {teacher.name}", self.styles['Normal']))
        elements.append(Paragraph(f"Email: {teacher.email}", self.styles['Normal']))
        elements.append(Spacer(1, 0.2*inch))
        
        # Organize by day and time
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        organized = {day: [] for day in days}
        
        for schedule in schedules:
            organized[schedule.day].append({
                'time_start': schedule.time_start,
                'time_end': schedule.time_end,
                'subject': schedule.subject.name,
                'section': f"{schedule.section.level.name}-{schedule.section.name}",
                'is_shs': crud.is_shs_level(db, schedule.section.level_id)
            })
        
        # Sort each day by time
        for day in days:
            organized[day].sort(key=lambda x: x['time_start'])
        
        # Prepare table data
        table_data = [['Day', 'Time', 'Subject', 'Section', 'Level']]
        
        for day in days:
            day_schedules = organized[day]
            if not day_schedules:
                table_data.append([day, '', '', '', ''])
                continue
            
            for i, schedule in enumerate(day_schedules):
                time_str = f"{schedule['time_start'].strftime('%H:%M')} - {schedule['time_end'].strftime('%H:%M')}"
                level_type = "SHS" if schedule['is_shs'] else "JHS"
                if i == 0:
                    table_data.append([day, time_str, schedule['subject'], schedule['section'], level_type])
                else:
                    table_data.append(['', time_str, schedule['subject'], schedule['section'], level_type])
        
        # Create table
        table = Table(table_data, colWidths=[1*inch, 1.5*inch, 2*inch, 1.5*inch, 0.8*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C3E50')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.HexColor('#ECF0F1')),
            ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#BDC3C7')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('SPAN', (0, 1), (0, len([s for s in organized['Monday']]))),
        ]))
        
        elements.append(table)
        
        # Build PDF
        doc.build(elements)
        print(f"✅ Teacher PDF generated: {filename}")
        return filename

class EmailService:
    def __init__(self, smtp_server: str, smtp_port: int, username: str, password: str):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
    
    def send_teacher_schedules(self, db: Session, email_content: schemas.EmailContent, 
                             academic_year_id: int) -> bool:
        """Send schedule PDFs to teachers via email"""
        
        pdf_service = PDFService()
        success_count = 0
        
        for teacher_id in email_content.teacher_ids:
            try:
                # Generate PDF for teacher
                pdf_filename = pdf_service.generate_teacher_schedule_pdf(
                    db, teacher_id, academic_year_id
                )
                
                if not pdf_filename:
                    print(f"⚠️ No schedule found for teacher {teacher_id}")
                    continue
                
                # Get teacher email
                teacher = crud.get_teacher(db, teacher_id)
                if not teacher or not teacher.email:
                    print(f"⚠️ No email found for teacher {teacher_id}")
                    continue
                
                # Create email
                msg = MIMEMultipart()
                msg['From'] = self.username
                msg['To'] = teacher.email
                msg['Subject'] = email_content.subject
                
                # Add email body
                body = email_content.body.replace("{teacher_name}", teacher.name)
                msg.attach(MIMEText(body, 'plain'))
                
                # Attach PDF
                with open(pdf_filename, "rb") as f:
                    attach = MIMEApplication(f.read(), _subtype="pdf")
                    attach.add_header('Content-Disposition', 'attachment', 
                                    filename=f"schedule_{teacher.name.replace(' ', '_')}.pdf")
                    msg.attach(attach)
                
                # Send email
                with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                    server.starttls()
                    server.login(self.username, self.password)
                    server.send_message(msg)
                
                print(f"✅ Email sent to {teacher.email}")
                success_count += 1
                
                # Clean up PDF file
                os.remove(pdf_filename)
                
            except Exception as e:
                print(f"❌ Failed to send email to teacher {teacher_id}: {str(e)}")
                continue
        
        return success_count > 0

class MasterSchedulePDFService:
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
        self.colors = {
            'header': colors.HexColor('#0b6fb1'),
            'border': colors.HexColor('#e1e4ea'),
            'light_bg': colors.HexColor('#f8f9fa'),
            'break_bg': colors.HexColor('#ffeb99'),
            'break_text': colors.HexColor('#5b4b00'),
        }
    
    def _setup_custom_styles(self):
        """Setup compact custom styles for PDF"""
        # School title style
        self.styles.add(ParagraphStyle(
            name='SchoolTitle',
            parent=self.styles['Heading1'],
            fontSize=16,
            spaceAfter=4,
            alignment=1,
            textColor=colors.HexColor('#0b6fb1'),
            fontName='Helvetica-Bold'
        ))
        
        # School subtitle style
        self.styles.add(ParagraphStyle(
            name='SchoolSub',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceAfter=8,
            alignment=1,
            textColor=colors.HexColor('#666b75'),
            fontName='Helvetica'
        ))
        
        # Program title style
        self.styles.add(ParagraphStyle(
            name='ProgramTitle',
            parent=self.styles['Heading2'],
            fontSize=12,
            spaceAfter=6,
            alignment=1,
            textColor=colors.black,
            fontName='Helvetica-Bold'
        ))
        
        # Meta info style
        self.styles.add(ParagraphStyle(
            name='MetaInfo',
            parent=self.styles['Normal'],
            fontSize=9,
            spaceAfter=12,
            alignment=1,
            textColor=colors.HexColor('#666b75'),
            fontName='Helvetica'
        ))

    def _create_compact_time_slots(self) -> List[Dict]:
        """Define compact time slots that fit on PDF pages"""
        return [
            {"start": "07:30", "end": "08:30", "label": "7:30-8:30"},
            {"start": "08:30", "end": "09:30", "label": "8:30-9:30"},
            {"start": "09:30", "end": "10:30", "label": "9:30-10:30"},
            {"start": "10:30", "end": "11:00", "label": "BREAK", "break": True},
            {"start": "11:00", "end": "12:00", "label": "11:00-12:00"},
            {"start": "12:00", "end": "13:00", "label": "LUNCH", "lunch": True},
            {"start": "13:00", "end": "14:00", "label": "1:00-2:00"},
            {"start": "14:00", "end": "15:00", "label": "2:00-3:00"},
            {"start": "15:00", "end": "16:00", "label": "3:00-4:00"},
        ]

    def _abbreviate_subject(self, subject_name: str) -> str:
        """Create compact subject abbreviation"""
        if not subject_name:
            return "N/A"
        # Take first 3 words or first 15 characters
        words = subject_name.split()
        if len(words) >= 3:
            return ' '.join(words[:3])
        return subject_name[:15]

    def _abbreviate_teacher(self, teacher_name: str) -> str:
        """Create compact teacher name abbreviation"""
        if not teacher_name:
            return "N/A"
        # Use last name only
        parts = teacher_name.split()
        return parts[-1] if parts else teacher_name[:8]

    def _abbreviate_section(self, section_name: str) -> str:
        """Create compact section abbreviation"""
        if not section_name:
            return "N/A"
        # Remove spaces and take first 8 chars
        return section_name.replace(' ', '')[:8]

    def _organize_schedules_compact(self, db: Session, schedules: List, time_slots: List) -> Dict:
        """Organize schedules into compact timetable format"""
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        
        organized_data = {day: {} for day in days}
        
        for slot in time_slots:
            time_label = slot['label']
            
            for day in days:
                organized_data[day][time_label] = []
                
                # Find schedules for this time slot and day
                for schedule in schedules:
                    if schedule.day != day:
                        continue
                        
                    schedule_start = schedule.time_start.strftime('%H:%M')
                    schedule_end = schedule.time_end.strftime('%H:%M')
                    
                    # Exact time matching
                    if schedule_start == slot['start'] and schedule_end == slot['end']:
                        section_abbr = self._abbreviate_section(f"{schedule.section.level.name}-{schedule.section.name}")
                        subject_abbr = self._abbreviate_subject(schedule.subject.name if schedule.subject.name else "N/A")
                        teacher_abbr = self._abbreviate_teacher(schedule.teacher.name if schedule.teacher.name else "N/A")
                        
                        organized_data[day][time_label].append({
                            'section': section_abbr,
                            'subject': subject_abbr,
                            'teacher': teacher_abbr,
                            'is_shs': crud.is_shs_level(db, schedule.section.level_id),
                        })
        
        return organized_data

    def _create_compact_timetable(self, organized_data: Dict, time_slots: List) -> Table:
        """Create a compact timetable table that fits on PDF pages"""
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        day_abbr = ['MON', 'TUE', 'WED', 'THU', 'FRI']
        
        # Table data with header
        table_data = []
        
        # Header row with abbreviated day names
        header_row = ['TIME'] + day_abbr
        table_data.append(header_row)
        
        # Add time slot rows
        for slot in time_slots:
            time_label = slot['label']
            row = [time_label]
            
            for day in days:
                day_entries = organized_data[day].get(time_label, [])
                
                if slot.get('break') or slot.get('lunch'):
                    # Very compact break/lunch text
                    break_text = 'BRK' if slot.get('break') else 'LUN'
                    cell_content = break_text
                elif day_entries:
                    # Create ultra-compact content
                    cell_content = []
                    for entry in day_entries:
                        # Combine subject and teacher in one line
                        compact_entry = f"{entry['subject']} ({entry['teacher']})"
                        cell_content.append(compact_entry[:20])  # Limit length
                    cell_content = '\n'.join(cell_content)
                else:
                    # Empty cell
                    cell_content = "—"
                
                row.append(cell_content)
            
            table_data.append(row)
        
        # Compact column widths - calculated to fit letter size
        time_col_width = 0.6 * inch    # Narrow time column
        day_col_width = 1.1 * inch     # Narrow day columns
        col_widths = [time_col_width] + [day_col_width] * len(days)
        
        # Compact row heights
        row_heights = [0.4 * inch] + [0.5 * inch] * (len(table_data) - 1)
        
        table = Table(table_data, colWidths=col_widths, rowHeights=row_heights, repeatRows=1)
        
        # Ultra-compact table styling
        table_style = TableStyle([
            # Header row
            ('BACKGROUND', (0, 0), (-1, 0), colors.white),
            ('TEXTCOLOR', (0, 0), (-1, 0), self.colors['header']),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),  # Smaller font
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('BOTTOMBORDER', (0, 0), (-1, 0), 1, self.colors['border']),
            
            # Time column
            ('BACKGROUND', (0, 1), (0, -1), self.colors['light_bg']),
            ('FONTNAME', (0, 1), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 1), (0, -1), 8),
            ('ALIGN', (0, 1), (0, -1), 'CENTER'),
            ('RIGHTPADDING', (0, 1), (0, -1), 3),
            
            # Content cells
            ('BACKGROUND', (1, 1), (-1, -1), colors.white),
            ('FONTSIZE', (1, 1), (-1, -1), 7),  # Very small font
            ('FONTNAME', (1, 1), (-1, -1), 'Helvetica'),
            ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
            ('LEFTPADDING', (1, 1), (-1, -1), 4),
            ('RIGHTPADDING', (1, 1), (-1, -1), 4),
            ('TOPPADDING', (1, 1), (-1, -1), 3),
            ('BOTTOMPADDING', (1, 1), (-1, -1), 3),
            
            # Grid and borders
            ('GRID', (0, 0), (-1, -1), 0.5, self.colors['border']),
            ('LINEBELOW', (0, 0), (-1, 0), 1, self.colors['border']),
        ])
        
        # Special styling for break and lunch rows
        for i, slot in enumerate(time_slots, 1):
            if slot.get('break') or slot.get('lunch'):
                table_style.add('BACKGROUND', (1, i), (-1, i), self.colors['break_bg'])
                table_style.add('TEXTCOLOR', (1, i), (-1, i), self.colors['break_text'])
                table_style.add('FONTNAME', (1, i), (-1, i), 'Helvetica-Bold')
                table_style.add('FONTSIZE', (1, i), (-1, i), 8)
        
        table.setStyle(table_style)
        return table

    def _get_all_schedules_detailed(self, db: Session, academic_year_id: int) -> List:
        """Get all schedules with proper joins"""
        try:
            stmt = select(models.Schedule).join(models.AcademicYear).where(
                models.Schedule.academic_year_id == academic_year_id
            ).options(
                joinedload(models.Schedule.section).joinedload(models.Section.level),
                joinedload(models.Schedule.subject).joinedload(models.Subject.semester),
                joinedload(models.Schedule.teacher),
                joinedload(models.Schedule.academic_year)
            )
            
            return db.execute(stmt).scalars().all()
        except Exception as e:
            print(f"❌ Error fetching schedules: {e}")
            return []

    def _create_page_header(self, academic_year, semester_id=None, school_name="DIVINE WORD COLLEGE OF BANGUED"):
        """Create compact page header"""
        header_elements = []
        
        header_elements.append(Paragraph(school_name, self.styles['SchoolTitle']))
        
        year_range = f"{academic_year.start_date.year} – {academic_year.end_date.year}" if academic_year else "2025 – 2026"
        semester_text = f" — Semester {semester_id}" if semester_id else " — First Semester"
        program_title = f"Master Schedule {year_range}{semester_text}"
        header_elements.append(Paragraph(program_title, self.styles['SchoolSub']))
        
        return header_elements

    def generate_master_schedule_pdf(self, db: Session, academic_year_id: int, 
                                   semester_id: Optional[int] = None,
                                   school_name: str = "DIVINE WORD COLLEGE OF BANGUED") -> str:
        """Generate compact master schedule PDF"""
        
        print(f"🔍 Generating compact master schedule PDF for academic year: {academic_year_id}, semester: {semester_id}")
        
        try:
            # Get all schedules using detailed query
            all_schedules = self._get_all_schedules_detailed(db, academic_year_id)
            
            if not all_schedules:
                print("❌ No schedules found for academic year:", academic_year_id)
                return None
            
            print(f"✅ Found {len(all_schedules)} total schedules")
            
            # Apply semester filtering for SHS schedules
            filtered_schedules = []
            for schedule in all_schedules:
                if crud.is_shs_level(db, schedule.section.level_id):
                    # Apply semester filter for SHS
                    if semester_id is None or schedule.subject.semester_id == semester_id:
                        filtered_schedules.append(schedule)
                else:
                    # JHS schedules always included (no semester filtering)
                    filtered_schedules.append(schedule)
            
            print(f"📊 Filtered schedules: {len(filtered_schedules)}")
            
            if not filtered_schedules:
                print("❌ No schedules match the filter criteria")
                return None
            
            # Get academic year info
            academic_year = crud.get_academic_year(db, academic_year_id)
            if not academic_year:
                print(f"❌ Academic year {academic_year_id} not found")
                return None
            
            # Create PDF filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            semester_suffix = f"_sem{semester_id}" if semester_id else ""
            year_range = f"{academic_year.start_date.year}-{academic_year.end_date.year}" if academic_year else "2025-2026"
            filename = f"master_schedule_{year_range}{semester_suffix}_{timestamp}.pdf"
            
            # Create PDF document with compact margins
            doc = SimpleDocTemplate(
                filename, 
                pagesize=letter,
                topMargin=0.8*inch,      # Reduced top margin
                bottomMargin=0.5*inch,   # Reduced bottom margin  
                leftMargin=0.4*inch,     # Reduced left margin
                rightMargin=0.4*inch     # Reduced right margin
            )
            
            elements = []
            
            # Add compact header
            header_elements = self._create_page_header(academic_year, semester_id, school_name)
            elements.extend(header_elements)
            
            # Add compact summary information
            summary_text = f"Total Classes: {len(filtered_schedules)} • Generated: {datetime.now().strftime('%m/%d/%Y %I:%M %p')}"
            elements.append(Paragraph(summary_text, self.styles['MetaInfo']))
            elements.append(Spacer(1, 0.1*inch))  # Reduced spacing
            
            # Create compact timetable
            time_slots = self._create_compact_time_slots()
            organized_data = self._organize_schedules_compact(db, filtered_schedules, time_slots)
            timetable_table = self._create_compact_timetable(organized_data, time_slots)
            
            elements.append(timetable_table)
            
            # Add compact footer
            elements.append(Spacer(1, 0.1*inch))
            footer_text = "High School Department • Master Schedule"
            elements.append(Paragraph(footer_text, self.styles['MetaInfo']))
            
            # Build PDF
            doc.build(elements)
            
            print(f"✅ Compact master schedule PDF generated: {filename}")
            return filename
            
        except Exception as e:
            print(f"❌ Error generating PDF: {str(e)}")
            import traceback
            traceback.print_exc()
            return None