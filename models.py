# filename: models.py
from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, Boolean, CheckConstraint, Text, Index, Time, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from db import Base

class AcademicYear(Base):
    __tablename__ = "academic_year"

    __table_args__ = (
        UniqueConstraint('start_date', 'end_date', name='uq_academic_year_dates'),
    )
    
    id = Column(Integer, primary_key=True, index=True)
    start_date = Column(Date, nullable=False, index=True)
    end_date = Column(Date, nullable=False)
    status = Column(String(10), nullable=False, index=True)
    created_at = Column(DateTime, default=func.now())
    
    schedules = relationship("Schedule", back_populates="academic_year", cascade="all, delete-orphan", lazy="select")
    
    __table_args__ = (
        CheckConstraint("status IN ('active', 'inactive')", name="status_check"),
        CheckConstraint("start_date < end_date", name="date_range_check"),
        Index('idx_academic_year_status_date', 'status', 'start_date')
    )

class Semester(Base):
    __tablename__ = "semester"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(20), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    
    subjects = relationship("Subject", back_populates="semester", lazy="select")

class Level(Base):
    __tablename__ = "levels"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(20), nullable=False, unique=True, index=True)
    has_semesters = Column(Boolean, default=False, nullable=False, index=True)
    description = Column(String(100), nullable=True)
    
    sections = relationship("Section", back_populates="level", lazy="select")
    subjects = relationship("Subject", back_populates="level", lazy="select")
    
    __table_args__ = (
        Index('idx_level_semester_flag', 'has_semesters'),
    )

class Strand(Base):
    __tablename__ = "strands"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), nullable=False, unique=True, index=True)
    code = Column(String(10), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, index=True)
    
    sections = relationship("Section", back_populates="strand", lazy="select")
    subjects = relationship("Subject", back_populates="strand", lazy="select")
    
    __table_args__ = (
        Index('idx_strand_code', 'code'),
        Index('idx_strand_active', 'is_active'),
    )

class CoreSubject(Base):
    __tablename__ = "core_subjects"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    category = Column(String(50), nullable=True, index=True)
    
    teachers = relationship("Teacher", back_populates="specialization", lazy="select")
    subjects = relationship("Subject", back_populates="core_subject", lazy="select")

class Teacher(Base):
    __tablename__ = "teachers"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    type = Column(String(20), nullable=False, index=True)
    specialization_id = Column(Integer, ForeignKey("core_subjects.id"), nullable=False)
    email = Column(String(100), nullable=True, unique=True, index=True)
    phone = Column(String(20), nullable=True)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=func.now())
    
    specialization = relationship("CoreSubject", back_populates="teachers", lazy="joined")
    availability = relationship("TeacherAvailability", back_populates="teacher", cascade="all, delete-orphan", lazy="select")
    schedules = relationship("Schedule", back_populates="teacher", lazy="select")
    advisory_sections = relationship("Section", back_populates="adviser", foreign_keys="Section.adviser_id", lazy="select")
    
    __table_args__ = (
        CheckConstraint("type IN ('full-time', 'part-time')", name="type_check"),
        Index('idx_teacher_type', 'type'),
        Index('idx_teacher_active', 'is_active'),
        Index('idx_teacher_specialization', 'specialization_id'),
    )

class TeacherAvailability(Base):
    __tablename__ = "teacher_availability"
    
    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(Integer, ForeignKey("teachers.id"), nullable=False, index=True)
    day = Column(String(10), nullable=False, index=True)
    time_start = Column(Time, nullable=False)
    time_end = Column(Time, nullable=False)
    created_at = Column(DateTime, default=func.now())
    
    teacher = relationship("Teacher", back_populates="availability", lazy="joined")
    
    __table_args__ = (
        CheckConstraint("time_start < time_end", name="time_range_check"),
        CheckConstraint("day IN ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday')", name="day_check"),
        Index('idx_availability_teacher_day', 'teacher_id', 'day'),
        Index('idx_availability_day_time', 'day', 'time_start', 'time_end'),
    )

class Section(Base):
    __tablename__ = "sections"
    
    id = Column(Integer, primary_key=True, index=True)
    level_id = Column(Integer, ForeignKey("levels.id"), nullable=False, index=True)
    strand_id = Column(Integer, ForeignKey("strands.id"), nullable=True, index=True)
    name = Column(String(50), nullable=False, index=True)
    adviser_id = Column(Integer, ForeignKey("teachers.id"), nullable=True, index=True)
    room = Column(String(20), nullable=True)
    capacity = Column(Integer, default=40)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=func.now())
    
    level = relationship("Level", back_populates="sections", lazy="joined")
    strand = relationship("Strand", back_populates="sections", lazy="joined")
    adviser = relationship("Teacher", back_populates="advisory_sections", foreign_keys=[adviser_id], lazy="joined")
    schedules = relationship("Schedule", back_populates="section", cascade="all, delete-orphan", lazy="select")
    
    __table_args__ = (
        Index('idx_section_level', 'level_id'),
        Index('idx_section_strand', 'strand_id'),
        Index('idx_section_adviser', 'adviser_id'),
        Index('idx_section_active', 'is_active'),
        Index('idx_section_name_level', 'name', 'level_id'),  # For unique constraint enforcement
    )

