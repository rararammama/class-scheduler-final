# filename: diagnose_section.py
"""
Comprehensive diagnostics for a specific section
"""

import sys
import os

# Add the backend directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from config import settings

def diagnose_section(section_name="8-B"):
    """Run comprehensive diagnostics on a section"""
    # Create database session
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    try:
        from models import Section, Level, Subject, Teacher, CoreSubject
        from autoscheduler import EnhancedAutoScheduler
        
        print(f"🔍 DIAGNOSING SECTION: {section_name}")
        print("=" * 60)
        
        # Find the section
        section = db.query(Section).filter(Section.name == section_name).first()
        if not section:
            print(f"❌ Section {section_name} not found!")
            return
        
        print(f"✅ Section found: {section.name} (ID: {section.id})")
        print(f"   Level: {section.level.name if section.level else 'None'}")
        print(f"   Adviser: {section.adviser.name if section.adviser else 'None'}")
        
        # Get academic year
        from crud import get_active_academic_year_id
        academic_year_id = get_active_academic_year_id(db)
        print(f"   Academic Year ID: {academic_year_id}")
        
        # Create scheduler for diagnostics
        scheduler = EnhancedAutoScheduler(db)
        
        # Get required subjects
        required_subjects = scheduler._get_required_subjects_final(section)
        print(f"\n📚 REQUIRED SUBJECTS ({len(required_subjects)}):")
        print("-" * 40)
        
        for subject in required_subjects:
            core_subject = db.query(CoreSubject).filter(CoreSubject.id == subject.core_subject_id).first()
            print(f"  {subject.name} (ID: {subject.id})")
            print(f"    - Load: {subject.load} units")
            print(f"    - Core Subject: {core_subject.name if core_subject else 'None'} (ID: {subject.core_subject_id})")
            print(f"    - Code: {subject.code}")
            
            # Check teacher availability
            teachers = scheduler._get_teachers_by_specialization_final(subject.core_subject_id, fallback=True)
            print(f"    - Available Teachers: {len(teachers)}")
            for teacher in teachers:
                specialization = db.query(CoreSubject).filter(CoreSubject.id == teacher.specialization_id).first()
                print(f"      * {teacher.name} (Specialization: {specialization.name if specialization else 'None'})")
            
            # Check patterns
            patterns = scheduler._get_all_possible_patterns(subject.load)
            print(f"    - Available Patterns: {len(patterns)}")
            for pattern in patterns:
                print(f"      * {pattern['type']}: {pattern['days']} ({pattern['total']} hours)")
            
            print()
        
        # Check currently scheduled subjects
        scheduled_subjects = scheduler._get_scheduled_subjects(section.id, academic_year_id)
        print(f"📅 CURRENTLY SCHEDULED SUBJECTS: {len(scheduled_subjects)}")
        for subject_id in scheduled_subjects:
            subject = db.query(Subject).filter(Subject.id == subject_id).first()
            if subject:
                print(f"  ✅ {subject.name}")
        
        # Run diagnosis
        print(f"\n🔧 RUNNING SCHEDULING DIAGNOSIS:")
        print("-" * 40)
        diagnosis = scheduler._diagnose_scheduling_issues(section, academic_year_id)
        
        if diagnosis['issues']:
            print("❌ POTENTIAL ISSUES FOUND:")
            for issue in diagnosis['issues']:
                print(f"  - {issue}")
        else:
            print("✅ No obvious issues found in diagnosis")
        
        # Check time slot availability
        print(f"\n⏰ TIME SLOT ANALYSIS:")
        print("-" * 40)
        all_days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        morning_slots = ['7:30', '8:30', '9:30', '10:30', '11:00', '12:00']
        afternoon_slots = ['13:30', '14:30', '15:30', '16:30']
        
        for day in all_days:
            available_count = 0
            for slot in morning_slots + afternoon_slots:
                # Convert slot to time object
                from datetime import time
                if ':' in slot:
                    hours, minutes = map(int, slot.split(':'))
                    slot_time = time(hours, minutes)
                    
                    if scheduler._is_section_available_final(section.id, day, slot_time, 1, academic_year_id):
                        available_count += 1
            
            print(f"  {day}: {available_count} available slots")
        
        print(f"\n💡 RECOMMENDATIONS:")
        print("-" * 40)
        
        if not required_subjects:
            print("1. ❌ No subjects found for this section's level")
            print("   Fix: Add subjects to the level or check level assignment")
        
        teacher_issues = [s for s in required_subjects if not scheduler._get_teachers_by_specialization_final(s.core_subject_id, fallback=True)]
        if teacher_issues:
            print("2. ❌ Some subjects have no available teachers")
            print("   Fix: Assign teachers with proper specializations")
        
        load_issues = [s for s in required_subjects if not s.load or s.load < 1]
        if load_issues:
            print("3. ❌ Some subjects have invalid load values")
            print("   Fix: Set proper load values (1 unit = 1 hour per week)")
        
        if not any(issue for issue in [teacher_issues, load_issues, not required_subjects]):
            print("✅ Database structure looks good!")
            print("   The issue might be with time slot conflicts")
            print("   Try running the auto-scheduler with debug mode")
        
    except Exception as e:
        print(f"❌ Error during diagnosis: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    # You can change the section name here
    diagnose_section("8-B")