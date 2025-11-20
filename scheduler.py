# filename: scheduler.py
from sqlalchemy.orm import Session
from sqlalchemy import select, and_, or_, func, text
from typing import List, Optional, Tuple, Dict, Any
from datetime import time, datetime, timedelta
import json
import logging

import models
import schemas
import crud
from draft_manager import draft_manager

logger = logging.getLogger(__name__)

# =============================================================================
# SCHEDULING CONFIGURATION
# =============================================================================

class SchedulingConfig:
    """Central configuration for scheduling rules and calculations"""
    
    # Load unit to time conversion (1 unit = 60 minutes)
    LOAD_UNIT_DURATION_MINUTES = 60
    
    # Session constraints
    MIN_SESSION_DURATION_MINUTES = 30
    MAX_SESSION_DURATION_MINUTES = 120
    
    # Teacher capacity
    TEACHER_MAX_HOURS_FULL_TIME = 40
    TEACHER_MAX_HOURS_PART_TIME = 20
    
    # Working hours
    WORKING_HOURS_START = time(7, 0)
    WORKING_HOURS_END = time(18, 0)
    
    @classmethod
    def load_units_to_hours(cls, load_units: int) -> float:
        """Convert load units to hours"""
        return load_units * (cls.LOAD_UNIT_DURATION_MINUTES / 60)
    
    @classmethod
    def hours_to_load_units(cls, hours: float) -> int:
        """Convert hours to load units"""
        return int(hours / (cls.LOAD_UNIT_DURATION_MINUTES / 60))
    
    @classmethod
    def calculate_duration_hours(cls, start_time: time, end_time: time) -> float:
        """Calculate duration in hours between two times"""
        start_dt = datetime.combine(datetime.today(), start_time)
        end_dt = datetime.combine(datetime.today(), end_time)
        return (end_dt - start_dt).total_seconds() / 3600
    
    @classmethod
    def calculate_duration_minutes(cls, start_time: time, end_time: time) -> float:
        """Calculate duration in minutes between two times"""
        return cls.calculate_duration_hours(start_time, end_time) * 60

# =============================================================================
# CONFLICT DETECTOR WITH ACTUAL HOURS CALCULATION
# =============================================================================

