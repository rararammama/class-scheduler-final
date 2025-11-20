# filename: homeroom_manager.py
from sqlalchemy.orm import Session
from sqlalchemy import text
from typing import Optional, Dict, List
from datetime import time, timedelta
import schemas

class HomeroomManager:
    def __init__(self, db: Session):
        self.db = db
        self.homeroom_core_subject_id = self._get_homeroom_core_subject()
    
    def _get_homeroom_core_subject(self) -> int:
        """Get or create the main homeroom core subject"""
        # Check if homeroom core subject exists
        result = self.db.execute(
            text("SELECT id FROM core_subjects WHERE name = 'Homeroom'")
        )
        existing = result.scalar_one_or_none()
        
        if not existing:
            # Create homeroom core subject
            result = self.db.execute(
                text("INSERT INTO core_subjects (name) VALUES ('Homeroom') RETURNING id")
            )
            existing = result.scalar_one()
            self.db.commit()
            print("🏠 Created Homeroom core subject")
        
        return existing

    def get_or_create_homeroom_subject(self, level_id: int, strand_id: Optional[int] = None) -> int:
        """
        Smart function that creates homeroom subjects on-demand
        when they're actually needed for scheduling
        """
        # Get level name
        level_result = self.db.execute(
            text("SELECT name FROM levels WHERE id = :level_id"),
            {"level_id": level_id}
        )
        level_name = level_result.scalar_one()
        
        # Build intelligent homeroom name
        if strand_id:
            strand_result = self.db.execute(
                text("SELECT name FROM strands WHERE id = :strand_id"),
                {"strand_id": strand_id}
            )
            strand_name = strand_result.scalar_one()
            homeroom_name = f"Homeroom - {level_name} - {strand_name}"
        else:
            homeroom_name = f"Homeroom - {level_name}"
        
        # Check if this specific homeroom already exists
        query = text("""
            SELECT id FROM subjects 
            WHERE name = :name AND level_id = :level_id AND core_subject_id = :core_id
        """)
        params = {
            "name": homeroom_name, 
            "level_id": level_id, 
            "core_id": self.homeroom_core_subject_id
        }
        
        if strand_id:
            query = text("""
                SELECT id FROM subjects 
                WHERE name = :name AND level_id = :level_id AND strand_id = :strand_id AND core_subject_id = :core_id
            """)
            params["strand_id"] = strand_id
        
        result = self.db.execute(query, params)
        existing_subject = result.scalar_one_or_none()
        
        if existing_subject:
            return existing_subject
        
        # Create new homeroom subject dynamically
        result = self.db.execute(
            text("""
                INSERT INTO subjects (name, load, level_id, strand_id, semester_id, core_subject_id)
                VALUES (:name, :load, :level_id, :strand_id, NULL, :core_id)
                RETURNING id
            """),
            {
                "name": homeroom_name,
                "load": 1,  # Default 1 unit load
                "level_id": level_id,
                "strand_id": strand_id,
                "core_id": self.homeroom_core_subject_id
            }
        )
        new_subject_id = result.scalar_one()
        self.db.commit()
        
        print(f"🏠 Created homeroom subject: {homeroom_name} (ID: {new_subject_id})")
        return new_subject_id

    def _get_homeroom_config(self, level_id: int, strand_id: Optional[int] = None, 
                           custom_config: Optional[dict] = None) -> dict:
        """
        Get homeroom configuration with intelligent defaults
        that adapt to level and strand requirements
        """
        # Start with base configuration
        config = {
            "duration_minutes": 30,
            "start_time": time(7, 30),  # 7:30 AM
            "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            "is_required": True
        }
        
        # Apply level-specific adjustments
        if level_id <= 2:  # Grades 7-8 (younger students)
            config.update({
                "duration_minutes": 45,  # Longer for attendance, announcements
                "start_time": time(7, 45)  # Later start for younger students
            })
        elif level_id >= 5:  # Grades 11-12 (older students)
            config.update({
                "duration_minutes": 25,  # Shorter, more focused
                "start_time": time(7, 30)  # Earlier start
            })
        
        # Apply strand-specific adjustments
        if strand_id == 1:  # STEM
            config.update({
                "start_time": time(7, 40),  # Slightly later
                "days": ["Monday", "Wednesday", "Friday"]  # Less frequent but focused
            })
        elif strand_id == 4:  # TVL (Technical-Vocational)
            config.update({
                "start_time": time(7, 15),  # Earlier for lab preparations
                "duration_minutes": 35
            })
        
        # Override with any custom configuration
        if custom_config:
            if 'start_time' in custom_config and isinstance(custom_config['start_time'], str):
                # Convert string time to time object
                hour, minute, second = map(int, custom_config['start_time'].split(':'))
                custom_config['start_time'] = time(hour, minute, second)
            config.update(custom_config)
        
        return config

    def _calculate_end_time(self, start_time: time, duration_minutes: int) -> time:
        """Calculate end time from start time and duration"""
        start_delta = timedelta(hours=start_time.hour, minutes=start_time.minute, seconds=start_time.second)
        end_delta = start_delta + timedelta(minutes=duration_minutes)
        
        # Convert back to time object
        total_seconds = int(end_delta.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        
        return time(hours, minutes, seconds)

    def schedule_section_homeroom(self, section_id: int, academic_year_id: int, 
                                custom_config: Optional[dict] = None) -> List[schemas.Schedule]:
        """Schedule homeroom for a section with semester awareness"""
        # Get section details
        section_result = self.db.execute(
            text("""
                SELECT s.level_id, s.strand_id, s.adviser_id, s.name as section_name,
                       l.name as level_name, st.name as strand_name, l.has_semesters
                FROM sections s
                LEFT JOIN levels l ON s.level_id = l.id
                LEFT JOIN strands st ON s.strand_id = st.id
                WHERE s.id = :section_id
            """),
            {"section_id": section_id}
        )
        section = section_result.fetchone()
        
        if not section:
            raise ValueError(f"Section {section_id} not found")
        
        level_id, strand_id, adviser_id, section_name, level_name, strand_name, has_semesters = section
        
        # Validate section has an adviser
        if not adviser_id:
            raise ValueError(f"Section {section_name} does not have an adviser assigned")
        
        # Get configuration for this section type
        config = self._get_homeroom_config(level_id, strand_id, custom_config)
        
        # Get or create homeroom subject
        homeroom_subject_id = self.get_or_create_homeroom_subject(level_id, strand_id)
        
        # Schedule homeroom sessions with semester awareness
        created_schedules = []
        
        # For SHS sections, schedule homeroom for both semesters
        # For JHS sections, schedule as normal
        if has_semesters:
            # SHS: Create homeroom for both semesters
            for semester_id in [1, 2]:
                semester_schedules = self._schedule_homeroom_for_semester(
                    section_id, academic_year_id, homeroom_subject_id, 
                    adviser_id, config, semester_id
                )
                created_schedules.extend(semester_schedules)
        else:
            # JHS: Schedule without semester consideration
            jhs_schedules = self._schedule_homeroom_for_semester(
                section_id, academic_year_id, homeroom_subject_id,
                adviser_id, config, None
            )
            created_schedules.extend(jhs_schedules)
        
        print(f"✅ Scheduled {len(created_schedules)} homeroom sessions for {section_name}")
        return created_schedules

    def _schedule_homeroom_for_semester(self, section_id: int, academic_year_id: int,
                                      homeroom_subject_id: int, adviser_id: int,
                                      config: dict, semester_id: Optional[int]) -> List[schemas.Schedule]:
        """Schedule homeroom sessions for a specific semester (or none for JHS)"""
        created_schedules = []
        
        for day in config['days']:
            end_time = self._calculate_end_time(config['start_time'], config['duration_minutes'])
            
            schedule_data = schemas.ScheduleCreate(
                academic_year_id=academic_year_id,
                section_id=section_id,
                subject_id=homeroom_subject_id,
                teacher_id=adviser_id,
                day=schemas.DayEnum(day.upper()),
                time_start=config['start_time'],
                time_end=end_time
            )
            
            try:
                from scheduler import Scheduler
                scheduler = Scheduler(self.db)
                result = scheduler.create_schedule_with_validation(schedule_data)
                
                if result.success and result.schedule:
                    created_schedules.append(result.schedule)
                else:
                    print(f"⚠️  Conflict scheduling homeroom on {day}: {result.message}")
                    
            except Exception as e:
                print(f"⚠️  Could not schedule homeroom on {day}: {e}")
        
        return created_schedules

    def bulk_schedule_homeroom(self, section_ids: List[int], academic_year_id: int,
                             custom_config: Optional[dict] = None) -> dict:
        """
        Schedule homeroom for multiple sections at once
        """
        results = {
            "successful": [],
            "failed": [],
            "total_sections": len(section_ids)
        }
        
        for section_id in section_ids:
            try:
                schedules = self.schedule_section_homeroom(section_id, academic_year_id, custom_config)
                results["successful"].append({
                    "section_id": section_id,
                    "schedules_created": len(schedules)
                })
            except Exception as e:
                results["failed"].append({
                    "section_id": section_id,
                    "error": str(e)
                })
        
        return results

    def get_section_homeroom_info(self, section_id: int) -> dict:
        """Get homeroom information and configuration for a section"""
        # Get section details
        section_result = self.db.execute(
            text("""
                SELECT s.level_id, s.strand_id, s.adviser_id, s.name as section_name,
                       l.name as level_name, st.name as strand_name, t.name as adviser_name
                FROM sections s
                LEFT JOIN levels l ON s.level_id = l.id
                LEFT JOIN strands st ON s.strand_id = st.id
                LEFT JOIN teachers t ON s.adviser_id = t.id
                WHERE s.id = :section_id
            """),
            {"section_id": section_id}
        )
        section = section_result.fetchone()
        
        if not section:
            raise ValueError(f"Section {section_id} not found")
        
        level_id, strand_id, adviser_id, section_name, level_name, strand_name, adviser_name = section
        
        # Get configuration
        config = self._get_homeroom_config(level_id, strand_id)
        
        # Check if homeroom subject exists
        homeroom_subject_id = None
        try:
            homeroom_subject_id = self.get_or_create_homeroom_subject(level_id, strand_id)
        except:
            pass  # Subject doesn't exist yet, that's fine
        
        return {
            "section_info": {
                "section_id": section_id,
                "section_name": section_name,
                "level_name": level_name,
                "strand_name": strand_name,
                "adviser_name": adviser_name,
                "has_adviser": adviser_id is not None
            },
            "homeroom_config": config,
            "homeroom_subject_id": homeroom_subject_id,
            "estimated_schedules": len(config['days'])
        }