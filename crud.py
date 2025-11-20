# filename: crud.py
from sqlalchemy import select, and_, or_, func, text
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional, Dict, Any
from datetime import datetime, time
import hashlib

import models
import schemas

# Make sure this import exists for the Schedule model
from models import Schedule, AcademicYear, Teacher, Section, Subject, TeacherAvailability, Level, Strand, CoreSubject, User, Notification, Semester

# =============================================================================
# LEVEL CRUD OPERATIONS
# =============================================================================

def get_level(db: Session, level_id: int):
    """Get a specific level by ID"""
    result = db.execute(
        select(models.Level).where(models.Level.id == level_id)
    )
    return result.scalar_one_or_none()

def get_level_by_name(db: Session, level_name: str):
    """Get a level by name"""
    result = db.execute(
        select(models.Level).where(models.Level.name == level_name)
    )
    return result.scalar_one_or_none()

def get_levels(db: Session):
    result = db.execute(select(models.Level))
    return result.scalars().all()

def get_level_semester_info(db: Session, level_id: int) -> Dict[str, Any]:
    """Get semester information for a level"""
    level = get_level(db, level_id)
    if not level:
        return {"has_semesters": False, "semesters_required": False}

    return {
        "has_semesters": level.has_semesters,
        "semesters_required": level.has_semesters,
        "level_name": level.name
    }

def is_shs_level(db: Session, level_id: int) -> bool:
    """Check if a level is SHS (has semesters)"""
    level = get_level(db, level_id)
    return level and level.has_semesters

def initialize_levels_semester_awareness(db: Session):
    """Initialize levels with proper semester configuration"""
    levels_data = [
        {"id": 1, "name": "Grade 7", "has_semesters": False},
        {"id": 2, "name": "Grade 8", "has_semesters": False},
        {"id": 3, "name": "Grade 9", "has_semesters": False},
        {"id": 4, "name": "Grade 10", "has_semesters": False},
        {"id": 5, "name": "Grade 11", "has_semesters": True},
        {"id": 6, "name": "Grade 12", "has_semesters": True},
    ]

    for level_data in levels_data:
        existing = db.execute(
            select(models.Level).where(models.Level.id == level_data["id"])
        ).scalar_one_or_none()

        if existing:
            existing.has_semesters = level_data["has_semesters"]
        else:
            db_level = models.Level(**level_data)
            db.add(db_level)

    db.commit()

# =============================================================================
# ACADEMIC YEAR CRUD OPERATIONS
# =============================================================================

def get_academic_year(db: Session, academic_year_id: int):
    """Get a specific academic year by ID"""
    return db.query(models.AcademicYear).filter(models.AcademicYear.id == academic_year_id).first()

def get_academic_years(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.AcademicYear).order_by(models.AcademicYear.start_date.desc()).offset(skip).limit(limit).all()

def get_academic_years_lazy(db: Session, skip: int = 0, limit: int = 100):
    """Get academic years with lazy loading support"""
    query = db.query(models.AcademicYear).order_by(models.AcademicYear.start_date.desc())
    
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {
        "items": items,
        "total": total,
        "has_more": (skip + limit) < total,
        "skip": skip,
        "limit": limit
    }

def create_academic_year(db: Session, academic_year: schemas.AcademicYearCreate):
    # === ADD THIS DUPLICATE CHECK ===
    from sqlalchemy import select, and_

    # Check for existing academic year with same dates
    existing_year = db.execute(
        select(models.AcademicYear).where(
            and_(
                models.AcademicYear.start_date == academic_year.start_date,
                models.AcademicYear.end_date == academic_year.end_date
            )
        )
    ).scalar_one_or_none()

    if existing_year:
        raise ValueError(
            f"Academic year with dates {academic_year.start_date} to "
            f"{academic_year.end_date} already exists (ID: {existing_year.id})"
        )
    # === END OF ADDED CODE ===

    # Rest of your existing function continues here...
    db_academic_year = models.AcademicYear(**academic_year.dict())
    db.add(db_academic_year)
    db.commit()
    db.refresh(db_academic_year)
    return db_academic_year

def update_academic_year(db: Session, academic_year_id: int, academic_year: schemas.AcademicYearUpdate):
    db_academic_year = get_academic_year(db, academic_year_id)
    if db_academic_year:
        update_data = academic_year.dict(exclude_unset=True)

        # Handle active status change - deactivate others if setting as active
        if update_data.get('status') == schemas.AcademicYearStatus.ACTIVE:
            db.query(models.AcademicYear).filter(models.AcademicYear.status == 'active').update({"status": "inactive"})

        for field, value in update_data.items():
            setattr(db_academic_year, field, value)

        db.commit()
        db.refresh(db_academic_year)
    return db_academic_year

def delete_academic_year(db: Session, academic_year_id: int):
    db_academic_year = get_academic_year(db, academic_year_id)
    if db_academic_year:
        # First, delete all associated schedules to avoid ghost data
        deleted_schedules_count = db.query(models.Schedule).filter(models.Schedule.academic_year_id == academic_year_id).delete()

        # Then delete the academic year
        db.delete(db_academic_year)
        db.commit()

        # Return info about what was deleted
        return {
            "deleted_schedules_count": deleted_schedules_count
        }
    return None

def set_academic_year_active(db: Session, academic_year_id: int):
    """Set a specific academic year as active and deactivate all others"""
    db_academic_year = get_academic_year(db, academic_year_id)
    if not db_academic_year:
        return None

    try:
        # Deactivate all academic years
        db.query(models.AcademicYear).update({"status": 'inactive'})

        # Activate the specified one
        db_academic_year.status = schemas.AcademicYearStatus.ACTIVE
        db.commit()
        db.refresh(db_academic_year)

        return db_academic_year
    except Exception as e:
        db.rollback()
        raise e