class ConflictDetector:
    """Enhanced conflict detector with actual hours calculation"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def check_time_conflict(self, schedule: schemas.ScheduleCreate) -> List[schemas.ConflictDetail]:
        """Check for time conflicts with comprehensive detection"""
        conflicts = []
        
        # Get subject for semester info
        subject = crud.get_subject(self.db, schedule.subject_id)
        if not subject:
            return conflicts
        
        # Get level info for semester-aware conflict checking
        level_info = crud.get_level_semester_info(self.db, subject.level_id)
        
        # SECTION CONFLICT CHECK
        section_conflicts = self._check_section_conflicts(schedule, level_info, subject.semester_id)
        conflicts.extend(section_conflicts)
        
        # TEACHER CONFLICT CHECK
        teacher_conflicts = self._check_teacher_conflicts(schedule, level_info, subject.semester_id)
        conflicts.extend(teacher_conflicts)
        
        # TEACHER AVAILABILITY CHECK
        availability_conflicts = self._check_teacher_availability(
            schedule.teacher_id, schedule.day, schedule.time_start, schedule.time_end
        )
        conflicts.extend(availability_conflicts)
        
        return conflicts
    
    def check_teacher_overload_conflict(self, schedule: schemas.ScheduleCreate) -> List[schemas.ConflictDetail]:
        """Check specifically for teacher overload conflicts using ACTUAL HOURS"""
        conflicts = []
        
        subject = crud.get_subject(self.db, schedule.subject_id)
        if not subject:
            return conflicts
        
        # Check teacher overload with semester awareness using ACTUAL HOURS
        if subject.semester_id:
            # SHS - check semester-specific overload
            is_overloaded, current_hours = self.check_teacher_actual_overload(
                schedule.teacher_id, schedule.academic_year_id, subject.semester_id
            )
        else:
            # JHS - check overall overload
            is_overloaded, current_hours = self.check_teacher_actual_overload(
                schedule.teacher_id, schedule.academic_year_id
            )
        
        if is_overloaded:
            teacher = crud.get_teacher(self.db, schedule.teacher_id)
            teacher_name = teacher.name if teacher else "Unknown"
            
            conflicts.append(schemas.ConflictDetail(
                type="teacher_overload",
                message=f"Teacher {teacher_name} would be overloaded (current: {current_hours:.1f} actual hours)",
                teacher_overload=True,
                severity=schemas.ConflictSeverity.HIGH
            ))
        
        return conflicts
    
    def check_teacher_actual_overload(self, teacher_id: int, academic_year_id: int, semester_id: Optional[int] = None) -> Tuple[bool, float]:
        """Check teacher overload using ACTUAL TEACHING HOURS (not load units)"""
        actual_hours = self.calculate_teacher_actual_hours(teacher_id, academic_year_id, semester_id)
        
        teacher = crud.get_teacher(self.db, teacher_id)
        if not teacher:
            return False, 0.0
        
        max_hours = SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME if teacher.type == schemas.TeacherType.FULL_TIME else SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME
        
        # For SHS semester load, use half the annual max
        if semester_id:
            max_hours = max_hours / 2.0
        
        return actual_hours > max_hours, actual_hours
    
    def calculate_teacher_actual_hours(self, teacher_id: int, academic_year_id: int, semester_id: Optional[int] = None) -> float:
        """Calculate actual teaching hours (not load units) with semester awareness"""
        # Build base query
        query = select(models.Schedule).where(
            and_(
                models.Schedule.teacher_id == teacher_id,
                models.Schedule.academic_year_id == academic_year_id
            )
        )
        
        # Apply semester filtering if needed
        if semester_id:
            query = query.where(
                models.Schedule.subject.has(
                    and_(
                        models.Subject.level.has(models.Level.has_semesters == True),
                        models.Subject.semester_id == semester_id
                    )
                )
            )
        else:
            # For JHS or overall calculation, include only non-semester subjects
            query = query.where(
                models.Schedule.subject.has(
                    models.Subject.level.has(models.Level.has_semesters == False)
                )
            )
        
        schedules = self.db.execute(query).scalars().all()
        
        # Calculate actual hours from schedule durations
        total_hours = 0.0
        for schedule in schedules:
            duration_hours = SchedulingConfig.calculate_duration_hours(
                schedule.time_start, schedule.time_end
            )
            total_hours += duration_hours
        
        return round(total_hours, 2)
    
    def _check_section_conflicts(self, schedule: schemas.ScheduleCreate, level_info: Dict, semester_id: Optional[int]) -> List[schemas.ConflictDetail]:
        """Check for section scheduling conflicts"""
        conflicts = []
        
        section_query = self._build_base_conflict_query(
            schedule, 
            models.Schedule.section_id == schedule.section_id,
            level_info,
            semester_id
        )
        
        conflicting_schedule = self.db.execute(section_query).scalar_one_or_none()
        if conflicting_schedule:
            conflicts.append(schemas.ConflictDetail(
                type="section_conflict",
                message=f"Section already has class at this time: {conflicting_schedule.subject.name}",
                conflicting_schedule=conflicting_schedule.__dict__,
                severity=schemas.ConflictSeverity.MEDIUM
            ))
        
        return conflicts
    
    def _check_teacher_conflicts(self, schedule: schemas.ScheduleCreate, level_info: Dict, semester_id: Optional[int]) -> List[schemas.ConflictDetail]:
        """Check for teacher scheduling conflicts"""
        conflicts = []
        
        teacher_query = self._build_base_conflict_query(
            schedule,
            models.Schedule.teacher_id == schedule.teacher_id,
            level_info,
            semester_id
        )
        
        conflicting_schedule = self.db.execute(teacher_query).scalar_one_or_none()
        if conflicting_schedule:
            conflicts.append(schemas.ConflictDetail(
                type="teacher_conflict",
                message=f"Teacher already teaching at this time: {conflicting_schedule.subject.name}",
                conflicting_schedule=conflicting_schedule.__dict__,
                severity=schemas.ConflictSeverity.MEDIUM
            ))
        
        return conflicts
     
    def _build_base_conflict_query(self, schedule: schemas.ScheduleCreate, entity_condition, level_info: Dict, semester_id: Optional[int]):
        """Build conflict query with semester awareness"""
        base_query = select(models.Schedule).where(
            and_(
                entity_condition,
                models.Schedule.day == schedule.day,
                models.Schedule.academic_year_id == schedule.academic_year_id,
                or_(
                    and_(
                        models.Schedule.time_start <= schedule.time_start,
                        models.Schedule.time_end > schedule.time_start
                    ),
                    and_(
                        models.Schedule.time_start < schedule.time_end,
                        models.Schedule.time_end >= schedule.time_end
                    ),
                    and_(
                        models.Schedule.time_start >= schedule.time_start,
                        models.Schedule.time_end <= schedule.time_end
                    )
                )
            )
        )
        
        # Apply semester-aware filtering
        if level_info['has_semesters'] and semester_id:
            # For SHS: only check conflicts within the same semester
            base_query = base_query.where(
                models.Schedule.subject.has(
                    and_(
                        models.Subject.level.has(models.Level.has_semesters == True),
                        models.Subject.semester_id == semester_id
                    )
                )
            )
        elif not level_info['has_semesters']:
            # For JHS: only check conflicts with other JHS subjects
            base_query = base_query.where(
                models.Schedule.subject.has(
                    models.Subject.level.has(models.Level.has_semesters == False)
                )
            )
        
        return base_query
    
    def _check_teacher_availability(self, teacher_id: int, day: str, time_start: time, time_end: time) -> List[schemas.ConflictDetail]:
        """Check teacher availability conflicts with full-time teacher support"""
        conflicts = []
        
        # Get teacher to check if they're full-time
        teacher = crud.get_teacher(self.db, teacher_id)
        if not teacher:
            return conflicts
        
        # Check if teacher is full-time (no specific availability needed)
        availability_slots = crud.get_teacher_availability(self.db, teacher_id)
        
        # If teacher has no availability slots, assume they're full-time and available
        if not availability_slots:
            return conflicts  # No conflicts for full-time teachers
        
        # For teachers with specific availability, check the day
        day_availability = [a for a in availability_slots if a.day == day]
        
        if not day_availability:
            conflicts.append(schemas.ConflictDetail(
                type="availability_conflict", 
                message="Part-time teacher has no availability set for this day",
                severity=schemas.ConflictSeverity.LOW
            ))
            return conflicts
        
        # Check if time slot falls within available hours
        is_available = False
        for avail in day_availability:
            if (avail.time_start <= time_start and avail.time_end >= time_end):
                is_available = True
                break
        
        if not is_available:
            conflicts.append(schemas.ConflictDetail(
                type="availability_conflict",
                message="Teacher is not available during this time slot",
                severity=schemas.ConflictSeverity.LOW
            ))
        
        return conflicts
 
    def get_teacher_load_breakdown(self, teacher_id: int, academic_year_id: int) -> Dict[str, Any]:
        """Get comprehensive teacher load breakdown using ACTUAL HOURS"""
        teacher = crud.get_teacher(self.db, teacher_id)
        if not teacher:
            return {}
        
        # FIX: Handle both enum and string types for teacher.type
        teacher_type = teacher.type.value if hasattr(teacher.type, 'value') else teacher.type
        max_hours = SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME if teacher_type == schemas.TeacherType.FULL_TIME.value else SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME
        
        # JHS Load (ACTUAL HOURS)
        jhs_query = select(models.Schedule).where(
            and_(
                models.Schedule.teacher_id == teacher_id,
                models.Schedule.academic_year_id == academic_year_id,
                models.Schedule.subject.has(
                    models.Subject.level.has(models.Level.has_semesters == False)
                )
            )
        )
        jhs_schedules = self.db.execute(jhs_query).scalars().all()
        jhs_hours = sum(
            SchedulingConfig.calculate_duration_hours(s.time_start, s.time_end) 
            for s in jhs_schedules
        )
        
        # SHS Semester 1 Load (ACTUAL HOURS)
        shs_sem1_query = select(models.Schedule).where(
            and_(
                models.Schedule.teacher_id == teacher_id,
                models.Schedule.academic_year_id == academic_year_id,
                models.Schedule.subject.has(
                    and_(
                        models.Subject.level.has(models.Level.has_semesters == True),
                        models.Subject.semester_id == 1
                    )
                )
            )
        )
        shs_sem1_schedules = self.db.execute(shs_sem1_query).scalars().all()
        shs_sem1_hours = sum(
            SchedulingConfig.calculate_duration_hours(s.time_start, s.time_end) 
            for s in shs_sem1_schedules
        )
        
        # SHS Semester 2 Load (ACTUAL HOURS)
        shs_sem2_query = select(models.Schedule).where(
            and_(
                models.Schedule.teacher_id == teacher_id,
                models.Schedule.academic_year_id == academic_year_id,
                models.Schedule.subject.has(
                    and_(
                        models.Subject.level.has(models.Level.has_semesters == True),
                        models.Subject.semester_id == 2
                    )
                )
            )
        )
        shs_sem2_schedules = self.db.execute(shs_sem2_query).scalars().all()
        shs_sem2_hours = sum(
            SchedulingConfig.calculate_duration_hours(s.time_start, s.time_end) 
            for s in shs_sem2_schedules
        )
        
        total_shs_hours = shs_sem1_hours + shs_sem2_hours
        total_all_hours = jhs_hours + total_shs_hours
        
        return {
            "teacher_id": teacher_id,
            "teacher_name": teacher.name,
            "teacher_type": teacher_type,  # FIX: Use the processed type
            "max_hours": max_hours,
            "jhs_hours": round(jhs_hours, 2),
            "shs_semester_1_hours": round(shs_sem1_hours, 2),
            "shs_semester_2_hours": round(shs_sem2_hours, 2),
            "total_shs_hours": round(total_shs_hours, 2),
            "total_all_hours": round(total_all_hours, 2),
            "is_overloaded": total_all_hours > max_hours,
            "semester_1_overloaded": shs_sem1_hours > (max_hours / 2),
            "semester_2_overloaded": shs_sem2_hours > (max_hours / 2),
            "utilization_percentage": round((total_all_hours / max_hours) * 100, 1) if max_hours > 0 else 0,
            "schedules_count": len(jhs_schedules) + len(shs_sem1_schedules) + len(shs_sem2_schedules)
        }

    def get_teacher_load_info(self, teacher_id: int, academic_year_id: int) -> Dict[str, Any]:
        """Get teacher load information for frontend display - ROBUST VERSION"""
        try:
            # Try to get the breakdown from conflict detector
            load_info = self.conflict_detector.get_teacher_load_breakdown(teacher_id, academic_year_id)
            
            # If we got valid data, return it
            if load_info and 'teacher_id' in load_info:
                return load_info
                
            # If we got empty dict or invalid data, create default
            teacher = crud.get_teacher(self.db, teacher_id)
            if not teacher:
                return {}
                
            # FIX: Handle both enum and string types for teacher.type
            teacher_type = teacher.type.value if hasattr(teacher.type, 'value') else teacher.type
            max_hours = SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME if teacher_type == schemas.TeacherType.FULL_TIME.value else SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME
            
            return {
                "teacher_id": teacher_id,
                "teacher_name": teacher.name,
                "teacher_type": teacher_type,  # FIX: Use the processed type
                "max_hours": max_hours,
                "jhs_hours": 0,
                "shs_semester_1_hours": 0,
                "shs_semester_2_hours": 0,
                "total_shs_hours": 0,
                "total_all_hours": 0,
                "is_overloaded": False,
                "semester_1_overloaded": False,
                "semester_2_overloaded": False,
                "utilization_percentage": 0,
                "schedules_count": 0
            }
            
        except Exception as e:
            logger.error(f"Error in get_teacher_load_info for teacher {teacher_id}: {e}")
            # Return safe default
            teacher = crud.get_teacher(self.db, teacher_id)
            if teacher:
                # FIX: Handle both enum and string types for teacher.type
                teacher_type = teacher.type.value if hasattr(teacher.type, 'value') else teacher.type
                max_hours = SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME if teacher_type == schemas.TeacherType.FULL_TIME.value else SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME
                return {
                    "teacher_id": teacher_id,
                    "teacher_name": teacher.name,
                    "teacher_type": teacher_type,  # FIX: Use the processed type
                    "max_hours": max_hours,
                    "jhs_hours": 0,
                    "shs_semester_1_hours": 0,
                    "shs_semester_2_hours": 0,
                    "total_shs_hours": 0,
                    "total_all_hours": 0,
                    "is_overloaded": False,
                    "semester_1_overloaded": False,
                    "semester_2_overloaded": False,
                    "utilization_percentage": 0,
                    "schedules_count": 0
                }
            return {}
# =============================================================================
# SUBJECT PROGRESS TRACKER
# =============================================================================

class SubjectProgressTracker:
    """Track subject scheduling progress and load compliance"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def get_subject_progress(self, section_id: int, subject_id: int, academic_year_id: int) -> schemas.SubjectProgressResponse:
        """Get detailed progress for a specific subject"""
        try:
            subject = crud.get_subject(self.db, subject_id)
            if not subject:
                logger.error(f"Subject {subject_id} not found")
                raise ValueError(f"Subject {subject_id} not found")
            
            # Get ONLY schedules for this specific subject in this section
            schedules = crud.get_schedules(self.db, schemas.ScheduleFilter(
                section_id=section_id,
                subject_id=subject_id,  # This filters for the specific subject
                academic_year_id=academic_year_id
            ))
            
            # Calculate total scheduled time for THIS SUBJECT ONLY
            total_scheduled_hours = 0.0
            session_details = []
            
            for schedule in schedules:
                try:
                    duration_hours = SchedulingConfig.calculate_duration_hours(
                        schedule.time_start, schedule.time_end
                    )
                    total_scheduled_hours += duration_hours
                    
                    session_details.append({
                        "schedule_id": schedule.id,
                        "day": schedule.day,
                        "time_start": schedule.time_start.isoformat(),
                        "time_end": schedule.time_end.isoformat(),
                        "duration_hours": round(duration_hours, 2),
                        "teacher_name": schedule.teacher.name if schedule.teacher else "Unknown"
                    })
                except Exception as e:
                    logger.warning(f"Error processing schedule {schedule.id}: {e}")
                    continue
            
            # Calculate progress for this subject
            required_hours = SchedulingConfig.load_units_to_hours(subject.load)
            progress_percentage = (total_scheduled_hours / required_hours * 100) if required_hours > 0 else 0
            missing_hours = max(0, required_hours - total_scheduled_hours)
            
            # Generate smart session suggestions
            suggestions = self._generate_session_suggestions(subject, total_scheduled_hours, required_hours)
            
            return schemas.SubjectProgressResponse(
                subject_id=subject_id,
                subject_name=subject.name,
                required_hours=required_hours,
                scheduled_hours=round(total_scheduled_hours, 2),
                progress_percentage=round(progress_percentage, 1),
                is_complete=total_scheduled_hours >= required_hours,
                missing_hours=round(missing_hours, 2),
                sessions_count=len(schedules),
                sessions=session_details,
                suggested_sessions=suggestions
            )
            
        except Exception as e:
            logger.error(f"Error in get_subject_progress for subject {subject_id}, section {section_id}: {e}")
            # Return a safe default response
            subject = crud.get_subject(self.db, subject_id)
            if subject:
                return schemas.SubjectProgressResponse(
                    subject_id=subject_id,
                    subject_name=subject.name,
                    required_hours=SchedulingConfig.load_units_to_hours(subject.load),
                    scheduled_hours=0.0,
                    progress_percentage=0.0,
                    is_complete=False,
                    missing_hours=SchedulingConfig.load_units_to_hours(subject.load),
                    sessions_count=0,
                    sessions=[],
                    suggested_sessions=[]
                )
            else:
                # If subject doesn't exist, return minimal response
                return schemas.SubjectProgressResponse(
                    subject_id=subject_id,
                    subject_name="Unknown Subject",
                    required_hours=0.0,
                    scheduled_hours=0.0,
                    progress_percentage=0.0,
                    is_complete=False,
                    missing_hours=0.0,
                    sessions_count=0,
                    sessions=[],
                    suggested_sessions=[]
                )
    
    def _generate_session_suggestions(self, subject: models.Subject, scheduled_hours: float, required_hours: float) -> List[schemas.SubjectSessionSuggestion]:
        """Generate intelligent session distribution suggestions"""
        suggestions = []
        missing_hours = required_hours - scheduled_hours
        
        if missing_hours <= 0:
            return suggestions
        
        # Use global config instead of subject-specific durations
        min_duration = SchedulingConfig.MIN_SESSION_DURATION_MINUTES
        max_duration = SchedulingConfig.MAX_SESSION_DURATION_MINUTES
        
        # Pattern 1: Balanced distribution (MWF)
        if missing_hours >= 1.5:
            session_count = 3
            session_duration = int((missing_hours / session_count) * 60)
            if session_duration >= min_duration and session_duration <= max_duration:
                suggestions.append(schemas.SubjectSessionSuggestion(
                    pattern="MWF",
                    session_count=session_count,
                    session_duration=session_duration,
                    total_hours=missing_hours,
                    confidence_score=0.8,
                    reason="Balanced distribution across week"
                ))
        
        # Pattern 2: Concentrated (TTh)
        if missing_hours >= 1.0:
            session_count = 2
            session_duration = int((missing_hours / session_count) * 60)
            if session_duration >= min_duration and session_duration <= max_duration:
                suggestions.append(schemas.SubjectSessionSuggestion(
                    pattern="TTh",
                    session_count=session_count,
                    session_duration=session_duration,
                    total_hours=missing_hours,
                    confidence_score=0.7,
                    reason="Concentrated sessions for deeper focus"
                ))
        
        # Pattern 3: Single longer session
        if missing_hours <= 2.0:
            session_duration = int(missing_hours * 60)
            if session_duration <= max_duration:
                suggestions.append(schemas.SubjectSessionSuggestion(
                    pattern="Single",
                    session_count=1,
                    session_duration=session_duration,
                    total_hours=missing_hours,
                    confidence_score=0.6,
                    reason="Single extended session for complete coverage"
                ))
        
        return suggestions
    
    def check_load_compliance(self, section_id: int, subject_id: int, academic_year_id: int) -> schemas.LoadComplianceCheck:
        """Check if subject load requirements are met"""
        progress = self.get_subject_progress(section_id, subject_id, academic_year_id)
        
        return schemas.LoadComplianceCheck(
            is_compliant=progress.is_complete,
            required_hours=progress.required_hours,
            scheduled_hours=progress.scheduled_hours,
            missing_hours=progress.missing_hours,
            sessions_required=self._calculate_optimal_sessions(progress.required_hours),
            current_sessions=progress.sessions_count,
            suggestions=progress.suggested_sessions
        )
    
    def _calculate_optimal_sessions(self, required_hours: float) -> int:
        """Calculate optimal number of sessions for given hours"""
        if required_hours <= 1.5:
            return 1
        elif required_hours <= 3.0:
            return 2
        else:
            return 3

