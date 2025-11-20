# filename: schemas.py
from pydantic import BaseModel, EmailStr, validator, Field, ConfigDict
from typing import List, Optional, Dict, Any
from datetime import date, time, datetime
from enum import Enum

# =============================================================================
# ENUM DEFINITIONS
# =============================================================================

class DayEnum(str, Enum):
    MONDAY = "Monday"
    TUESDAY = "Tuesday"
    WEDNESDAY = "Wednesday"
    THURSDAY = "Thursday"
    FRIDAY = "Friday"
    SATURDAY = "Saturday"

class TeacherType(str, Enum):
    FULL_TIME = "full-time"
    PART_TIME = "part-time"

class AcademicYearStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"

class ConflictSeverity(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"

class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"

# =============================================================================
# BASE RESPONSE SCHEMAS
# =============================================================================

class LazyLoadingResponse(BaseModel):
    items: List[Any]
    total: int
    has_more: bool
    skip: int
    limit: int

class BulkOperationResult(BaseModel):
    success: bool
    message: str
    created_count: int = 0
    updated_count: int = 0
    failed_count: int = 0
    errors: List[Dict[str, Any]] = []

class ValidationResponse(BaseModel):
    available: bool
    message: str

# =============================================================================
# AUTHENTICATION SCHEMAS
# =============================================================================

class LoginRequest(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str

# =============================================================================
# ACADEMIC YEAR SCHEMAS
# =============================================================================

class AcademicYearBase(BaseModel):
    start_date: date
    end_date: date
    status: AcademicYearStatus

class AcademicYearCreate(AcademicYearBase):
    pass

class AcademicYearUpdate(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[AcademicYearStatus] = None

class AcademicYear(AcademicYearBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

class AcademicYearLazyResponse(LazyLoadingResponse):
    items: List[AcademicYear]

# =============================================================================
# SEMESTER SCHEMAS
# =============================================================================

class SemesterBase(BaseModel):
    name: str

class Semester(SemesterBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

# =============================================================================
# LEVEL SCHEMAS
# =============================================================================

class LevelBase(BaseModel):
    name: str
    has_semesters: bool = False

class Level(LevelBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

# =============================================================================
# STRAND SCHEMAS
# =============================================================================

class StrandBase(BaseModel):
    name: str = Field(..., min_length=1)
    code: str = Field(..., min_length=1)

    @validator('code')
    def code_must_be_uppercase(cls, v):
        return v.strip().upper()

class StrandCreate(StrandBase):
    pass

class StrandUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1)
    code: Optional[str] = Field(None, min_length=1)

    @validator('code')
    def code_must_be_uppercase(cls, v):
        if v is None:
            return v
        return v.strip().upper()

class Strand(StrandBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

class StrandLazyResponse(LazyLoadingResponse):
    items: List[Strand]

# =============================================================================
# CORE SUBJECT SCHEMAS
# =============================================================================

class CoreSubjectBase(BaseModel):
    name: str

class CoreSubject(CoreSubjectBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

# =============================================================================
# TEACHER SCHEMAS
# =============================================================================

class TeacherBase(BaseModel):
    name: str
    type: TeacherType
    specialization_id: int
    email: Optional[str] = None  # This should already be Optional

class TeacherCreate(TeacherBase):
    pass

class TeacherUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[TeacherType] = None
    specialization_id: Optional[int] = None
    email: Optional[str] = None  # This should already be Optional

class Teacher(TeacherBase):
    id: int
    specialization: CoreSubject

    model_config = ConfigDict(from_attributes=True)

class TeacherWithLoad(Teacher):
    current_load: int = 0
    max_capacity: int = 40
    actual_hours: float = 0.0
    utilization_percentage: float = 0.0

class TeacherLazyResponse(LazyLoadingResponse):
    items: List[Teacher]

# =============================================================================
# TEACHER AVAILABILITY SCHEMAS
# =============================================================================

class TeacherAvailabilityBase(BaseModel):
    teacher_id: int
    day: DayEnum
    time_start: time
    time_end: time

class TeacherAvailabilityCreate(TeacherAvailabilityBase):
    pass

class TeacherAvailability(TeacherAvailabilityBase):
    id: int

    model_config = ConfigDict(from_attributes=True)

class TeacherAvailabilityTimeSlot(BaseModel):
    day: DayEnum
    time_start: time
    time_end: time

class FullTimeAvailabilityRequest(BaseModel):
    teacher_id: int
    work_days: List[DayEnum] = [DayEnum.MONDAY, DayEnum.TUESDAY, DayEnum.WEDNESDAY, DayEnum.THURSDAY, DayEnum.FRIDAY]
    work_hours_start: time = time(8, 0)
    work_hours_end: time = time(17, 0)

class PartTimeAvailabilityRequest(BaseModel):
    teacher_id: int
    availability_slots: List[TeacherAvailabilityTimeSlot]

class TeacherWithAvailabilityCreate(BaseModel):
    teacher_data: TeacherCreate
    availability_type: str
    availability_slots: Optional[List[TeacherAvailabilityTimeSlot]] = None
    full_time_days: Optional[List[DayEnum]] = None
    full_time_start: Optional[time] = None
    full_time_end: Optional[time] = None

class TeacherAvailabilityBulkResponse(BaseModel):
    success: bool
    message: str
    created: List[TeacherAvailability] = []
    failed: List[Dict] = []

# =============================================================================
# SECTION SCHEMAS
# =============================================================================

class SectionBase(BaseModel):
    level_id: int
    strand_id: Optional[int] = None
    name: str
    adviser_id: Optional[int] = None

class SectionCreate(SectionBase):
    pass

class SectionUpdate(BaseModel):
    level_id: Optional[int] = None
    strand_id: Optional[int] = None
    name: Optional[str] = None
    adviser_id: Optional[int] = None

class Section(SectionBase):
    id: int
    level: Level
    strand: Optional[Strand] = None
    adviser: Optional[Teacher] = None

    model_config = ConfigDict(from_attributes=True)

class SectionWithSchedules(Section):
    schedules: List['Schedule'] = []
    schedule_count: int = 0

class SectionLazyResponse(LazyLoadingResponse):
    items: List[Section]

# =============================================================================
# SUBJECT SCHEMAS
# =============================================================================

class SubjectBase(BaseModel):
    name: str
    load: int = Field(..., ge=1, le=10, description="Subject load in units (1 unit = 1 hour)")
    level_id: int
    strand_id: Optional[int] = None
    semester_id: Optional[int] = None
    core_subject_id: int
   

class SubjectCreate(SubjectBase):
    @validator('semester_id', always=True)
    def validate_semester_based_on_level(cls, v, values):
        if 'level_id' in values:
            level_id = values['level_id']
            if level_id >= 5 and v is None:
                raise ValueError("SHS subjects require a semester")
            if level_id <= 4 and v is not None:
                raise ValueError("JHS subjects should not have semesters")
        return v

class SubjectUpdate(BaseModel):
    name: Optional[str] = None
    load: Optional[int] = Field(None, ge=1, le=10)
    level_id: Optional[int] = None
    strand_id: Optional[int] = None
    semester_id: Optional[int] = None
    core_subject_id: Optional[int] = None
    preferred_sessions_per_week: Optional[int] = Field(None, ge=1, le=7)

class Subject(SubjectBase):
    id: int
    level: Level
    strand: Optional[Strand] = None
    semester: Optional[Semester] = None
    core_subject: CoreSubject

    model_config = ConfigDict(from_attributes=True)

class SubjectLazyResponse(LazyLoadingResponse):
    items: List[Subject]

# =============================================================================
# SCHEDULE SCHEMAS
# =============================================================================

class ScheduleBase(BaseModel):
    academic_year_id: int
    section_id: int
    subject_id: int
    teacher_id: int
    day: DayEnum
    time_start: time
    time_end: time

class ScheduleCreate(ScheduleBase):
    @validator('time_end')
    def validate_times(cls, v, values):
        if 'time_start' in values and v <= values['time_start']:
            raise ValueError("End time must be after start time")
        
        # Validate session duration matches subject requirements
        if 'time_start' in values and 'subject_id' in values:
            start_dt = datetime.combine(datetime.today(), values['time_start'])
            end_dt = datetime.combine(datetime.today(), v)
            duration_minutes = (end_dt - start_dt).total_seconds() / 60
            
            # Basic duration validation (subject-specific validation happens in service layer)
            if duration_minutes < 15:
                raise ValueError("Session duration must be at least 15 minutes")
            if duration_minutes > 240:
                raise ValueError("Session duration cannot exceed 4 hours")
                
        return v

    @validator('time_start')
    def validate_start_time(cls, v, values):
        if v < time(7, 0):
            raise ValueError("Start time too early")
        if v > time(20, 0):
            raise ValueError("Start time too late")
        return v

class ScheduleUpdate(BaseModel):
    academic_year_id: Optional[int] = None
    section_id: Optional[int] = None
    subject_id: Optional[int] = None
    teacher_id: Optional[int] = None
    day: Optional[DayEnum] = None
    time_start: Optional[time] = None
    time_end: Optional[time] = None

class Schedule(ScheduleBase):
    id: int
    academic_year: AcademicYear
    section: Section
    subject: Subject
    teacher: Teacher

    model_config = ConfigDict(from_attributes=True)

class ScheduleWithDuration(Schedule):
    duration_minutes: float
    duration_hours: float

    @classmethod
    def from_orm(cls, obj):
        schedule = super().from_orm(obj)
        start_dt = datetime.combine(datetime.today(), obj.time_start)
        end_dt = datetime.combine(datetime.today(), obj.time_end)
        schedule.duration_minutes = (end_dt - start_dt).total_seconds() / 60
        schedule.duration_hours = schedule.duration_minutes / 60
        return schedule

# =============================================================================
# BULK SCHEDULE SCHEMAS
# =============================================================================

class BulkScheduleCreateRequest(BaseModel):
    schedules: List[ScheduleCreate]
    academic_year_id: Optional[int] = None
    validate_conflicts: bool = True

class BulkScheduleCreateResponse(BulkOperationResult):
    created: List[Schedule] = []
    conflicts: List[Dict[str, Any]] = []

class BulkScheduleDeleteRequest(BaseModel):
    schedule_ids: List[int]

class BulkScheduleDeleteResponse(BaseModel):
    success: bool
    message: str
    deleted_count: int = 0
    failed_count: int = 0
    errors: List[Dict[str, Any]] = []

# =============================================================================
# USER SCHEMAS
# =============================================================================

class UserBase(BaseModel):
    username: str
    email: EmailStr

class UserCreate(UserBase):
    password: str

class User(UserBase):
    id: int
    is_active: bool
    last_login: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class UserLazyResponse(LazyLoadingResponse):
    items: List[User]

# =============================================================================
# NOTIFICATION SCHEMAS
# =============================================================================

class NotificationBase(BaseModel):
    type: str
    message: str
    details: Optional[str] = None

class Notification(NotificationBase):
    id: int
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class NotificationLazyResponse(LazyLoadingResponse):
    items: List[Notification]

# =============================================================================
# FILTER SCHEMAS
# =============================================================================

class SubjectFilter(BaseModel):
    level_id: Optional[int] = None
    strand_id: Optional[int] = None
    semester_id: Optional[int] = None

class SectionFilter(BaseModel):
    level_id: Optional[int] = None
    strand_id: Optional[int] = None
    adviser_id: Optional[int] = None

class ScheduleFilter(BaseModel):
    academic_year_id: Optional[int] = None
    section_id: Optional[int] = None
    teacher_id: Optional[int] = None
    subject_id: Optional[int] = None  # NEW: Filter by subject
    semester_id: Optional[int] = None  # NEW: Filter by semester

class AdvancedSectionFilter(BaseModel):
    level_ids: Optional[List[int]] = None
    strand_ids: Optional[List[int]] = None
    has_adviser: Optional[bool] = None
    search_term: Optional[str] = None

class AdvancedTeacherFilter(BaseModel):
    types: Optional[List[TeacherType]] = None
    specialization_ids: Optional[List[int]] = None
    search_term: Optional[str] = None

# =============================================================================
# CONFLICT AND SCHEDULING SCHEMAS
# =============================================================================

class ConflictDetail(BaseModel):
    type: str
    message: str
    severity: ConflictSeverity = ConflictSeverity.MEDIUM
    conflicting_schedule: Optional[Schedule] = None
    teacher_overload: Optional[bool] = None
    load_compliance: Optional[bool] = None
    subject_progress: Optional[Dict[str, Any]] = None

class SchedulingResult(BaseModel):
    success: bool
    message: str
    conflicts: List[ConflictDetail] = []
    schedule: Optional[Schedule] = None
    visualization_data: Optional[Dict[str, Any]] = None
    subject_progress: Optional[Dict[str, Any]] = None  # NEW: Subject scheduling progress

class AutoSchedulingRequest(BaseModel):
    academic_year_id: int
    section_ids: List[int]
    max_attempts: int = 100

class AutoSchedulingResult(BaseModel):
    success: bool
    message: str
    generated_schedules: List[Schedule] = []
    conflicts: List[ConflictDetail] = []
    unscheduled_sections: List[int] = []
    quality_metrics: Optional[Dict[str, Any]] = None
    notifications: List[Dict[str, Any]] = []

# =============================================================================
# DRAG-DROP OPERATION SCHEMAS
# =============================================================================

class ScheduleMoveRequest(BaseModel):
    schedule_id: int
    new_day: DayEnum
    new_time_start: time
    new_time_end: time

class BulkScheduleMoveRequest(BaseModel):
    moves: List[ScheduleMoveRequest]
    academic_year_id: int

class DragDropScheduleUpdate(BaseModel):
    id: int
    day: Optional[DayEnum] = None
    time_start: Optional[time] = None
    time_end: Optional[time] = None
    section_id: Optional[int] = None
    teacher_id: Optional[int] = None

class BulkScheduleUpdateRequest(BaseModel):
    updates: List[DragDropScheduleUpdate]
    validate_conflicts: bool = True

class DragDropResponse(BaseModel):
    success: bool
    message: str
    updated_schedules: List[Schedule] = []
    conflicts: List[ConflictDetail] = []
    subject_progress_updates: List[Dict[str, Any]] = []  # NEW: Track subject progress changes

class DragValidationRequest(BaseModel):
    schedule_id: int
    new_day: str
    new_time_start: time
    new_time_end: time

class DragValidationResponse(BaseModel):
    valid: bool
    conflicts: List[Dict[str, Any]]
    snapped_times: Dict[str, Any]
    visualization: Dict[str, Any]
    schedule_info: Dict[str, Any]
    operation_id: Optional[str] = None  # CHANGE: Make this optional
    error: Optional[str] = None
    error_type: Optional[str] = None
    subject_progress: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)
# =============================================================================
# SCHEDULING PREVIEW AND VALIDATION SCHEMAS
# =============================================================================

class SchedulingPreviewResponse(BaseModel):
    can_proceed: bool
    conflicts: List[Dict[str, Any]]
    suggestions: List[Dict[str, Any]]
    quality_metrics: Dict[str, float]
    visualization_data: Dict[str, Any]
    confidence_level: ConfidenceLevel
    operation_id: str
    subject_progress: Dict[str, Any]  # NEW: Subject scheduling progress

class QuickSuggestionRequest(BaseModel):
    section_id: int
    day: str
    time_start: time
    time_end: time

class SchedulePreviewRequest(BaseModel):
    academic_year_id: int
    section_id: int
    subject_id: int
    teacher_id: int
    day: str
    time_start: str
    time_end: str
    semester_id: Optional[int] = None  # Add this for SHS

class DragValidationRequest(BaseModel):
    schedule_id: int
    new_day: str
    new_time_start: str
    new_time_end: str
    semester_id: Optional[int] = None  # Add this for SHS
# =============================================================================
# TEACHER LOAD AND CAPACITY SCHEMAS
# =============================================================================

class TeacherLoadBreakdown(BaseModel):
    teacher_id: int
    teacher_name: str
    max_hours: int
    jhs_hours: int
    shs_semester_1_hours: int
    shs_semester_2_hours: int
    total_shs_hours: int
    total_all_hours: int
    is_overloaded: bool
    semester_1_overloaded: bool
    semester_2_overloaded: bool

class TeacherLoadInfoResponse(BaseModel):
    teacher_id: int
    teacher_name: str
    teacher_type: str
    max_hours: int
    jhs_hours: int
    shs_semester_1_hours: int
    shs_semester_2_hours: int
    total_shs_hours: int
    total_all_hours: int
    is_overloaded: bool
    semester_1_overloaded: bool
    semester_2_overloaded: bool
    utilization_percentage: float

class TeacherActualLoadResponse(BaseModel):
    teacher_id: int
    actual_hours: float
    max_hours: float
    utilization_percentage: float
    is_overloaded: bool
    schedules_count: int

class SectionSemesterInfo(BaseModel):
    section_id: int
    section_name: str
    level_info: Dict[str, Any]
    is_shs: bool
    requires_semesters: bool

# =============================================================================
# HOMEROOM MANAGEMENT SCHEMAS
# =============================================================================

class HomeroomConfig(BaseModel):
    duration_minutes: int = 30
    start_time: time = time(7, 30)
    days: List[DayEnum] = [DayEnum.MONDAY, DayEnum.TUESDAY, DayEnum.WEDNESDAY, DayEnum.THURSDAY, DayEnum.FRIDAY]
    is_required: bool = True

class HomeroomScheduleRequest(BaseModel):
    academic_year_id: int
    config: Optional[HomeroomConfig] = None

class HomeroomBulkScheduleRequest(BaseModel):
    section_ids: List[int]
    academic_year_id: int
    config: Optional[HomeroomConfig] = None

class HomeroomScheduleResponse(BaseModel):
    success: bool
    message: str
    schedules_created: int
    schedules: List[Schedule] = []

class HomeroomBulkScheduleResponse(BaseModel):
    total_sections: int
    successful: List[dict]
    failed: List[dict]

class HomeroomInfoResponse(BaseModel):
    section_info: dict
    homeroom_config: HomeroomConfig
    homeroom_subject_id: Optional[int]
    estimated_schedules: int

# =============================================================================
# DASHBOARD AND ANALYTICS SCHEMAS
# =============================================================================

class FrontendScheduleResponse(BaseModel):
    id: int
    day: str
    time_start: str
    time_end: str
    display_time: str
    subject_name: str
    teacher_name: str
    section_name: str
    duration_minutes: int
    quality_score: Optional[float] = None
    has_conflicts: bool = False
    subject_progress: Optional[Dict[str, Any]] = None  # NEW: Subject progress info

class DashboardResponse(BaseModel):
    overview: Dict[str, Any]
    actions: Dict[str, List[Dict[str, Any]]]
    breakdowns: Dict[str, Any]
    system_status: Dict[str, Any]

class ActionItemResponse(BaseModel):
    type: str
    title: str
    count: int
    items: List[Dict[str, Any]]
    action_url: Optional[str] = None

class QuickStatsResponse(BaseModel):
    total_sections: int
    scheduled_sections: int
    coverage_percentage: float
    total_teachers: int
    total_classes: int

class OperationHistoryResponse(BaseModel):
    """Response model for operation history"""
    undo_count: int
    redo_count: int
    can_undo: bool
    can_redo: bool
    max_stack_size: int

    model_config = ConfigDict(from_attributes=True)

# =============================================================================
# BULK OPERATION SCHEMAS
# =============================================================================

class BulkSectionCreateRequest(BaseModel):
    sections: List[SectionCreate]

class BulkTeacherCreateRequest(BaseModel):
    teachers: List[TeacherCreate]

class BulkSubjectCreateRequest(BaseModel):
    subjects: List[SubjectCreate]

class BulkStrandCreateRequest(BaseModel):
    strands: List[StrandCreate]

class BulkSectionCreateResponse(BulkOperationResult):
    created: List[Section] = []

class BulkTeacherCreateResponse(BulkOperationResult):
    created: List[Teacher] = []

class BulkSubjectCreateResponse(BulkOperationResult):
    created: List[Subject] = []

class BulkStrandCreateResponse(BulkOperationResult):
    created: List[Strand] = []

# =============================================================================
# CHATBOT AND NOTIFICATION SCHEMAS
# =============================================================================

# Add to schemas.py

class ChatbotQuery(BaseModel):
    question: str
    
    class Config:
        from_attributes = True

class ChatbotResponse(BaseModel):
    answer: str
    intent: Optional[str] = None
    entities: Optional[Dict[str, Any]] = None
    reasoning: Optional[str] = None
    relevant_data: Optional[Dict[str, Any]] = None
    
    class Config:
        from_attributes = True

class EmailContent(BaseModel):
    subject: str
    body: str
    teacher_ids: List[int]

# =============================================================================
# ENHANCED SCHEDULING SCHEMAS - NEW ADDITIONS
# =============================================================================

class ScheduleDraft(BaseModel):
    """In-memory draft representation"""
    section_id: int
    academic_year_id: int
    schedules: List['ScheduleCreate']
    last_modified: datetime
    user_id: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)

class SchedulingProgress(BaseModel):
    """Progress tracking response"""
    section_id: int
    academic_year_id: int
    total_required_subjects: int
    scheduled_subjects_count: int
    unscheduled_subjects_count: int
    completion_percentage: float
    scheduled_subjects: List['Subject']
    unscheduled_subjects: List['Subject']

    model_config = ConfigDict(from_attributes=True)

class CurriculumValidationResult(BaseModel):
    """Subject validation result"""
    subject: Optional['Subject'] = None
    is_required: bool
    reason: str  # "Level match", "Strand match", "Not required"

    model_config = ConfigDict(from_attributes=True)

class DraftSaveResponse(BaseModel):
    """Response for draft save operations"""
    success: bool
    message: str
    last_modified: Optional[str] = None

class DraftLoadResponse(BaseModel):
    """Response for draft load operations"""
    success: bool
    draft: Optional['ScheduleDraft'] = None
    message: Optional[str] = None

class UnscheduledSubjectsResponse(BaseModel):
    """Response for unscheduled subjects"""
    unscheduled_subjects: List['Subject']
    count: int

class CurriculumRequirementsResponse(BaseModel):
    """Response for curriculum requirements"""
    section_id: int
    requirements: List['Subject']
    count: int

# =============================================================================
# SUBJECT PROGRESS AND LOAD TRACKING SCHEMAS - NEW ADDITIONS
# =============================================================================

class SubjectProgressResponse(BaseModel):
    """Detailed subject scheduling progress"""
    subject_id: int
    subject_name: str
    required_hours: int
    scheduled_hours: float
    progress_percentage: float
    is_complete: bool
    missing_hours: float
    sessions_count: int
    sessions: List[Dict[str, Any]] = []
    suggested_sessions: List[Dict[str, Any]] = []  # NEW: Smart session suggestions

class SubjectSessionSuggestion(BaseModel):
    """Smart session distribution suggestion"""
    pattern: str  # "MWF", "TTh", "Daily", etc.
    session_count: int
    session_duration: int
    total_hours: float
    confidence_score: float
    reason: str

class LoadComplianceCheck(BaseModel):
    """Load compliance validation result"""
    is_compliant: bool
    required_hours: int
    scheduled_hours: float
    missing_hours: float
    sessions_required: int
    current_sessions: int
    suggestions: List[SubjectSessionSuggestion]

class TeacherActualLoadBreakdown(BaseModel):
    """Actual teaching hours breakdown (not load units)"""
    teacher_id: int
    teacher_name: str
    teacher_type: TeacherType
    actual_hours: float
    max_hours: float
    utilization_percentage: float
    is_overloaded: bool
    schedules_count: int
    daily_breakdown: Dict[str, float] = {}
    weekly_total: float = 0.0

class SchedulingQualityMetrics(BaseModel):
    """Enhanced quality metrics for scheduling"""
    overall_score: float
    time_score: float
    specialization_score: float
    load_score: float
    distribution_score: float
    conflict_free: bool
    load_compliant: bool
    teacher_utilization: float
    subject_completion: float

# =============================================================================
# CONFIGURATION SCHEMAS
# =============================================================================

class SchedulingConfig(BaseModel):
    """Central scheduling configuration"""
    load_unit_duration_minutes: int = Field(default=60, ge=30, le=120)
    min_session_duration_minutes: int = Field(default=30, ge=15, le=60)
    max_session_duration_minutes: int = Field(default=120, ge=60, le=240)
    teacher_max_hours_full_time: int = Field(default=40, ge=20, le=60)
    teacher_max_hours_part_time: int = Field(default=20, ge=10, le=30)
    working_hours_start: time = time(7, 0)
    working_hours_end: time = time(18, 0)
    preferred_break_times: List[Dict[str, Any]] = [
        {"start": "12:00", "end": "13:00", "type": "lunch"},
        {"start": "10:00", "end": "10:15", "type": "recess"}
    ]

class ConfigUpdateRequest(BaseModel):
    """Request to update scheduling configuration"""
    load_unit_duration_minutes: Optional[int] = None
    min_session_duration_minutes: Optional[int] = None
    max_session_duration_minutes: Optional[int] = None
    teacher_max_hours_full_time: Optional[int] = None
    teacher_max_hours_part_time: Optional[int] = None
    working_hours_start: Optional[time] = None
    working_hours_end: Optional[time] = None

# =============================================================================
# FORWARD REFERENCES RESOLUTION
# =============================================================================

# Update forward references for existing schemas
SectionWithSchedules.update_forward_refs()

# Update forward references for new enhanced scheduling schemas
ScheduleDraft.update_forward_refs()
SchedulingProgress.update_forward_refs()
CurriculumValidationResult.update_forward_refs()
DraftLoadResponse.update_forward_refs()
UnscheduledSubjectsResponse.update_forward_refs()
CurriculumRequirementsResponse.update_forward_refs()
SubjectProgressResponse.update_forward_refs()

# Update forward references for schedule-related schemas
ScheduleWithDuration.update_forward_refs()

print("✅ Enhanced schemas.py with complete fixes for single-user system")