def get_active_academic_year(db: Session):
    return db.query(models.AcademicYear).filter(models.AcademicYear.status == 'active').first()

def get_active_academic_year_id(db: Session) -> int:
    """Get the active academic year ID - used across the system"""
    active_year = get_active_academic_year(db)
    if not active_year:
        raise ValueError("No active academic year found")
    return active_year.id

# =============================================================================
# TEACHER CRUD OPERATIONS
# =============================================================================

def get_teachers(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Teacher).options(joinedload(models.Teacher.specialization)).offset(skip).limit(limit).all()

def get_teachers_lazy(db: Session, skip: int = 0, limit: int = 100):
    """Get teachers with lazy loading support"""
    query = db.query(models.Teacher).options(joinedload(models.Teacher.specialization))
    
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {
        "items": items,
        "total": total,
        "has_more": (skip + limit) < total,
        "skip": skip,
        "limit": limit
    }

def get_teacher(db: Session, teacher_id: int):
    return db.query(models.Teacher).options(joinedload(models.Teacher.specialization)).filter(models.Teacher.id == teacher_id).first()

def get_teacher_by_email(db: Session, email: str):
    """Get teacher by email for frontend validation"""
    return db.query(models.Teacher).filter(models.Teacher.email == email).first()

def create_teacher(db: Session, teacher: schemas.TeacherCreate):
    # Only check for duplicate email if email is provided and not empty
    if teacher.email and teacher.email.strip():
        existing = get_teacher_by_email(db, teacher.email)
        if existing:
            raise ValueError(f"Teacher with email '{teacher.email}' already exists")
    
    # Convert teacher to dict and handle null email
    teacher_data = teacher.dict()
    
    # If email is None, set it to empty string
    if teacher_data.get('email') is None:
        teacher_data['email'] = ""
    
    db_teacher = models.Teacher(**teacher_data)
    db.add(db_teacher)
    db.commit()
    db.refresh(db_teacher)
    return db_teacher

def update_teacher(db: Session, teacher_id: int, teacher: schemas.TeacherUpdate):
    db_teacher = get_teacher(db, teacher_id)
    if db_teacher:
        update_data = teacher.dict(exclude_unset=True)
        
        # Handle email conversion if it's in the update
        if 'email' in update_data and update_data['email'] is None:
            update_data['email'] = ""
            
        if 'email' in update_data and update_data['email']:
            existing = get_teacher_by_email(db, update_data['email'])
            if existing and existing.id != teacher_id:
                raise ValueError(f"Teacher with email '{update_data['email']}' already exists")
                
        for field, value in update_data.items():
            setattr(db_teacher, field, value)
        db.commit()
        db.refresh(db_teacher)
    return db_teacher

def delete_teacher(db: Session, teacher_id: int):
    db_teacher = get_teacher(db, teacher_id)
    if db_teacher:
        # First, remove teacher from any advisory roles
        advisory_sections = db.execute(
            select(models.Section).where(models.Section.adviser_id == teacher_id)
        ).scalars().all()
        
        for section in advisory_sections:
            section.adviser_id = None
        
        # Delete all associated teacher availability records
        db.query(models.TeacherAvailability).filter(models.TeacherAvailability.teacher_id == teacher_id).delete()

        # Then delete the teacher
        db.delete(db_teacher)
        db.commit()

        # Return info about what was affected
        return {
            "teacher": db_teacher,
            "advisory_sections_cleared": len(advisory_sections),
            "advisory_section_names": [section.name for section in advisory_sections]
        }
    return None

def bulk_create_teachers(db: Session, teachers: List[schemas.TeacherCreate]):
    """Create multiple teachers at once"""
    created = []
    errors = []
    
    for teacher_data in teachers:
        try:
            # Check for duplicates
            existing = get_teacher_by_email(db, teacher_data.email)
            if existing:
                errors.append({
                    "teacher": teacher_data.dict(),
                    "error": f"Teacher with email '{teacher_data.email}' already exists"
                })
                continue
                
            db_teacher = create_teacher(db, teacher_data)
            created.append(db_teacher)
            
        except Exception as e:
            errors.append({
                "teacher": teacher_data.dict(),
                "error": str(e)
            })
    
    return {
        "created": created,
        "errors": errors,
        "success_count": len(created),
        "error_count": len(errors)
    }

def bulk_update_teachers(db: Session, updates: List[Dict[str, Any]]):
    """Update multiple teachers at once"""
    updated = []
    errors = []
    
    for update_data in updates:
        try:
            teacher_id = update_data['id']
            update_schema = schemas.TeacherUpdate(**{k: v for k, v in update_data.items() if k != 'id'})
            updated_teacher = update_teacher(db, teacher_id, update_schema)
            if updated_teacher:
                updated.append(updated_teacher)
        except Exception as e:
            errors.append({
                "teacher_id": update_data.get('id'),
                "error": str(e)
            })
    
    return {
        "updated": updated,
        "errors": errors
    }

# =============================================================================
# TEACHER AVAILABILITY CRUD OPERATIONS
# =============================================================================

def get_teacher_availability(db: Session, teacher_id: int):
    return db.query(models.TeacherAvailability).filter(models.TeacherAvailability.teacher_id == teacher_id).order_by(
            models.TeacherAvailability.day,
            models.TeacherAvailability.time_start
        ).all()