class Subject(Base):
    __tablename__ = "subjects"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, index=True)
    code = Column(String(20), nullable=True, index=True)
    load = Column(Integer, nullable=False)  # in hours per week
    level_id = Column(Integer, ForeignKey("levels.id"), nullable=False, index=True)
    strand_id = Column(Integer, ForeignKey("strands.id"), nullable=True, index=True)
    semester_id = Column(Integer, ForeignKey("semester.id"), nullable=True, index=True)
    core_subject_id = Column(Integer, ForeignKey("core_subjects.id"), nullable=False, index=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, index=True)
    created_at = Column(DateTime, default=func.now())
    
    level = relationship("Level", back_populates="subjects", lazy="joined")
    strand = relationship("Strand", back_populates="subjects", lazy="joined")
    semester = relationship("Semester", back_populates="subjects", lazy="joined")
    core_subject = relationship("CoreSubject", back_populates="subjects", lazy="joined")
    schedules = relationship("Schedule", back_populates="subject", cascade="all, delete-orphan", lazy="select")
    
    __table_args__ = (
        CheckConstraint("load > 0", name="positive_load_check"),
        Index('idx_subject_level', 'level_id'),
        Index('idx_subject_strand', 'strand_id'),
        Index('idx_subject_semester', 'semester_id'),
        Index('idx_subject_core', 'core_subject_id'),
        Index('idx_subject_active', 'is_active'),
        Index('idx_subject_name_level', 'name', 'level_id'),  # For unique constraint enforcement
    )

class Schedule(Base):
    __tablename__ = "schedules"
    
    id = Column(Integer, primary_key=True, index=True)
    academic_year_id = Column(Integer, ForeignKey("academic_year.id"), nullable=False, index=True)
    section_id = Column(Integer, ForeignKey("sections.id"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id"), nullable=False, index=True)
    teacher_id = Column(Integer, ForeignKey("teachers.id"), nullable=False, index=True)
    day = Column(String(10), nullable=False, index=True)
    time_start = Column(Time, nullable=False)
    time_end = Column(Time, nullable=False)
    room = Column(String(20), nullable=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    academic_year = relationship("AcademicYear", back_populates="schedules", lazy="joined")
    section = relationship("Section", back_populates="schedules", lazy="joined")
    subject = relationship("Subject", back_populates="schedules", lazy="joined")
    teacher = relationship("Teacher", back_populates="schedules", lazy="joined")
    
    __table_args__ = (
        CheckConstraint("time_start < time_end", name="schedule_time_check"),
        CheckConstraint("day IN ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday')", name="schedule_day_check"),
        Index('idx_schedule_academic_year', 'academic_year_id'),
        Index('idx_schedule_section', 'section_id'),
        Index('idx_schedule_teacher', 'teacher_id'),
        Index('idx_schedule_day_time', 'day', 'time_start', 'time_end'),
        Index('idx_schedule_composite', 'academic_year_id', 'section_id', 'day', 'time_start'),
        Index('idx_schedule_teacher_time', 'teacher_id', 'day', 'time_start', 'time_end'),
    )

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), nullable=False, unique=True, index=True)
    password = Column(String(255), nullable=False)
    email = Column(String(100), nullable=False, unique=True, index=True)
    first_name = Column(String(50), nullable=True)
    last_name = Column(String(50), nullable=True)
    role = Column(String(20), default="user", index=True)
    is_active = Column(Boolean, default=True, index=True)
    last_login = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=func.now())
    
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'user', 'viewer')", name="role_check"),
        Index('idx_user_role', 'role'),
        Index('idx_user_active', 'is_active'),
    )

class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    type = Column(String(50), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    details = Column(Text)
    is_read = Column(Boolean, default=False, index=True)
    recipient_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=func.now(), index=True)
    read_at = Column(DateTime, nullable=True)
    
    recipient = relationship("User", lazy="joined")
    
    __table_args__ = (
        Index('idx_notification_type', 'type'),
        Index('idx_notification_read', 'is_read'),
        Index('idx_notification_created', 'created_at'),
        Index('idx_notification_recipient', 'recipient_id'),
    )

# Additional models for enhanced functionality

class SystemSetting(Base):
    __tablename__ = "system_settings"
    
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), nullable=False, unique=True, index=True)
    value = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    data_type = Column(String(20), default="string")  # string, integer, boolean, json
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())
    
    __table_args__ = (
        CheckConstraint("data_type IN ('string', 'integer', 'boolean', 'json')", name="data_type_check"),
        Index('idx_setting_key', 'key'),
    )

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(50), nullable=False, index=True)
    table_name = Column(String(50), nullable=False, index=True)
    record_id = Column(Integer, nullable=True, index=True)
    old_values = Column(Text, nullable=True)
    new_values = Column(Text, nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    created_at = Column(DateTime, default=func.now(), index=True)
    
    user = relationship("User", lazy="joined")
    
    __table_args__ = (
        Index('idx_audit_action', 'action'),
        Index('idx_audit_table', 'table_name'),
        Index('idx_audit_created', 'created_at'),
    )

class ImportBatch(Base):
    __tablename__ = "import_batches"
    
    id = Column(Integer, primary_key=True, index=True)
    batch_type = Column(String(50), nullable=False, index=True)  # teachers, sections, subjects, etc.
    file_name = Column(String(255), nullable=False)
    total_records = Column(Integer, default=0)
    successful_records = Column(Integer, default=0)
    failed_records = Column(Integer, default=0)
    status = Column(String(20), default="processing", index=True)  # processing, completed, failed
    errors = Column(Text, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=func.now(), index=True)
    completed_at = Column(DateTime, nullable=True)
    
    creator = relationship("User", lazy="joined")
    
    __table_args__ = (
        CheckConstraint("status IN ('processing', 'completed', 'failed')", name="import_status_check"),
        Index('idx_import_type', 'batch_type'),
        Index('idx_import_status', 'status'),
        Index('idx_import_created', 'created_at'),
    )