# =============================================================================
# FRONTEND CONFLICT VISUALIZER WITH PROGRESS TRACKING
# =============================================================================

class FrontendConflictVisualizer:
    """Enhanced conflict visualizer with subject progress tracking"""
    
    def __init__(self, db: Session):
        self.db = db
        self.progress_tracker = SubjectProgressTracker(db)
    
# In scheduler.py - Update the get_conflict_preview method in FrontendConflictVisualizer class

    def get_conflict_preview(self, schedule: schemas.ScheduleCreate) -> Dict[str, Any]:
        """Generate real-time conflict visualization with progress tracking"""
        try:
            detector = ConflictDetector(self.db)
            
            # Check for all conflict types
            time_conflicts = detector.check_time_conflict(schedule)
            overload_conflicts = detector.check_teacher_overload_conflict(schedule)
            
            all_conflicts = time_conflicts + overload_conflicts
            
            # Get subject progress
            subject_progress = self._get_subject_progress_for_preview(schedule)
            
            # Generate frontend-friendly visualization data
            visualization_data = self._generate_frontend_visualization(schedule, all_conflicts, subject_progress)
            
            # Calculate quality metrics for frontend progress bars
            quality_metrics = self._calculate_quality_metrics(schedule, all_conflicts, subject_progress)
            
            # Generate intelligent suggestions
            suggestions = self._generate_frontend_suggestions(schedule, all_conflicts, subject_progress)
            
            return {
                "has_conflicts": len(all_conflicts) > 0,
                "conflicts": [self._conflict_to_dict(conflict) for conflict in all_conflicts],
                "suggestions": suggestions,
                "quality_metrics": quality_metrics,
                "visualization_data": visualization_data,
                "subject_progress": subject_progress,
                "confidence_level": self._get_confidence_level(quality_metrics["overall_score"]),
                "can_proceed": len(all_conflicts) == 0
            }
        except Exception as e:
            logger.error(f"Conflict preview generation failed: {e}")
            # Return safe fallback
            return {
                "has_conflicts": True,
                "conflicts": [{
                    "type": "system_error",
                    "message": f"Preview system error: {str(e)}",
                    "severity": "high"
                }],
                "suggestions": [],
                "quality_metrics": {
                    "overall_score": 0,
                    "time_score": 0,
                    "specialization_score": 0,
                    "load_score": 0,
                    "progress_score": 0,
                    "conflict_free": False,
                    "load_compliant": False
                },
                "visualization_data": {
                    "proposed_schedule": {
                        "id": "proposed",
                        "day": schedule.day if schedule else "Monday",
                        "time_start": schedule.time_start.isoformat() if schedule and schedule.time_start else "07:00:00",
                        "time_end": schedule.time_end.isoformat() if schedule and schedule.time_end else "08:00:00",
                        "section_id": schedule.section_id if schedule else 0,
                        "teacher_id": schedule.teacher_id if schedule else 0,
                        "type": "proposed",
                        "color": "#ff6b6b"
                    },
                    "conflicting_schedules": [],
                    "time_grid": [],
                    "day_order": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
                },
                "subject_progress": {
                    "available": False,
                    "message": "Progress data not available"
                },
                "confidence_level": "very_low",
                "can_proceed": False
            }
    
    def _get_subject_progress_for_preview(self, schedule: schemas.ScheduleCreate) -> Dict[str, Any]:
        """Get subject progress for frontend display with error handling"""
        try:
            if not schedule or not schedule.section_id or not schedule.subject_id:
                return {
                    "available": False,
                    "message": "Incomplete schedule data"
                }
                
            progress = self.progress_tracker.get_subject_progress(
                schedule.section_id, 
                schedule.subject_id, 
                schedule.academic_year_id or crud.get_active_academic_year_id(self.db)
            )
            return progress.dict()
        except Exception as e:
            logger.warning(f"Could not get subject progress: {e}")
            return {
                "available": False,
                "message": f"Progress data not available: {str(e)}"
            }
    
    def _conflict_to_dict(self, conflict: schemas.ConflictDetail) -> Dict[str, Any]:
        """Convert conflict to frontend-friendly dictionary"""
        conflict_dict = {
            "type": conflict.type,
            "message": conflict.message,
            "severity": conflict.severity.value,
            "teacher_overload": conflict.teacher_overload or False,
            "load_compliance": conflict.load_compliance or True
        }
        
        if conflict.conflicting_schedule:
            conflict_dict["conflicting_schedule"] = {
                "id": conflict.conflicting_schedule.id,
                "subject_name": conflict.conflicting_schedule.subject.name,
                "teacher_name": conflict.conflicting_schedule.teacher.name,
                "section_name": conflict.conflicting_schedule.section.name,
                "day": conflict.conflicting_schedule.day,
                "time_start": conflict.conflicting_schedule.time_start.isoformat(),
                "time_end": conflict.conflicting_schedule.time_end.isoformat()
            }
        
        return conflict_dict
    
    def _generate_frontend_visualization(self, schedule: schemas.ScheduleCreate, conflicts: List[schemas.ConflictDetail], subject_progress: Dict[str, Any]) -> Dict[str, Any]:
        """Generate visualization data optimized for frontend charts"""
        return {
            "proposed_schedule": {
                "id": "proposed",
                "day": schedule.day,
                "time_start": schedule.time_start.isoformat(),
                "time_end": schedule.time_end.isoformat(),
                "section_id": schedule.section_id,
                "teacher_id": schedule.teacher_id,
                "type": "proposed",
                "color": "#ff6b6b" if conflicts else "#51cf66"
            },
            "conflicting_schedules": [
                {
                    "id": f"conflict_{i}",
                    "day": conflict.conflicting_schedule.day,
                    "time_start": conflict.conflicting_schedule.time_start.isoformat(),
                    "time_end": conflict.conflicting_schedule.time_end.isoformat(),
                    "section_name": conflict.conflicting_schedule.section.name,
                    "teacher_name": conflict.conflicting_schedule.teacher.name,
                    "subject_name": conflict.conflicting_schedule.subject.name,
                    "type": "conflict",
                    "color": "#ffa94d",
                    "conflict_type": conflict.type
                }
                for i, conflict in enumerate(conflicts) if conflict.conflicting_schedule
            ],
            "time_grid": self._generate_interactive_time_grid(),
            "day_order": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
            "subject_progress": subject_progress
        }
    
    def _generate_interactive_time_grid(self) -> List[Dict[str, Any]]:
        """Generate time grid for frontend calendar view"""
        times = []
        for hour in range(7, 18):  # 7 AM to 6 PM
            for minute in [0, 30]:  # Half-hour intervals
                time_obj = time(hour, minute)
                times.append({
                    "time": time_obj.isoformat(),
                    "display": time_obj.strftime("%I:%M %p").lstrip('0'),
                    "hour": hour,
                    "minute": minute,
                    "is_break": self._is_break_time(time_obj)
                })
        return times
    
    def _is_break_time(self, time_obj: time) -> bool:
        """Check if time falls during break periods for frontend styling"""
        break_periods = [
            (time(12, 0), time(13, 30)),  # Lunch
            (time(10, 0), time(10, 30)),  # JHS Recess
            (time(10, 30), time(11, 0))   # SHS Recess
        ]
        return any(start <= time_obj < end for start, end in break_periods)
    
    def _calculate_quality_metrics(self, schedule: schemas.ScheduleCreate, conflicts: List[schemas.ConflictDetail], subject_progress: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate quality metrics for frontend progress bars with error handling"""
        try:
            base_score = 100.0
            
            # Deduct for conflicts
            conflict_penalty = len(conflicts) * 25
            base_score -= conflict_penalty
            
            # Time of day preferences
            time_score = self._calculate_time_score(schedule.time_start) if schedule and schedule.time_start else 50.0
            
            # Teacher specialization match
            specialization_score = self._calculate_specialization_score(schedule) if schedule else 50.0
            
            # Load distribution score
            load_score = self._calculate_load_score(schedule) if schedule else 50.0
            
            # Subject progress score (NEW)
            progress_score = self._calculate_progress_score(subject_progress)
            
            overall_score = max(0, min(100, (base_score + time_score + specialization_score + load_score + progress_score) / 5))
            
            return {
                "overall_score": overall_score,
                "time_score": time_score,
                "specialization_score": specialization_score,
                "load_score": load_score,
                "progress_score": progress_score,
                "conflict_free": len(conflicts) == 0,
                "load_compliant": all(conflict.load_compliance != False for conflict in conflicts)
            }
        except Exception as e:
            logger.error(f"Quality metrics calculation failed: {e}")
            return {
                "overall_score": 0,
                "time_score": 0,
                "specialization_score": 0,
                "load_score": 0,
                "progress_score": 0,
                "conflict_free": False,
                "load_compliant": False
            }
    
    def _calculate_time_score(self, start_time: time) -> float:
        """Calculate score based on time of day preferences"""
        if time(8, 0) <= start_time <= time(14, 0):
            return 100.0  # Prime time
        elif time(7, 0) <= start_time < time(8, 0) or time(14, 0) < start_time <= time(16, 0):
            return 75.0   # Good time
        else:
            return 50.0   # Less ideal
    
    def _calculate_specialization_score(self, schedule: schemas.ScheduleCreate) -> float:
        """Calculate teacher specialization match score"""
        try:
            teacher = crud.get_teacher(self.db, schedule.teacher_id)
            subject = crud.get_subject(self.db, schedule.subject_id)
            
            if teacher and subject and teacher.specialization_id == subject.core_subject_id:
                return 100.0
            else:
                return 60.0
        except:
            return 50.0
    
    def _calculate_load_score(self, schedule: schemas.ScheduleCreate) -> float:
        """Calculate teacher load distribution score"""
        try:
            detector = ConflictDetector(self.db)
            load_info = detector.get_teacher_load_breakdown(schedule.teacher_id, schedule.academic_year_id)
            
            if load_info and not load_info["is_overloaded"]:
                utilization = load_info["total_all_hours"] / load_info["max_hours"]
                return max(0, 100 - (utilization * 50))  # Penalize high utilization
            else:
                return 30.0
        except:
            return 50.0
    
    def _calculate_progress_score(self, subject_progress: Dict[str, Any]) -> float:
        """Calculate score based on subject scheduling progress"""
        if not subject_progress.get("available", False):
            return 50.0
        
        progress_percentage = subject_progress.get("progress_percentage", 0)
        if progress_percentage >= 100:
            return 100.0  # Complete
        elif progress_percentage >= 80:
            return 80.0   # Almost complete
        elif progress_percentage >= 50:
            return 60.0   # Halfway
        else:
            return 40.0   # Just started
    
    def _get_confidence_level(self, quality_score: float) -> str:
        """Convert quality score to confidence level for frontend display"""
        if quality_score >= 80:
            return schemas.ConfidenceLevel.HIGH.value
        elif quality_score >= 60:
            return schemas.ConfidenceLevel.MEDIUM.value
        elif quality_score >= 40:
            return schemas.ConfidenceLevel.LOW.value
        else:
            return schemas.ConfidenceLevel.VERY_LOW.value
    
    def _generate_frontend_suggestions(self, schedule: schemas.ScheduleCreate, conflicts: List[schemas.ConflictDetail], subject_progress: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate intelligent suggestions for frontend display"""
        suggestions = []
        
        if conflicts:
            # Generate conflict resolution suggestions
            for conflict in conflicts:
                if conflict.type == "section_conflict":
                    suggestions.append({
                        "type": "alternative_time",
                        "title": "Try Different Time",
                        "message": f"Section has conflict at this time. Consider moving to another slot.",
                        "priority": "high",
                        "actions": ["change_time", "change_day"]
                    })
                elif conflict.type == "teacher_conflict":
                    suggestions.append({
                        "type": "alternative_teacher",
                        "title": "Try Different Teacher",
                        "message": f"Teacher is busy at this time. Consider another teacher.",
                        "priority": "high",
                        "actions": ["change_teacher"]
                    })
                elif conflict.type == "teacher_overload":
                    suggestions.append({
                        "type": "reduce_load",
                        "title": "Teacher Overloaded",
                        "message": f"Teacher exceeds recommended load. Consider redistributing.",
                        "priority": "medium",
                        "actions": ["change_teacher", "auto_redistribute"]
                    })
                elif conflict.type == "session_duration":
                    suggestions.append({
                        "type": "adjust_duration",
                        "title": "Adjust Session Duration",
                        "message": conflict.message,
                        "priority": "medium",
                        "actions": ["change_duration"]
                    })
        
        # Subject progress suggestions (NEW)
        if subject_progress.get("available", False):
            if subject_progress.get("missing_hours", 0) > 0:
                suggestions.append({
                    "type": "complete_subject",
                    "title": "Complete Subject Scheduling",
                    "message": f"Subject needs {subject_progress['missing_hours']} more hours scheduled",
                    "priority": "medium",
                    "actions": ["schedule_more_sessions"]
                })
            
            if subject_progress.get("suggested_sessions"):
                best_suggestion = subject_progress["suggested_sessions"][0]
                suggestions.append({
                    "type": "session_pattern",
                    "title": "Recommended Session Pattern",
                    "message": f"Try {best_suggestion['pattern']} pattern: {best_suggestion['session_count']} sessions of {best_suggestion['session_duration']}min each",
                    "priority": "low",
                    "actions": ["apply_pattern"]
                })
        
        # Always provide optimization suggestions
        quality_metrics = self._calculate_quality_metrics(schedule, conflicts, subject_progress)
        if quality_metrics["time_score"] < 80:
            suggestions.append({
                "type": "optimize_time",
                "title": "Optimize Time Slot",
                "message": "Consider prime time slots (8 AM - 2 PM) for better scheduling.",
                "priority": "low",
                "actions": ["change_time"]
            })
        
        return suggestions

# =============================================================================
# FRONTEND DRAG-DROP MANAGER WITH PROGRESS TRACKING
# =============================================================================

class FrontendDragDropManager:
    """Enhanced drag-drop manager with progress tracking"""
    
    def __init__(self, db: Session):
        self.db = db
        self.undo_stack = []
        self.redo_stack = []
        self.max_stack_size = 50
        self.snap_grid_minutes = 15  # 15-minute grid for snapping
        self.progress_tracker = SubjectProgressTracker(db)
    
    def snap_to_grid(self, time_val: time, grid_size_minutes: int = None) -> time:
        """Snap time to the nearest grid interval for smooth frontend interaction"""
        if grid_size_minutes is None:
            grid_size_minutes = self.snap_grid_minutes
            
        total_minutes = time_val.hour * 60 + time_val.minute
        snapped_minutes = round(total_minutes / grid_size_minutes) * grid_size_minutes
        
        hours = snapped_minutes // 60
        minutes = snapped_minutes % 60
        
        return time(hours, minutes)
    
    def validate_drag_drop(self, schedule_id: int, new_day: str, new_start: time, new_end: time) -> Dict[str, Any]:
        """Validate drag-drop operation with progress tracking"""
        schedule = crud.get_schedule(self.db, schedule_id)
        if not schedule:
            return {
                "valid": False, 
                "error": "Schedule not found",
                "error_type": "not_found"
            }
        
        # Snap to grid for consistent frontend behavior
        snapped_start = self.snap_to_grid(new_start)
        snapped_end = self.snap_to_grid(new_end)
        
        # Validate time order
        if snapped_start >= snapped_end:
            return {
                "valid": False,
                "error": "End time must be after start time",
                "error_type": "invalid_time_range"
            }
        
        # Create temporary schedule for validation
        temp_schedule = schemas.ScheduleCreate(
            academic_year_id=schedule.academic_year_id,
            section_id=schedule.section_id,
            subject_id=schedule.subject_id,
            teacher_id=schedule.teacher_id,
            day=new_day,
            time_start=snapped_start,
            time_end=snapped_end
        )
        
        # Check for conflicts
        scheduler = Scheduler(self.db)
        conflicts = scheduler.validate_schedule_update(schedule_id, temp_schedule)
        
        # Get subject progress (NEW)
        subject_progress = self._get_subject_progress_for_drag(schedule)
        
        # Generate frontend response
        response = {
            "valid": len(conflicts) == 0,
            "conflicts": [self._conflict_to_frontend_dict(conflict) for conflict in conflicts],
            "snapped_times": {
                "start": snapped_start.isoformat(),
                "end": snapped_end.isoformat(),
                "display_start": snapped_start.strftime("%I:%M %p").lstrip('0'),
                "display_end": snapped_end.strftime("%I:%M %p").lstrip('0')
            },
            "visualization": self._get_drag_visualization(schedule, new_day, snapped_start, snapped_end, conflicts),
            "schedule_info": {
                "id": schedule_id,
                "subject_name": schedule.subject.name,
                "teacher_name": schedule.teacher.name,
                "section_name": schedule.section.name
            },
            "subject_progress": subject_progress  # NEW
        }
        
        return response
    
    def _get_subject_progress_for_drag(self, schedule: models.Schedule) -> Dict[str, Any]:
        """Get subject progress for drag operation"""
        try:
            progress = self.progress_tracker.get_subject_progress(
                schedule.section_id,
                schedule.subject_id,
                schedule.academic_year_id
            )
            return progress.dict()
        except Exception as e:
            logger.warning(f"Could not get subject progress for drag: {e}")
            return {"available": False}
    
    def _conflict_to_frontend_dict(self, conflict: schemas.ConflictDetail) -> Dict[str, Any]:
        """Convert conflict to frontend-friendly format"""
        conflict_dict = {
            "type": conflict.type,
            "message": conflict.message,
            "severity": conflict.severity.value
        }
        
        if conflict.conflicting_schedule:
            # FIX: Use proper time formatting and ensure all required fields are present
            conflicting_schedule = conflict.conflicting_schedule
            conflict_dict["conflicting_schedule"] = {
                "id": conflicting_schedule.id,
                "subject_name": conflicting_schedule.subject.name,
                "teacher_name": conflicting_schedule.teacher.name,
                "time_range": f"{conflicting_schedule.time_start.strftime('%I:%M %p').lstrip('0')} - {conflicting_schedule.time_end.strftime('%I:%M %p').lstrip('0')}",
                "day": conflicting_schedule.day,
                "section_name": conflicting_schedule.section.name
            }
        
        return conflict_dict
    
    def _get_drag_visualization(self, schedule: models.Schedule, new_day: str, new_start: time, new_end: time, conflicts: List[schemas.ConflictDetail]) -> Dict[str, Any]:
        """Generate visualization data for drag operation"""
        return {
            "original": {
                "day": schedule.day,
                "time_start": schedule.time_start.isoformat(),
                "time_end": schedule.time_end.isoformat(),
                "display_time": f"{schedule.time_start.strftime('%I:%M %p')} - {schedule.time_end.strftime('%I:%M %p')}".lstrip('0')
            },
            "proposed": {
                "day": new_day,
                "time_start": new_start.isoformat(),
                "time_end": new_end.isoformat(),
                "display_time": f"{new_start.strftime('%I:%M %p')} - {new_end.strftime('%I:%M %p')}".lstrip('0')
            },
            "subject": schedule.subject.name,
            "teacher": schedule.teacher.name,
            "section": schedule.section.name,
            "has_conflicts": len(conflicts) > 0,
            "conflict_count": len(conflicts)
        }
    
    def execute_drag_drop(self, schedule_id: int, new_day: str, new_start: time, new_end: time) -> Dict[str, Any]:
        """Execute drag-drop operation with progress tracking"""
        # Store current state for undo
        current_schedule = crud.get_schedule(self.db, schedule_id)
        if current_schedule:
            self._push_undo_state([{
                'id': schedule_id,
                'day': current_schedule.day,
                'time_start': current_schedule.time_start,
                'time_end': current_schedule.time_end,
                'section_id': current_schedule.section_id,
                'teacher_id': current_schedule.teacher_id
            }])
        
        # Update schedule
        update_data = {
            'day': new_day,
            'time_start': new_start,
            'time_end': new_end
        }
        
        try:
            updated_schedules = crud.update_schedule_bulk(self.db, [{
                'id': schedule_id,
                **update_data
            }])
            
            if updated_schedules:
                updated_schedule = updated_schedules[0]
                
                # Get updated subject progress (NEW)
                subject_progress = self._get_subject_progress_for_drag(updated_schedule)
                
                return {
                    "success": True,
                    "message": "Schedule moved successfully",
                    "updated_schedule": {
                        "id": updated_schedule.id,
                        "day": updated_schedule.day,
                        "time_start": updated_schedule.time_start.isoformat(),
                        "time_end": updated_schedule.time_end.isoformat(),
                        "display_time": f"{updated_schedule.time_start.strftime('%I:%M %p')} - {updated_schedule.time_end.strftime('%I:%M %p')}".lstrip('0'),
                        "subject_name": updated_schedule.subject.name,
                        "teacher_name": updated_schedule.teacher.name,
                        "section_name": updated_schedule.section.name
                    },
                    "subject_progress": subject_progress,  # NEW
                    "undo_available": len(self.undo_stack) > 0,
                    "operation_id": f"move_{schedule_id}_{datetime.now().timestamp()}"
                }
            else:
                return {
                    "success": False,
                    "error": "Failed to update schedule",
                    "error_type": "update_failed"
                }
                
        except Exception as e:
            logger.error(f"Drag-drop execution failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "execution_error"
            }
    
    def batch_drag_drop(self, schedule_moves: List[Dict]) -> Dict[str, Any]:
        """Execute multiple drag-drop operations with batch validation and progress tracking"""
        original_states = []
        validated_moves = []
        
        # Validate all moves first
        for move in schedule_moves:
            validation = self.validate_drag_drop(
                move['schedule_id'], 
                move['new_day'], 
                move['new_time_start'], 
                move['new_time_end']
            )
            
            if validation['valid']:
                validated_moves.append(move)
                
                # Store original state for undo
                schedule = crud.get_schedule(self.db, move['schedule_id'])
                if schedule:
                    original_states.append({
                        'id': move['schedule_id'],
                        'day': schedule.day,
                        'time_start': schedule.time_start,
                        'time_end': schedule.time_end,
                        'section_id': schedule.section_id,
                        'teacher_id': schedule.teacher_id
                    })
        
        if not validated_moves:
            return {
                "success": False,
                "error": "No valid moves to execute",
                "error_type": "no_valid_moves"
            }
        
        # Store original states for undo
        if original_states:
            self._push_undo_state(original_states)
        
        # Prepare updates
        updates = []
        for move in validated_moves:
            updates.append({
                'id': move['schedule_id'],
                'day': move['new_day'],
                'time_start': move['new_time_start'],
                'time_end': move['new_time_end']
            })
        
        try:
            updated_schedules = crud.update_schedule_bulk(self.db, updates)
            
            # Get progress updates for all affected subjects (NEW)
            subject_progress_updates = []
            for schedule in updated_schedules:
                try:
                    progress = self.progress_tracker.get_subject_progress(
                        schedule.section_id,
                        schedule.subject_id,
                        schedule.academic_year_id
                    )
                    subject_progress_updates.append(progress.dict())
                except Exception as e:
                    logger.warning(f"Could not get progress for schedule {schedule.id}: {e}")
            
            return {
                "success": True,
                "message": f"Successfully moved {len(updated_schedules)} schedules",
                "updated_schedules": [
                    {
                        "id": s.id,
                        "day": s.day,
                        "time_start": s.time_start.isoformat(),
                        "time_end": s.time_end.isoformat(),
                        "display_time": f"{s.time_start.strftime('%I:%M %p')} - {s.time_end.strftime('%I:%M %p')}".lstrip('0'),
                        "subject_name": s.subject.name,
                        "teacher_name": s.teacher.name,
                        "section_name": s.section.name
                    }
                    for s in updated_schedules
                ],
                "subject_progress_updates": subject_progress_updates,  # NEW
                "total_moved": len(updated_schedules),
                "undo_available": len(self.undo_stack) > 0,
                "operation_id": f"batch_move_{datetime.now().timestamp()}"
            }
            
        except Exception as e:
            logger.error(f"Batch drag-drop failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "batch_execution_error"
            }
    
    def undo_last_operation(self) -> Dict[str, Any]:
        """Undo the last drag-drop operation with progress tracking"""
        if not self.undo_stack:
            return {
                "success": False, 
                "error": "Nothing to undo",
                "error_type": "empty_undo_stack"
            }
        
        last_states = self.undo_stack.pop()
        
        # Store current states for redo
        current_states = []
        for state in last_states:
            schedule = crud.get_schedule(self.db, state['id'])
            if schedule:
                current_states.append({
                    'id': state['id'],
                    'day': schedule.day,
                    'time_start': schedule.time_start,
                    'time_end': schedule.time_end,
                    'section_id': schedule.section_id,
                    'teacher_id': schedule.teacher_id
                })
        
        if current_states:
            self.redo_stack.append(current_states)
            if len(self.redo_stack) > self.max_stack_size:
                self.redo_stack.pop(0)
        
        # Restore previous states
        updates = []
        for state in last_states:
            updates.append({
                'id': state['id'],
                'day': state['day'],
                'time_start': state['time_start'],
                'time_end': state['time_end']
            })
        
        try:
            restored_schedules = crud.update_schedule_bulk(self.db, updates)
            
            # Get progress updates for restored subjects (NEW)
            subject_progress_updates = []
            for schedule in restored_schedules:
                try:
                    progress = self.progress_tracker.get_subject_progress(
                        schedule.section_id,
                        schedule.subject_id,
                        schedule.academic_year_id
                    )
                    subject_progress_updates.append(progress.dict())
                except Exception as e:
                    logger.warning(f"Could not get progress for restored schedule {schedule.id}: {e}")
            
            return {
                "success": True,
                "message": f"Undo completed for {len(restored_schedules)} schedules",
                "restored_schedules": [
                    {
                        "id": s.id,
                        "day": s.day,
                        "time_start": s.time_start.isoformat(),
                        "time_end": s.time_end.isoformat(),
                        "display_time": f"{s.time_start.strftime('%I:%M %p')} - {s.time_end.strftime('%I:%M %p')}".lstrip('0'),
                        "subject_name": s.subject.name,
                        "teacher_name": s.teacher.name,
                        "section_name": s.section.name
                    }
                    for s in restored_schedules
                ],
                "subject_progress_updates": subject_progress_updates,  # NEW
                "undo_available": len(self.undo_stack) > 0,
                "redo_available": len(self.redo_stack) > 0,
                "operation_id": f"undo_{datetime.now().timestamp()}"
            }
            
        except Exception as e:
            logger.error(f"Undo operation failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "undo_failed"
            }
    
    def redo_last_operation(self) -> Dict[str, Any]:
        """Redo the last undone operation with progress tracking"""
        if not self.redo_stack:
            return {
                "success": False, 
                "error": "Nothing to redo",
                "error_type": "empty_redo_stack"
            }
        
        last_states = self.redo_stack.pop()
        
        # Store current states for undo
        current_states = []
        for state in last_states:
            schedule = crud.get_schedule(self.db, state['id'])
            if schedule:
                current_states.append({
                    'id': state['id'],
                    'day': schedule.day,
                    'time_start': schedule.time_start,
                    'time_end': schedule.time_end,
                    'section_id': schedule.section_id,
                    'teacher_id': schedule.teacher_id
                })
        
        if current_states:
            self.undo_stack.append(current_states)
        
        # Apply the redone states
        updates = []
        for state in last_states:
            updates.append({
                'id': state['id'],
                'day': state['day'],
                'time_start': state['time_start'],
                'time_end': state['time_end']
            })
        
        try:
            restored_schedules = crud.update_schedule_bulk(self.db, updates)
            
            # Get progress updates for redone subjects (NEW)
            subject_progress_updates = []
            for schedule in restored_schedules:
                try:
                    progress = self.progress_tracker.get_subject_progress(
                        schedule.section_id,
                        schedule.subject_id,
                        schedule.academic_year_id
                    )
                    subject_progress_updates.append(progress.dict())
                except Exception as e:
                    logger.warning(f"Could not get progress for redone schedule {schedule.id}: {e}")
            
            return {
                "success": True,
                "message": f"Redo completed for {len(restored_schedules)} schedules",
                "restored_schedules": [
                    {
                        "id": s.id,
                        "day": s.day,
                        "time_start": s.time_start.isoformat(),
                        "time_end": s.time_end.isoformat(),
                        "display_time": f"{s.time_start.strftime('%I:%M %p')} - {s.time_end.strftime('%I:%M %p')}".lstrip('0'),
                        "subject_name": s.subject.name,
                        "teacher_name": s.teacher.name,
                        "section_name": s.section.name
                    }
                    for s in restored_schedules
                ],
                "subject_progress_updates": subject_progress_updates,  # NEW
                "undo_available": len(self.undo_stack) > 0,
                "redo_available": len(self.redo_stack) > 0,
                "operation_id": f"redo_{datetime.now().timestamp()}"
            }
            
        except Exception as e:
            logger.error(f"Redo operation failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "error_type": "redo_failed"
            }
    
    def _push_undo_state(self, states: List[Dict]):
        """Push state to undo stack with size management"""
        self.undo_stack.append(states)
        if len(self.undo_stack) > self.max_stack_size:
            self.undo_stack.pop(0)
        # Clear redo stack when new operation is performed
        self.redo_stack.clear()
    
    def get_operation_history(self) -> Dict[str, Any]:
        """Get undo/redo history for frontend display"""
        return {
            "undo_count": len(self.undo_stack),
            "redo_count": len(self.redo_stack),
            "can_undo": len(self.undo_stack) > 0,
            "can_redo": len(self.redo_stack) > 0,
            "max_stack_size": self.max_stack_size
        }
    
    def clear_history(self) -> Dict[str, Any]:
        """Clear operation history"""
        self.undo_stack.clear()
        self.redo_stack.clear()
        return {
            "success": True,
            "message": "Operation history cleared"
        }

# =============================================================================
# MAIN SCHEDULER CLASS WITH ALL ENHANCEMENTS
# =============================================================================

class Scheduler:
    """Base scheduler class with actual hours calculation and progress tracking"""
    
    def __init__(self, db: Session):
        self.db = db
        self.conflict_detector = ConflictDetector(db)
        self.conflict_visualizer = FrontendConflictVisualizer(db)
        self.drag_drop_manager = FrontendDragDropManager(db)
        self.progress_tracker = SubjectProgressTracker(db)
    
    def create_schedule_with_validation(self, schedule: schemas.ScheduleCreate) -> schemas.SchedulingResult:
        """Create schedule with comprehensive validation and progress tracking"""
        # Auto-use active academic year if not specified
        if not schedule.academic_year_id:
            try:
                schedule.academic_year_id = crud.get_active_academic_year_id(self.db)
            except ValueError as e:
                return schemas.SchedulingResult(
                    success=False,
                    message=str(e),
                    conflicts=[],
                    visualization_data={"error": str(e)}
                )
        
        # Validate semester consistency
        subject = crud.get_subject(self.db, schedule.subject_id)
        if subject:
            level_info = crud.get_level_semester_info(self.db, subject.level_id)
            if level_info['has_semesters'] and not subject.semester_id:
                return schemas.SchedulingResult(
                    success=False,
                    message=f"SHS subject requires a semester",
                    conflicts=[],
                    visualization_data={"error": "SHS subject requires a semester"}
                )
        
        # Get real-time conflict visualization with progress tracking
        conflict_preview = self.conflict_visualizer.get_conflict_preview(schedule)
        
        # Check for conflicts
        time_conflicts = self.conflict_detector.check_time_conflict(schedule)
        overload_conflicts = self.conflict_detector.check_teacher_overload_conflict(schedule)
        all_conflicts = time_conflicts + overload_conflicts
        
        if all_conflicts:
            return schemas.SchedulingResult(
                success=False,
                message="Scheduling conflicts detected",
                conflicts=all_conflicts,
                visualization_data=conflict_preview,
                subject_progress=conflict_preview.get("subject_progress")
            )
        
        # Create the schedule
        try:
            db_schedule = crud.create_schedule(self.db, schedule)
            
            # Get updated subject progress
            updated_progress = self.progress_tracker.get_subject_progress(
                schedule.section_id, 
                schedule.subject_id, 
                schedule.academic_year_id
            )
            
            # Enhanced success response for frontend
            success_visualization = conflict_preview.copy()
            success_visualization.update({
                "success": True,
                "schedule_created": {
                    "id": db_schedule.id,
                    "day": db_schedule.day,
                    "time_start": db_schedule.time_start.isoformat(),
                    "time_end": db_schedule.time_end.isoformat(),
                    "subject_name": db_schedule.subject.name,
                    "teacher_name": db_schedule.teacher.name,
                    "section_name": db_schedule.section.name
                }
            })
            
            return schemas.SchedulingResult(
                success=True,
                message="Schedule created successfully",
                schedule=db_schedule.__dict__,
                visualization_data=success_visualization,
                subject_progress=updated_progress.dict()
            )
        except Exception as e:
            logger.error(f"Schedule creation failed: {e}")
            return schemas.SchedulingResult(
                success=False,
                message=f"Error creating schedule: {str(e)}",
                conflicts=[],
                visualization_data=conflict_preview,
                subject_progress=conflict_preview.get("subject_progress")
            )
    
    def validate_schedule_update(self, schedule_id: int, schedule: schemas.ScheduleCreate) -> List[schemas.ConflictDetail]:
        """Validate schedule update for drag-drop operations"""
        # Get existing schedule to exclude from conflict checks
        existing_schedule = crud.get_schedule(self.db, schedule_id)
        
        if not existing_schedule:
            return [schemas.ConflictDetail(type="not_found", message="Schedule not found")]
        
        # Get subject for semester info
        subject = crud.get_subject(self.db, schedule.subject_id)
        if not subject:
            return []
        
        level_info = crud.get_level_semester_info(self.db, subject.level_id)
        
        conflicts = []
        
        # Section conflict check (excluding current schedule)
        section_query = self.conflict_detector._build_base_conflict_query(
            schedule,
            and_(
                models.Schedule.section_id == schedule.section_id,
                models.Schedule.id != schedule_id
            ),
            level_info,
            subject.semester_id
        )
        
        conflicting_schedule = self.db.execute(section_query).scalar_one_or_none()
        if conflicting_schedule:
            conflicts.append(schemas.ConflictDetail(
                type="section_conflict",
                message="Section already has class at this time",
                conflicting_schedule=conflicting_schedule.__dict__
            ))
        
        # Teacher conflict check (excluding current schedule)
        teacher_query = self.conflict_detector._build_base_conflict_query(
            schedule,
            and_(
                models.Schedule.teacher_id == schedule.teacher_id,
                models.Schedule.id != schedule_id
            ),
            level_info,
            subject.semester_id
        )
        
        conflicting_teacher_schedule = self.db.execute(teacher_query).scalar_one_or_none()
        if conflicting_teacher_schedule:
            conflicts.append(schemas.ConflictDetail(
                type="teacher_conflict",
                message="Teacher already teaching at this time",
                conflicting_schedule=schemas.Schedule.from_orm(conflicting_teacher_schedule)
            ))
        
        return conflicts
    
    def get_scheduled_subjects(self, section_id: int, academic_year_id: int) -> List[schemas.Subject]:
        """Get all subjects currently scheduled for a section"""
        schedules = crud.get_schedules(self.db,
            filter=schemas.ScheduleFilter(
                academic_year_id=academic_year_id,
                section_id=section_id
            )
        )
        
        # Use set to avoid duplicates (in case subject scheduled multiple times)
        scheduled_subjects = []
        seen_subject_ids = set()
        
        for schedule in schedules:
            if schedule.subject.id not in seen_subject_ids:
                scheduled_subjects.append(schedule.subject)
                seen_subject_ids.add(schedule.subject.id)
                
        return scheduled_subjects
    
    # NEW METHODS FOR ACTUAL HOURS CALCULATION
    def calculate_teacher_actual_hours(self, teacher_id: int, academic_year_id: int, semester_id: Optional[int] = None) -> float:
        """Calculate actual teaching hours for a teacher"""
        return self.conflict_detector.calculate_teacher_actual_hours(teacher_id, academic_year_id, semester_id)
    
    def get_teacher_actual_load(self, teacher_id: int, academic_year_id: int) -> schemas.TeacherActualLoadResponse:
        """Get teacher's actual load information"""
        actual_hours = self.calculate_teacher_actual_hours(teacher_id, academic_year_id)
        
        teacher = crud.get_teacher(self.db, teacher_id)
        if not teacher:
            raise ValueError(f"Teacher {teacher_id} not found")
        
        max_hours = SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME if teacher.type == schemas.TeacherType.FULL_TIME else SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME
        
        # Get schedules count
        schedules = crud.get_schedules(self.db, schemas.ScheduleFilter(
            teacher_id=teacher_id,
            academic_year_id=academic_year_id
        ))
        
        utilization_percentage = (actual_hours / max_hours * 100) if max_hours > 0 else 0
        
        return schemas.TeacherActualLoadResponse(
            teacher_id=teacher_id,
            actual_hours=round(actual_hours, 2),
            max_hours=max_hours,
            utilization_percentage=round(utilization_percentage, 1),
            is_overloaded=actual_hours > max_hours,
            schedules_count=len(schedules)
        )
    
    # NEW METHODS FOR SUBJECT PROGRESS TRACKING
    def get_subject_progress(self, section_id: int, subject_id: int, academic_year_id: int) -> schemas.SubjectProgressResponse:
        """Get detailed progress for a specific subject - FIXED VERSION"""
        try:
            subject = crud.get_subject(self.db, subject_id)
            if not subject:
                logger.error(f"Subject {subject_id} not found")
                raise ValueError(f"Subject {subject_id} not found")
            
            # DEBUG: Log what we're looking for
            logger.info(f"🔍 Getting progress for subject {subject_id} in section {section_id}")
            
            # Get ONLY schedules for this specific subject in this section
            schedules = crud.get_schedules(self.db, schemas.ScheduleFilter(
                section_id=section_id,
                subject_id=subject_id,  # This should filter for the specific subject only
                academic_year_id=academic_year_id
            ))
            
            # DEBUG: Log what schedules we found
            logger.info(f"📊 Found {len(schedules)} schedules for subject {subject_id}")
            for schedule in schedules:
                logger.info(f"   - Schedule {schedule.id}: {schedule.time_start} to {schedule.time_end}")
            
            # Calculate total scheduled time for THIS SUBJECT ONLY
            total_scheduled_hours = 0.0
            session_details = []
            
            for schedule in schedules:
                try:
                    duration_hours = SchedulingConfig.calculate_duration_hours(
                        schedule.time_start, schedule.time_end
                    )
                    total_scheduled_hours += duration_hours
                    
                    session_details.append({
                        "schedule_id": schedule.id,
                        "day": schedule.day,
                        "time_start": schedule.time_start.isoformat(),
                        "time_end": schedule.time_end.isoformat(),
                        "duration_hours": round(duration_hours, 2),
                        "teacher_name": schedule.teacher.name if schedule.teacher else "Unknown"
                    })
                except Exception as e:
                    logger.warning(f"Error processing schedule {schedule.id}: {e}")
                    continue
            
            # Calculate progress for this subject
            required_hours = SchedulingConfig.load_units_to_hours(subject.load)
            progress_percentage = (total_scheduled_hours / required_hours * 100) if required_hours > 0 else 0
            missing_hours = max(0, required_hours - total_scheduled_hours)
            
            # DEBUG: Log the calculation
            logger.info(f"📈 Progress calculation: {total_scheduled_hours}h / {required_hours}h = {progress_percentage}%")
            
            # Generate smart session suggestions
            suggestions = self._generate_session_suggestions(subject, total_scheduled_hours, required_hours)
            
            return schemas.SubjectProgressResponse(
                subject_id=subject_id,
                subject_name=subject.name,
                required_hours=required_hours,
                scheduled_hours=round(total_scheduled_hours, 2),
                progress_percentage=round(progress_percentage, 1),
                is_complete=total_scheduled_hours >= required_hours,
                missing_hours=round(missing_hours, 2),
                sessions_count=len(schedules),
                sessions=session_details,
                suggested_sessions=suggestions
            )
            
        except Exception as e:
            logger.error(f"Error in get_subject_progress for subject {subject_id}, section {section_id}: {e}")
            # Return a safe default response
            subject = crud.get_subject(self.db, subject_id)
            if subject:
                return schemas.SubjectProgressResponse(
                    subject_id=subject_id,
                    subject_name=subject.name,
                    required_hours=SchedulingConfig.load_units_to_hours(subject.load),
                    scheduled_hours=0.0,
                    progress_percentage=0.0,
                    is_complete=False,
                    missing_hours=SchedulingConfig.load_units_to_hours(subject.load),
                    sessions_count=0,
                    sessions=[],
                    suggested_sessions=[]
                )
            else:
                # If subject doesn't exist, return minimal response
                return schemas.SubjectProgressResponse(
                    subject_id=subject_id,
                    subject_name="Unknown Subject",
                    required_hours=0.0,
                    scheduled_hours=0.0,
                    progress_percentage=0.0,
                    is_complete=False,
                    missing_hours=0.0,
                    sessions_count=0,
                    sessions=[],
                    suggested_sessions=[]
                )
    
    def check_subject_load_compliance(self, section_id: int, subject_id: int, academic_year_id: int) -> schemas.LoadComplianceCheck:
        """Check if subject load requirements are met"""
        return self.progress_tracker.check_load_compliance(section_id, subject_id, academic_year_id)


    def get_schedule_preview(self, schedule: schemas.ScheduleCreate) -> Dict[str, Any]:
        """Get comprehensive preview for frontend before creation"""
        try:
            return self.conflict_visualizer.get_conflict_preview(schedule)
        except Exception as e:
            logger.error(f"Schedule preview failed: {e}")
            # Return a safe default preview response
            return {
                "has_conflicts": True,
                "conflicts": [{
                    "type": "preview_error",
                    "message": f"Preview generation failed: {str(e)}",
                    "severity": "high"
                }],
                "suggestions": [],
                "quality_metrics": {
                    "overall_score": 0,
                    "time_score": 0,
                    "specialization_score": 0,
                    "load_score": 0,
                    "progress_score": 0,
                    "conflict_free": False,
                    "load_compliant": False
                },
                "visualization_data": {
                    "proposed_schedule": {
                        "id": "proposed",
                        "day": schedule.day,
                        "time_start": schedule.time_start.isoformat(),
                        "time_end": schedule.time_end.isoformat(),
                        "section_id": schedule.section_id,
                        "teacher_id": schedule.teacher_id,
                        "type": "proposed",
                        "color": "#ff6b6b"
                    },
                    "conflicting_schedules": [],
                    "time_grid": [],
                    "day_order": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
                },
                "subject_progress": {
                    "available": False,
                    "message": "Progress data not available due to preview error"
                },
                "confidence_level": "very_low",
                "can_proceed": False
            }
    
    def validate_drag_drop(self, schedule_id: int, new_day: str, new_start: time, new_end: time) -> Dict[str, Any]:
        """Validate drag-drop operation for frontend"""
        return self.drag_drop_manager.validate_drag_drop(schedule_id, new_day, new_start, new_end)
    
    def execute_drag_drop(self, schedule_id: int, new_day: str, new_start: time, new_end: time) -> Dict[str, Any]:
        """Execute drag-drop operation for frontend"""
        return self.drag_drop_manager.execute_drag_drop(schedule_id, new_day, new_start, new_end)
    
    def batch_drag_drop(self, schedule_moves: List[Dict]) -> Dict[str, Any]:
        """Execute multiple drag-drop operations for frontend"""
        return self.drag_drop_manager.batch_drag_drop(schedule_moves)
    
    def undo_operation(self) -> Dict[str, Any]:
        """Undo last operation for frontend"""
        return self.drag_drop_manager.undo_last_operation()
    
    def redo_operation(self) -> Dict[str, Any]:
        """Redo last undone operation for frontend"""
        return self.drag_drop_manager.redo_last_operation()
    
    def get_operation_history(self) -> Dict[str, Any]:
        """Get undo/redo history for frontend"""
        return self.drag_drop_manager.get_operation_history()
    
    def clear_operation_history(self) -> Dict[str, Any]:
        """Clear operation history for frontend"""
        return self.drag_drop_manager.clear_history()
    

    def get_teacher_load_info(self, teacher_id: int, academic_year_id: int) -> Dict[str, Any]:
        """Get teacher load information for frontend display - ROBUST VERSION"""
        try:
            # Try to get the breakdown from conflict detector
            load_info = self.conflict_detector.get_teacher_load_breakdown(teacher_id, academic_year_id)
            
            # If we got valid data, return it
            if load_info and 'teacher_id' in load_info:
                return load_info
                
            # If we got empty dict or invalid data, create default
            teacher = crud.get_teacher(self.db, teacher_id)
            if not teacher:
                return {}
                
            max_hours = SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME if teacher.type == schemas.TeacherType.FULL_TIME else SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME
            
            return {
                "teacher_id": teacher_id,
                "teacher_name": teacher.name,
                "teacher_type": teacher.type.value,
                "max_hours": max_hours,
                "jhs_hours": 0,
                "shs_semester_1_hours": 0,
                "shs_semester_2_hours": 0,
                "total_shs_hours": 0,
                "total_all_hours": 0,
                "is_overloaded": False,
                "semester_1_overloaded": False,
                "semester_2_overloaded": False,
                "utilization_percentage": 0,
                "schedules_count": 0
            }
            
        except Exception as e:
            logger.error(f"Error in get_teacher_load_info for teacher {teacher_id}: {e}")
            # Return safe default
            teacher = crud.get_teacher(self.db, teacher_id)
            if teacher:
                max_hours = SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME if teacher.type == schemas.TeacherType.FULL_TIME else SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME
                return {
                    "teacher_id": teacher_id,
                    "teacher_name": teacher.name,
                    "teacher_type": teacher.type.value,
                    "max_hours": max_hours,
                    "jhs_hours": 0,
                    "shs_semester_1_hours": 0,
                    "shs_semester_2_hours": 0,
                    "total_shs_hours": 0,
                    "total_all_hours": 0,
                    "is_overloaded": False,
                    "semester_1_overloaded": False,
                    "semester_2_overloaded": False,
                    "utilization_percentage": 0,
                    "schedules_count": 0
                }
            return {}
# =============================================================================
# ENHANCED SCHEDULER WITH CURRICULUM VALIDATION
# =============================================================================

class EnhancedScheduler(Scheduler):
    """Extended scheduler with curriculum validation and progress tracking"""
    
    def __init__(self, db: Session):
        super().__init__(db)
        self.draft_manager = draft_manager
    
    def get_curriculum_requirements(self, section_id: int) -> List[schemas.Subject]:
        """Get required subjects for a section based on level and strand"""
        section = crud.get_section(self.db, section_id)
        if not section:
            raise ValueError(f"Section {section_id} not found")
        
        # JHS: All subjects in the level
        if not section.level.has_semesters:
            subjects = crud.get_subjects(self.db, 
                filter=schemas.SubjectFilter(level_id=section.level_id)
            )
        # SHS: All subjects in the level AND strand
        else:
            if not section.strand_id:
                raise ValueError(f"SHS section {section_id} must have a strand")
            
            subjects = crud.get_subjects(self.db,
                filter=schemas.SubjectFilter(
                    level_id=section.level_id,
                    strand_id=section.strand_id
                )
            )
        
        return subjects
    
    def validate_subject_for_section(self, section_id: int, subject_id: int) -> schemas.CurriculumValidationResult:
        """Validate if a subject belongs to section's curriculum"""
        required_subjects = self.get_curriculum_requirements(section_id)
        subject = crud.get_subject(self.db, subject_id)
        
        if not subject:
            return schemas.CurriculumValidationResult(
                subject=None,
                is_required=False,
                reason="Subject not found"
            )
        
        # Check if subject is in required list
        is_required = any(req_subj.id == subject_id for req_subj in required_subjects)
        
        if is_required:
            return schemas.CurriculumValidationResult(
                subject=subject,
                is_required=True,
                reason="Subject matches section curriculum requirements"
            )
        else:
            return schemas.CurriculumValidationResult(
                subject=subject,
                is_required=False,
                reason="Subject not in section curriculum requirements"
            )
    
    def get_scheduling_progress(self, section_id: int, academic_year_id: int) -> schemas.SchedulingProgress:
        """Get comprehensive scheduling progress for a section"""
        # Get required subjects
        required_subjects = self.get_curriculum_requirements(section_id)
        
        # Get currently scheduled subjects
        scheduled_subjects = self.get_scheduled_subjects(section_id, academic_year_id)
        
        # Calculate progress
        scheduled_ids = {subj.id for subj in scheduled_subjects}
        required_ids = {subj.id for subj in required_subjects}
        
        unscheduled_ids = required_ids - scheduled_ids
        unscheduled_subjects = [subj for subj in required_subjects if subj.id in unscheduled_ids]
        
        total_required = len(required_subjects)
        scheduled_count = len(scheduled_subjects)
        completion_percentage = (scheduled_count / total_required * 100) if total_required > 0 else 0
        
        return schemas.SchedulingProgress(
            section_id=section_id,
            academic_year_id=academic_year_id,
            total_required_subjects=total_required,
            scheduled_subjects_count=scheduled_count,
            unscheduled_subjects_count=len(unscheduled_subjects),
            completion_percentage=round(completion_percentage, 1),
            scheduled_subjects=scheduled_subjects,
            unscheduled_subjects=unscheduled_subjects
        )
    
    def create_schedule_with_curriculum_validation(self, schedule: schemas.ScheduleCreate) -> schemas.SchedulingResult:
        """Enhanced schedule creation with curriculum validation"""
        
        # Validate subject belongs to section curriculum
        validation = self.validate_subject_for_section(schedule.section_id, schedule.subject_id)
        
        if not validation.is_required:
            return schemas.SchedulingResult(
                success=False,
                message=f"Subject validation failed: {validation.reason}",
                conflicts=[schemas.ConflictDetail(
                    type="curriculum_validation",
                    message=validation.reason
                )]
            )
        
        # Proceed with normal scheduling validation
        return super().create_schedule_with_validation(schedule)

print("✅ Enhanced scheduler.py with actual hours calculation and progress tracking")