def create_teacher_availability(db: Session, availability: schemas.TeacherAvailabilityCreate):
    # Validate time order
    if availability.time_start >= availability.time_end:
        raise ValueError("Start time must be before end time")

    db_availability = models.TeacherAvailability(**availability.dict())
    db.add(db_availability)
    db.commit()
    db.refresh(db_availability)
    return db_availability

def delete_teacher_availability(db: Session, availability_id: int):
    db_availability = db.query(models.TeacherAvailability).filter(models.TeacherAvailability.id == availability_id).first()
    if db_availability:
        db.delete(db_availability)
        db.commit()
    return db_availability

# Enhanced Teacher Availability Operations
def create_full_time_availability(db: Session, request: schemas.FullTimeAvailabilityRequest):
    """Create full-time availability for a teacher (all specified days with same hours)"""
    created = []
    failed = []

    # Validate time range
    if request.work_hours_start >= request.work_hours_end:
        raise ValueError("Start time must be before end time")

    for day in request.work_days:
        try:
            # Check if availability already exists for this day and time
            existing = db.query(models.TeacherAvailability).filter(
                    models.TeacherAvailability.teacher_id == request.teacher_id,
                    models.TeacherAvailability.day == day.value,
                    models.TeacherAvailability.time_start == request.work_hours_start,
                    models.TeacherAvailability.time_end == request.work_hours_end
                ).first()

            if existing:
                failed.append({
                    "day": day.value,
                    "error": "Availability already exists for this time slot"
                })
                continue

            # Create availability slot
            availability_data = {
                "teacher_id": request.teacher_id,
                "day": day.value,
                "time_start": request.work_hours_start,
                "time_end": request.work_hours_end
            }

            db_availability = models.TeacherAvailability(**availability_data)
            db.add(db_availability)
            created.append(db_availability)

        except Exception as e:
            db.rollback()
            failed.append({
                "day": day.value,
                "error": str(e)
            })
    db.commit()
    for av in created:
        db.refresh(av)

    return {
        "created": created,
        "failed": failed,
        "total_days": len(request.work_days),
        "successful": len(created),
        "failed_count": len(failed)
    }

def create_part_time_availability(db: Session, request: schemas.PartTimeAvailabilityRequest):
    """Create part-time availability with specific time slots"""
    created = []
    failed = []

    for slot in request.availability_slots:
        try:
            # Validate time order
            if slot.time_start >= slot.time_end:
                failed.append({
                    "slot": slot.dict(),
                    "error": "Start time must be before end time"
                })
                continue

            # Check for overlapping availability
            overlapping = db.query(models.TeacherAvailability).filter(
                    models.TeacherAvailability.teacher_id == request.teacher_id,
                    models.TeacherAvailability.day == slot.day.value,
                    or_(
                        and_(models.TeacherAvailability.time_start <= slot.time_start,
                             models.TeacherAvailability.time_end > slot.time_start),
                        and_(models.TeacherAvailability.time_start < slot.time_end,
                             models.TeacherAvailability.time_end >= slot.time_end),
                        and_(models.TeacherAvailability.time_start >= slot.time_start,
                             models.TeacherAvailability.time_end <= slot.time_end)
                    )
                ).first()

            if overlapping:
                failed.append({
                    "slot": slot.dict(),
                    "error": "Time slot overlaps with existing availability"
                })
                continue

            # Create availability
            availability_data = {
                "teacher_id": request.teacher_id,
                "day": slot.day.value,
                "time_start": slot.time_start,
                "time_end": slot.time_end
            }

            db_availability = models.TeacherAvailability(**availability_data)
            db.add(db_availability)
            created.append(db_availability)

        except Exception as e:
            failed.append({
                "slot": slot.dict(),
                "error": str(e)
            })

    # Commit all successful creations
    if created:
        db.commit()
        for availability in created:
            db.refresh(availability)

    return {
        "created": created,
        "failed": failed,
        "total_slots": len(request.availability_slots),
        "successful": len(created),
        "failed_count": len(failed)
    }

def create_teacher_with_availability(db: Session, request: schemas.TeacherWithAvailabilityCreate):
    """Create a teacher along with their availability in one transaction"""
    try:
        # First create the teacher with proper validation
        if not request.teacher_data.name or request.teacher_data.name.strip() == "":
            raise ValueError("Teacher name is required")
        
        # Convert teacher data to dict and handle null email
        teacher_data = request.teacher_data.dict()
        
        # If email is None, set it to empty string
        if teacher_data.get('email') is None:
            teacher_data['email'] = ""
            
        # Check for duplicate email if provided
        if teacher_data.get('email') and teacher_data['email'].strip():
            existing = get_teacher_by_email(db, teacher_data['email'])
            if existing:
                raise ValueError(f"Teacher with email '{teacher_data['email']}' already exists")
        
        # Create teacher
        db_teacher = models.Teacher(**teacher_data)
        db.add(db_teacher)
        db.flush()  # Flush to get the ID but don't commit yet
        
        # Then create availability based on type
        if request.availability_type == "full-time":
            work_days = request.full_time_days or [
                schemas.DayEnum.MONDAY, schemas.DayEnum.TUESDAY, schemas.DayEnum.WEDNESDAY,
                schemas.DayEnum.THURSDAY, schemas.DayEnum.FRIDAY
            ]
            work_start = request.full_time_start or time(8, 0)
            work_end = request.full_time_end or time(17, 0)

            full_time_request = schemas.FullTimeAvailabilityRequest(
                teacher_id=db_teacher.id,
                work_days=work_days,
                work_hours_start=work_start,
                work_hours_end=work_end
            )
            availability_result = create_full_time_availability(db, full_time_request)

        else:  # part-time
            if not request.availability_slots:
                raise ValueError("Part-time teachers require availability slots")

            part_time_request = schemas.PartTimeAvailabilityRequest(
                teacher_id=db_teacher.id,
                availability_slots=request.availability_slots
            )
            availability_result = create_part_time_availability(db, part_time_request)

        # Commit everything
        db.commit()
        db.refresh(db_teacher)
        
        return {
            "teacher": db_teacher,
            "availability": availability_result
        }
        
    except Exception as e:
        db.rollback()
        raise ValueError(f"Failed to create teacher with availability: {str(e)}")

