# filename: find_sections.py
"""
Script to find all sections and their IDs in the database
"""

import sys
import os

# Add the backend directory to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend'))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from main import Base, get_db
from config import settings

def find_all_sections():
    """Find all sections in the database"""
    # Create database session
    engine = create_engine(settings.DATABASE_URL)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    try:
        # Import models
        from models import Section, Level
        
        # Get all sections with their levels
        sections = db.query(Section).join(Level).all()
        
        print("📋 ALL SECTIONS IN DATABASE:")
        print("=" * 50)
        
        for section in sections:
            print(f"ID: {section.id} | Name: {section.name} | Level: {section.level.name} | Adviser: {section.adviser.name if section.adviser else 'None'}")
        
        print(f"\n🎯 Total sections: {len(sections)}")
        
        # Find section 8-B specifically
        print("\n🔍 LOOKING FOR SECTION 8-B:")
        section_8b = db.query(Section).filter(Section.name == "8-B").first()
        if section_8b:
            print(f"✅ FOUND: Section 8-B has ID: {section_8b.id}")
            return section_8b.id
        else:
            print("❌ Section 8-B not found!")
            print("Available sections with '8' in name:")
            sections_with_8 = db.query(Section).filter(Section.name.like('%8%')).all()
            for section in sections_with_8:
                print(f"  - {section.name} (ID: {section.id})")
            return None
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return None
    finally:
        db.close()

if __name__ == "__main__":
    section_id = find_all_sections()
    if section_id:
        print(f"\n💡 Use this ID for debugging: {section_id}")