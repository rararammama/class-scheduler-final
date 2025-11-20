# filename: clear_schedules.py
"""
Script to erase all schedules from the database
Use with caution - this will delete ALL schedule data
"""

import logging
from sqlalchemy.orm import Session
from sqlalchemy import delete
import sys
import os

# Add the parent directory to Python path to import modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from db import SessionLocal
import models

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def clear_all_schedules():
    """
    Delete all schedules from the database
    Returns: Number of schedules deleted
    """
    db = SessionLocal()
    try:
        # Count schedules before deletion
        schedule_count = db.query(models.Schedule).count()
        logger.info(f"📊 Found {schedule_count} schedules in database")
        
        if schedule_count == 0:
            logger.info("✅ No schedules found to delete")
            return 0
        
        # Ask for confirmation
        if not confirm_deletion(schedule_count):
            logger.info("❌ Operation cancelled by user")
            return 0
        
        # Delete all schedules
        result = db.execute(delete(models.Schedule))
        db.commit()
        
        deleted_count = result.rowcount
        logger.info(f"✅ Successfully deleted {deleted_count} schedules")
        
        return deleted_count
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Error deleting schedules: {e}")
        return 0
    finally:
        db.close()

def confirm_deletion(count: int) -> bool:
    """
    Ask user for confirmation before deletion
    """
    print(f"\n⚠️  WARNING: This will delete ALL {count} schedules from the database!")
    print("   This action cannot be undone!")
    
    response = input("\nAre you sure you want to continue? (yes/NO): ").strip().lower()
    return response in ['yes', 'y']

def clear_schedules_by_academic_year(academic_year_id: int):
    """
    Delete schedules for a specific academic year only
    """
    db = SessionLocal()
    try:
        # Count schedules for the academic year
        schedule_count = db.query(models.Schedule).filter(
            models.Schedule.academic_year_id == academic_year_id
        ).count()
        
        logger.info(f"📊 Found {schedule_count} schedules for academic year {academic_year_id}")
        
        if schedule_count == 0:
            logger.info("✅ No schedules found to delete for this academic year")
            return 0
        
        # Ask for confirmation
        if not confirm_deletion(schedule_count):
            logger.info("❌ Operation cancelled by user")
            return 0
        
        # Delete schedules for specific academic year
        result = db.execute(
            delete(models.Schedule).where(
                models.Schedule.academic_year_id == academic_year_id
            )
        )
        db.commit()
        
        deleted_count = result.rowcount
        logger.info(f"✅ Successfully deleted {deleted_count} schedules for academic year {academic_year_id}")
        
        return deleted_count
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Error deleting schedules: {e}")
        return 0
    finally:
        db.close()

def clear_schedules_by_section(section_id: int):
    """
    Delete schedules for a specific section only
    """
    db = SessionLocal()
    try:
        # Count schedules for the section
        schedule_count = db.query(models.Schedule).filter(
            models.Schedule.section_id == section_id
        ).count()
        
        logger.info(f"📊 Found {schedule_count} schedules for section {section_id}")
        
        if schedule_count == 0:
            logger.info("✅ No schedules found to delete for this section")
            return 0
        
        # Ask for confirmation
        if not confirm_deletion(schedule_count):
            logger.info("❌ Operation cancelled by user")
            return 0
        
        # Delete schedules for specific section
        result = db.execute(
            delete(models.Schedule).where(
                models.Schedule.section_id == section_id
            )
        )
        db.commit()
        
        deleted_count = result.rowcount
        logger.info(f"✅ Successfully deleted {deleted_count} schedules for section {section_id}")
        
        return deleted_count
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Error deleting schedules: {e}")
        return 0
    finally:
        db.close()