def get_teacher_availability_summary(db: Session, teacher_id: int):
    """Get a summary of teacher availability by day"""
    availability = get_teacher_availability(db, teacher_id)

    # Group by day
    availability_by_day = {}
    for slot in availability:
        day = slot.day
        if day not in availability_by_day:
            availability_by_day[day] = []
        availability_by_day[day].append({
            "id": slot.id,
            "time_start": slot.time_start.strftime("%H:%M"),
            "time_end": slot.time_end.strftime("%H:%M")
        })

    return availability_by_day

def clear_teacher_availability(db: Session, teacher_id: int):
    """Remove all availability for a teacher"""
    deleted_count = db.query(models.TeacherAvailability).filter(models.TeacherAvailability.teacher_id == teacher_id).delete()
    db.commit()
    return deleted_count

# =============================================================================
# SECTION CRUD OPERATIONS (with adviser support)
# =============================================================================

def get_sections(db: Session, filter: Optional[schemas.SectionFilter] = None, skip: int = 0, limit: int = 100):
    query = db.query(models.Section).options(
        joinedload(models.Section.level),
        joinedload(models.Section.strand),
        joinedload(models.Section.adviser)
    )

    if filter:
        if filter.level_id:
            query = query.filter(models.Section.level_id == filter.level_id)
        if filter.strand_id:
            query = query.filter(models.Section.strand_id == filter.strand_id)
        if filter.adviser_id:
            query = query.filter(models.Section.adviser_id == filter.adviser_id)

    return query.offset(skip).limit(limit).all()

def get_sections_lazy(db: Session, filter: Optional[schemas.SectionFilter] = None, skip: int = 0, limit: int = 100):
    """Get sections with lazy loading support"""
    query = db.query(models.Section).options(
        joinedload(models.Section.level),
        joinedload(models.Section.strand),
        joinedload(models.Section.adviser)
    )

    if filter:
        if filter.level_id:
            query = query.filter(models.Section.level_id == filter.level_id)
        if filter.strand_id:
            query = query.filter(models.Section.strand_id == filter.strand_id)
        if filter.adviser_id:
            query = query.filter(models.Section.adviser_id == filter.adviser_id)

    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {
        "items": items,
        "total": total,
        "has_more": (skip + limit) < total,
        "skip": skip,
        "limit": limit
    }

def get_section(db: Session, section_id: int):
    return db.query(models.Section).options(
        joinedload(models.Section.level),
        joinedload(models.Section.strand),
        joinedload(models.Section.adviser)
    ).filter(models.Section.id == section_id).first()

def get_section_by_name(db: Session, section_name: str):
    """Get section by name for frontend validation"""
    return db.query(models.Section).filter(models.Section.name == section_name).first()

def create_section(db: Session, section: schemas.SectionCreate):
    """Create a section with comprehensive validation"""
    
    # 1. Check for duplicate section name
    existing = get_section_by_name(db, section.name)
    if existing:
        raise ValueError(f"Section with name '{section.name}' already exists")
    
    # 2. Validate level exists
    level = get_level(db, section.level_id)
    if not level:
        raise ValueError(f"Level with ID {section.level_id} does not exist")
    
    # 3. Enhanced strand validation based on level type
    if level.has_semesters:  # SHS level
        if not section.strand_id:
            raise ValueError(f"SHS level '{level.name}' requires a strand")
        
        # Validate strand exists
        strand = get_strand(db, section.strand_id)
        if not strand:
            raise ValueError(f"Strand with ID {section.strand_id} does not exist")
    else:  # JHS level
        if section.strand_id:
            raise ValueError(f"JHS level '{level.name}' should not have a strand")
    
    # 4. Validate adviser if provided
    if section.adviser_id:
        teacher = get_teacher(db, section.adviser_id)
        if not teacher:
            raise ValueError(f"Teacher with ID {section.adviser_id} does not exist")
        
        # NEW: Check if teacher is already an adviser for another section
        existing_advisory = db.execute(
            select(models.Section).where(models.Section.adviser_id == section.adviser_id)
        ).scalar_one_or_none()
        
        if existing_advisory:
            raise ValueError(f"Teacher '{teacher.name}' is already an adviser for section '{existing_advisory.name}'")
    
    db_section = models.Section(**section.dict())
    db.add(db_section)
    db.commit()
    db.refresh(db_section)
    return db_section

def update_section(db: Session, section_id: int, section: schemas.SectionUpdate):
    db_section = get_section(db, section_id)
    if db_section:
        update_data = section.dict(exclude_unset=True)
        
        # Check for duplicate name if updating
        if 'name' in update_data:
            existing = get_section_by_name(db, update_data['name'])
            if existing and existing.id != section_id:
                raise ValueError(f"Section with name '{update_data['name']}' already exists")
        
        # NEW: Check if new adviser is already advising another section
        if 'adviser_id' in update_data and update_data['adviser_id']:
            # If setting a new adviser, check if they're already an adviser elsewhere
            existing_advisory = db.execute(
                select(models.Section).where(
                    models.Section.adviser_id == update_data['adviser_id'],
                    models.Section.id != section_id  # Exclude current section
                )
            ).scalar_one_or_none()
            
            if existing_advisory:
                teacher = get_teacher(db, update_data['adviser_id'])
                raise ValueError(f"Teacher '{teacher.name}' is already an adviser for section '{existing_advisory.name}'")
                
        for field, value in update_data.items():
            setattr(db_section, field, value)
        db.commit()
        db.refresh(db_section)
    return db_section

