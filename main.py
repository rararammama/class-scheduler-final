# filename: main.py
from fastapi.responses import FileResponse
import os
from dotenv import load_dotenv
import asyncio
import logging

# Force load .env file
load_dotenv(override=True)
print("✅ .env file loaded manually")

try:
    import experta_patch
except ImportError:
    import collections
    import collections.abc
    if not hasattr(collections, 'Mapping'):
        collections.Mapping = collections.abc.Mapping
    if not hasattr(collections, 'MutableMapping'):
        collections.MutableMapping = collections.abc.MutableMapping
    print("✅ Manual experta patch applied")

# IMPORT CONFIG BEFORE USING settings
from config import settings
print(f"🔗 DATABASE_URL from env: {os.getenv('DATABASE_URL')}")
print(f"🔗 Final DATABASE_URL: {settings.DATABASE_URL}")

from db import get_db, Base, sync_engine

print("🔄 Creating database tables...")
print(f"📁 Current directory: {os.getcwd()}")

Base.metadata.create_all(bind=sync_engine)
print("✅ Database tables created!")

# Check if file exists
if "sqlite" in settings.DATABASE_URL:
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    if os.path.exists(db_path):
        print(f"✅ Database file created: {db_path}")
        print(f"📁 Full path: {os.path.abspath(db_path)}")
    else:
        print(f"❌ Database file NOT found: {db_path}")
        print(f"📁 Files in directory: {os.listdir('.')}")

from fastapi import FastAPI, Depends, HTTPException, status, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from sqlalchemy import select, or_, and_, text
from typing import List, Optional, Dict, Any
import hashlib
from datetime import datetime, timedelta
import jwt
from jwt.exceptions import InvalidTokenError, ExpiredSignatureError

try:
    import jwt
    HAS_JWT = True
except ImportError:
    HAS_JWT = False
    class SimpleJWT:
        @staticmethod
        def encode(payload, secret, algorithm):
            return f"mock_token_{payload.get('sub', 'user')}"
        
        @staticmethod
        def decode(token, secret, algorithms):
            return {"sub": "admin", "exp": datetime.utcnow() + timedelta(hours=1)}
    
    jwt = SimpleJWT()

import models
import schemas
import crud
from enhanced_dashboard import EnhancedDashboardService
from homeroom_manager import HomeroomManager
from scheduler import Scheduler, EnhancedScheduler
from autoscheduler import EnhancedAutoScheduler, validate_enhanced_request
from services import PDFService, EmailService, MasterSchedulePDFService
from chatbot import ChatbotService
from draft_manager import draft_manager

logger = logging.getLogger(__name__)

app = FastAPI(
    title="DWCB High School Class Scheduler",
    description="A comprehensive class scheduling system for high schools",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000", 
        "http://127.0.0.1:3000",
        "http://localhost:5173",  # Vite dev server
        "http://127.0.0.1:5173",
        "http://localhost:8080",  # Vue dev server
        "http://127.0.0.1:8080",
        "http://localhost:5174",  # Additional Vite port
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods
    allow_headers=["*"],  # Allow all headers
    expose_headers=["*"]  # Expose all headers
)

security = HTTPBearer()

@app.exception_handler(SQLAlchemyError)
async def sqlalchemy_exception_handler(request, exc):
    return JSONResponse(
        status_code=500,
        content={"message": "Database error occurred", "detail": str(exc)}
    )

@app.exception_handler(IntegrityError)
async def integrity_error_handler(request, exc):
    return JSONResponse(
        status_code=400,
        content={"message": "Data integrity error", "detail": "This record conflicts with existing data"}
    )

@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return JSONResponse(
        status_code=400,
        content={"message": "Invalid data provided", "detail": str(exc)}
    )

@app.post("/auth/create-admin")
def create_admin_account(
    username: str = "admin",
    password: str = "admin123",
    email: str = "admin@school.edu",
    db: Session = Depends(get_db)
):
    """Temporary endpoint to create admin account"""
    
    # Check if user already exists
    existing_user = crud.get_user_by_username(db, username)
    if existing_user:
        return {"message": f"User '{username}' already exists", "user_id": existing_user.id}
    
    # Hash password
    hashed_password = hashlib.sha256(password.encode()).hexdigest()
    
    # Create user
    user_data = schemas.UserCreate(
        username=username,
        password=hashed_password,
        email=email,
        role="admin"
    )
    
    user = crud.create_user(db, user_data)
    
    return {
        "message": "Admin account created successfully!",
        "username": username,
        "password": password,  # Return the plain password for reference
        "user_id": user.id
    }

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), 
                    db: Session = Depends(get_db)):
    if not HAS_JWT:
        # Simple mock authentication for development
        user = crud.get_user_by_username(db, "admin")
        if user:
            return user
        raise HTTPException(status_code=401, detail="JWT not available")
    
    try:
        payload = jwt.decode(credentials.credentials, settings.SECRET_KEY, algorithms=["HS256"])
        username: str = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    except ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    
    user = crud.get_user_by_username(db, username=username)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user