def show_schedule_stats():
    """
    Show statistics about current schedules
    """
    db = SessionLocal()
    try:
        # Total schedules
        total_schedules = db.query(models.Schedule).count()
        
        # Schedules by academic year
        from sqlalchemy import func
        schedules_by_year = db.query(
            models.Schedule.academic_year_id,
            func.count(models.Schedule.id)
        ).group_by(models.Schedule.academic_year_id).all()
        
        # Schedules by section
        schedules_by_section = db.query(
            models.Schedule.section_id,
            func.count(models.Schedule.id)
        ).group_by(models.Schedule.section_id).all()
        
        print("\n📊 CURRENT SCHEDULE STATISTICS:")
        print(f"   Total schedules: {total_schedules}")
        
        if schedules_by_year:
            print("\n   By Academic Year:")
            for year_id, count in schedules_by_year:
                print(f"     Academic Year {year_id}: {count} schedules")
        
        if schedules_by_section:
            print("\n   By Section (top 10):")
            for section_id, count in schedules_by_section[:10]:
                print(f"     Section {section_id}: {count} schedules")
        
        return total_schedules
        
    except Exception as e:
        logger.error(f"Error getting schedule stats: {e}")
        return 0
    finally:
        db.close()

def interactive_menu():
    """
    Interactive menu for schedule deletion
    """
    while True:
        print("\n" + "="*50)
        print("🗑️  SCHEDULE DELETION TOOL")
        print("="*50)
        print("1. Show current schedule statistics")
        print("2. Delete ALL schedules")
        print("3. Delete schedules by academic year")
        print("4. Delete schedules by section")
        print("5. Exit")
        
        choice = input("\nEnter your choice (1-5): ").strip()
        
        if choice == '1':
            show_schedule_stats()
        
        elif choice == '2':
            deleted = clear_all_schedules()
            if deleted > 0:
                print(f"\n🎉 Successfully deleted {deleted} schedules!")
        
        elif choice == '3':
            try:
                year_id = int(input("Enter academic year ID: "))
                deleted = clear_schedules_by_academic_year(year_id)
                if deleted > 0:
                    print(f"\n🎉 Successfully deleted {deleted} schedules for academic year {year_id}!")
            except ValueError:
                print("❌ Invalid academic year ID")
        
        elif choice == '4':
            try:
                section_id = int(input("Enter section ID: "))
                deleted = clear_schedules_by_section(section_id)
                if deleted > 0:
                    print(f"\n🎉 Successfully deleted {deleted} schedules for section {section_id}!")
            except ValueError:
                print("❌ Invalid section ID")
        
        elif choice == '5':
            print("👋 Exiting...")
            break
        
        else:
            print("❌ Invalid choice, please try again")
        
        input("\nPress Enter to continue...")

def quick_clear_all():
    """
    Quick function to clear all schedules without confirmation
    Use for testing purposes only
    """
    db = SessionLocal()
    try:
        schedule_count = db.query(models.Schedule).count()
        logger.info(f"Quick clearing {schedule_count} schedules...")
        
        result = db.execute(delete(models.Schedule))
        db.commit()
        
        deleted_count = result.rowcount
        logger.info(f"✅ Quick cleared {deleted_count} schedules")
        return deleted_count
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Quick clear failed: {e}")
        return 0
    finally:
        db.close()

if __name__ == "__main__":
    # Check if command line arguments are provided
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "all":
            # Quick clear all schedules
            deleted = quick_clear_all()
            print(f"Deleted {deleted} schedules")
        
        elif command == "stats":
            # Show statistics only
            show_schedule_stats()
        
        elif command == "year" and len(sys.argv) > 2:
            # Clear by academic year
            try:
                year_id = int(sys.argv[2])
                deleted = clear_schedules_by_academic_year(year_id)
                print(f"Deleted {deleted} schedules for academic year {year_id}")
            except ValueError:
                print("Invalid academic year ID")
        
        elif command == "section" and len(sys.argv) > 2:
            # Clear by section
            try:
                section_id = int(sys.argv[2])
                deleted = clear_schedules_by_section(section_id)
                print(f"Deleted {deleted} schedules for section {section_id}")
            except ValueError:
                print("Invalid section ID")
        
        else:
            print("Usage:")
            print("  python clear_schedules.py all          - Delete all schedules")
            print("  python clear_schedules.py stats        - Show statistics only")
            print("  python clear_schedules.py year <id>    - Delete by academic year")
            print("  python clear_schedules.py section <id> - Delete by section")
            print("  python clear_schedules.py              - Interactive menu")
    
    else:
        # Run interactive menu
        interactive_menu()