def delete_section(db: Session, section_id: int):
    db_section = get_section(db, section_id)
    if db_section:
        db.delete(db_section)
        db.commit()
        return db_section
    return None

def bulk_create_sections(db: Session, sections: List[schemas.SectionCreate]):
    """Create multiple sections at once"""
    created = []
    errors = []
    
    for section_data in sections:
        try:
            # Check for duplicates
            existing = get_section_by_name(db, section_data.name)
            if existing:
                errors.append({
                    "section": section_data.dict(),
                    "error": f"Section '{section_data.name}' already exists"
                })
                continue
                
            db_section = create_section(db, section_data)
            created.append(db_section)
            
        except Exception as e:
            errors.append({
                "section": section_data.dict(),
                "error": str(e)
            })
    
    return {
        "created": created,
        "errors": errors,
        "success_count": len(created),
        "error_count": len(errors)
    }

# Adviser Management Functions
def get_sections_by_adviser(db: Session, teacher_id: int):
    """Get all sections where a teacher is the adviser"""
    return db.query(models.Section).filter(models.Section.adviser_id == teacher_id).all()

def set_section_adviser(db: Session, section_id: int, teacher_id: int):
    """Set or update the adviser for a section"""
    db_section = get_section(db, section_id)
    if db_section:
        db_section.adviser_id = teacher_id
        db.commit()
        db.refresh(db_section)
    return db_section

def remove_section_adviser(db: Session, section_id: int):
    """Remove the adviser from a section"""
    db_section = get_section(db, section_id)
    if db_section:
        db_section.adviser_id = None
        db.commit()
        db.refresh(db_section)
    return db_section

def get_sections_without_adviser(db: Session):
    """Get all sections that don't have an adviser"""
    return db.query(models.Section).filter(models.Section.adviser_id == None).all()

# =============================================================================
# SUBJECT CRUD OPERATIONS
# =============================================================================

def get_subjects(db: Session, filter: Optional[schemas.SubjectFilter] = None, skip: int = 0, limit: int = 100):
    query = db.query(models.Subject).options(
        joinedload(models.Subject.level),
        joinedload(models.Subject.strand),
        joinedload(models.Subject.semester),
        joinedload(models.Subject.core_subject)
    )

    if filter:
        if filter.level_id:
            query = query.filter(models.Subject.level_id == filter.level_id)
        if filter.strand_id:
            query = query.filter(models.Subject.strand_id == filter.strand_id)
        if filter.semester_id:
            query = query.filter(models.Subject.semester_id == filter.semester_id)

    return query.offset(skip).limit(limit).all()

def get_subjects_lazy(db: Session, filter: Optional[schemas.SubjectFilter] = None, skip: int = 0, limit: int = 100):
    """Get subjects with lazy loading support"""
    query = db.query(models.Subject).options(
        joinedload(models.Subject.level),
        joinedload(models.Subject.strand),
        joinedload(models.Subject.semester),
        joinedload(models.Subject.core_subject)
    )

    if filter:
        if filter.level_id:
            query = query.filter(models.Subject.level_id == filter.level_id)
        if filter.strand_id:
            query = query.filter(models.Subject.strand_id == filter.strand_id)
        if filter.semester_id:
            query = query.filter(models.Subject.semester_id == filter.semester_id)

    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {
        "items": items,
        "total": total,
        "has_more": (skip + limit) < total,
        "skip": skip,
        "limit": limit
    }

def get_subject(db: Session, subject_id: int):
    return db.query(models.Subject).options(
        joinedload(models.Subject.level),
        joinedload(models.Subject.strand),
        joinedload(models.Subject.semester),
        joinedload(models.Subject.core_subject)
    ).filter(models.Subject.id == subject_id).first()

def get_subject_by_name_and_level(db: Session, name: str, level_id: int):
    """Check for duplicate subjects in same level"""
    return db.query(models.Subject).filter(
        models.Subject.name == name,
        models.Subject.level_id == level_id
    ).first()

def create_subject(db: Session, subject: schemas.SubjectCreate):
    # Validate semester requirements based on level
    level = get_level(db, subject.level_id)
    if not level:
        raise ValueError("Level not found")

    # Enhanced semester validation - FIXED: More specific error messages
    if level.has_semesters and not subject.semester_id:
        raise ValueError(f"SHS level '{level.name}' requires a semester for subjects")
    if not level.has_semesters and subject.semester_id:
        raise ValueError(f"JHS level '{level.name}' should not have semesters")

    # Enhanced strand validation - FIXED: More specific error messages
    if level.has_semesters and not subject.strand_id:
        raise ValueError(f"SHS level '{level.name}' requires a strand for subjects")
    if not level.has_semesters and subject.strand_id:
        raise ValueError(f"JHS level '{level.name}' should not have a strand")

    # Check for duplicate subject name in same level
    existing = get_subject_by_name_and_level(db, subject.name, subject.level_id)
    if existing:
        raise ValueError(f"Subject '{subject.name}' already exists in this level")

    db_subject = models.Subject(**subject.dict())
    db.add(db_subject)
    db.commit()
    db.refresh(db_subject)
    return db_subject