@app.post("/auth/login", response_model=schemas.Token)
def login(login_data: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = crud.get_user_by_username(db, login_data.username)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    hashed_password = hashlib.sha256(login_data.password.encode()).hexdigest()
    if user.password != hashed_password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Create token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    if HAS_JWT:
        access_token = jwt.encode(
            {
                "sub": user.username,
                "exp": datetime.utcnow() + access_token_expires
            },
            settings.SECRET_KEY,
            algorithm="HS256"
        )
    else:
        access_token = f"mock_token_{user.username}"
    
    return schemas.Token(access_token=access_token, token_type="bearer")

@app.post("/auth/register")
def register(user_data: schemas.UserCreate, db: Session = Depends(get_db)):
    existing_user = crud.get_user_by_username(db, user_data.username)
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already exists")
    
    user = crud.create_user(db, user_data)
    return {"message": "User created successfully"}

enhanced_scheduler = None

def get_enhanced_scheduler(db: Session = Depends(get_db)):
    global enhanced_scheduler
    if enhanced_scheduler is None:
        enhanced_scheduler = EnhancedScheduler(db)
    return enhanced_scheduler

# DRAFT MANAGEMENT ENDPOINTS
@app.post("/schedules/drafts", status_code=status.HTTP_201_CREATED)
def save_schedule_draft(
    draft: schemas.ScheduleDraft,
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Save scheduling draft"""
    try:
        success = scheduler.draft_manager.save_draft(draft)
        if success:
            return {
                "success": True,
                "message": "Draft saved successfully",
                "last_modified": draft.last_modified.isoformat()
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to save draft")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Draft save failed: {str(e)}")

@app.get("/sections/{section_id}/drafts")
def get_schedule_draft(
    section_id: int,
    academic_year_id: int,
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Get scheduling draft for section"""
    draft = scheduler.draft_manager.get_draft(section_id, academic_year_id)
    if not draft:
        raise HTTPException(status_code=404, detail="No draft found")
    return draft

@app.delete("/sections/{section_id}/drafts")
def delete_schedule_draft(
    section_id: int,
    academic_year_id: int,
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Delete scheduling draft"""
    success = scheduler.draft_manager.delete_draft(section_id, academic_year_id)
    if success:
        return {"success": True, "message": "Draft deleted successfully"}
    else:
        raise HTTPException(status_code=404, detail="No draft found to delete")

# PROGRESS TRACKING ENDPOINTS
@app.get("/sections/{section_id}/scheduling-progress")
def get_scheduling_progress(
    section_id: int,
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db),
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Get scheduling progress and unscheduled subjects"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
            
        progress = scheduler.get_scheduling_progress(section_id, academic_year_id)
        return progress
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get progress: {str(e)}")

@app.get("/sections/{section_id}/unscheduled-subjects")
def get_unscheduled_subjects(
    section_id: int,
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db),
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Get subjects that need to be scheduled"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
            
        progress = scheduler.get_scheduling_progress(section_id, academic_year_id)
        return {
            "unscheduled_subjects": progress.unscheduled_subjects,
            "count": progress.unscheduled_subjects_count
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get unscheduled subjects: {str(e)}")

# CURRICULUM VALIDATION ENDPOINTS
@app.get("/sections/{section_id}/curriculum-requirements")
def get_curriculum_requirements(
    section_id: int,
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Get all required subjects for section"""
    try:
        requirements = scheduler.get_curriculum_requirements(section_id)
        return {
            "section_id": section_id,
            "requirements": requirements,
            "count": len(requirements)
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get curriculum: {str(e)}")

@app.get("/sections/{section_id}/validate-subject/{subject_id}")
def validate_subject_for_section(
    section_id: int,
    subject_id: int,
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Validate if subject belongs to section curriculum"""
    try:
        validation = scheduler.validate_subject_for_section(section_id, subject_id)
        return validation
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Validation failed: {str(e)}")

@app.get("/schedules/master-view")
def get_master_schedule_data(
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,  # Add semester_id parameter
    db: Session = Depends(get_db)
):
    """Get master schedule data with semester-based filtering for SHS"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
        
        print(f"🔍 Fetching master schedule for academic year {academic_year_id}, semester {semester_id}")
        
        # Get all schedules for the academic year with proper loading
        from sqlalchemy import select
        from sqlalchemy.orm import joinedload
        
        stmt = select(models.Schedule).join(models.AcademicYear).where(
            models.Schedule.academic_year_id == academic_year_id
        ).options(
            joinedload(models.Schedule.section).joinedload(models.Section.level),
            joinedload(models.Schedule.subject).joinedload(models.Subject.semester),
            joinedload(models.Schedule.teacher)
        )
        
        all_schedules = db.execute(stmt).scalars().all()
        
        print(f"✅ Found {len(all_schedules)} total schedules")
        
        if not all_schedules:
            return {
                "academic_year_id": academic_year_id,
                "semester_id": semester_id,
                "jhs_schedule": [],
                "shs_schedule": [],
                "total_classes": 0,
                "jhs_classes": 0,
                "shs_classes": 0
            }
        
        # Separate JHS and SHS schedules with semester filtering
        jhs_schedules = []
        shs_schedules = []
        
        for schedule in all_schedules:
            if crud.is_shs_level(db, schedule.section.level_id):
                # Apply semester filter for SHS
                if semester_id is None or schedule.subject.semester_id == semester_id:
                    shs_schedules.append(schedule)
            else:
                # JHS schedules always included (no semester filtering)
                jhs_schedules.append(schedule)
        
        print(f"📊 JHS: {len(jhs_schedules)}, SHS (semester {semester_id}): {len(shs_schedules)}")
        
        # Use original time slot definitions with different breaks
        jhs_time_slots = [
            # Morning sessions
            {"start": "07:00", "end": "07:30", "label": "Homeroom"},
            {"start": "07:30", "end": "08:30", "label": "Period 1"},
            {"start": "08:30", "end": "09:30", "label": "Period 2"},
            {"start": "09:30", "end": "10:00", "label": "Period 3"},
            {"start": "09:30", "end": "10:30", "label": "Period 3 (Extended)"},  # For existing schedules
            {"start": "10:00", "end": "10:30", "label": "JHS Recess"},
            {"start": "10:30", "end": "11:30", "label": "Period 4"},
            {"start": "11:00", "end": "12:00", "label": "Period 4 (Alternative)"},
            {"start": "11:30", "end": "12:30", "label": "Period 5"},
            # Lunch break
            {"start": "12:30", "end": "13:30", "label": "Lunch Break"},
            # Afternoon sessions
            {"start": "13:30", "end": "14:30", "label": "Period 6"},
            {"start": "14:30", "end": "15:30", "label": "Period 7"},
        ]
        
        shs_time_slots = [
            # Morning sessions
            {"start": "07:00", "end": "07:30", "label": "Homeroom"},
            {"start": "07:30", "end": "08:30", "label": "Period 1"},
            {"start": "08:30", "end": "09:30", "label": "Period 2"},
            {"start": "09:30", "end": "10:30", "label": "Period 3"},
            {"start": "10:30", "end": "11:00", "label": "SHS Recess"},
            {"start": "11:00", "end": "12:00", "label": "Period 4"},
            {"start": "12:00", "end": "13:00", "label": "Period 5"},
            # Lunch break
            {"start": "13:00", "end": "14:00", "label": "Lunch Break"},
            {"start": "13:30", "end": "14:30", "label": "Lunch (Alternative)"},  # For existing schedules
            # Afternoon sessions
            {"start": "14:00", "end": "15:00", "label": "Period 6"},
            {"start": "14:30", "end": "15:30", "label": "Period 6 (Alternative)"},  # For existing schedules
            {"start": "15:00", "end": "16:00", "label": "Period 7"},
            {"start": "15:30", "end": "16:30", "label": "Period 7 (Extended)"},
        ]
        
        def organize_schedules_comprehensive(schedules, time_slots, schedule_type):
            """Organize schedules with comprehensive time matching"""
            organized_data = []
            
            for slot in time_slots:
                slot_key = f"{slot['start']}-{slot['end']}"
                slot_data = {
                    'time_slot': slot_key,
                    'label': slot['label'],
                    'schedule_type': schedule_type,
                    'days': {
                        'Monday': [], 'Tuesday': [], 'Wednesday': [], 
                        'Thursday': [], 'Friday': [], 'Saturday': []
                    }
                }
                
                for schedule in schedules:
                    schedule_start = schedule.time_start.strftime('%H:%M')
                    schedule_end = schedule.time_end.strftime('%H:%M')
                    
                    if (schedule_start == slot['start'] and 
                        schedule_end == slot['end']):
                        day = schedule.day
                        semester_info = ""
                        if schedule.subject.semester:
                            semester_info = f" (Sem {schedule.subject.semester_id})"
                        
                        slot_data['days'][day].append({
                            "id": schedule.id,
                            "section": f"G{schedule.section.level.name.split()[-1]}-{schedule.section.name}",
                            "subject": schedule.subject.name + semester_info,
                            "teacher": schedule.teacher.name,
                            "teacher_lastname": schedule.teacher.name.split()[-1],
                            "subject_abbr": schedule.subject.name.split()[0][:10],
                            "level": schedule.section.level.name,
                            "is_shs": crud.is_shs_level(db, schedule.section.level_id),
                            "semester": schedule.subject.semester.name if schedule.subject.semester else None,
                            "semester_id": schedule.subject.semester_id if schedule.subject.semester else None,
                            "color": f"#{hash(schedule.subject.name) % 0xFFFFFF:06x}"
                        })
                
                # Only include time slots that actually have schedules
                has_schedules = any(len(slot_data['days'][day]) > 0 for day in slot_data['days'])
                if has_schedules:
                    organized_data.append(slot_data)
            
            return organized_data
        
        # Organize schedules
        jhs_organized = organize_schedules_comprehensive(jhs_schedules, jhs_time_slots, "JHS")
        shs_organized = organize_schedules_comprehensive(shs_schedules, shs_time_slots, "SHS")
        
        # Count matched classes
        jhs_matched = sum(len(slot['days'][day]) for slot in jhs_organized for day in slot['days'])
        shs_matched = sum(len(slot['days'][day]) for slot in shs_organized for day in slot['days'])
        
        print(f"✅ JHS matched: {jhs_matched}/{len(jhs_schedules)}, SHS matched: {shs_matched}/{len(shs_schedules)}")
        
        return {
            "academic_year_id": academic_year_id,
            "semester_id": semester_id,
            "jhs_schedule": jhs_organized,
            "shs_schedule": shs_organized,
            "total_classes": len(all_schedules),
            "jhs_classes": len(jhs_schedules),
            "shs_classes": len(shs_schedules),
            "jhs_matched_count": jhs_matched,
            "shs_matched_count": shs_matched,
            "total_matched": jhs_matched + shs_matched,
            "match_rate": f"{(jhs_matched + shs_matched) / len(all_schedules) * 100:.1f}%" if all_schedules else "0%",
            "timeline_notes": {
                "jhs_recess": "10:00-10:30",
                "shs_recess": "10:30-11:00", 
                "jhs_lunch": "12:30-13:30",
                "shs_lunch": "13:00-14:00"
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to get master schedule data: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get master schedule data: {str(e)}")

@app.get("/debug/schedule-times")
def debug_schedule_times(
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Debug endpoint to see actual schedule times in database"""
    if not academic_year_id:
        academic_year_id = crud.get_active_academic_year_id(db)
    
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload
    
    stmt = select(models.Schedule).join(models.AcademicYear).where(
        models.Schedule.academic_year_id == academic_year_id
    ).options(
        joinedload(models.Schedule.section).joinedload(models.Section.level),
        joinedload(models.Schedule.subject),
        joinedload(models.Schedule.teacher)
    )
    
    schedules = db.execute(stmt).scalars().all()
    
    time_analysis = {}
    for schedule in schedules:
        time_key = f"{schedule.time_start.strftime('%H:%M')}-{schedule.time_end.strftime('%H:%M')}"
        if time_key not in time_analysis:
            time_analysis[time_key] = []
        
        time_analysis[time_key].append({
            "id": schedule.id,
            "section": f"{schedule.section.level.name}-{schedule.section.name}",
            "subject": schedule.subject.name,
            "day": schedule.day,
            "teacher": schedule.teacher.name,
            "is_shs": crud.is_shs_level(db, schedule.section.level_id)
        })
    
    return {
        "academic_year_id": academic_year_id,
        "total_schedules": len(schedules),
        "unique_time_slots": len(time_analysis),
        "time_slots": time_analysis
    }

@app.post("/schedules/with-validation", response_model=schemas.SchedulingResult)
def create_schedule_with_curriculum_validation(
    schedule: schemas.ScheduleCreate,
    db: Session = Depends(get_db),
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Create schedule with full curriculum validation"""
    try:
        if not schedule.academic_year_id:
            schedule.academic_year_id = crud.get_active_academic_year_id(db)
            
        return scheduler.create_schedule_with_curriculum_validation(schedule)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Schedule creation failed: {str(e)}")

@app.get("/teachers/{teacher_id}/actual-load")
def get_teacher_actual_load(
    teacher_id: int,
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db),
    scheduler: Scheduler = Depends(get_enhanced_scheduler)
):
    """Get teacher's actual teaching hours (not load units)"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
            
        load_info = scheduler.get_teacher_actual_load(teacher_id, academic_year_id)
        return load_info
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get actual load: {str(e)}")

@app.get("/sections/{section_id}/subjects/{subject_id}/progress")
def get_subject_progress(
    section_id: int,
    subject_id: int,
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db),
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Get detailed scheduling progress for a specific subject"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
            
        progress = scheduler.get_subject_progress(section_id, subject_id, academic_year_id)
        return progress
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get subject progress: {str(e)}")

@app.get("/sections/{section_id}/subjects/{subject_id}/load-compliance")
def check_subject_load_compliance(
    section_id: int,
    subject_id: int,
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db),
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Check if subject load requirements are met"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
            
        compliance = scheduler.check_subject_load_compliance(section_id, subject_id, academic_year_id)
        return compliance
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to check load compliance: {str(e)}")

@app.get("/schedules/with-duration")
def get_schedules_with_duration(
    academic_year_id: Optional[int] = None,
    section_id: Optional[int] = None,
    teacher_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get schedules with calculated duration information"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
            
        filter = schemas.ScheduleFilter(
            academic_year_id=academic_year_id,
            section_id=section_id,
            teacher_id=teacher_id,
            subject_id=subject_id
        )
        
        schedules = crud.get_schedules(db, filter=filter)
        
        # Convert to ScheduleWithDuration
        schedules_with_duration = []
        for schedule in schedules:
            schedule_dict = schedule.__dict__.copy()
            # Calculate duration
            start_dt = datetime.combine(datetime.today(), schedule.time_start)
            end_dt = datetime.combine(datetime.today(), schedule.time_end)
            duration_minutes = (end_dt - start_dt).total_seconds() / 60
            duration_hours = duration_minutes / 60
            
            schedules_with_duration.append({
                **schedule_dict,
                "duration_minutes": round(duration_minutes, 2),
                "duration_hours": round(duration_hours, 2)
            })
        
        return schedules_with_duration
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get schedules with duration: {str(e)}")


@app.get("/academic-years", response_model=List[schemas.AcademicYear])
def read_academic_years(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_academic_years(db, skip=skip, limit=limit)

@app.get("/academic-years/lazy", response_model=schemas.AcademicYearLazyResponse)
def read_academic_years_lazy(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get academic years with lazy loading support"""
    return crud.get_academic_years_lazy(db, skip=skip, limit=limit)

@app.get("/academic-years/active", response_model=schemas.AcademicYear)
def read_active_academic_year(db: Session = Depends(get_db)):
    academic_year = crud.get_active_academic_year(db)
    if not academic_year:
        raise HTTPException(status_code=404, detail="No active academic year found")
    return academic_year

@app.get("/academic-years/{academic_year_id}", response_model=schemas.AcademicYear)
def read_academic_year(academic_year_id: int, db: Session = Depends(get_db)):
    """Get a specific academic year by ID"""
    academic_year = crud.get_academic_year(db, academic_year_id)
    if not academic_year:
        raise HTTPException(status_code=404, detail="Academic year not found")
    return academic_year

@app.post("/academic-years", response_model=schemas.AcademicYear, status_code=status.HTTP_201_CREATED)
def create_academic_year(academic_year: schemas.AcademicYearCreate, db: Session = Depends(get_db)):
    try:
        return crud.create_academic_year(db, academic_year)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/academic-years/{academic_year_id}", response_model=schemas.AcademicYear)
def update_academic_year(academic_year_id: int, academic_year: schemas.AcademicYearUpdate, 
                        db: Session = Depends(get_db)):
    updated = crud.update_academic_year(db, academic_year_id, academic_year)
    if not updated:
        raise HTTPException(status_code=404, detail="Academic year not found")
    return updated

@app.put("/academic-years/{academic_year_id}/activate", response_model=schemas.AcademicYear)
def activate_academic_year(academic_year_id: int, db: Session = Depends(get_db)):
    """Set a specific academic year as active (deactivates all others)"""
    activated_year = crud.set_academic_year_active(db, academic_year_id)
    if not activated_year:
        raise HTTPException(status_code=404, detail="Academic year not found")
    return activated_year

@app.delete("/academic-years/{academic_year_id}", status_code=status.HTTP_200_OK)
def delete_academic_year(academic_year_id: int, db: Session = Depends(get_db)):
    result = crud.delete_academic_year(db, academic_year_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Academic year not found")
    
    return {
        "message": "Academic year deleted successfully",
        "deleted_schedules_count": result["deleted_schedules_count"]
    }

@app.get("/teachers", response_model=List[schemas.Teacher])
def read_teachers(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return crud.get_teachers(db, skip=skip, limit=limit)

@app.get("/teachers/lazy", response_model=schemas.TeacherLazyResponse)
def read_teachers_lazy(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get teachers with lazy loading support"""
    return crud.get_teachers_lazy(db, skip=skip, limit=limit)

@app.get("/teachers/validate-email", response_model=schemas.ValidationResponse)
def validate_teacher_email(email: str, db: Session = Depends(get_db)):
    """Check if teacher email is available"""
    existing = crud.get_teacher_by_email(db, email)
    return schemas.ValidationResponse(
        available=existing is None,
        message="Email already exists" if existing else "Email available"
    )

@app.get("/teachers/{teacher_id}", response_model=schemas.Teacher)
def read_teacher(teacher_id: int, db: Session = Depends(get_db)):
    teacher = crud.get_teacher(db, teacher_id)
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    return teacher

@app.post("/teachers", response_model=schemas.Teacher, status_code=status.HTTP_201_CREATED)
def create_teacher(teacher: schemas.TeacherCreate, db: Session = Depends(get_db)):
    return crud.create_teacher(db, teacher)

@app.put("/teachers/{teacher_id}", response_model=schemas.Teacher)
def update_teacher(teacher_id: int, teacher: schemas.TeacherUpdate, db: Session = Depends(get_db)):
    updated = crud.update_teacher(db, teacher_id, teacher)
    if not updated:
        raise HTTPException(status_code=404, detail="Teacher not found")
    return updated

@app.delete("/teachers/{teacher_id}", status_code=status.HTTP_200_OK)
def delete_teacher(teacher_id: int, db: Session = Depends(get_db)):
    deleted_teacher = crud.delete_teacher(db, teacher_id)
    if not deleted_teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    return {"message": "Teacher deleted successfully"}

@app.post("/teachers/bulk-create", response_model=schemas.BulkTeacherCreateResponse)
def bulk_create_teachers(
    request: schemas.BulkTeacherCreateRequest,
    db: Session = Depends(get_db)
):
    """Create multiple teachers at once"""
    try:
        result = crud.bulk_create_teachers(db, request.teachers)
        return schemas.BulkTeacherCreateResponse(
            success=result["error_count"] == 0,
            message=f"Created {result['success_count']} teachers, {result['error_count']} failed",
            created_count=result["success_count"],
            failed_count=result["error_count"],
            errors=result["errors"],
            created=result["created"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/teachers/bulk-update")
def bulk_update_teachers(
    updates: List[Dict[str, Any]],
    db: Session = Depends(get_db)
):
    """Update multiple teachers at once"""
    try:
        result = crud.bulk_update_teachers(db, updates)
        return {
            "success": True,
            "message": f"Updated {len(result['updated'])} teachers, {len(result['errors'])} failed",
            "updated_count": len(result["updated"]),
            "failed_count": len(result["errors"]),
            "errors": result["errors"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/teachers/{teacher_id}/validate-adviser", response_model=schemas.ValidationResponse)
def validate_teacher_adviser(teacher_id: int, db: Session = Depends(get_db)):
    """Check if teacher can be assigned as adviser (not already an adviser)"""
    existing_advisory = db.execute(
        select(models.Section).where(models.Section.adviser_id == teacher_id)
    ).scalar_one_or_none()
    
    return schemas.ValidationResponse(
        available=existing_advisory is None,
        message="Teacher is already an adviser for another section" if existing_advisory else "Teacher can be assigned as adviser"
    )

@app.get("/teachers/{teacher_id}/availability", response_model=List[schemas.TeacherAvailability])
def read_teacher_availability(teacher_id: int, db: Session = Depends(get_db)):
    return crud.get_teacher_availability(db, teacher_id)

@app.post("/teacher-availability", response_model=schemas.TeacherAvailability, status_code=status.HTTP_201_CREATED)
def create_teacher_availability(availability: schemas.TeacherAvailabilityCreate, 
                              db: Session = Depends(get_db)):
    return crud.create_teacher_availability(db, availability)

@app.delete("/teacher-availability/{availability_id}", status_code=status.HTTP_200_OK)
def delete_teacher_availability(availability_id: int, db: Session = Depends(get_db)):
    crud.delete_teacher_availability(db, availability_id)
    return {"message": "Availability deleted successfully"}

# Enhanced Teacher Availability Endpoints
@app.post("/teachers/with-availability", status_code=status.HTTP_201_CREATED)
def create_teacher_with_availability_endpoint(
    request: schemas.TeacherWithAvailabilityCreate, 
    db: Session = Depends(get_db)
):
    """Create a teacher along with their availability"""
    try:
        result = crud.create_teacher_with_availability(db, request)
        return {
            "success": True,
            "message": "Teacher created with availability",
            "teacher": result["teacher"],
            "availability_created": result["availability"]["successful"],
            "availability_failed": result["availability"]["failed_count"]
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create teacher with availability: {str(e)}")

@app.post("/teachers/{teacher_id}/availability/full-time", status_code=status.HTTP_201_CREATED)
def create_full_time_availability_endpoint(
    teacher_id: int,
    request: schemas.FullTimeAvailabilityRequest,
    db: Session = Depends(get_db)
):
    """Set full-time availability for a teacher"""
    try:
        request.teacher_id = teacher_id
        result = crud.create_full_time_availability(db, request)
        return {
            "success": True,
            "message": f"Created {result['successful']} full-time availability slots",
            "created": result["created"],
            "failed": result["failed"]
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create full-time availability: {str(e)}")

@app.post("/teachers/{teacher_id}/availability/part-time", status_code=status.HTTP_201_CREATED)
def create_part_time_availability_endpoint(
    teacher_id: int,
    request: schemas.PartTimeAvailabilityRequest,
    db: Session = Depends(get_db)
):
    """Set part-time availability for a teacher"""
    try:
        request.teacher_id = teacher_id
        result = crud.create_part_time_availability(db, request)
        return {
            "success": True,
            "message": f"Created {result['successful']} part-time availability slots",
            "created": result["created"],
            "failed": result["failed"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create part-time availability: {str(e)}")

@app.get("/teachers/{teacher_id}/availability/summary")
def get_teacher_availability_summary_endpoint(teacher_id: int, db: Session = Depends(get_db)):
    """Get teacher availability summarized by day"""
    try:
        summary = crud.get_teacher_availability_summary(db, teacher_id)
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get availability summary: {str(e)}")

@app.delete("/teachers/{teacher_id}/availability/clear", status_code=status.HTTP_200_OK)
def clear_teacher_availability_endpoint(teacher_id: int, db: Session = Depends(get_db)):
    """Clear all availability for a teacher"""
    try:
        deleted_count = crud.clear_teacher_availability(db, teacher_id)
        return {
            "success": True,
            "message": f"Cleared {deleted_count} availability slots"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to clear availability: {str(e)}")

@app.get("/sections", response_model=List[schemas.Section])
def read_sections(
    level_id: Optional[int] = None,
    strand_id: Optional[int] = None,
    adviser_id: Optional[int] = None,
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db)
):
    filter = schemas.SectionFilter(level_id=level_id, strand_id=strand_id, adviser_id=adviser_id)
    return crud.get_sections(db, filter=filter, skip=skip, limit=limit)

@app.get("/sections/lazy", response_model=schemas.SectionLazyResponse)
def read_sections_lazy(
    level_id: Optional[int] = None,
    strand_id: Optional[int] = None,
    adviser_id: Optional[int] = None,
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db)
):
    """Get sections with lazy loading support"""
    filter = schemas.SectionFilter(level_id=level_id, strand_id=strand_id, adviser_id=adviser_id)
    return crud.get_sections_lazy(db, filter=filter, skip=skip, limit=limit)

# SECTION VALIDATION ENDPOINTS - MUST COME BEFORE PARAMETER ROUTES
@app.get("/sections/validate-name", response_model=schemas.ValidationResponse)
def validate_section_name(name: str, db: Session = Depends(get_db)):
    """Check if section name is available"""
    existing = crud.get_section_by_name(db, name)
    return schemas.ValidationResponse(
        available=existing is None,
        message="Name already exists" if existing else "Name available"
    )

@app.get("/sections/{section_id}", response_model=schemas.Section)
def read_section(section_id: int, db: Session = Depends(get_db)):
    section = crud.get_section(db, section_id)
    if not section:
        raise HTTPException(status_code=404, detail="Section not found")
    return section

@app.post("/sections", response_model=schemas.Section, status_code=status.HTTP_201_CREATED)
def create_section(section: schemas.SectionCreate, db: Session = Depends(get_db)):
    return crud.create_section(db, section)

@app.put("/sections/{section_id}", response_model=schemas.Section)
def update_section(section_id: int, section: schemas.SectionUpdate, db: Session = Depends(get_db)):
    updated = crud.update_section(db, section_id, section)
    if not updated:
        raise HTTPException(status_code=404, detail="Section not found")
    return updated

@app.delete("/sections/{section_id}", status_code=status.HTTP_200_OK)
def delete_section(section_id: int, db: Session = Depends(get_db)):
    deleted_section = crud.delete_section(db, section_id)
    if not deleted_section:
        raise HTTPException(status_code=404, detail="Section not found")
    return {"message": "Section deleted successfully"}

@app.post("/sections/bulk-create", response_model=schemas.BulkSectionCreateResponse)
def bulk_create_sections(
    request: schemas.BulkSectionCreateRequest,
    db: Session = Depends(get_db)
):
    """Create multiple sections at once"""
    try:
        result = crud.bulk_create_sections(db, request.sections)
        return schemas.BulkSectionCreateResponse(
            success=result["error_count"] == 0,
            message=f"Created {result['success_count']} sections, {result['error_count']} failed",
            created_count=result["success_count"],
            failed_count=result["error_count"],
            errors=result["errors"],
            created=result["created"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/sections/{section_id}/adviser/{teacher_id}", response_model=schemas.Section)
def set_section_adviser(section_id: int, teacher_id: int, db: Session = Depends(get_db)):
    """Set a teacher as section adviser"""
    # Verify section exists
    section = crud.get_section(db, section_id)
    if not section:
        raise HTTPException(status_code=404, detail="Section not found")
    
    # Verify teacher exists
    teacher = crud.get_teacher(db, teacher_id)
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    
    updated_section = crud.set_section_adviser(db, section_id, teacher_id)
    return updated_section

@app.delete("/sections/{section_id}/adviser", response_model=schemas.Section)
def remove_section_adviser(section_id: int, db: Session = Depends(get_db)):
    """Remove adviser from section"""
    section = crud.get_section(db, section_id)
    if not section:
        raise HTTPException(status_code=404, detail="Section not found")
    
    updated_section = crud.remove_section_adviser(db, section_id)
    return updated_section

@app.get("/teachers/{teacher_id}/advisory-sections", response_model=List[schemas.Section])
def get_teacher_advisory_sections(teacher_id: int, db: Session = Depends(get_db)):
    """Get all sections where teacher is adviser"""
    teacher = crud.get_teacher(db, teacher_id)
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher not found")
    
    sections = crud.get_sections_by_adviser(db, teacher_id)
    return sections

@app.get("/teachers/{teacher_id}/schedules-semester-aware")
def get_teacher_schedules_semester_aware(
    teacher_id: int,
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get teacher schedules with proper semester awareness - JHS schedules always included"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
        
        # Get all schedules for the teacher
        filter = schemas.ScheduleFilter(
            academic_year_id=academic_year_id,
            teacher_id=teacher_id
        )
        all_schedules = crud.get_schedules(db, filter=filter)
        
        if not semester_id:
            return all_schedules
        
        # Apply semester filtering: keep JHS, filter SHS by semester
        filtered_schedules = []
        for schedule in all_schedules:
            # Check if this is a JHS schedule (no semester)
            is_jhs = not schedule.subject.semester_id
            
            # JHS schedules - always include regardless of selected semester
            if is_jhs:
                filtered_schedules.append(schedule)
            # SHS schedules - only include if matching semester
            elif schedule.subject.semester_id == semester_id:
                filtered_schedules.append(schedule)
        
        return filtered_schedules
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get teacher schedules: {str(e)}")

@app.get("/sections-without-adviser", response_model=List[schemas.Section])
def get_sections_without_adviser(db: Session = Depends(get_db)):
    """Get all sections that don't have an adviser"""
    sections = crud.get_sections_without_adviser(db)
    return sections

@app.post("/sections/{section_id}/schedule-homeroom", response_model=schemas.HomeroomScheduleResponse)
def schedule_section_homeroom(
    section_id: int,
    homeroom_request: schemas.HomeroomScheduleRequest,
    db: Session = Depends(get_db)
):
    """Schedule homeroom for a section"""
    homeroom_manager = HomeroomManager(db)
    
    try:
        schedules = homeroom_manager.schedule_section_homeroom(
            section_id=section_id,
            academic_year_id=homeroom_request.academic_year_id,
            custom_config=homeroom_request.config.dict() if homeroom_request.config else None
        )
        
        return schemas.HomeroomScheduleResponse(
            success=True,
            message=f"Scheduled {len(schedules)} homeroom sessions",
            schedules_created=len(schedules),
            schedules=schedules
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to schedule homeroom: {str(e)}")

@app.post("/sections/bulk-schedule-homeroom", response_model=schemas.HomeroomBulkScheduleResponse)
def bulk_schedule_homeroom(
    bulk_request: schemas.HomeroomBulkScheduleRequest,
    db: Session = Depends(get_db)
):
    """Schedule homeroom for multiple sections at once"""
    homeroom_manager = HomeroomManager(db)
    
    try:
        results = homeroom_manager.bulk_schedule_homeroom(
            section_ids=bulk_request.section_ids,
            academic_year_id=bulk_request.academic_year_id,
            custom_config=bulk_request.config.dict() if bulk_request.config else None
        )
        
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to bulk schedule homeroom: {str(e)}")

@app.get("/sections/{section_id}/homeroom-info", response_model=schemas.HomeroomInfoResponse)
def get_section_homeroom_info(section_id: int, db: Session = Depends(get_db)):
    """Get homeroom information for a section"""
    homeroom_manager = HomeroomManager(db)
    
    try:
        info = homeroom_manager.get_section_homeroom_info(section_id)
        return info
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get homeroom info: {str(e)}")

@app.get("/homeroom/core-subject")
def get_homeroom_core_subject(db: Session = Depends(get_db)):
    """Get the homeroom core subject ID"""
    homeroom_manager = HomeroomManager(db)
    return {"homeroom_core_subject_id": homeroom_manager.homeroom_core_subject_id}

@app.get("/subjects", response_model=List[schemas.Subject])
def read_subjects(
    level_id: Optional[int] = None,
    strand_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db)
):
    filter = schemas.SubjectFilter(level_id=level_id, strand_id=strand_id, semester_id=semester_id)
    return crud.get_subjects(db, filter=filter, skip=skip, limit=limit)

@app.get("/subjects/lazy", response_model=schemas.SubjectLazyResponse)
def read_subjects_lazy(
    level_id: Optional[int] = None,
    strand_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db)
):
    """Get subjects with lazy loading support"""
    filter = schemas.SubjectFilter(level_id=level_id, strand_id=strand_id, semester_id=semester_id)
    return crud.get_subjects_lazy(db, filter=filter, skip=skip, limit=limit)

@app.get("/subjects/{subject_id}", response_model=schemas.Subject)
def read_subject(subject_id: int, db: Session = Depends(get_db)):
    subject = crud.get_subject(db, subject_id)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    return subject

@app.post("/subjects", response_model=schemas.Subject, status_code=status.HTTP_201_CREATED)
def create_subject(subject: schemas.SubjectCreate, db: Session = Depends(get_db)):
    return crud.create_subject(db, subject)

@app.put("/subjects/{subject_id}", response_model=schemas.Subject)
def update_subject(subject_id: int, subject: schemas.SubjectUpdate, db: Session = Depends(get_db)):
    updated = crud.update_subject(db, subject_id, subject)
    if not updated:
        raise HTTPException(status_code=404, detail="Subject not found")
    return updated

@app.delete("/subjects/{subject_id}", status_code=status.HTTP_200_OK)
def delete_subject(subject_id: int, db: Session = Depends(get_db)):
    deleted_subject = crud.delete_subject(db, subject_id)
    if not deleted_subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    return {"message": "Subject deleted successfully"}

@app.post("/subjects/bulk-create", response_model=schemas.BulkSubjectCreateResponse)
def bulk_create_subjects(
    request: schemas.BulkSubjectCreateRequest,
    db: Session = Depends(get_db)
):
    """Create multiple subjects at once"""
    try:
        result = crud.bulk_create_subjects(db, request.subjects)
        return schemas.BulkSubjectCreateResponse(
            success=result["error_count"] == 0,
            message=f"Created {result['success_count']} subjects, {result['error_count']} failed",
            created_count=result["success_count"],
            failed_count=result["error_count"],
            errors=result["errors"],
            created=result["created"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# =============================================================================
# SCHEDULES ENDPOINTS
# =============================================================================

@app.get("/schedules", response_model=List[schemas.Schedule])
def read_schedules(
    academic_year_id: Optional[int] = None,
    section_id: Optional[int] = None,
    teacher_id: Optional[int] = None,
    subject_id: Optional[int] = None, 
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db)
):
    filter = schemas.ScheduleFilter(
        academic_year_id=academic_year_id,
        section_id=section_id,
        teacher_id=teacher_id,
        subject_id=subject_id 
    )
    return crud.get_schedules(db, filter=filter, skip=skip, limit=limit)

@app.get("/schedules/semester-aware", response_model=List[schemas.Schedule])
def read_schedules_semester_aware(
    section_id: Optional[int] = None,
    teacher_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get schedules with automatic semester awareness based on active academic year"""
    try:
        academic_year_id = crud.get_active_academic_year_id(db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    filter = schemas.ScheduleFilter(
        academic_year_id=academic_year_id,
        section_id=section_id,
        teacher_id=teacher_id,
        subject_id=subject_id 
    )
    
    schedules = crud.get_schedules(db, filter=filter)
    
    if semester_id:
        schedules = [s for s in schedules if s.subject.semester_id == semester_id]
    
    return schedules

@app.get("/schedules/{schedule_id}", response_model=schemas.Schedule)
def read_schedule(schedule_id: int, db: Session = Depends(get_db)):
    schedule = crud.get_schedule(db, schedule_id)
    if not schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return schedule

@app.post("/schedules", response_model=schemas.SchedulingResult, status_code=status.HTTP_201_CREATED)
def create_schedule(schedule: schemas.ScheduleCreate, db: Session = Depends(get_db)):
    """Create schedule - automatically uses active academic year if not specified"""
    try:
        # If academic_year_id not provided, use active one
        if not schedule.academic_year_id:
            schedule.academic_year_id = crud.get_active_academic_year_id(db)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    try:
        scheduler = Scheduler(db)
        return scheduler.create_schedule_with_validation(schedule)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@app.put("/schedules/{schedule_id}", response_model=schemas.SchedulingResult)
def update_schedule(schedule_id: int, schedule: schemas.ScheduleUpdate, db: Session = Depends(get_db)):
    scheduler = Scheduler(db)
    conflicts = scheduler.validate_schedule_update(schedule_id, schedule)
    if conflicts:
        return schemas.SchedulingResult(
            success=False,
            message="Schedule conflicts detected",
            conflicts=conflicts
        )
    try:
        updated_schedule = crud.update_schedule(db, schedule_id, schedule)
        return schemas.SchedulingResult(
            success=True,
            message="Schedule updated successfully",
            schedule=updated_schedule
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/schedules/{schedule_id}", status_code=status.HTTP_200_OK)
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    deleted_schedule = crud.delete_schedule(db, schedule_id)
    if not deleted_schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    return {"message": "Schedule deleted successfully"}

@app.post("/schedules/bulk-create", response_model=dict)
def bulk_create_schedules(
    schedules: List[schemas.ScheduleCreate], 
    db: Session = Depends(get_db)
):
    """Create multiple schedules at once with semester awareness"""
    created = []
    errors = []
    section_subjects = {}
    for schedule_data in schedules:
        if schedule_data.section_id not in section_subjects:
            section_subjects[schedule_data.section_id] = []
        section_subjects[schedule_data.section_id].append(schedule_data)
    for section_id, section_schedules in section_subjects.items():
        section = crud.get_section(db, section_id)
        if section:
            level_info = crud.get_level_semester_info(db, section.level_id)
            if level_info['has_semesters']:
                semesters_used = set()
                for schedule in section_schedules:
                    subject = crud.get_subject(db, schedule.subject_id)
                    if subject and subject.semester_id:
                        semesters_used.add(subject.semester_id)
                
                if len(semesters_used) > 1:
                    errors.append({
                        "section_id": section_id,
                        "error": "SHS section schedules must be for a single semester in bulk operations"
                    })
                    continue
    
    for schedule_data in schedules:
        try:
            if not schedule_data.academic_year_id:
                schedule_data.academic_year_id = crud.get_active_academic_year_id(db)
                
            scheduler = Scheduler(db)
            result = scheduler.create_schedule_with_validation(schedule_data)
            
            if result.success and result.schedule:
                created.append(result.schedule)
            else:
                errors.append({
                    "schedule": schedule_data.dict(),
                    "error": result.message,
                    "conflicts": result.conflicts
                })
        except Exception as e:
            errors.append({
                "schedule": schedule_data.dict(),
                "error": str(e)
            })
    
    return {
        "success": len(errors) == 0,
        "message": f"Created {len(created)} schedules, {len(errors)} failed",
        "created_schedules": created,
        "errors": errors
    }

# Drag-Drop Schedule Operations
@app.put("/schedules/bulk-update", response_model=schemas.DragDropResponse)
def bulk_update_schedules(
    bulk_request: schemas.BulkScheduleUpdateRequest,
    db: Session = Depends(get_db)
):
    """Update multiple schedules for drag-drop operations"""
    scheduler = Scheduler(db)
    
    conflicts = []
    validated_updates = []
    if bulk_request.validate_conflicts:
        for update in bulk_request.updates:
            current_schedule = crud.get_schedule(db, update.id)
            if not current_schedule:
                continue
            temp_schedule = schemas.ScheduleUpdate(
                academic_year_id=current_schedule.academic_year_id,
                section_id=update.section_id or current_schedule.section_id,
                subject_id=current_schedule.subject_id,
                teacher_id=update.teacher_id or current_schedule.teacher_id,
                day=update.day or current_schedule.day,
                time_start=update.time_start or current_schedule.time_start,
                time_end=update.time_end or current_schedule.time_end
            )
            
            # Check for conflicts (excluding current schedule)
            update_conflicts = scheduler.validate_schedule_update(update.id, temp_schedule)
            if update_conflicts:
                conflicts.extend(update_conflicts)
            else:
                validated_updates.append(update)
    else:
        validated_updates = bulk_request.updates
    
    if conflicts and bulk_request.validate_conflicts:
        return schemas.DragDropResponse(
            success=False,
            message="Conflicts detected during drag-drop operation",
            conflicts=conflicts
        )
    try:
        updated_schedules = crud.update_schedule_bulk(db, [
            {**update.dict(exclude_unset=True), 'id': update.id} for update in validated_updates
        ])
        
        return schemas.DragDropResponse(
            success=True,
            message=f"Successfully updated {len(updated_schedules)} schedules",
            updated_schedules=updated_schedules
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk update failed: {str(e)}")

@app.post("/schedules/validate-move", response_model=schemas.SchedulingResult)
def validate_schedule_move(
    move_request: schemas.ScheduleMoveRequest,
    db: Session = Depends(get_db)
):
    """Validate a schedule move before executing (for real-time drag validation)"""
    scheduler = Scheduler(db)
    

    current_schedule = crud.get_schedule(db, move_request.schedule_id)
    if not current_schedule:
        raise HTTPException(status_code=404, detail="Schedule not found")
    
    proposed_schedule = schemas.ScheduleUpdate(
        day=move_request.new_day,
        time_start=move_request.new_time_start,
        time_end=move_request.new_time_end
    )
    conflicts = scheduler.validate_schedule_update(move_request.schedule_id, proposed_schedule)
    
    if conflicts:
        return schemas.SchedulingResult(
            success=False,
            message="Schedule move conflicts detected",
            conflicts=conflicts
        )
    else:
        return schemas.SchedulingResult(
            success=True,
            message="Schedule move is valid"
        )

@app.post("/schedules/bulk-move", response_model=schemas.DragDropResponse)
def bulk_move_schedules(
    bulk_move_request: schemas.BulkScheduleMoveRequest,
    db: Session = Depends(get_db)
):
    """Move multiple schedules at once (for multi-select drag-drop)"""
    scheduler = Scheduler(db)
    
    conflicts = []
    valid_moves = []
    
    # Validate each move
    for move in bulk_move_request.moves:
        current_schedule = crud.get_schedule(db, move.schedule_id)
        if not current_schedule:
            continue
            
        proposed_schedule = schemas.ScheduleUpdate(
            day=move.new_day,
            time_start=move.new_time_start,
            time_end=move.new_time_end
        )
        
        move_conflicts = scheduler.validate_schedule_update(move.schedule_id, proposed_schedule)
        if move_conflicts:
            conflicts.extend(move_conflicts)
        else:
            valid_moves.append(move)
    
    if conflicts:
        return schemas.DragDropResponse(
            success=False,
            message="Some schedule moves have conflicts",
            conflicts=conflicts
        )

    try:
        updates = []
        for move in valid_moves:
            updates.append({
                'id': move.schedule_id,
                'day': move.new_day.value,
                'time_start': move.new_time_start,
                'time_end': move.new_time_end
            })
        
        updated_schedules = crud.update_schedule_bulk(db, updates)
        
        return schemas.DragDropResponse(
            success=True,
            message=f"Successfully moved {len(updated_schedules)} schedules",
            updated_schedules=updated_schedules
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Bulk move failed: {str(e)}")
    
    
@app.get("/teachers/{teacher_id}/load-breakdown")
def get_teacher_load_breakdown(
    teacher_id: int,
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get teacher load breakdown with actual hours calculation - FIXED VERSION"""
    try:
        # Use active academic year if not specified
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
        
        # Use the scheduler's method which has proper error handling
        scheduler = Scheduler(db)
        load_info = scheduler.get_teacher_load_info(teacher_id, academic_year_id)
        
        if not load_info:
            # Return a safe default response if teacher not found
            teacher = crud.get_teacher(db, teacher_id)
            if not teacher:
                raise HTTPException(status_code=404, detail="Teacher not found")
            
            # Create default load info
            max_hours = 40 if teacher.type == schemas.TeacherType.FULL_TIME else 20
            load_info = {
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
            
        return load_info
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error getting teacher load breakdown for teacher {teacher_id}: {e}")
        # Return a safe fallback response
        teacher = crud.get_teacher(db, teacher_id)
        if teacher:
            max_hours = 40 if teacher.type == schemas.TeacherType.FULL_TIME else 20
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
        raise HTTPException(status_code=500, detail="Failed to get teacher load information")

@app.post("/schedules/preview", response_model=schemas.SchedulingPreviewResponse)
def preview_schedule(
    schedule: schemas.SchedulePreviewRequest,  # Use new model
    db: Session = Depends(get_db),
    scheduler: EnhancedScheduler = Depends(get_enhanced_scheduler)
):
    """Preview schedule before creation with conflict analysis - SEMESTER AWARE"""
    try:
        # Auto-use active academic year if not specified
        if not schedule.academic_year_id:
            schedule.academic_year_id = crud.get_active_academic_year_id(db)
        
        # Validate semester consistency for SHS
        subject = crud.get_subject(db, schedule.subject_id)
        if subject:
            level_info = crud.get_level_semester_info(db, subject.level_id)
            
            # SHS validation
            if level_info['has_semesters']:
                if not schedule.semester_id:
                    return schemas.SchedulingPreviewResponse(
                        can_proceed=False,
                        conflicts=[{
                            "type": "semester_required",
                            "message": "SHS subject requires a semester",
                            "severity": "high"
                        }],
                        suggestions=[],
                        quality_metrics={
                            "overall_score": 0,
                            "time_score": 0,
                            "specialization_score": 0,
                            "load_score": 0,
                            "distribution_score": 0,
                            "conflict_free": False,
                            "load_compliant": False,
                            "teacher_utilization": 0,
                            "subject_completion": 0
                        },
                        visualization_data={},
                        confidence_level="very_low",
                        operation_id=f"preview_{datetime.now().timestamp()}",
                        subject_progress={"available": False, "message": "Semester required"}
                    )
                
                # Check if subject belongs to the specified semester
                if subject.semester_id != schedule.semester_id:
                    return schemas.SchedulingPreviewResponse(
                        can_proceed=False,
                        conflicts=[{
                            "type": "semester_mismatch",
                            "message": f"Subject belongs to Semester {subject.semester_id}, but preview requested for Semester {schedule.semester_id}",
                            "severity": "high"
                        }],
                        suggestions=[],
                        quality_metrics={
                            "overall_score": 0,
                            "time_score": 0,
                            "specialization_score": 0,
                            "load_score": 0,
                            "distribution_score": 0,
                            "conflict_free": False,
                            "load_compliant": False,
                            "teacher_utilization": 0,
                            "subject_completion": 0
                        },
                        visualization_data={},
                        confidence_level="very_low",
                        operation_id=f"preview_{datetime.now().timestamp()}",
                        subject_progress={"available": False, "message": "Semester mismatch"}
                    )
        
        # Convert to ScheduleCreate for the scheduler
        schedule_create = schemas.ScheduleCreate(
            academic_year_id=schedule.academic_year_id,
            section_id=schedule.section_id,
            subject_id=schedule.subject_id,
            teacher_id=schedule.teacher_id,
            day=schedule.day,
            time_start=schedule.time_start,
            time_end=schedule.time_end
        )
        
        # Check if teacher is full-time and skip availability checks
        teacher = crud.get_teacher(db, schedule.teacher_id)
        if teacher:
            availability_slots = crud.get_teacher_availability(db, schedule.teacher_id)
            # If teacher has no specific availability, they're full-time
            if not availability_slots:
                # For full-time teachers, we can skip some availability checks
                # but still check for time conflicts and overload
                pass
        
        preview_data = scheduler.get_schedule_preview(schedule_create)
        
        # Enhance preview data with semester info
        if schedule.semester_id:
            preview_data["semester_id"] = schedule.semester_id
            preview_data["semester_aware"] = True
        
        # Ensure all required fields are present for the response model
        return schemas.SchedulingPreviewResponse(
            can_proceed=preview_data.get("can_proceed", False),
            conflicts=preview_data.get("conflicts", []),
            suggestions=preview_data.get("suggestions", []),
            quality_metrics=preview_data.get("quality_metrics", {}),
            visualization_data=preview_data.get("visualization_data", {}),
            confidence_level=preview_data.get("confidence_level", "very_low"),
            operation_id=f"preview_{datetime.now().timestamp()}",
            subject_progress=preview_data.get("subject_progress", {})
        )
    except Exception as e:
        logger.error(f"Schedule preview endpoint failed: {e}")
        # Return a safe error response
        return schemas.SchedulingPreviewResponse(
            can_proceed=False,
            conflicts=[{
                "type": "system_error",
                "message": f"Preview failed: {str(e)}",
                "severity": "high"
            }],
            suggestions=[],
            quality_metrics={
                "overall_score": 0,
                "time_score": 0,
                "specialization_score": 0,
                "load_score": 0,
                "distribution_score": 0,
                "conflict_free": False,
                "load_compliant": False,
                "teacher_utilization": 0,
                "subject_completion": 0
            },
            visualization_data={},
            confidence_level="very_low",
            operation_id=f"error_{datetime.now().timestamp()}",
            subject_progress={"available": False, "message": "Error generating preview"}
        )
    
@app.post("/schedules/validate-drag", response_model=schemas.DragValidationResponse)
def validate_drag_drop(
    drag_request: schemas.DragValidationRequest,
    db: Session = Depends(get_db)
):
    """Validate drag-drop operation in real-time - SEMESTER AWARE"""
    try:
        # Get the existing schedule to check semester info
        existing_schedule = crud.get_schedule(db, drag_request.schedule_id)
        if not existing_schedule:
            raise HTTPException(status_code=404, detail="Schedule not found")
        
        # Get subject and level info for semester validation
        subject = crud.get_subject(db, existing_schedule.subject_id)
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")
        
        level_info = crud.get_level_semester_info(db, subject.level_id)
        
        # For SHS schedules, validate semester consistency
        if level_info['has_semesters'] and drag_request.semester_id:
            # Check if the dragged schedule belongs to the specified semester
            if subject.semester_id != drag_request.semester_id:
                return schemas.DragValidationResponse(
                    valid=False,
                    conflicts=[{
                        "type": "semester_mismatch",
                        "message": f"Cannot move schedule from Semester {subject.semester_id} to Semester {drag_request.semester_id} view",
                        "severity": "high"
                    }],
                    snapped_times={
                        "start": drag_request.new_time_start,
                        "end": drag_request.new_time_end,
                        "display_start": drag_request.new_time_start[:-3],  # Remove seconds
                        "display_end": drag_request.new_time_end[:-3]
                    },
                    visualization={},
                    schedule_info={
                        "id": drag_request.schedule_id,
                        "subject_name": subject.name,
                        "teacher_name": existing_schedule.teacher.name,
                        "section_name": existing_schedule.section.name
                    },
                    subject_progress={"available": False, "message": "Semester mismatch"}
                )
        
        scheduler = Scheduler(db)
        result = scheduler.validate_drag_drop(
            drag_request.schedule_id,
            drag_request.new_day,
            drag_request.new_time_start,
            drag_request.new_time_end
        )
        
        # Enhance result with semester info
        if level_info['has_semesters']:
            result["semester_id"] = drag_request.semester_id or subject.semester_id
            result["semester_aware"] = True
            
        return result
        
    except Exception as e:
        logger.error(f"Drag validation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Drag validation failed: {str(e)}")

@app.post("/schedules/execute-drag", response_model=schemas.DragDropResponse)
def execute_drag_drop(
    drag_request: schemas.DragValidationRequest,
    db: Session = Depends(get_db)
):
    """Execute validated drag-drop operation"""
    try:
        scheduler = Scheduler(db)
        return scheduler.execute_drag_drop(
            drag_request.schedule_id,
            drag_request.new_day,
            drag_request.new_time_start,
            drag_request.new_time_end
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Drag execution failed: {str(e)}")

@app.get("/teachers/{teacher_id}/load-info")
def get_teacher_load_info(
    teacher_id: int, 
    academic_year_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get teacher load information for frontend display"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
            
        from scheduler import ConflictDetector
        detector = ConflictDetector(db)
        load_info = detector.get_teacher_load_breakdown(teacher_id, academic_year_id)
        
        if not load_info:
            raise HTTPException(status_code=404, detail="Teacher not found")
            
        return load_info
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get teacher load info: {str(e)}")

@app.get("/strands", response_model=List[schemas.Strand])
def read_strands(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all strands with pagination"""
    return crud.get_strands(db, skip=skip, limit=limit)

@app.get("/strands/lazy", response_model=schemas.StrandLazyResponse)
def read_strands_lazy(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get strands with lazy loading support"""
    return crud.get_strands_lazy(db, skip=skip, limit=limit)

@app.get("/strands/{strand_id}", response_model=schemas.Strand)
def read_strand(strand_id: int, db: Session = Depends(get_db)):
    """Get a specific strand by ID"""
    strand = crud.get_strand(db, strand_id)
    if not strand:
        raise HTTPException(status_code=404, detail="Strand not found")
    return strand

@app.get("/strands/code/{code}", response_model=schemas.Strand)
def read_strand_by_code(code: str, db: Session = Depends(get_db)):
    """Get a strand by its code"""
    strand = crud.get_strand_by_code(db, code)
    if not strand:
        raise HTTPException(status_code=404, detail="Strand not found")
    return strand

@app.post("/strands", response_model=schemas.Strand, status_code=status.HTTP_201_CREATED)
def create_strand(strand: schemas.StrandCreate, db: Session = Depends(get_db)):
    """Create a new strand"""
    try:
        return crud.create_strand(db, strand)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/strands/{strand_id}", response_model=schemas.Strand)
def update_strand(strand_id: int, strand: schemas.StrandUpdate, db: Session = Depends(get_db)):
    """Update an existing strand"""
    try:
        updated_strand = crud.update_strand(db, strand_id, strand)
        if not updated_strand:
            raise HTTPException(status_code=404, detail="Strand not found")
        return updated_strand
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/strands/{strand_id}", status_code=status.HTTP_200_OK)
def delete_strand(strand_id: int, db: Session = Depends(get_db)):
    """Delete a strand"""
    try:
        deleted_strand = crud.delete_strand(db, strand_id)
        if not deleted_strand:
            raise HTTPException(status_code=404, detail="Strand not found")
        return {"message": "Strand deleted successfully"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/levels/{level_id}/strands", response_model=List[schemas.Strand])
def read_strands_by_level(level_id: int, db: Session = Depends(get_db)):
    """Get strands that have sections in a specific level"""
    return crud.get_strands_by_level(db, level_id)

@app.post("/strands/bulk-create", response_model=schemas.BulkStrandCreateResponse)
def bulk_create_strands(
    request: schemas.BulkStrandCreateRequest,
    db: Session = Depends(get_db)
):
    """Create multiple strands at once"""
    try:
        result = crud.bulk_create_strands(db, request.strands)
        return schemas.BulkStrandCreateResponse(
            success=result["error_count"] == 0,
            message=f"Created {result['success_count']} strands, {result['error_count']} failed",
            created_count=result["success_count"],
            failed_count=result["error_count"],
            errors=result["errors"],
            created=result["created"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/auto-schedule", response_model=schemas.AutoSchedulingResult)
def auto_schedule(request: schemas.AutoSchedulingRequest, db: Session = Depends(get_db)):
    """
    Enhanced auto-scheduling endpoint with comprehensive validation
    Uses the new EnhancedAutoScheduler that implements all 13 requirements
    """
    try:
        # Log the scheduling request
        logger.info(f"🚀 Auto-scheduling request received: {request}")
        
        # Validate the request before processing
        validation_errors = validate_enhanced_request(db, request)
        if validation_errors:
            raise HTTPException(
                status_code=400, 
                detail=f"Request validation failed: {', '.join(validation_errors)}"
            )
        
        # Use the enhanced autoscheduler
        scheduler = EnhancedAutoScheduler(db)
        result = scheduler.generate_schedules(request)
        
        # Log the result
        if result.success:
            logger.info(f"✅ Auto-scheduling completed successfully: {result.message}")
        else:
            logger.warning(f"⚠️ Auto-scheduling completed with issues: {result.message}")
            
        return result
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        logger.error(f"❌ Auto-scheduling failed unexpectedly: {str(e)}")
        raise HTTPException(
            status_code=500, 
            detail=f"Auto-scheduling failed: {str(e)}"
        )

@app.get("/levels", response_model=List[schemas.Level])
def read_levels(db: Session = Depends(get_db)):
    return crud.get_levels(db)

@app.get("/semesters", response_model=List[schemas.Semester])
def read_semesters(db: Session = Depends(get_db)):
    return crud.get_semesters(db)

@app.get("/core-subjects", response_model=List[schemas.CoreSubject])
def read_core_subjects(db: Session = Depends(get_db)):
    return crud.get_core_subjects(db)

@app.get("/users", response_model=List[schemas.User])
def read_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Get all users (requires authentication)"""
    return crud.get_users(db, skip=skip, limit=limit)

@app.get("/users/lazy", response_model=schemas.UserLazyResponse)
def read_users_lazy(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Get users with lazy loading support"""
    return crud.get_users_lazy(db, skip=skip, limit=limit)

@app.get("/users/{user_id}", response_model=schemas.User)
def read_user(user_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Get a specific user by ID"""
    user = db.execute(
        select(models.User).where(models.User.id == user_id)
    ).scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@app.put("/users/{user_id}", response_model=schemas.User)
def update_user(user_id: int, user: schemas.UserCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Update user information"""
    updated_user = crud.update_user(db, user_id, user)
    if not updated_user:
        raise HTTPException(status_code=404, detail="User not found")
    return updated_user

@app.delete("/users/{user_id}", status_code=status.HTTP_200_OK)
def delete_user(user_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Delete a user"""
    deleted_user = crud.delete_user(db, user_id)
    if not deleted_user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"message": "User deleted successfully"}

@app.get("/search/teachers")
def search_teachers(query: str, db: Session = Depends(get_db)):
    """Search teachers by name - for frontend search boxes"""
    return crud.search_teachers(db, query)

@app.get("/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    return crud.get_dashboard_stats(db)

@app.get("/analytics/scheduling-coverage")
def get_scheduling_coverage(
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Get scheduling completion statistics with semester awareness"""
    # Use active academic year if not specified
    if not academic_year_id:
        try:
            academic_year_id = crud.get_active_academic_year_id(db)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    
    coverage = crud.get_scheduling_coverage(db, academic_year_id)
    
    if semester_id:
        shs_sections = db.execute(
            select(models.Section)
            .join(models.Level)
            .where(models.Level.has_semesters == True)
        ).scalars().all()
        
        shs_section_ids = [section.id for section in shs_sections]
        
        # Get schedules for this semester
        semester_schedules = db.execute(
            select(models.Schedule)
            .join(models.Subject)
            .where(
                and_(
                    models.Schedule.academic_year_id == academic_year_id,
                    models.Schedule.section_id.in_(shs_section_ids),
                    models.Subject.semester_id == semester_id
                )
            )
        ).scalars().all()
        
        scheduled_shs_sections = set(s.section_id for s in semester_schedules)
        
        coverage["semester_specific"] = {
            "semester_id": semester_id,
            "shs_sections_total": len(shs_sections),
            "shs_sections_scheduled": len(scheduled_shs_sections),
            "shs_coverage_percentage": round((len(scheduled_shs_sections) / len(shs_sections) * 100), 2) if shs_sections else 0
        }
    
    return coverage

@app.get("/dashboard/comprehensive", response_model=schemas.DashboardResponse)
def get_comprehensive_dashboard(db: Session = Depends(get_db)):
    """Get comprehensive dashboard data"""
    dashboard_service = EnhancedDashboardService(db)
    return dashboard_service.get_comprehensive_dashboard()

@app.get("/dashboard/quick-stats", response_model=schemas.QuickStatsResponse)
def get_quick_stats(db: Session = Depends(get_db)):
    """Get lightweight stats for header/widget display"""
    dashboard_service = EnhancedDashboardService(db)
    overview = dashboard_service._get_overview_metrics()
    
    return {
        "total_sections": overview.get("total_sections", 0),
        "scheduled_sections": overview.get("scheduled_sections", 0),
        "coverage_percentage": overview.get("coverage_percentage", 0),
        "total_teachers": overview.get("total_teachers", 0),
        "total_classes": overview.get("total_classes", 0)
    }

@app.get("/dashboard/action-items")
def get_dashboard_action_items(db: Session = Depends(get_db)):
    """Get actionable items for the dashboard"""
    dashboard_service = EnhancedDashboardService(db)
    return dashboard_service._get_action_items()

@app.post("/schedules/semester-aware", response_model=schemas.SchedulingResult)
def create_schedule_semester_aware(
    schedule: schemas.ScheduleCreate,
    db: Session = Depends(get_db)
):
    """Create schedule with automatic active academic year and semester validation"""
    try:
        # Get active academic year
        academic_year_id = crud.get_active_academic_year_id(db)
        schedule.academic_year_id = academic_year_id

        # Validate subject exists and has semester info if needed
        subject = crud.get_subject(db, schedule.subject_id)
        if not subject:
            raise HTTPException(status_code=404, detail="Subject not found")

        # Get section to check if it's SHS
        section = crud.get_section(db, schedule.section_id)
        if not section:
            raise HTTPException(status_code=404, detail="Section not found")

        # Check if section is SHS and validate semester
        level_info = crud.get_level_semester_info(db, section.level_id)
        if level_info['has_semesters']:
            # SHS section - subject must have semester
            if not subject.semester_id:
                raise HTTPException(
                    status_code=400, 
                    detail=f"SHS subject requires a semester"
                )
        else:
            # JHS section - subject should not have semester
            if subject.semester_id:
                raise HTTPException(
                    status_code=400, 
                    detail=f"JHS subject should not have a semester"
                )
        
        # Use the regular scheduler for creation (it will handle semester awareness)
        scheduler = Scheduler(db)
        return scheduler.create_schedule_with_validation(schedule)
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Semester-aware schedule creation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}") 

@app.get("/sections/{section_id}/semester-info")
def get_section_semester_info(section_id: int, db: Session = Depends(get_db)):
    """Get semester information for a section"""
    section = crud.get_section(db, section_id)
    if not section:
        raise HTTPException(status_code=404, detail="Section not found")
    
    level_info = crud.get_level_semester_info(db, section.level_id)
    
    return schemas.SectionSemesterInfo(
        section_id=section_id,
        section_name=section.name,
        level_info=level_info,
        is_shs=level_info["has_semesters"],
        requires_semesters=level_info["semesters_required"]
    )

from fastapi.responses import FileResponse
import os

@app.get("/download/{filename}")
def download_file(filename: str):
    """Serve generated PDF files for download"""
    file_path = f"./{filename}"
    
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type='application/pdf'
    )

@app.get("/export/master-schedule/pdf")
def export_master_schedule_pdf(
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,  # Add semester_id parameter
    db: Session = Depends(get_db)
):
    """Generate and return master schedule PDF download info with semester filtering"""
    try:
        if not academic_year_id:
            academic_year_id = crud.get_active_academic_year_id(db)
        
        pdf_service = MasterSchedulePDFService()
        filename = pdf_service.generate_master_schedule_pdf(db, academic_year_id, semester_id)
        
        if not filename:
            raise HTTPException(status_code=404, detail="No schedules found to export")
        
        return {
            "filename": filename,
            "message": "Master schedule PDF generated successfully",
            "download_url": f"/download/{filename}",
            "semester_id": semester_id
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {str(e)}")

@app.get("/config/scheduling")
def get_scheduling_config():
    """Get current scheduling configuration"""
    from scheduler import SchedulingConfig
    
    return {
        "load_unit_duration_minutes": SchedulingConfig.LOAD_UNIT_DURATION_MINUTES,
        "min_session_duration_minutes": SchedulingConfig.MIN_SESSION_DURATION_MINUTES,
        "max_session_duration_minutes": SchedulingConfig.MAX_SESSION_DURATION_MINUTES,
        "teacher_max_hours_full_time": SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME,
        "teacher_max_hours_part_time": SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME,
        "working_hours_start": SchedulingConfig.WORKING_HOURS_START.isoformat(),
        "working_hours_end": SchedulingConfig.WORKING_HOURS_END.isoformat()
    }

@app.put("/config/scheduling")
def update_scheduling_config(
    config_update: schemas.ConfigUpdateRequest,
    db: Session = Depends(get_db)
):
    """Update scheduling configuration"""
    from scheduler import SchedulingConfig
    
    try:
        if config_update.load_unit_duration_minutes is not None:
            SchedulingConfig.LOAD_UNIT_DURATION_MINUTES = config_update.load_unit_duration_minutes
        
        if config_update.min_session_duration_minutes is not None:
            SchedulingConfig.MIN_SESSION_DURATION_MINUTES = config_update.min_session_duration_minutes
        
        if config_update.max_session_duration_minutes is not None:
            SchedulingConfig.MAX_SESSION_DURATION_MINUTES = config_update.max_session_duration_minutes
        
        if config_update.teacher_max_hours_full_time is not None:
            SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME = config_update.teacher_max_hours_full_time
        
        if config_update.teacher_max_hours_part_time is not None:
            SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME = config_update.teacher_max_hours_part_time
        
        if config_update.working_hours_start is not None:
            SchedulingConfig.WORKING_HOURS_START = config_update.working_hours_start
        
        if config_update.working_hours_end is not None:
            SchedulingConfig.WORKING_HOURS_END = config_update.working_hours_end
        
        return {
            "success": True,
            "message": "Scheduling configuration updated successfully",
            "config": {
                "load_unit_duration_minutes": SchedulingConfig.LOAD_UNIT_DURATION_MINUTES,
                "min_session_duration_minutes": SchedulingConfig.MIN_SESSION_DURATION_MINUTES,
                "max_session_duration_minutes": SchedulingConfig.MAX_SESSION_DURATION_MINUTES,
                "teacher_max_hours_full_time": SchedulingConfig.TEACHER_MAX_HOURS_FULL_TIME,
                "teacher_max_hours_part_time": SchedulingConfig.TEACHER_MAX_HOURS_PART_TIME,
                "working_hours_start": SchedulingConfig.WORKING_HOURS_START.isoformat(),
                "working_hours_end": SchedulingConfig.WORKING_HOURS_END.isoformat()
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update configuration: {str(e)}")
 
@app.get("/")
def read_root():
    return {
        "message": "DWCB High School Class Scheduler API is running",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy", 
        "jwt_available": HAS_JWT,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/info")
def api_info():
    """Get API information - for frontend to check connectivity"""
    return {
        "name": "DWCB High School Scheduler API",
        "version": "1.0.0", 
        "status": "operational",
        "timestamp": datetime.now().isoformat(),
        "endpoints": {
            "authentication": ["/auth/login", "/auth/register"],
            "academic": ["/academic-years", "/sections", "/subjects", "/strands"],
            "scheduling": ["/schedules", "/auto-schedule", "/schedules/bulk-create"],
            "teachers": ["/teachers", "/teacher-availability"],
            "export": ["/export/schedules/pdf", "/export/teacher-schedule/{teacher_id}/pdf"],
            "search": ["/search/teachers", "/search/sections", "/search/strands", "/search/subjects"],
            "analytics": ["/analytics/scheduling-coverage", "/dashboard/stats"],
            "progress_tracking": [
                "/sections/{section_id}/subjects/{subject_id}/progress",
                "/teachers/{teacher_id}/actual-load",
                "/schedules/with-duration"
            ]
        },
        "features": {
            "auto_scheduling": True,
            "conflict_detection": True,
            "pdf_export": True,
            "email_notifications": True,
            "chatbot": True,
            "homeroom_management": True,
            "enhanced_scheduling": True,
            "draft_management": True,
            "progress_tracking": True,
            "actual_hours_calculation": True,
            "curriculum_validation": True,
            "subject_progress_monitoring": True
        }
    }

@app.on_event("startup")
async def startup_event():
    """Startup tasks"""
    asyncio.create_task(cleanup_expired_drafts())
    print("✅ Enhanced scheduling system initialized with actual hours calculation")

async def cleanup_expired_drafts():
    """Periodically clean up expired drafts"""
    while True:
        await asyncio.sleep(3600)
        try:
            draft_manager.cleanup_expired_drafts()
            print("🧹 Cleaned up expired drafts")
        except Exception as e:
            print(f"❌ Draft cleanup failed: {e}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)