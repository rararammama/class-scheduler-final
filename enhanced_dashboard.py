# enhanced_dashboard.py
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, and_, or_
import crud
import models
import schemas

class EnhancedDashboardService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_comprehensive_dashboard(self) -> Dict[str, Any]:
        """Get all dashboard data in one optimized query"""
        return {
            "overview": self._get_overview_metrics(),
            "actions": self._get_action_items(),
            "breakdowns": self._get_data_breakdowns(),
            "system_status": self._get_system_status()
        }
    
    def _get_overview_metrics(self) -> Dict[str, Any]:
        """Enhanced overview metrics with semester awareness"""
        active_year = crud.get_active_academic_year(self.db)
        if not active_year:
            return {"error": "No active academic year"}
        
        # Get basic counts
        total_teachers = self.db.query(models.Teacher).count()
        total_sections = self.db.query(models.Section).count()
        
        # Get scheduled sections count (optimized)
        scheduled_sections_count = self.db.query(models.Schedule.section_id)\
            .filter(models.Schedule.academic_year_id == active_year.id)\
            .distinct()\
            .count()
        
        # Get total classes scheduled
        total_classes = self.db.query(models.Schedule)\
            .filter(models.Schedule.academic_year_id == active_year.id)\
            .count()
        
        # Calculate coverage
        coverage = (scheduled_sections_count / total_sections * 100) if total_sections > 0 else 0
        
        return {
            "active_academic_year": {
                "id": active_year.id,
                "name": f"{active_year.start_date} to {active_year.end_date}",
                "status": active_year.status
            },
            "total_teachers": total_teachers,
            "total_sections": total_sections,
            "scheduled_sections": scheduled_sections_count,
            "unscheduled_sections": total_sections - scheduled_sections_count,
            "total_classes": total_classes,
            "coverage_percentage": round(coverage, 1)
        }
    
    def _get_action_items(self) -> Dict[str, List[Dict[str, Any]]]:
        """Get prioritized action items"""
        actions = {
            "critical": [],
            "warning": [],
            "info": []
        }
        
        # Critical: Sections without advisers
        sections_without_advisers = crud.get_sections_without_adviser(self.db)
        if sections_without_advisers:
            actions["critical"].append({
                "type": "sections_without_advisers",
                "title": "Sections Missing Advisers",
                "count": len(sections_without_advisers),
                "items": [{"id": s.id, "name": s.name} for s in sections_without_advisers],
                "action_url": "/sections?filter=no_adviser"
            })
        
        # Warning: Teachers near capacity
        overloaded_teachers = self._get_teachers_near_capacity()
        if overloaded_teachers:
            actions["warning"].append({
                "type": "teachers_near_capacity",
                "title": "Teachers Near Capacity",
                "count": len(overloaded_teachers),
                "items": overloaded_teachers,
                "action_url": "/teachers?filter=high_load"
            })
        
        # Info: Recent activity
        recent_schedules = self._get_recent_activity()
        if recent_schedules:
            actions["info"].append({
                "type": "recent_activity",
                "title": "Recent Scheduling Activity",
                "count": len(recent_schedules),
                "items": recent_schedules
            })
        
        return actions
    
    def _get_data_breakdowns(self) -> Dict[str, Any]:
        """Get data breakdowns for charts"""
        active_year = crud.get_active_academic_year(self.db)
        if not active_year:
            return {}
        
        return {
            "by_level": self._get_section_breakdown_by_level(active_year.id),
            "by_day": self._get_schedule_breakdown_by_day(active_year.id),
            "teacher_load_distribution": self._get_teacher_load_distribution(active_year.id)
        }
    
    def _get_system_status(self) -> Dict[str, Any]:
        """Get system health and status"""
        return {
            "database_connected": True,
            "active_users": self._get_active_users_count(),
            "last_backup": self._get_last_backup_date(),
            "system_version": "1.0.0"
        }
    
    def _get_teachers_near_capacity(self, threshold: int = 35) -> List[Dict[str, Any]]:
        """Get teachers with high teaching load"""
        teachers = self.db.query(models.Teacher).all()
        high_load_teachers = []
        
        for teacher in teachers:
            teacher_load = self.db.query(models.Schedule)\
                .filter(models.Schedule.teacher_id == teacher.id)\
                .count()
            
            if teacher_load >= threshold:
                high_load_teachers.append({
                    "id": teacher.id,
                    "name": teacher.name,
                    "current_load": teacher_load,
                    "max_capacity": 40
                })
        
        return high_load_teachers
    
    def _get_recent_activity(self, limit: int = 5) -> List[Dict[str, Any]]:
        """Get recent scheduling activity"""
        recent_schedules = self.db.query(models.Schedule)\
            .order_by(models.Schedule.id.desc())\
            .limit(limit)\
            .all()
        
        return [{
            "id": s.id,
            "section": s.section.name,
            "teacher": s.teacher.name,
            "subject": s.subject.name,
            "time": f"{s.time_start.strftime('%H:%M')}-{s.time_end.strftime('%H:%M')}"
        } for s in recent_schedules]
    
    def _get_section_breakdown_by_level(self, academic_year_id: int) -> Dict[str, Any]:
        """Break down sections by level with scheduling status"""
        levels = crud.get_levels(self.db)
        breakdown = {}
        
        for level in levels:
            total_sections = self.db.query(models.Section)\
                .filter(models.Section.level_id == level.id)\
                .count()
            
            scheduled_sections = self.db.query(models.Schedule.section_id)\
                .join(models.Section)\
                .filter(
                    models.Schedule.academic_year_id == academic_year_id,
                    models.Section.level_id == level.id
                )\
                .distinct()\
                .count()
            
            breakdown[level.name] = {
                "total": total_sections,
                "scheduled": scheduled_sections,
                "unscheduled": total_sections - scheduled_sections,
                "coverage": round((scheduled_sections / total_sections * 100), 1) if total_sections > 0 else 0
            }
        
        return breakdown
    
    def _get_schedule_breakdown_by_day(self, academic_year_id: int) -> Dict[str, int]:
        """Break down schedules by day of week (Monday-Friday only)"""
        from schemas import DayEnum
        
        schedules = self.db.query(models.Schedule)\
            .filter(models.Schedule.academic_year_id == academic_year_id)\
            .all()
        
        # Only include Monday through Friday
        valid_days = [DayEnum.MONDAY, DayEnum.TUESDAY, DayEnum.WEDNESDAY, 
                    DayEnum.THURSDAY, DayEnum.FRIDAY]
        
        day_counts = {day.value: 0 for day in valid_days}
        
        for schedule in schedules:
            # Only count schedules for valid days (Mon-Fri)
            if schedule.day in [day.value for day in valid_days]:
                day_counts[schedule.day] += 1
        
        return day_counts
    
    def _get_teacher_load_distribution(self, academic_year_id: int) -> Dict[str, int]:
        """Get distribution of teacher workloads"""
        teacher_loads = self.db.query(
            models.Schedule.teacher_id,
            func.count(models.Schedule.id).label('class_count')
        )\
        .filter(models.Schedule.academic_year_id == academic_year_id)\
        .group_by(models.Schedule.teacher_id)\
        .all()
        
        distribution = {
            "0-10": 0,
            "11-20": 0,
            "21-30": 0,
            "31-40": 0,
            "41+": 0
        }
        
        for teacher_id, count in teacher_loads:
            if count <= 10:
                distribution["0-10"] += 1
            elif count <= 20:
                distribution["11-20"] += 1
            elif count <= 30:
                distribution["21-30"] += 1
            elif count <= 40:
                distribution["31-40"] += 1
            else:
                distribution["41+"] += 1
        
        return distribution
    
    def _get_active_users_count(self) -> int:
        """Get count of active users (simplified)"""
        return self.db.query(models.User).count()
    
    def _get_last_backup_date(self) -> Optional[str]:
        """Get last backup date (placeholder)"""
        return None