def update_subject(db: Session, subject_id: int, subject: schemas.SubjectUpdate):
    db_subject = get_subject(db, subject_id)
    if db_subject:
        update_data = subject.dict(exclude_unset=True)
        # Validate semester requirements if level_id is changing
        if 'level_id' in update_data:
            level = get_level(db, update_data['level_id'])
            if not level:
                raise ValueError("New Level not found")
            semester_id = update_data.get('semester_id', db_subject.semester_id)
            if level.has_semesters and not semester_id:
                 raise ValueError(f"New SHS level '{level.name}' requires a semester")
            if not level.has_semesters and semester_id:
                 raise ValueError(f"New JHS level '{level.name}' should not have a semester")

        # Check for duplicate name if updating
        if 'name' in update_data and 'level_id' in update_data:
            existing = get_subject_by_name_and_level(db, update_data['name'], update_data['level_id'])
            if existing and existing.id != subject_id:
                raise ValueError(f"Subject '{update_data['name']}' already exists in this level")
        elif 'name' in update_data:
            existing = get_subject_by_name_and_level(db, update_data['name'], db_subject.level_id)
            if existing and existing.id != subject_id:
                raise ValueError(f"Subject '{update_data['name']}' already exists in this level")

        for field, value in update_data.items():
            setattr(db_subject, field, value)
        db.commit()
        db.refresh(db_subject)
    return db_subject

def delete_subject(db: Session, subject_id: int):
    db_subject = get_subject(db, subject_id)
    if db_subject:
        db.delete(db_subject)
        db.commit()
        return db_subject
    return None

def bulk_create_subjects(db: Session, subjects: List[schemas.SubjectCreate]):
    """Create multiple subjects at once"""
    created = []
    errors = []
    
    for subject_data in subjects:
        try:
            # Check for duplicates
            existing = get_subject_by_name_and_level(db, subject_data.name, subject_data.level_id)
            if existing:
                errors.append({
                    "subject": subject_data.dict(),
                    "error": f"Subject '{subject_data.name}' already exists in this level"
                })
                continue
                
            db_subject = create_subject(db, subject_data)
            created.append(db_subject)
            
        except Exception as e:
            errors.append({
                "subject": subject_data.dict(),
                "error": str(e)
            })
    
    return {
        "created": created,
        "errors": errors,
        "success_count": len(created),
        "error_count": len(errors)
    }

# =============================================================================
# SCHEDULE CRUD OPERATIONS
# =============================================================================

def get_schedules(db: Session, filter: Optional[schemas.ScheduleFilter] = None, skip: int = 0, limit: int = 100):
    query = db.query(models.Schedule).options(
        joinedload(models.Schedule.academic_year),
        joinedload(models.Schedule.section),
        joinedload(models.Schedule.subject),
        joinedload(models.Schedule.teacher)
    )

    if filter:
        if filter.academic_year_id:
            query = query.filter(models.Schedule.academic_year_id == filter.academic_year_id)
        if filter.section_id:
            query = query.filter(models.Schedule.section_id == filter.section_id)
        if filter.teacher_id:
            query = query.filter(models.Schedule.teacher_id == filter.teacher_id)

    return query.offset(skip).limit(limit).all()

def get_schedule(db: Session, schedule_id: int):
     return db.query(models.Schedule).options(
        joinedload(models.Schedule.academic_year),
        joinedload(models.Schedule.section),
        joinedload(models.Schedule.subject),
        joinedload(models.Schedule.teacher)
    ).filter(models.Schedule.id == schedule_id).first()

def create_schedule(db: Session, schedule: schemas.ScheduleCreate):
    # Validate time order
    if schedule.time_start >= schedule.time_end:
        raise ValueError("Start time must be before end time")

    db_schedule = models.Schedule(**schedule.dict())
    db.add(db_schedule)
    db.commit()
    db.refresh(db_schedule)
    return db_schedule

def update_schedule(db: Session, schedule_id: int, schedule: schemas.ScheduleUpdate):
    db_schedule = get_schedule(db, schedule_id)
    if db_schedule:
        update_data = schedule.dict(exclude_unset=True)
        # Validate time order
        if 'time_start' in update_data and 'time_end' in update_data and update_data['time_start'] >= update_data['time_end']:
            raise ValueError("Start time must be before end time")

        for field, value in update_data.items():
            setattr(db_schedule, field, value)
        db.commit()
        db.refresh(db_schedule)
    return db_schedule

def delete_schedule(db: Session, schedule_id: int):
    db_schedule = get_schedule(db, schedule_id)
    if db_schedule:
        db.delete(db_schedule)
        db.commit()
    return db_schedule

def create_schedules_bulk(db: Session, schedules: List[schemas.ScheduleCreate]) -> List[models.Schedule]:
    """Create multiple schedules in one transaction"""
    db_schedules = []
    for schedule_data in schedules:
        db_schedule = models.Schedule(**schedule_data.dict())
        db.add(db_schedule)
        db_schedules.append(db_schedule)

    try:
        db.commit()
        for schedule in db_schedules:
            db.refresh(schedule)
        return db_schedules
    except Exception as e:
        db.rollback()
        raise e

def update_schedule_bulk(db: Session, schedule_updates: List[dict]) -> List[Schedule]:
    """Update multiple schedules in one transaction"""
    updated_schedules = []
    ids = [item['id'] for item in schedule_updates]
    schedules = db.query(models.Schedule).filter(models.Schedule.id.in_(ids)).all()
    schedule_map = {schedule.id: schedule for schedule in schedules}

    for update_data in schedule_updates:
        schedule_id = update_data['id']
        schedule = schedule_map.get(schedule_id)

        if schedule:
            # Update fields
            for field, value in update_data.items():
                if field != 'id' and hasattr(schedule, field):
                    setattr(schedule, field, value)
            updated_schedules.append(schedule)

    try:
        db.commit()
        for schedule in updated_schedules:
            db.refresh(schedule)
        return updated_schedules
    except Exception as e:
        db.rollback()
        raise e

