# filename: quick_check.py
"""
Quick check of database health and section info
"""

import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from config import settings

def quick_database_check():
    """Quick health check of the database"""
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    try:
        from models import Section, Subject, Teacher, Level, CoreSubject
        
        print("🏥 DATABASE HEALTH CHECK")
        print("=" * 50)
        
        # Count records
        sections_count = db.query(Section).count()
        subjects_count = db.query(Subject).count()
        teachers_count = db.query(Teacher).count()
        levels_count = db.query(Level).count()
        core_subjects_count = db.query(CoreSubject).count()
        
        print(f"📊 RECORD COUNTS:")
        print(f"  Sections: {sections_count}")
        print(f"  Subjects: {subjects_count}")
        print(f"  Teachers: {teachers_count}")
        print(f"  Levels: {levels_count}")
        print(f"  Core Subjects: {core_subjects_count}")
        
        # Check for section 8-B
        section_8b = db.query(Section).filter(Section.name == "8-B").first()
        print(f"\n🔍 SECTION 8-B:")
        if section_8b:
            print(f"  ✅ Found: ID = {section_8b.id}")
            print(f"  Level: {section_8b.level.name if section_8b.level else 'None'}")
            
            # Check subjects for this level
            if section_8b.level:
                level_subjects = db.query(Subject).filter(Subject.level_id == section_8b.level.id).all()
                print(f"  Subjects for this level: {len(level_subjects)}")
                for subject in level_subjects:
                    core_subject = db.query(CoreSubject).filter(CoreSubject.id == subject.core_subject_id).first()
                    print(f"    - {subject.name} (Load: {subject.load}, Core: {core_subject.name if core_subject else 'None'})")
        else:
            print("  ❌ Not found!")
            print("  Available sections:")
            all_sections = db.query(Section).all()
            for section in all_sections[:10]:  # Show first 10
                print(f"    - {section.name} (ID: {section.id})")
        
        # Check if teachers have specializations
        print(f"\n👨‍🏫 TEACHER SPECIALIZATIONS:")
        teachers_without_spec = db.query(Teacher).filter(Teacher.specialization_id == None).count()
        print(f"  Teachers without specialization: {teachers_without_spec}")
        
        if teachers_without_spec > 0:
            print("  ⚠️  Some teachers don't have specializations assigned")
        
        # Check subjects with invalid loads
        print(f"\n📚 SUBJECT LOAD VALIDATION:")
        invalid_loads = db.query(Subject).filter((Subject.load == None) | (Subject.load < 1)).count()
        print(f"  Subjects with invalid load: {invalid_loads}")
        
        if invalid_loads > 0:
            invalid_subjects = db.query(Subject).filter((Subject.load == None) | (Subject.load < 1)).all()
            for subject in invalid_subjects:
                print(f"    - {subject.name}: load = {subject.load}")
        
        print(f"\n💡 SUMMARY:")
        if sections_count == 0:
            print("  ❌ No sections found - need to create sections")
        elif subjects_count == 0:
            print("  ❌ No subjects found - need to create subjects")
        elif teachers_count == 0:
            print("  ❌ No teachers found - need to create teachers")
        else:
            print("  ✅ Basic database structure looks good")
            
    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    quick_database_check()