def delete_schedules_bulk(db: Session, schedule_ids: List[int]) -> bool:
    """Delete multiple schedules in one transaction"""
    try:
        db.query(models.Schedule).filter(models.Schedule.id.in_(schedule_ids)).delete(synchronize_session=False)
        db.commit()
        return True
    except Exception as e:
        db.rollback()
        raise e

# =============================================================================
# STRAND CRUD OPERATIONS
# =============================================================================

def get_strands(db: Session, skip: int = 0, limit: int = 100):
    """Get all strands with pagination"""
    return db.query(models.Strand).order_by(models.Strand.name).offset(skip).limit(limit).all()

def get_strands_lazy(db: Session, skip: int = 0, limit: int = 100):
    """Get strands with lazy loading support"""
    query = db.query(models.Strand).order_by(models.Strand.name)
    
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {
        "items": items,
        "total": total,
        "has_more": (skip + limit) < total,
        "skip": skip,
        "limit": limit
    }

def get_strand(db: Session, strand_id: int):
    """Get a specific strand by ID"""
    return db.query(models.Strand).filter(models.Strand.id == strand_id).first()

def get_strand_by_code(db: Session, code: str):
    """Get a strand by its code"""
    return db.query(models.Strand).filter(func.upper(models.Strand.code) == code.upper()).first()

def create_strand(db: Session, strand: schemas.StrandCreate):
    """Create a new strand with comprehensive validation"""
    # Normalize code to uppercase and name to proper case
    strand.code = strand.code.upper().strip()
    strand.name = strand.name.strip()

    # Check if strand code already exists (case-insensitive)
    existing_by_code = get_strand_by_code(db, strand.code)

    if existing_by_code:
        raise ValueError(f"Strand with code '{strand.code}' already exists")

    # Check if strand name already exists (case-insensitive)
    existing_by_name = db.query(models.Strand).filter(
            func.lower(models.Strand.name) == func.lower(strand.name)
        ).first()

    if existing_by_name:
        raise ValueError(f"Strand with name '{strand.name}' already exists")

    db_strand = models.Strand(**strand.dict())
    db.add(db_strand)
    db.commit()
    db.refresh(db_strand)
    return db_strand

def update_strand(db: Session, strand_id: int, strand: schemas.StrandUpdate):
    """Update an existing strand with comprehensive validation"""
    db_strand = get_strand(db, strand_id)
    if not db_strand:
        return None

    update_data = strand.dict(exclude_unset=True)
    # Normalize code to uppercase
    if 'code' in update_data:
        update_data['code'] = update_data['code'].upper().strip()
        # Check if new code conflicts with existing strands (excluding current strand)
        if update_data['code'] != db_strand.code:
            existing_by_code = get_strand_by_code(db, update_data['code'])
            if existing_by_code:
                raise ValueError(f"Strand with code '{update_data['code']}' already exists")

    if 'name' in update_data:
        update_data['name'] = update_data['name'].strip()
        # Check if new name conflicts with existing strands (excluding current strand)
        if update_data['name'].lower() != db_strand.name.lower():
            existing_by_name = db.query(models.Strand).filter(
                    func.lower(models.Strand.name) == func.lower(update_data['name']),
                    models.Strand.id != strand_id
                ).first()
            if existing_by_name:
                raise ValueError(f"Strand with name '{update_data['name']}' already exists")

    # Update fields
    for field, value in update_data.items():
        setattr(db_strand, field, value)

    db.commit()
    db.refresh(db_strand)
    return db_strand

def delete_strand(db: Session, strand_id: int):
    """Delete a strand with usage validation"""
    db_strand = get_strand(db, strand_id)
    if not db_strand:
        return None

    # Check if strand is being used by any sections
    sections_using_count = db.query(models.Section).filter(models.Section.strand_id == strand_id).count()

    # Check if strand is being used by any subjects
    subjects_using_count = db.query(models.Subject).filter(models.Subject.strand_id == strand_id).count()

    if sections_using_count > 0 or subjects_using_count > 0:
        raise ValueError(
            f"Cannot delete strand '{db_strand.name}'. It is being used by "
            f"{sections_using_count} sections and {subjects_using_count} subjects."
        )

    db.delete(db_strand)
    db.commit()
    return db_strand

def get_strands_by_level(db: Session, level_id: int):
    """Get strands that have sections in a specific level"""
    return db.query(models.Strand).join(models.Section).filter(models.Section.level_id == level_id).distinct().all()

def bulk_create_strands(db: Session, strands: List[schemas.StrandCreate]):
    """Create multiple strands at once"""
    created = []
    errors = []
    
    for strand_data in strands:
        try:
            # Check for duplicates
            existing_by_code = get_strand_by_code(db, strand_data.code)
            if existing_by_code:
                errors.append({
                    "strand": strand_data.dict(),
                    "error": f"Strand with code '{strand_data.code}' already exists"
                })
                continue
                
            db_strand = create_strand(db, strand_data)
            created.append(db_strand)
            
        except Exception as e:
            errors.append({
                "strand": strand_data.dict(),
                "error": str(e)
            })
    
    return {
        "created": created,
        "errors": errors,
        "success_count": len(created),
        "error_count": len(errors)
    }

# =============================================================================
# FIXED DATA CRUD OPERATIONS (Semesters, Core Subjects)
# =============================================================================

def get_semesters(db: Session):
    return db.query(models.Semester).all()

def get_core_subjects(db: Session):
    return db.query(models.CoreSubject).all()

def get_core_subject(db: Session, core_subject_id: int):
    """Get a specific core subject by ID"""
    return db.query(models.CoreSubject).filter(models.CoreSubject.id == core_subject_id).first()

# =============================================================================
# USER CRUD OPERATIONS
# =============================================================================

def get_user_by_username(db: Session, username: str):
    return db.query(models.User).filter(models.User.username == username).first()

def create_user(db: Session, user: schemas.UserCreate):
    hashed_password = hashlib.sha256(user.password.encode()).hexdigest()
    db_user = models.User(
        username=user.username,
        email=user.email,
        password=hashed_password
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_users(db: Session, skip: int = 0, limit: int = 100):
    """Get all users with pagination"""
    return db.query(models.User).offset(skip).limit(limit).all()

def get_users_lazy(db: Session, skip: int = 0, limit: int = 100):
    """Get users with lazy loading support"""
    query = db.query(models.User)
    
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {
        "items": items,
        "total": total,
        "has_more": (skip + limit) < total,
        "skip": skip,
        "limit": limit
    }

def update_user(db: Session, user_id: int, user: schemas.UserCreate):
    """Update user information"""
    db_user = db.query(models.User).filter(models.User.id == user_id).first()

    if db_user:
        hashed_password = hashlib.sha256(user.password.encode()).hexdigest()
        db_user.username = user.username
        db_user.email = user.email
        db_user.password = hashed_password
        db.commit()
        db.refresh(db_user)
    return db_user

def delete_user(db: Session, user_id: int):
    """Delete a user"""
    db_user = db.query(models.User).filter(models.User.id == user_id).first()

    if db_user:
        db.delete(db_user)
        db.commit()
        return db_user
    return None

# =============================================================================
# NOTIFICATION CRUD OPERATIONS
# =============================================================================

def get_notifications(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Notification).order_by(models.Notification.created_at.desc()).offset(skip).limit(limit).all()

def get_notifications_lazy(db: Session, skip: int = 0, limit: int = 100):
    """Get notifications with lazy loading support"""
    query = db.query(models.Notification).order_by(models.Notification.created_at.desc())
    
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    
    return {
        "items": items,
        "total": total,
        "has_more": (skip + limit) < total,
        "skip": skip,
        "limit": limit
    }

def create_notification(db: Session, notification: schemas.NotificationBase):
    db_notification = models.Notification(
        **notification.dict(),
        created_at=datetime.now()
    )
    db.add(db_notification)
    db.commit()
    db.refresh(db_notification)
    return db_notification

def mark_notification_read(db: Session, notification_id: int):
    db_notification = db.query(models.Notification).filter(models.Notification.id == notification_id).first()
    if db_notification:
        db_notification.is_read = True
        db.commit()
        db.refresh(db_notification)
    return db_notification

def delete_notification(db: Session, notification_id: int):
    """Delete a notification"""
    db_notification = db.query(models.Notification).filter(models.Notification.id == notification_id).first()

    if db_notification:
        db.delete(db_notification)
        db.commit()
        return db_notification
    return None

# =============================================================================
# SEARCH AND UTILITY FUNCTIONS
# =============================================================================

def search_teachers(db: Session, query: str):
    """Search teachers by name"""
    if not query or len(query) < 2:
        return []

    return db.query(models.Teacher).filter(models.Teacher.name.ilike(f"%{query}%")).all()

# =============================================================================
# ANALYTICS AND DASHBOARD FUNCTIONS
# =============================================================================

def get_scheduling_coverage(db: Session, academic_year_id: int):
    """Get scheduling completion statistics"""
    total_sections = db.query(models.Section).count()

    schedules = get_schedules(db, filter=schemas.ScheduleFilter(academic_year_id=academic_year_id))
    scheduled_sections = len(set(s.section_id for s in schedules))

    coverage = (scheduled_sections / total_sections * 100) if total_sections > 0 else 0

    return {
        "total_sections": total_sections,
        "scheduled_sections": scheduled_sections,
        "unscheduled_sections": total_sections - scheduled_sections,
        "coverage_percentage": round(coverage, 2),
        "academic_year_id": academic_year_id
    }

def get_dashboard_stats(db: Session):
    """Get dashboard statistics"""
    active_year = get_active_academic_year(db)
    if not active_year:
        return {"message": "No active academic year"}

    # Get basic statistics
    total_teachers = db.query(models.Teacher).count()
    total_sections = db.query(models.Section).count()
    schedules = get_schedules(db, filter=schemas.ScheduleFilter(academic_year_id=active_year.id))

    # Calculate unscheduled sections
    scheduled_sections = len(set(schedule.section_id for schedule in schedules))
    unscheduled_sections = total_sections - scheduled_sections

    return {
        "active_academic_year": f"{active_year.start_date} to {active_year.end_date}",
        "total_teachers": total_teachers,
        "total_sections": total_sections,
        "scheduled_sections": scheduled_sections,
        "unscheduled_sections": unscheduled_sections,
        "total_classes": len(schedules)
    }

def get_sections_without_adviser(db: Session):
    """Get all sections that don't have an adviser"""
    return db.query(models.Section).filter(models.Section.adviser_id == None).all()

def get_sections_by_adviser(db: Session, teacher_id: int):
    """Get all sections where a teacher is the adviser"""
    return db.query(models.Section).filter(models.Section.adviser_id == teacher_id).all()

def get_teachers_by_specialization(db: Session, core_subject_id: int):
    """Get teachers by their specialization"""
    return db.query(models.Teacher).filter(models.Teacher.specialization_id == core_subject_id).all()