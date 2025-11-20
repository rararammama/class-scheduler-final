# filename: chatbot_expert_enhanced.py
from experta import *
import re
from typing import Dict, Any, List, Optional, Tuple, Set
from sqlalchemy import select, and_, or_, func, case
from sqlalchemy.orm import Session, joinedload
from datetime import datetime, time, date, timedelta
import requests
import json

import models
import schemas
import crud

# =============================================================================
# ENHANCED DETERMINISTIC NLP ENTITY EXTRACTOR
# =============================================================================

class EnhancedDeterministicEntityExtractor:
    """Enhanced rule-based entity extraction with better natural language handling"""
    
    @staticmethod
    def extract_entities(question: str) -> Dict[str, Any]:
        """Enhanced entity extraction with better pattern matching"""
        question_lower = question.lower()
        entities = {}
        
        # Enhanced teacher name extraction with various formats
        teacher_patterns = [
            r'(?:teacher|professor|mr\.|ms\.|mrs\.|dr\.)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
            r'([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\'s|\'|\s+(?:schedule|classes|teaching))',
            r'schedule for\s+([A-Z][a-z]+\s+[A-Z][a-z]+)',
            r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\s+(?:is|has|teaches)'
        ]
        
        for pattern in teacher_patterns:
            matches = re.findall(pattern, question, re.IGNORECASE)
            if matches and 'teacher_name' not in entities:
                entities['teacher_name'] = matches[0]
                break
        
        # Enhanced section/grade extraction
        section_patterns = [
            r'([Gg]rade\s+\d+\s+[A-Z][A-Za-z]+(?:\s+[A-Za-z])*)',
            r'([Ss]ection\s+[A-Z]\d*[A-Z]*)',
            r'(\d+(?:st|nd|rd|th)\s+[Gg]rade\s+[A-Z]+)',
            r'([Gg]\d+\s+[A-Z]+)',
            r'(\d+-[A-Z]+(?:-[A-Z])?)'  # Matches patterns like "11-STEM-A"
        ]
        
        for pattern in section_patterns:
            matches = re.findall(pattern, question)
            if matches and 'section_name' not in entities:
                entities['section_name'] = matches[0]
                break
        
        # Enhanced multi-day extraction
        day_abbreviations = {
            'mon': 'Monday', 'tue': 'Tuesday', 'wed': 'Wednesday',
            'thu': 'Thursday', 'fri': 'Friday', 'sat': 'Saturday',
            'sun': 'Sunday'
        }
        
        days_found = []
        for day_abbr, day_full in day_abbreviations.items():
            if day_abbr in question_lower:
                days_found.append(day_full)
        
        # Handle day ranges and lists (Mon/Wed/Fri, Monday and Wednesday, etc.)
        day_list_patterns = [
            r'(\b(?:mon|tue|wed|thu|fri|sat|sun)(?:\s*\/\s*(?:mon|tue|wed|thu|fri|sat|sun))+\b)',
            r'(\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)(?:\s+and\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))+\b)'
        ]
        
        for pattern in day_list_patterns:
            matches = re.findall(pattern, question_lower)
            if matches:
                day_matches = re.findall(r'\b(mon|tue|wed|thu|fri|sat|sun|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b', matches[0])
                for day_match in day_matches:
                    day_short = day_match[:3].lower()
                    if day_short in day_abbreviations and day_abbreviations[day_short] not in days_found:
                        days_found.append(day_abbreviations[day_short])
        
        if days_found:
            entities['days'] = days_found
        else:
            # Single day extraction
            days = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
            for day in days:
                if day in question_lower:
                    entities['day'] = day.capitalize()
                    break
        
        # Enhanced time range extraction
        time_patterns = [
            r'(\d{1,2}:\d{2})\s*(?:-|to|until)\s*(\d{1,2}:\d{2})',  # 10:00-11:30
            r'(\d{1,2}\s*(?:am|pm))\s*(?:-|to|until)\s*(\d{1,2}\s*(?:am|pm))',  # 10 am - 11:30 am
            r'(\d{1,2})\s*(?:-|to|until)\s*(\d{1,2})',  # 10-11 (implied hours)
            r'from\s+(\d{1,2}:\d{2})\s+to\s+(\d{1,2}:\d{2})'  # from 10:00 to 11:30
        ]
        
        for pattern in time_patterns:
            matches = re.findall(pattern, question_lower)
            if matches:
                entities['time_start'], entities['time_end'] = matches[0]
                # Convert simple hours to time format
                if ':' not in entities['time_start']:
                    entities['time_start'] = f"{entities['time_start']}:00"
                if ':' not in entities['time_end']:
                    entities['time_end'] = f"{entities['time_end']}:00"
                break
        
        # Enhanced room extraction
        room_patterns = [
            r'room\s+([A-Z0-9-]+)',
            r'([A-Za-z]+-\d+[A-Z]?)',  # Lab-2B, Room-101
            r'(\b\d{3}\b)'  # 101, 202, etc.
        ]
        
        for pattern in room_patterns:
            matches = re.findall(pattern, question_lower)
            if matches and 'room' not in entities:
                entities['room'] = matches[0].upper()
                break
        
        # Enhanced subject extraction with broader matching
        subject_keywords = {
            'math': ['math', 'mathematics', 'algebra', 'calculus', 'geometry'],
            'science': ['science', 'biology', 'physics', 'chemistry', 'earth science'],
            'english': ['english', 'literature', 'writing', 'reading', 'composition'],
            'filipino': ['filipino', 'tagalog'],
            'history': ['history', 'social studies', 'philippine history'],
            'programming': ['programming', 'computer science', 'coding', 'ict'],
            'business': ['business', 'accounting', 'economics', 'entrepreneurship']
        }
        
        for subject, keywords in subject_keywords.items():
            for keyword in keywords:
                if keyword in question_lower:
                    entities['subject_keyword'] = subject.capitalize()
                    break
            if 'subject_keyword' in entities:
                break
        
        # Enhanced strand extraction
        strand_matches = re.findall(r'\b(STEM|ABM|HUMSS|GAS|TVL|ICT|HE|ADT|HUMSS-ABM)\b', question, re.IGNORECASE)
        if strand_matches:
            entities['strand'] = strand_matches[0].upper()
        
        # Enhanced level/grade extraction
        level_patterns = [
            r'\b(grade\s+\d+)\b',
            r'\b(g\d+)\b',
            r'\b(\d+(?:st|nd|rd|th)\s+grade)\b',
            r'\b(junior|senior|grade\s+(?:seven|eight|nine|ten|eleven|twelve))\b'
        ]
        
        for pattern in level_patterns:
            matches = re.findall(pattern, question_lower)
            if matches and 'level' not in entities:
                entities['level'] = matches[0]
                break
        
        # Enhanced semester extraction
        if 'first semester' in question_lower or 'semester 1' in question_lower or '1st semester' in question_lower:
            entities['semester'] = 1
        elif 'second semester' in question_lower or 'semester 2' in question_lower or '2nd semester' in question_lower:
            entities['semester'] = 2
        
        # Academic year extraction
        year_matches = re.findall(r'(\d{4}[-–]\d{4})', question)
        if year_matches:
            entities['academic_year'] = year_matches[0]
        
        # Load/hour extraction
        load_matches = re.findall(r'(\d+)\s*(?:hours|hrs|hour)', question_lower)
        if load_matches:
            entities['hours'] = int(load_matches[0])
        
        # Conflict-related entities
        conflict_terms = ['conflict', 'clash', 'overlap', 'overlapping', 'double booking']
        if any(term in question_lower for term in conflict_terms):
            entities['conflict_check'] = True
        
        # Availability-related entities
        availability_terms = ['available', 'free', 'open', 'vacant', 'not busy']
        if any(term in question_lower for term in availability_terms):
            entities['availability_check'] = True
        
        # Load/overload related entities
        load_terms = ['load', 'hours', 'teaching', 'workload', 'overload']
        if any(term in question_lower for term in load_terms):
            entities['load_check'] = True
        
        return entities

# =============================================================================
# ENHANCED EXPERT SYSTEM FACTS
# =============================================================================

class UserQuery(Fact):
    """Fact representing user query with extracted intent and entities"""
    pass

class SystemState(Fact):
    """Fact representing current system state"""
    pass

class Context(Fact):
    """Fact representing conversation context"""
    pass

# =============================================================================
# ENHANCED DETERMINISTIC SCHEDULING EXPERT SYSTEM
# =============================================================================

class EnhancedSchedulerExpertSystem(KnowledgeEngine):
    """
    Enhanced deterministic expert system for scheduling assistance
    with comprehensive coverage of all query types
    """
    
    def __init__(self, db: Session):
        super().__init__()
        self.db = db
        self.response = ""
        self.relevant_data = {}
        self.rule_fired = ""
        self.entity_extractor = EnhancedDeterministicEntityExtractor()
        self.conversation_context = {}
    
    def set_context(self, context: Dict):
        """Set conversation context for follow-up questions"""
        self.conversation_context = context
    
    # =============================================================================
    # RULE CATEGORY 1: SCHEDULE INQUIRY (ENHANCED)
    # =============================================================================
    
    @Rule(UserQuery(
        intent='teacher_schedule',
        teacher_name=MATCH.teacher_name
    ))
    def rule_teacher_schedule_enhanced(self, teacher_name):
        """R1: Enhanced teacher schedule with better formatting and error handling"""
        self.rule_fired = "rule_teacher_schedule_enhanced"
        
        if not teacher_name:
            self.response = "❌ Please provide a teacher name to check their schedule."
            return
            
        teacher = self._find_teacher(teacher_name)
        if teacher:
            try:
                schedules = self._get_teacher_schedules(teacher.id)
                if schedules:
                    self.response = self._format_teacher_schedule_enhanced(teacher.name, schedules)
                    total_hours = self._calculate_weekly_hours(schedules)
                    self.relevant_data = {
                        "teacher": teacher.name,
                        "schedules": schedules,
                        "total_classes": len(schedules),
                        "weekly_hours": total_hours,
                        "teacher_type": teacher.type if teacher.type else "Unknown"
                    }
                else:
                    self.response = f"📅 {teacher.name} has no scheduled classes in the current academic year."
                    self.relevant_data = {"teacher": teacher.name, "schedules": []}
            except Exception as e:
                self.response = f"❌ Error retrieving schedule for {teacher.name}: {str(e)}"
                self.relevant_data = {"error": str(e)}
        else:
            self.response = f"❌ Teacher '{teacher_name}' not found in the system. Please check the spelling or try another name."
    
    @Rule(UserQuery(
        intent='section_schedule', 
        section_name=MATCH.section_name
    ))
    def rule_section_schedule_enhanced(self, section_name):
        """R1: Enhanced section schedule with conflict detection"""
        self.rule_fired = "rule_section_schedule_enhanced"
        section = self._find_section(section_name)
        if section:
            try:
                schedules = self._get_section_schedules(section.id)
                if schedules:
                    conflicts = self._detect_section_conflicts(section.id)
                    self.response = self._format_section_schedule_enhanced(section.name, schedules, conflicts)
                    self.relevant_data = {
                        "section": section.name,
                        "schedules": schedules,
                        "level": section.level.name if section.level else "Unknown",
                        "conflicts": conflicts,
                        "total_classes": len(schedules)
                    }
                else:
                    self.response = f"📅 Section {section.name} has no scheduled classes."
                    self.relevant_data = {"section": section.name, "schedules": []}
            except Exception as e:
                self.response = f"❌ Error retrieving schedule for section {section.name}: {str(e)}"
                self.relevant_data = {"error": str(e)}
        else:
            self.response = f"❌ Section '{section_name}' not found. Please check the section name format (e.g., 'Grade 11 STEM' or '11-STEM-A')."
    
    # =============================================================================
    # RULE CATEGORY 2: CONFLICT & OVERLOAD DETECTION (ENHANCED)
    # =============================================================================
    
    @Rule(UserQuery(intent='conflict_check'))
    def rule_general_conflicts_enhanced(self):
        """R2: Enhanced conflict detection with categorization"""
        self.rule_fired = "rule_general_conflicts_enhanced"
        try:
            teacher_conflicts = self._detect_all_teacher_conflicts()
            section_conflicts = self._detect_all_section_conflicts()
            room_conflicts = self._detect_room_conflicts()
            
            all_conflicts = teacher_conflicts + section_conflicts + room_conflicts
            
            if all_conflicts:
                self.response = "🚨 **Scheduling Conflicts Detected:**\n\n"
                
                if teacher_conflicts:
                    self.response += "**Teacher Conflicts:**\n"
                    for i, conflict in enumerate(teacher_conflicts[:5], 1):
                        self.response += f"{i}. {conflict}\n"
                    if len(teacher_conflicts) > 5:
                        self.response += f"   ... and {len(teacher_conflicts) - 5} more teacher conflicts\n"
                    self.response += "\n"
                
                if section_conflicts:
                    self.response += "**Section Conflicts:**\n"
                    for i, conflict in enumerate(section_conflicts[:5], 1):
                        self.response += f"{i}. {conflict}\n"
                    if len(section_conflicts) > 5:
                        self.response += f"   ... and {len(section_conflicts) - 5} more section conflicts\n"
                    self.response += "\n"
                
                if room_conflicts:
                    self.response += "**Room Conflicts:**\n"
                    for i, conflict in enumerate(room_conflicts[:3], 1):
                        self.response += f"{i}. {conflict}\n"
                    if len(room_conflicts) > 3:
                        self.response += f"   ... and {len(room_conflicts) - 3} more room conflicts\n"
                
                self.response += f"\n💡 **Total conflicts detected: {len(all_conflicts)}**"
            else:
                self.response = "✅ No scheduling conflicts detected in the current system."
            
            self.relevant_data = {
                "teacher_conflicts": teacher_conflicts,
                "section_conflicts": section_conflicts, 
                "room_conflicts": room_conflicts,
                "total_conflicts": len(all_conflicts)
            }
        except Exception as e:
            self.response = f"❌ Error checking for conflicts: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    @Rule(UserQuery(intent='overload_check'))
    def rule_overload_check_enhanced(self):
        """R2: Enhanced overload detection with detailed reporting"""
        self.rule_fired = "rule_overload_check_enhanced"
        try:
            overloads = self._detect_teacher_overloads_detailed()
            
            if overloads:
                self.response = "⚠️ **Teacher Overloads Detected:**\n\n"
                full_time_overloads = [o for o in overloads if o['type'] == 'full-time']
                part_time_overloads = [o for o in overloads if o['type'] == 'part-time']
                
                if full_time_overloads:
                    self.response += "**Full-time Teachers (40h limit):**\n"
                    for overload in full_time_overloads[:5]:
                        self.response += f"• {overload['name']}: {overload['hours']}h/week (exceeds by {overload['excess']}h)\n"
                
                if part_time_overloads:
                    self.response += "\n**Part-time Teachers (20h limit):**\n"
                    for overload in part_time_overloads[:5]:
                        self.response += f"• {overload['name']}: {overload['hours']}h/week (exceeds by {overload['excess']}h)\n"
                
                if len(overloads) > 10:
                    self.response += f"\n... and {len(overloads) - 10} more overloaded teachers"
                    
                self.response += f"\n\n📊 **Total overloaded teachers: {len(overloads)}**"
            else:
                self.response = "✅ All teachers are within their weekly hour limits."
            
            self.relevant_data = {"overloads": overloads}
        except Exception as e:
            self.response = f"❌ Error checking for overloads: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    # =============================================================================
    # RULE CATEGORY 3: AVAILABILITY QUERIES (ENHANCED)
    # =============================================================================
    
    @Rule(UserQuery(
        intent='teacher_availability',
        teacher_name=MATCH.teacher_name,
        days=MATCH.days
    ))
    def rule_teacher_availability_multiple_days(self, teacher_name, days):
        """R3: Enhanced availability for multiple days"""
        self.rule_fired = "rule_teacher_availability_multiple_days"
        teacher = self._find_teacher(teacher_name)
        if teacher:
            try:
                self.response = f"📅 **{teacher.name}'s Availability:**\n\n"
                
                for day in days:
                    availability = self._get_teacher_availability(teacher.id, day)
                    scheduled = self._get_teacher_scheduled_slots(teacher.id, day)
                    free_slots = self._calculate_free_slots(availability, scheduled)
                    
                    self.response += f"**{day}:**\n"
                    if scheduled:
                        self.response += "Scheduled Classes:\n"
                        for slot in scheduled:
                            self.response += f"• {slot['time_start']} - {slot['time_end']}: {slot['subject']} ({slot['section']})\n"
                    
                    if free_slots:
                        self.response += "Available Slots:\n"
                        for slot in free_slots:
                            self.response += f"• {slot['start']} - {slot['end']}\n"
                    else:
                        self.response += "• No available slots (fully booked)\n"
                    
                    self.response += "\n"
            except Exception as e:
                self.response = f"❌ Error retrieving availability for {teacher.name}: {str(e)}"
        else:
            self.response = f"❌ Teacher '{teacher_name}' not found."
    
    @Rule(UserQuery(
        intent='free_slots',
        teacher_name=MATCH.teacher_name
    ))
    def rule_teacher_free_slots_enhanced(self, teacher_name):
        """R3: Enhanced free slots with idle period detection"""
        self.rule_fired = "rule_teacher_free_slots_enhanced"
        teacher = self._find_teacher(teacher_name)
        if teacher:
            try:
                free_slots_by_day = self._get_all_free_slots(teacher.id)
                idle_periods = self._detect_teacher_idle_periods(teacher.id)
                
                if free_slots_by_day or idle_periods:
                    self.response = f"🕒 **Availability for {teacher.name}:**\n\n"
                    
                    # Free slots
                    if free_slots_by_day:
                        self.response += "**Free Time Slots:**\n"
                        for day, slots in free_slots_by_day.items():
                            if slots:
                                self.response += f"**{day}:**\n"
                                for slot in slots:
                                    self.response += f"• {slot['start']} - {slot['end']}\n"
                                self.response += "\n"
                    
                    # Idle periods
                    if idle_periods:
                        self.response += "**Long Idle Periods (>2 hours):**\n"
                        for period in idle_periods[:3]:
                            self.response += f"• {period['day']}: {period['start']} - {period['end']} ({period['duration']} hours)\n"
                else:
                    self.response = f"❌ No available free slots found for {teacher.name} this week."
            except Exception as e:
                self.response = f"❌ Error retrieving free slots for {teacher.name}: {str(e)}"
        else:
            self.response = f"❌ Teacher '{teacher_name}' not found."
    
    # =============================================================================
    # NEW RULE CATEGORY: ROOM AVAILABILITY & MANAGEMENT
    # =============================================================================
    
    @Rule(UserQuery(
        intent='room_availability',
        day=MATCH.day,
        time_start=MATCH.time_start,
        time_end=MATCH.time_end
    ))
    def rule_room_availability_specific(self, day, time_start, time_end):
        """NEW: Find available rooms for specific time slot"""
        self.rule_fired = "rule_room_availability_specific"
        try:
            free_rooms = self._get_free_rooms(day, time_start, time_end)
            
            if free_rooms:
                self.response = f"🏫 **Available Rooms on {day} from {time_start} to {time_end}:**\n\n"
                for room in free_rooms[:10]:
                    self.response += f"• {room}\n"
                
                if len(free_rooms) > 10:
                    self.response += f"\n... and {len(free_rooms) - 10} more rooms available"
            else:
                self.response = f"❌ No rooms available on {day} from {time_start} to {time_end}."
            
            self.relevant_data = {
                "free_rooms": free_rooms,
                "day": day,
                "time_range": f"{time_start}-{time_end}"
            }
        except Exception as e:
            self.response = f"❌ Error checking room availability: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    @Rule(UserQuery(
        intent='room_availability',
        room=MATCH.room
    ))
    def rule_room_schedule(self, room):
        """NEW: Show room schedule"""
        self.rule_fired = "rule_room_schedule"
        try:
            schedule = self._get_room_schedule(room)
            
            if schedule:
                self.response = f"🏫 **Schedule for Room {room}:**\n\n"
                
                # Group by day
                day_groups = {}
                for item in schedule:
                    day = item['day']
                    if day not in day_groups:
                        day_groups[day] = []
                    day_groups[day].append(item)
                
                for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']:
                    if day in day_groups:
                        self.response += f"**{day}:**\n"
                        for item in day_groups[day]:
                            self.response += f"• {item['time_start']} - {item['time_end']}: {item['subject']} ({item['section']}) by {item['teacher']}\n"
                        self.response += "\n"
            else:
                self.response = f"🏫 Room {room} has no scheduled classes this week."
            
            self.relevant_data = {"room": room, "schedule": schedule}
        except Exception as e:
            self.response = f"❌ Error retrieving room schedule: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    # =============================================================================
    # NEW RULE CATEGORY: CURRICULUM COMPLETENESS
    # =============================================================================
    
    @Rule(UserQuery(
        intent='curriculum_completeness',
        section_name=MATCH.section_name
    ))
    def rule_section_curriculum_completeness(self, section_name):
        """NEW: Check if section has all required subjects scheduled"""
        self.rule_fired = "rule_section_curriculum_completeness"
        section = self._find_section(section_name)
        if section:
            try:
                scheduled_subjects = self._get_section_scheduled_subjects(section.id)
                required_subjects = self._get_required_subjects(section.level_id, section.strand_id)
                unscheduled_subjects = [subj for subj in required_subjects if subj['name'] not in scheduled_subjects]
                
                self.response = f"📚 **Curriculum Completeness for {section.name}:**\n\n"
                self.response += f"**Scheduled Subjects:** {len(scheduled_subjects)}/{len(required_subjects)}\n"
                
                if scheduled_subjects:
                    self.response += "• " + ", ".join(scheduled_subjects) + "\n"
                
                if unscheduled_subjects:
                    self.response += f"\n**Unscheduled Subjects ({len(unscheduled_subjects)}):**\n"
                    for subject in unscheduled_subjects:
                        self.response += f"• {subject['name']} ({subject['load']}h/week)\n"
                else:
                    self.response += "\n✅ All required subjects are scheduled!"
                
                completion_rate = (len(scheduled_subjects) / len(required_subjects)) * 100 if required_subjects else 0
                self.response += f"\n📊 **Completion Rate: {completion_rate:.1f}%**"
                
                self.relevant_data = {
                    "section": section.name,
                    "scheduled_count": len(scheduled_subjects),
                    "required_count": len(required_subjects),
                    "completion_rate": completion_rate,
                    "unscheduled_subjects": unscheduled_subjects
                }
            except Exception as e:
                self.response = f"❌ Error checking curriculum completeness: {str(e)}"
                self.relevant_data = {"error": str(e)}
        else:
            self.response = f"❌ Section '{section_name}' not found."
    
    # =============================================================================
    # NEW RULE CATEGORY: TEACHER LOAD SUMMARIES
    # =============================================================================
    
    @Rule(UserQuery(
        intent='teacher_load',
        teacher_name=MATCH.teacher_name
    ))
    def rule_teacher_load_summary(self, teacher_name):
        """NEW: Show detailed teacher load summary"""
        self.rule_fired = "rule_teacher_load_summary"
        teacher = self._find_teacher(teacher_name)
        if teacher:
            try:
                load_summary = self._get_teacher_load_summary(teacher.id)
                
                self.response = f"📊 **Teaching Load Summary for {teacher.name}:**\n\n"
                self.response += f"**Total Weekly Hours:** {load_summary['total_hours']}h\n"
                self.response += f"**Teacher Type:** {teacher.type if teacher.type else 'Unknown'}\n"
                self.response += f"**Maximum Allowed:** {load_summary['max_hours']}h\n"
                self.response += f"**Status:** {load_summary['status']}\n\n"
                
                self.response += "**Breakdown by Day:**\n"
                for day, hours in load_summary['daily_hours'].items():
                    self.response += f"• {day}: {hours}h\n"
                
                if load_summary['excess_hours'] > 0:
                    self.response += f"\n⚠️ **Overload:** {load_summary['excess_hours']}h over limit"
                
                self.relevant_data = {
                    "teacher": teacher.name,
                    "load_summary": load_summary
                }
            except Exception as e:
                self.response = f"❌ Error retrieving load summary for {teacher.name}: {str(e)}"
                self.relevant_data = {"error": str(e)}
        else:
            self.response = f"❌ Teacher '{teacher_name}' not found."
    
    @Rule(UserQuery(intent='all_teacher_loads'))
    def rule_all_teacher_loads(self):
        """NEW: Show summary of all teacher loads"""
        self.rule_fired = "rule_all_teacher_loads"
        try:
            all_loads = self._get_all_teacher_loads()
            
            self.response = "📊 **All Teacher Loads Summary:**\n\n"
            
            # Group by status
            overloaded = [load for load in all_loads if load['status'] == 'OVERLOADED']
            within_limit = [load for load in all_loads if load['status'] == 'WITHIN_LIMIT']
            under_utilized = [load for load in all_loads if load['status'] == 'UNDER_UTILIZED']
            
            if overloaded:
                self.response += "🚨 **Overloaded Teachers:**\n"
                for load in overloaded[:5]:
                    self.response += f"• {load['name']}: {load['hours']}h/{load['max_hours']}h (+{load['excess']}h)\n"
                self.response += "\n"
            
            if within_limit:
                self.response += "✅ **Within Limit:**\n"
                for load in within_limit[:5]:
                    self.response += f"• {load['name']}: {load['hours']}h/{load['max_hours']}h\n"
                self.response += "\n"
            
            if under_utilized:
                self.response += "ℹ️ **Underutilized (<50% capacity):**\n"
                for load in under_utilized[:5]:
                    self.response += f"• {load['name']}: {load['hours']}h/{load['max_hours']}h ({load['utilization']}%)\n"
            
            self.response += f"\n**Statistics:**\n"
            self.response += f"• Total Teachers: {len(all_loads)}\n"
            self.response += f"• Overloaded: {len(overloaded)}\n"
            self.response += f"• Within Limit: {len(within_limit)}\n"
            self.response += f"• Underutilized: {len(under_utilized)}"
            
            self.relevant_data = {
                "all_loads": all_loads,
                "statistics": {
                    "total": len(all_loads),
                    "overloaded": len(overloaded),
                    "within_limit": len(within_limit),
                    "underutilized": len(under_utilized)
                }
            }
        except Exception as e:
            self.response = f"❌ Error retrieving all teacher loads: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    # =============================================================================
    # NEW RULE CATEGORY: IDLE TIME DETECTION
    # =============================================================================
    
    @Rule(UserQuery(
        intent='idle_detection',
        teacher_name=MATCH.teacher_name
    ))
    def rule_teacher_idle_time(self, teacher_name):
        """NEW: Detect idle periods for teacher"""
        self.rule_fired = "rule_teacher_idle_time"
        teacher = self._find_teacher(teacher_name)
        if teacher:
            try:
                idle_periods = self._detect_teacher_idle_periods(teacher.id)
                
                if idle_periods:
                    self.response = f"⏰ **Idle Periods for {teacher.name}:**\n\n"
                    self.response += "**Long Gaps (>2 hours):**\n"
                    for period in idle_periods:
                        self.response += f"• {period['day']}: {period['start']} - {period['end']} ({period['duration']} hours)\n"
                    
                    total_idle_hours = sum(period['duration'] for period in idle_periods)
                    self.response += f"\n**Total long idle time:** {total_idle_hours} hours/week"
                else:
                    self.response = f"✅ No significant idle periods (>2 hours) detected for {teacher.name}."
                
                self.relevant_data = {
                    "teacher": teacher.name,
                    "idle_periods": idle_periods,
                    "total_idle_hours": sum(period['duration'] for period in idle_periods) if idle_periods else 0
                }
            except Exception as e:
                self.response = f"❌ Error detecting idle time for {teacher.name}: {str(e)}"
                self.relevant_data = {"error": str(e)}
        else:
            self.response = f"❌ Teacher '{teacher_name}' not found."
    
    # =============================================================================
    # NEW RULE CATEGORY: ACADEMIC YEAR & SYSTEM STATUS
    # =============================================================================
    
    @Rule(UserQuery(intent='academic_year_info'))
    def rule_academic_year_info_enhanced(self):
        """R5: Enhanced academic year information"""
        self.rule_fired = "rule_academic_year_info_enhanced"
        try:
            academic_year = self._get_active_academic_year()
            if academic_year:
                stats = self._get_academic_year_stats(academic_year.id)
                
                self.response = f"🎓 **Active Academic Year Information:**\n\n"
                self.response += f"• **Period:** {academic_year.start_date} to {academic_year.end_date}\n"
                self.response += f"• **Status:** {academic_year.status}\n"
                self.response += f"• **Description:** {academic_year.description or 'No description'}\n\n"
                
                self.response += "**System Statistics:**\n"
                self.response += f"• Scheduled Sections: {stats['scheduled_sections']}/{stats['total_sections']} ({stats['section_coverage']}%)\n"
                self.response += f"• Scheduled Teachers: {stats['scheduled_teachers']}/{stats['total_teachers']} ({stats['teacher_utilization']}%)\n"
                self.response += f"• Total Classes: {stats['total_classes']}\n"
                self.response += f"• Total Conflicts: {stats['total_conflicts']}\n"
                self.response += f"• Overloaded Teachers: {stats['overloaded_teachers']}\n"
                
                self.relevant_data = {
                    "academic_year": {
                        "period": f"{academic_year.start_date} to {academic_year.end_date}",
                        "status": academic_year.status,
                        "description": academic_year.description
                    },
                    "statistics": stats
                }
            else:
                self.response = "❌ No active academic year found in the system."
        except Exception as e:
            self.response = f"❌ Error retrieving academic year information: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    # =============================================================================
    # NEW RULE CATEGORY: CROSS-SEMESTER COMPARISON
    # =============================================================================
    
    @Rule(UserQuery(
        intent='semester_comparison',
        teacher_name=MATCH.teacher_name
    ))
    def rule_teacher_semester_comparison(self, teacher_name):
        """NEW: Compare teacher loads between semesters"""
        self.rule_fired = "rule_teacher_semester_comparison"
        teacher = self._find_teacher(teacher_name)
        if teacher:
            try:
                semester_comparison = self._compare_teacher_semesters(teacher.id)
                
                self.response = f"📊 **Semester Comparison for {teacher.name}:**\n\n"
                
                for semester_data in semester_comparison:
                    self.response += f"**Semester {semester_data['semester']}:**\n"
                    self.response += f"• Hours: {semester_data['hours']}h\n"
                    self.response += f"• Classes: {semester_data['classes']}\n"
                    self.response += f"• Subjects: {', '.join(semester_data['subjects'][:3])}"
                    if len(semester_data['subjects']) > 3:
                        self.response += f" ... and {len(semester_data['subjects']) - 3} more"
                    self.response += "\n\n"
                
                if len(semester_comparison) > 1:
                    hours_diff = semester_comparison[0]['hours'] - semester_comparison[1]['hours']
                    if hours_diff > 0:
                        self.response += f"📈 **Load increased by {hours_diff}h from Semester 2 to Semester 1**"
                    elif hours_diff < 0:
                        self.response += f"📉 **Load decreased by {abs(hours_diff)}h from Semester 2 to Semester 1**"
                    else:
                        self.response += "➡️ **Load unchanged between semesters**"
                
                self.relevant_data = {
                    "teacher": teacher.name,
                    "semester_comparison": semester_comparison
                }
            except Exception as e:
                self.response = f"❌ Error comparing semesters for {teacher.name}: {str(e)}"
                self.relevant_data = {"error": str(e)}
        else:
            self.response = f"❌ Teacher '{teacher_name}' not found."
    
    # =============================================================================
    # NEW RULE CATEGORY: CURRICULUM & SUBJECT LISTING
    # =============================================================================
    
    @Rule(UserQuery(
        intent='subject_listing',
        level=MATCH.level
    ))
    def rule_subjects_by_level(self, level):
        """NEW: List subjects by grade level"""
        self.rule_fired = "rule_subjects_by_level"
        try:
            subjects = self._get_subjects_by_level(level)
            
            if subjects:
                self.response = f"📚 **Subjects for {level.capitalize()}:**\n\n"
                
                # Group by strand
                strand_groups = {}
                for subject in subjects:
                    strand = subject['strand'] or 'Core'
                    if strand not in strand_groups:
                        strand_groups[strand] = []
                    strand_groups[strand].append(subject)
                
                for strand, strand_subjects in strand_groups.items():
                    self.response += f"**{strand}:**\n"
                    for subject in strand_subjects:
                        self.response += f"• {subject['name']} ({subject['load']}h/week"
                        if subject['semester']:
                            self.response += f", Semester {subject['semester']}"
                        self.response += ")\n"
                    self.response += "\n"
            else:
                self.response = f"❌ No subjects found for {level}."
            
            self.relevant_data = {
                "level": level,
                "subjects": subjects,
                "total_subjects": len(subjects)
            }
        except Exception as e:
            self.response = f"❌ Error retrieving subjects for {level}: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    # =============================================================================
    # NEW RULE CATEGORY: SUMMARY REPORTS
    # =============================================================================
    
    @Rule(UserQuery(intent='daily_summary'))
    def rule_daily_summary(self):
        """NEW: Daily schedule summary"""
        self.rule_fired = "rule_daily_summary"
        try:
            daily_summary = self._get_daily_summary()
            
            self.response = "📊 **Daily Schedule Summary:**\n\n"
            
            for day, stats in daily_summary.items():
                self.response += f"**{day}:**\n"
                self.response += f"• Classes: {stats['total_classes']}\n"
                self.response += f"• Teachers Active: {stats['active_teachers']}\n"
                self.response += f"• Rooms Used: {stats['rooms_used']}\n"
                self.response += f"• Peak Hour: {stats['peak_hour']} ({stats['peak_classes']} classes)\n\n"
            
            self.relevant_data = {"daily_summary": daily_summary}
        except Exception as e:
            self.response = f"❌ Error generating daily summary: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    @Rule(UserQuery(intent='system_summary'))
    def rule_system_summary(self):
        """NEW: Complete system summary"""
        self.rule_fired = "rule_system_summary"
        try:
            summary = self._get_system_summary()
            
            self.response = "🏫 **Scheduling System Summary:**\n\n"
            
            self.response += "**Academic Overview:**\n"
            self.response += f"• Active Academic Year: {summary['academic_year']}\n"
            self.response += f"• Total Sections: {summary['total_sections']}\n"
            self.response += f"• Total Teachers: {summary['total_teachers']}\n"
            self.response += f"• Total Rooms: {summary['total_rooms']}\n\n"
            
            self.response += "**Current Schedule Status:**\n"
            self.response += f"• Scheduled Classes: {summary['scheduled_classes']}\n"
            self.response += f"• Section Coverage: {summary['section_coverage']}%\n"
            self.response += f"• Teacher Utilization: {summary['teacher_utilization']}%\n"
            self.response += f"• Room Utilization: {summary['room_utilization']}%\n\n"
            
            self.response += "**Quality Metrics:**\n"
            self.response += f"• Scheduling Conflicts: {summary['conflicts']}\n"
            self.response += f"• Overloaded Teachers: {summary['overloaded_teachers']}\n"
            self.response += f"• Curriculum Completeness: {summary['curriculum_completeness']}%\n"
            
            self.relevant_data = {"system_summary": summary}
        except Exception as e:
            self.response = f"❌ Error generating system summary: {str(e)}"
            self.relevant_data = {"error": str(e)}
    
    # =============================================================================
    # NEW RULE CATEGORY: HELP & GLOSSARY
    # =============================================================================
    
    @Rule(UserQuery(intent='help'))
    def rule_help_system_enhanced(self):
        """NEW: Enhanced help system with examples"""
        self.rule_fired = "rule_help_system_enhanced"
        
        self.response = "🤖 **Scheduling Assistant Help**\n\n"
        self.response += "I can help you with various scheduling queries:\n\n"
        
        help_categories = {
            "📅 Schedule Queries": [
                "Show teacher schedule: 'What is Ms. Cruz teaching?'",
                "Show section schedule: 'Grade 11 STEM schedule'",
                "Room schedule: 'Show schedule for Room 101'"
            ],
            "⚠️ Conflict & Load": [
                "Check conflicts: 'Are there any scheduling conflicts?'",
                "Teacher overload: 'Who has too many teaching hours?'",
                "Section conflicts: 'Does 11-STEM have overlaps?'"
            ],
            "🕒 Availability": [
                "Teacher availability: 'When is Mr. Reyes free on Monday?'",
                "Room availability: 'Which rooms are free Tuesday 10-11 AM?'",
                "Free slots: 'Show free time for all Math teachers'"
            ],
            "📊 Reports & Analysis": [
                "Teacher loads: 'Show all teacher workloads'",
                "Curriculum check: 'Are all Grade 11 subjects scheduled?'",
                "System summary: 'Give me a system overview'",
                "Idle time: 'Who has long gaps in schedule?'"
            ],
            "🎓 Academic Info": [
                "Academic year: 'Which academic year is active?'",
                "Subject lists: 'List all Grade 9 subjects'",
                "Semester comparison: 'Compare teacher loads between semesters'"
            ]
        }
        
        for category, examples in help_categories.items():
            self.response += f"**{category}**\n"
            for example in examples:
                self.response += f"• {example}\n"
            self.response += "\n"
        
        self.response += "💡 **Tip:** Be specific with names and include time/day for availability queries."
    
    @Rule(UserQuery(intent='glossary'))
    def rule_glossary(self):
        """NEW: Explain system terms"""
        self.rule_fired = "rule_glossary"
        
        glossary = {
            "Teacher Overload": "When a teacher exceeds their weekly hour limit (40h for full-time, 20h for part-time)",
            "Scheduling Conflict": "When a teacher, room, or section is double-booked at the same time",
            "Curriculum Completeness": "Percentage of required subjects that are actually scheduled for a section",
            "Idle Period": "A gap of 2+ hours between classes for a teacher",
            "Teacher Utilization": "Percentage of available teaching hours that are actually scheduled",
            "Section Coverage": "Percentage of sections that have at least one scheduled class",
            "Room Utilization": "Percentage of available room time that is actually used for classes"
        }
        
        self.response = "📖 **Scheduling System Glossary**\n\n"
        for term, definition in glossary.items():
            self.response += f"**{term}:** {definition}\n\n"
    
    # =============================================================================
    # FALLBACK RULES
    # =============================================================================
    
    @Rule(UserQuery())
    def rule_fallback_enhanced(self):
        """Enhanced fallback with suggestions"""
        self.rule_fired = "rule_fallback_enhanced"
        
        self.response = "🤔 I'm not sure I understand your question. Here are some things I can help with:\n\n"
        self.response += "• Teacher schedules and availability\n"
        self.response += "• Section schedules and conflicts\n"
        self.response += "• Room availability and schedules\n"
        self.response += "• Teacher workloads and overloads\n"
        self.response += "• Curriculum completeness checks\n"
        self.response += "• System summaries and reports\n\n"
        self.response += "💡 Try being more specific, like 'Show me Ms. Cruz's schedule' or 'Which rooms are free on Monday?'"
    
    # =============================================================================
    # COMPLETE HELPER METHODS IMPLEMENTATION
    # =============================================================================
    
    def _find_teacher(self, name: str):
        """Enhanced teacher finding with fuzzy matching and null safety"""
        if not name or not name.strip():
            return None
            
        # Try exact match first
        teacher = self.db.query(models.Teacher).filter(
            models.Teacher.name.ilike(f"%{name}%")
        ).first()
        
        if not teacher:
            # Try splitting and matching parts
            name_parts = name.split()
            for part in name_parts:
                if len(part) > 2:  # Avoid very short parts
                    teacher = self.db.query(models.Teacher).filter(
                        models.Teacher.name.ilike(f"%{part}%")
                    ).first()
                    if teacher:
                        break
        
        return teacher
    
    def _find_section(self, section_name: str):
        """Enhanced section finding with pattern matching"""
        if not section_name or not section_name.strip():
            return None
            
        # Clean the section name
        clean_name = section_name.upper().replace('GRADE', 'G').replace('SECTION', '')
        clean_name = re.sub(r'\s+', '', clean_name)
        
        # Try various patterns
        patterns = [
            f"%{clean_name}%",
            f"%{section_name}%",
            f"%{section_name.replace(' ', '')}%"
        ]
        
        for pattern in patterns:
            section = self.db.query(models.Section).filter(
                models.Section.name.ilike(pattern)
            ).first()
            if section:
                return section
        
        return None
    
    def _get_teacher_schedules(self, teacher_id: int, semester: Optional[int] = None):
        """Enhanced schedule retrieval with semester filtering and null safety"""
        query = self.db.query(models.Schedule).filter(models.Schedule.teacher_id == teacher_id)
        
        if semester:
            query = query.filter(models.Schedule.semester == semester)
        
        schedules = query.all()
        return [{
            'day': s.day,
            'time_start': s.time_start.strftime('%H:%M') if s.time_start else 'N/A',
            'time_end': s.time_end.strftime('%H:%M') if s.time_end else 'N/A',
            'subject': s.subject.name if s.subject else 'Unknown Subject',
            'section': s.section.name if s.section else 'Unknown Section',
            'room': s.room.name if s.room else 'No Room',
            'semester': s.semester
        } for s in schedules]
    
    def _get_section_schedules(self, section_id: int):
        """Get section schedules with null safety"""
        schedules = self.db.query(models.Schedule).filter(models.Schedule.section_id == section_id).all()
        return [{
            'day': s.day,
            'time_start': s.time_start.strftime('%H:%M') if s.time_start else 'N/A',
            'time_end': s.time_end.strftime('%H:%M') if s.time_end else 'N/A',
            'subject': s.subject.name if s.subject else 'Unknown Subject',
            'teacher': s.teacher.name if s.teacher else 'Unknown Teacher',
            'room': s.room.name if s.room else 'No Room'
        } for s in schedules]
    
    def _calculate_weekly_hours(self, schedules):
        """Calculate total weekly hours from schedules with null safety"""
        total_minutes = 0
        for schedule in schedules:
            try:
                if schedule['time_start'] != 'N/A' and schedule['time_end'] != 'N/A':
                    start = datetime.strptime(schedule['time_start'], '%H:%M')
                    end = datetime.strptime(schedule['time_end'], '%H:%M')
                    duration = (end - start).total_seconds() / 60
                    total_minutes += duration
            except (ValueError, TypeError):
                # Skip invalid time formats
                continue
        
        return round(total_minutes / 60, 1)
    
    def _time_difference(self, time1: str, time2: str):
        """Calculate time difference in hours with null safety"""
        try:
            if time1 == 'N/A' or time2 == 'N/A':
                return 0.0
            t1 = datetime.strptime(time1, '%H:%M')
            t2 = datetime.strptime(time2, '%H:%M')
            return round((t2 - t1).total_seconds() / 3600, 1)
        except (ValueError, TypeError):
            return 0.0
    
    def _format_teacher_schedule_enhanced(self, teacher_name: str, schedules):
        """Enhanced schedule formatting with null safety"""
        response = f"📅 **Schedule for {teacher_name}:**\n\n"
        
        # Group by day
        day_groups = {}
        for schedule in schedules:
            day = schedule['day']
            if day not in day_groups:
                day_groups[day] = []
            day_groups[day].append(schedule)
        
        for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']:
            if day in day_groups:
                response += f"**{day}:**\n"
                for schedule in day_groups[day]:
                    response += f"• {schedule['time_start']} - {schedule['time_end']}: {schedule['subject']} ({schedule['section']}) in {schedule['room']}\n"
                response += "\n"
        
        total_hours = self._calculate_weekly_hours(schedules)
        response += f"📊 **Total weekly hours: {total_hours}h**"
        
        return response
    
    def _format_section_schedule_enhanced(self, section_name: str, schedules, conflicts):
        """Enhanced section schedule with conflict info"""
        response = f"📅 **Schedule for {section_name}:**\n\n"
        
        # Group by day
        day_groups = {}
        for schedule in schedules:
            day = schedule['day']
            if day not in day_groups:
                day_groups[day] = []
            day_groups[day].append(schedule)
        
        for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']:
            if day in day_groups:
                response += f"**{day}:**\n"
                for schedule in day_groups[day]:
                    response += f"• {schedule['time_start']} - {schedule['time_end']}: {schedule['subject']} with {schedule['teacher']} in {schedule['room']}\n"
                response += "\n"
        
        if conflicts:
            response += "⚠️ **Schedule Conflicts Detected:**\n"
            for conflict in conflicts[:3]:
                response += f"• {conflict}\n"
            if len(conflicts) > 3:
                response += f"  ... and {len(conflicts) - 3} more conflicts\n"
        
        response += f"📊 **Total weekly classes: {len(schedules)}**"
        
        return response
    
    def _get_free_rooms(self, day: str, time_start: str, time_end: str):
        """Get available rooms for specific time slot"""
        try:
            # Get all rooms
            all_rooms = self.db.query(models.Room).all()
            free_rooms = []
            
            for room in all_rooms:
                # Check if room has any classes during this time
                conflicting_classes = self.db.query(models.Schedule).filter(
                    models.Schedule.room_id == room.id,
                    models.Schedule.day == day,
                    models.Schedule.time_start < time_end,
                    models.Schedule.time_end > time_start
                ).first()
                
                if not conflicting_classes:
                    free_rooms.append(room.name if room.name else f"Room {room.id}")
            
            return free_rooms
        except Exception:
            return []
    
    def _get_room_schedule(self, room_name: str):
        """Get room schedule with null safety"""
        try:
            room = self.db.query(models.Room).filter(models.Room.name == room_name).first()
            if not room:
                return []
            
            schedules = self.db.query(models.Schedule).filter(models.Schedule.room_id == room.id).all()
            return [{
                'day': s.day,
                'time_start': s.time_start.strftime('%H:%M') if s.time_start else 'N/A',
                'time_end': s.time_end.strftime('%H:%M') if s.time_end else 'N/A',
                'subject': s.subject.name if s.subject else 'Unknown Subject',
                'section': s.section.name if s.section else 'Unknown Section',
                'teacher': s.teacher.name if s.teacher else 'Unknown Teacher'
            } for s in schedules]
        except Exception:
            return []
    
    def _get_teacher_load_summary(self, teacher_id: int):
        """Get detailed load summary for teacher with null safety"""
        try:
            schedules = self._get_teacher_schedules(teacher_id)
            total_hours = self._calculate_weekly_hours(schedules)
            
            teacher = self.db.query(models.Teacher).filter(models.Teacher.id == teacher_id).first()
            max_hours = 40 if teacher and teacher.type == 'full-time' else 20
            
            # Calculate daily hours
            daily_hours = {}
            for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']:
                day_schedules = [s for s in schedules if s['day'] == day]
                daily_hours[day] = sum(self._time_difference(s['time_start'], s['time_end']) for s in day_schedules)
            
            # Determine status
            if total_hours > max_hours:
                status = 'OVERLOADED'
            elif total_hours < max_hours * 0.5:
                status = 'UNDER_UTILIZED'
            else:
                status = 'WITHIN_LIMIT'
            
            return {
                'total_hours': total_hours,
                'max_hours': max_hours,
                'excess_hours': max(0, total_hours - max_hours),
                'daily_hours': daily_hours,
                'status': status,
                'utilization': round((total_hours / max_hours) * 100, 1) if max_hours > 0 else 0
            }
        except Exception:
            return {
                'total_hours': 0,
                'max_hours': 0,
                'excess_hours': 0,
                'daily_hours': {},
                'status': 'UNKNOWN',
                'utilization': 0
            }
    
    def _detect_all_teacher_conflicts(self):
        """Detect conflicts where teachers are double-booked"""
        conflicts = []
        try:
            # Get all schedules grouped by teacher and day
            schedules = self.db.query(models.Schedule).all()
            
            # Group by teacher and day
            teacher_day_schedules = {}
            for schedule in schedules:
                key = (schedule.teacher_id, schedule.day)
                if key not in teacher_day_schedules:
                    teacher_day_schedules[key] = []
                teacher_day_schedules[key].append(schedule)
            
            # Check for overlaps
            for (teacher_id, day), day_schedules in teacher_day_schedules.items():
                if len(day_schedules) > 1:
                    # Sort by start time
                    day_schedules.sort(key=lambda x: x.time_start)
                    
                    # Check for overlaps between consecutive schedules
                    for i in range(len(day_schedules) - 1):
                        current = day_schedules[i]
                        next_schedule = day_schedules[i + 1]
                        
                        if current.time_end > next_schedule.time_start:
                            teacher = self.db.query(models.Teacher).filter(models.Teacher.id == teacher_id).first()
                            conflict_msg = f"{teacher.name if teacher else 'Unknown teacher'} has overlap on {day}: {current.time_start.strftime('%H:%M')}-{current.time_end.strftime('%H:%M')} and {next_schedule.time_start.strftime('%H:%M')}-{next_schedule.time_end.strftime('%H:%M')}"
                            conflicts.append(conflict_msg)
        except Exception as e:
            conflicts.append(f"Error detecting teacher conflicts: {str(e)}")
        
        return conflicts
    
    def _detect_all_section_conflicts(self):
        """Detect conflicts where sections are double-booked"""
        conflicts = []
        try:
            # Get all schedules grouped by section and day
            schedules = self.db.query(models.Schedule).all()
            
            # Group by section and day
            section_day_schedules = {}
            for schedule in schedules:
                key = (schedule.section_id, schedule.day)
                if key not in section_day_schedules:
                    section_day_schedules[key] = []
                section_day_schedules[key].append(schedule)
            
            # Check for overlaps
            for (section_id, day), day_schedules in section_day_schedules.items():
                if len(day_schedules) > 1:
                    # Sort by start time
                    day_schedules.sort(key=lambda x: x.time_start)
                    
                    # Check for overlaps between consecutive schedules
                    for i in range(len(day_schedules) - 1):
                        current = day_schedules[i]
                        next_schedule = day_schedules[i + 1]
                        
                        if current.time_end > next_schedule.time_start:
                            section = self.db.query(models.Section).filter(models.Section.id == section_id).first()
                            conflict_msg = f"Section {section.name if section else 'Unknown section'} has overlap on {day}: {current.time_start.strftime('%H:%M')}-{current.time_end.strftime('%H:%M')} and {next_schedule.time_start.strftime('%H:%M')}-{next_schedule.time_end.strftime('%H:%M')}"
                            conflicts.append(conflict_msg)
        except Exception as e:
            conflicts.append(f"Error detecting section conflicts: {str(e)}")
        
        return conflicts
    
    def _detect_room_conflicts(self):
        """Detect conflicts where rooms are double-booked"""
        conflicts = []
        try:
            # Get all schedules grouped by room and day
            schedules = self.db.query(models.Schedule).all()
            
            # Group by room and day
            room_day_schedules = {}
            for schedule in schedules:
                if schedule.room_id:  # Only check schedules with rooms assigned
                    key = (schedule.room_id, schedule.day)
                    if key not in room_day_schedules:
                        room_day_schedules[key] = []
                    room_day_schedules[key].append(schedule)
            
            # Check for overlaps
            for (room_id, day), day_schedules in room_day_schedules.items():
                if len(day_schedules) > 1:
                    # Sort by start time
                    day_schedules.sort(key=lambda x: x.time_start)
                    
                    # Check for overlaps between consecutive schedules
                    for i in range(len(day_schedules) - 1):
                        current = day_schedules[i]
                        next_schedule = day_schedules[i + 1]
                        
                        if current.time_end > next_schedule.time_start:
                            room = self.db.query(models.Room).filter(models.Room.id == room_id).first()
                            conflict_msg = f"Room {room.name if room else 'Unknown room'} double-booked on {day}: {current.time_start.strftime('%H:%M')}-{current.time_end.strftime('%H:%M')} and {next_schedule.time_start.strftime('%H:%M')}-{next_schedule.time_end.strftime('%H:%M')}"
                            conflicts.append(conflict_msg)
        except Exception as e:
            conflicts.append(f"Error detecting room conflicts: {str(e)}")
        
        return conflicts
    
    def _detect_teacher_overloads_detailed(self):
        """Detect teachers who are overloaded"""
        overloads = []
        try:
            teachers = self.db.query(models.Teacher).all()
            
            for teacher in teachers:
                load_summary = self._get_teacher_load_summary(teacher.id)
                
                if load_summary['status'] == 'OVERLOADED':
                    overloads.append({
                        'name': teacher.name,
                        'hours': load_summary['total_hours'],
                        'max_hours': load_summary['max_hours'],
                        'excess': load_summary['excess_hours'],
                        'type': teacher.type if teacher.type else 'unknown'
                    })
        except Exception as e:
            overloads.append({
                'name': f"Error: {str(e)}",
                'hours': 0,
                'max_hours': 0,
                'excess': 0,
                'type': 'error'
            })
        
        return overloads
    
    def _get_teacher_availability(self, teacher_id: int, day: str):
        """Get teacher availability for a specific day"""
        # This is a simplified implementation - in a real system you'd query teacher availability table
        return [
            {'start': '08:00', 'end': '17:00'}  # Assume teachers are available 8 AM - 5 PM
        ]
    
    def _get_teacher_scheduled_slots(self, teacher_id: int, day: str):
        """Get teacher's scheduled slots for a specific day"""
        schedules = self.db.query(models.Schedule).filter(
            models.Schedule.teacher_id == teacher_id,
            models.Schedule.day == day
        ).all()
        
        return [{
            'time_start': s.time_start.strftime('%H:%M') if s.time_start else 'N/A',
            'time_end': s.time_end.strftime('%H:%M') if s.time_end else 'N/A',
            'subject': s.subject.name if s.subject else 'Unknown',
            'section': s.section.name if s.section else 'Unknown'
        } for s in schedules]
    
    def _calculate_free_slots(self, availability, scheduled):
        """Calculate free time slots based on availability and scheduled classes"""
        free_slots = []
        
        # Simplified implementation - assume 8 AM to 5 PM availability
        work_day_start = datetime.strptime('08:00', '%H:%M')
        work_day_end = datetime.strptime('17:00', '%H:%M')
        
        # Convert scheduled slots to datetime objects for easier comparison
        scheduled_slots = []
        for slot in scheduled:
            try:
                start = datetime.strptime(slot['time_start'], '%H:%M')
                end = datetime.strptime(slot['time_end'], '%H:%M')
                scheduled_slots.append((start, end))
            except (ValueError, TypeError):
                continue
        
        # Sort scheduled slots by start time
        scheduled_slots.sort(key=lambda x: x[0])
        
        # Find gaps between scheduled slots
        current_time = work_day_start
        
        for scheduled_start, scheduled_end in scheduled_slots:
            if scheduled_start > current_time:
                # Found a free slot
                free_slots.append({
                    'start': current_time.strftime('%H:%M'),
                    'end': scheduled_start.strftime('%H:%M')
                })
            current_time = max(current_time, scheduled_end)
        
        # Check for free time after last scheduled class
        if current_time < work_day_end:
            free_slots.append({
                'start': current_time.strftime('%H:%M'),
                'end': work_day_end.strftime('%H:%M')
            })
        
        return free_slots
    
    def _get_all_free_slots(self, teacher_id: int):
        """Get all free slots for a teacher across the week"""
        free_slots_by_day = {}
        
        for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']:
            availability = self._get_teacher_availability(teacher_id, day)
            scheduled = self._get_teacher_scheduled_slots(teacher_id, day)
            free_slots = self._calculate_free_slots(availability, scheduled)
            
            if free_slots:
                free_slots_by_day[day] = free_slots
        
        return free_slots_by_day
    
    def _detect_teacher_idle_periods(self, teacher_id: int, min_gap_hours: int = 2):
        """Detect idle periods for teacher"""
        idle_periods = []
        
        for day in ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']:
            scheduled = self._get_teacher_scheduled_slots(teacher_id, day)
            
            if len(scheduled) > 1:
                # Sort by start time
                scheduled.sort(key=lambda x: x['time_start'])
                
                # Check gaps between classes
                for i in range(len(scheduled) - 1):
                    current_end = scheduled[i]['time_end']
                    next_start = scheduled[i + 1]['time_start']
                    
                    try:
                        end_time = datetime.strptime(current_end, '%H:%M')
                        start_time = datetime.strptime(next_start, '%H:%M')
                        gap_hours = (start_time - end_time).total_seconds() / 3600
                        
                        if gap_hours >= min_gap_hours:
                            idle_periods.append({
                                'day': day,
                                'start': current_end,
                                'end': next_start,
                                'duration': round(gap_hours, 1)
                            })
                    except (ValueError, TypeError):
                        continue
        
        return idle_periods
    
    def _get_section_scheduled_subjects(self, section_id: int):
        """Get list of subjects already scheduled for section"""
        schedules = self._get_section_schedules(section_id)
        return list(set([s['subject'] for s in schedules if s['subject'] != 'Unknown Subject']))
    
    def _get_required_subjects(self, level_id: int, strand_id: int):
        """Get required subjects for level and strand"""
        try:
            subjects = self.db.query(models.Subject).filter(
                models.Subject.level_id == level_id,
                or_(
                    models.Subject.strand_id == strand_id,
                    models.Subject.strand_id.is_(None)  # Core subjects
                )
            ).all()
            
            return [{'name': s.name, 'load': s.weekly_load} for s in subjects]
        except Exception:
            return []
    
    def _compare_teacher_semesters(self, teacher_id: int):
        """Compare teacher load between semesters"""
        comparison = []
        
        for semester in [1, 2]:
            schedules = self._get_teacher_schedules(teacher_id, semester)
            hours = self._calculate_weekly_hours(schedules)
            subjects = list(set([s['subject'] for s in schedules if s['subject'] != 'Unknown Subject']))
            
            comparison.append({
                'semester': semester,
                'hours': hours,
                'classes': len(schedules),
                'subjects': subjects
            })
        
        return comparison
    
    def _get_subjects_by_level(self, level_pattern: str):
        """Get subjects by grade level"""
        try:
            # Extract grade number
            grade_match = re.search(r'(\d+)', level_pattern)
            if not grade_match:
                return []
            
            grade_num = int(grade_match.group(1))
            level = self.db.query(models.Level).filter(models.Level.name.ilike(f"%{grade_num}%")).first()
            if not level:
                return []
            
            subjects = self.db.query(models.Subject).filter(models.Subject.level_id == level.id).all()
            
            result = []
            for subject in subjects:
                result.append({
                    'name': subject.name,
                    'load': subject.weekly_load,
                    'strand': subject.strand.name if subject.strand else None,
                    'semester': subject.semester
                })
            
            return result
        except Exception:
            return []
    
    def _get_daily_summary(self):
        """Get daily schedule summary"""
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
        summary = {}
        
        for day in days:
            try:
                day_schedules = self.db.query(models.Schedule).filter(models.Schedule.day == day).all()
                
                if day_schedules:
                    # Count active teachers and rooms
                    teachers = set(s.teacher_id for s in day_schedules)
                    rooms = set(s.room_id for s in day_schedules if s.room_id)
                    
                    # Find peak hour
                    hourly_counts = {}
                    for schedule in day_schedules:
                        if schedule.time_start:
                            hour = schedule.time_start.strftime('%H:00')
                            hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
                    
                    peak_hour = max(hourly_counts.items(), key=lambda x: x[1]) if hourly_counts else ('N/A', 0)
                    
                    summary[day] = {
                        'total_classes': len(day_schedules),
                        'active_teachers': len(teachers),
                        'rooms_used': len(rooms),
                        'peak_hour': peak_hour[0],
                        'peak_classes': peak_hour[1]
                    }
                else:
                    summary[day] = {
                        'total_classes': 0,
                        'active_teachers': 0,
                        'rooms_used': 0,
                        'peak_hour': 'N/A',
                        'peak_classes': 0
                    }
            except Exception:
                summary[day] = {
                    'total_classes': 0,
                    'active_teachers': 0,
                    'rooms_used': 0,
                    'peak_hour': 'N/A',
                    'peak_classes': 0
                }
        
        return summary
    
    def _get_system_summary(self):
        """Get complete system summary"""
        try:
            # Basic counts
            total_sections = self.db.query(models.Section).count()
            total_teachers = self.db.query(models.Teacher).count()
            total_rooms = self.db.query(models.Room).count()
            scheduled_classes = self.db.query(models.Schedule).count()
            
            # Section coverage
            sections_with_classes = self.db.query(models.Section).join(models.Schedule).distinct().count()
            section_coverage = round((sections_with_classes / total_sections) * 100, 1) if total_sections > 0 else 0
            
            # Teacher utilization
            teachers_with_classes = self.db.query(models.Teacher).join(models.Schedule).distinct().count()
            teacher_utilization = round((teachers_with_classes / total_teachers) * 100, 1) if total_teachers > 0 else 0
            
            # Room utilization (simplified)
            rooms_used = self.db.query(models.Room).join(models.Schedule).distinct().count()
            room_utilization = round((rooms_used / total_rooms) * 100, 1) if total_rooms > 0 else 0
            
            # Conflicts and overloads
            conflicts = len(self._detect_all_teacher_conflicts()) + len(self._detect_all_section_conflicts()) + len(self._detect_room_conflicts())
            overloads = len(self._detect_teacher_overloads_detailed())
            
            # Academic year
            academic_year = self._get_active_academic_year()
            
            return {
                'academic_year': f"{academic_year.start_date} to {academic_year.end_date}" if academic_year else 'Not set',
                'total_sections': total_sections,
                'total_teachers': total_teachers,
                'total_rooms': total_rooms,
                'scheduled_classes': scheduled_classes,
                'section_coverage': section_coverage,
                'teacher_utilization': teacher_utilization,
                'room_utilization': room_utilization,
                'conflicts': conflicts,
                'overloaded_teachers': overloads,
                'curriculum_completeness': 75.0  # Simplified for now
            }
        except Exception:
            return {
                'academic_year': 'Error',
                'total_sections': 0,
                'total_teachers': 0,
                'total_rooms': 0,
                'scheduled_classes': 0,
                'section_coverage': 0,
                'teacher_utilization': 0,
                'room_utilization': 0,
                'conflicts': 0,
                'overloaded_teachers': 0,
                'curriculum_completeness': 0
            }
    
    def _get_active_academic_year(self):
        """Get active academic year"""
        try:
            return self.db.query(models.AcademicYear).filter(models.AcademicYear.status == 'active').first()
        except Exception:
            return None
    
    def _get_academic_year_stats(self, academic_year_id: int):
        """Get academic year statistics"""
        try:
            total_sections = self.db.query(models.Section).count()
            total_teachers = self.db.query(models.Teacher).count()
            total_classes = self.db.query(models.Schedule).filter(
                models.Schedule.academic_year_id == academic_year_id
            ).count()
            
            sections_with_classes = self.db.query(models.Section).join(
                models.Schedule
            ).filter(
                models.Schedule.academic_year_id == academic_year_id
            ).distinct().count()
            
            teachers_with_classes = self.db.query(models.Teacher).join(
                models.Schedule
            ).filter(
                models.Schedule.academic_year_id == academic_year_id
            ).distinct().count()
            
            conflicts = len(self._detect_all_teacher_conflicts()) + len(self._detect_all_section_conflicts()) + len(self._detect_room_conflicts())
            overloads = len(self._detect_teacher_overloads_detailed())
            
            return {
                'total_sections': total_sections,
                'total_teachers': total_teachers,
                'total_classes': total_classes,
                'scheduled_sections': sections_with_classes,
                'scheduled_teachers': teachers_with_classes,
                'section_coverage': round((sections_with_classes / total_sections) * 100, 1) if total_sections > 0 else 0,
                'teacher_utilization': round((teachers_with_classes / total_teachers) * 100, 1) if total_teachers > 0 else 0,
                'total_conflicts': conflicts,
                'overloaded_teachers': overloads
            }
        except Exception:
            return {
                'total_sections': 0,
                'total_teachers': 0,
                'total_classes': 0,
                'scheduled_sections': 0,
                'scheduled_teachers': 0,
                'section_coverage': 0,
                'teacher_utilization': 0,
                'total_conflicts': 0,
                'overloaded_teachers': 0
            }
    
    def _get_all_teacher_loads(self):
        """Get load summary for all teachers"""
        try:
            teachers = self.db.query(models.Teacher).all()
            all_loads = []
            
            for teacher in teachers:
                load_summary = self._get_teacher_load_summary(teacher.id)
                all_loads.append({
                    'name': teacher.name,
                    'hours': load_summary['total_hours'],
                    'max_hours': load_summary['max_hours'],
                    'excess': load_summary['excess_hours'],
                    'status': load_summary['status'],
                    'utilization': load_summary['utilization']
                })
            
            return sorted(all_loads, key=lambda x: x['hours'], reverse=True)
        except Exception:
            return []
    
    def _detect_section_conflicts(self, section_id: int):
        """Detect conflicts for a specific section"""
        conflicts = []
        try:
            schedules = self.db.query(models.Schedule).filter(models.Schedule.section_id == section_id).all()
            
            # Group by day
            day_schedules = {}
            for schedule in schedules:
                if schedule.day not in day_schedules:
                    day_schedules[schedule.day] = []
                day_schedules[schedule.day].append(schedule)
            
            # Check for overlaps in each day
            for day, day_schedules_list in day_schedules.items():
                if len(day_schedules_list) > 1:
                    # Sort by start time
                    day_schedules_list.sort(key=lambda x: x.time_start)
                    
                    # Check for overlaps between consecutive schedules
                    for i in range(len(day_schedules_list) - 1):
                        current = day_schedules_list[i]
                        next_schedule = day_schedules_list[i + 1]
                        
                        if current.time_end > next_schedule.time_start:
                            conflict_msg = f"Overlap on {day}: {current.time_start.strftime('%H:%M')}-{current.time_end.strftime('%H:%M')} and {next_schedule.time_start.strftime('%H:%M')}-{next_schedule.time_end.strftime('%H:%M')}"
                            conflicts.append(conflict_msg)
        except Exception as e:
            conflicts.append(f"Error detecting conflicts: {str(e)}")
        
        return conflicts

# =============================================================================
# ENHANCED DETERMINISTIC INTENT CLASSIFIER
# =============================================================================

class EnhancedDeterministicIntentClassifier:
    """Enhanced intent classification with better natural language understanding"""
    
    def __init__(self):
        self.intent_patterns = {
            'teacher_schedule': [
                r'(?:show|what is|tell me).*?(?:schedule|classes|teaching).*?(?:teacher|professor|mr\.|ms\.|mrs\.|dr\.)?\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
                r'([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\'s|\'|\s+)?\s*(?:schedule|classes|teaching)',
                r'when does\s+([A-Z][a-z]+\s+[A-Z][a-z]+)\s+teach',
                r'what (?:is|are)\s+([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\'s)?\s+classes'
            ],
            'section_schedule': [
                r'(?:grade\s+\d+\s+[A-Z]+|\d+-[A-Z]+(?:\s+[A-Z])?)(?:\'s|\'|\s+)?\s*(?:schedule|classes)',
                r'schedule for (?:grade\s+)?(\d+\s+[A-Z]+|\d+-[A-Z]+(?:\s+[A-Z])?)',
                r'what (?:is|are).*?(?:grade\s+\d+\s+[A-Z]+|\d+-[A-Z]+(?:\s+[A-Z])?)(?:\'s)?\s+classes',
                r'when does (?:grade\s+)?(\d+\s+[A-Z]+|\d+-[A-Z]+(?:\s+[A-Z])?)\s+have class'
            ],
            'teacher_availability': [
                r'(?:when is|availability of|free time for)\s+([A-Z][a-z]+\s+[A-Z][a-z]+)',
                r'([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\'s|\'|\s+)?\s*(?:available|free)',
                r'is\s+([A-Z][a-z]+\s+[A-Z][a-z]+)\s+free on',
                r'when can i meet with\s+([A-Z][a-z]+\s+[A-Z][a-z]+)'
            ],
            'free_slots': [
                r'(?:show|find|what are).*?(?:free slots|available time|openings).*?(?:teacher|professor)',
                r'when is.*?free.*?(?:teacher|professor)',
                r'available.*?time.*?(?:teacher|professor)'
            ],
            'conflict_check': [
                r'(?:any|are there|show).*?(?:conflicts|clashes|overlaps|double booking)',
                r'(?:schedule|scheduling).*?(?:conflicts|problems|issues)',
                r'check.*?(?:conflicts|overlaps)',
                r'does.*?have.*?(?:conflict|overlap)'
            ],
            'overload_check': [
                r'(?:who has|show|find).*?(?:too many|excess|overload).*?(?:hours|teaching|load)',
                r'(?:teacher|faculty).*?(?:overload|too many hours)',
                r'teaching load.*?(?:exceed|over|too much)',
                r'hours.*?(?:limit|maximum|exceed)'
            ],
            'room_availability': [
                r'(?:which|what).*?rooms?.*?(?:available|free|open).*?(?:mon|tue|wed|thu|fri|monday|tuesday|wednesday|thursday|friday).*?\d',
                r'rooms?.*?free.*?(?:mon|tue|wed|thu|fri|monday|tuesday|wednesday|thursday|friday)',
                r'available.*?rooms?.*?\d.*?(?:am|pm)',
                r'schedule for room'
            ],
            'curriculum_completeness': [
                r'(?:are all|is every).*?(?:subjects?|classes).*?(?:scheduled|assigned)',
                r'(?:missing|unscheduled).*?(?:subjects?|classes)',
                r'curriculum.*?(?:complete|finished|scheduled)',
                r'all.*?(?:required|mandatory).*?(?:subjects?|classes).*?(?:scheduled)'
            ],
            'teacher_load': [
                r'(?:how many|total).*?(?:hours|teaching).*?(?:teacher|professor)',
                r'([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\'s|\'|\s+)?\s*(?:load|hours|teaching time)',
                r'teaching load.*?([A-Z][a-z]+\s+[A-Z][a-z]+)',
                r'workload.*?(?:teacher|professor)'
            ],
            'all_teacher_loads': [
                r'all.*?(?:teacher|faculty).*?(?:loads|hours|workloads)',
                r'show.*?(?:every|all).*?(?:teacher|faculty).*?(?:hours|load)',
                r'teaching.*?hours.*?all.*?(?:teacher|faculty)'
            ],
            'idle_detection': [
                r'(?:who has|find).*?(?:gap|idle|break).*?(?:schedule|time)',
                r'(?:long|big).*?(?:gap|break).*?(?:teacher|schedule)',
                r'idle.*?time.*?(?:teacher|faculty)',
                r'free.*?period.*?(?:teacher|faculty)'
            ],
            'academic_year_info': [
                r'(?:which|what).*?(?:academic year|school year).*?(?:active|current)',
                r'current.*?(?:academic year|school year)',
                r'active.*?(?:academic year|school year)',
                r'system.*?status'
            ],
            'semester_comparison': [
                r'compare.*?(?:semester|term).*?(?:teacher|load)',
                r'(?:first|second).*?semester.*?(?:difference|compare)',
                r'semester.*?comparison',
                r'load.*?between.*?semesters'
            ],
            'subject_listing': [
                r'list.*?(?:subjects?|classes).*?(?:grade|level)',
                r'(?:grade|level).*?\d+.*?(?:subjects?|classes)',
                r'all.*?(?:subjects?|classes).*?(?:grade|level)',
                r'curriculum.*?(?:grade|level)'
            ],
            'daily_summary': [
                r'(?:daily|today).*?(?:summary|overview|schedule)',
                r'how many.*?classes.*?(?:today|monday|tuesday|wednesday|thursday|friday)',
                r'summary.*?(?:today|monday|tuesday|wednesday|thursday|friday)'
            ],
            'system_summary': [
                r'(?:system|overall|complete).*?(?:summary|overview|status)',
                r'how is.*?scheduling.*?system',
                r'status.*?of.*?scheduling',
                r'report.*?on.*?scheduling'
            ],
            'help': [
                r'help|what can you do|how to use|commands',
                r'show.*?examples|what.*?questions',
                r'guide|tutorial|assistance'
            ],
            'glossary': [
                r'what is.*?(?:overload|conflict|curriculum|idle)',
                r'explain.*?(?:term|concept)',
                r'meaning of.*?(?:overload|conflict)',
                r'glossary|definitions'
            ]
        }
    
    def classify_intent(self, question: str) -> str:
        """Enhanced intent classification with confidence scoring"""
        question_lower = question.lower()
        
        # Check for exact matches first
        exact_matches = {
            'help': ['help', 'what can you do', 'how to use'],
            'system_summary': ['system summary', 'overall status'],
            'all_teacher_loads': ['all teacher loads', 'all faculty hours'],
            'conflict_check': ['any conflicts', 'scheduling conflicts'],
            'overload_check': ['teacher overloads', 'who has too many hours']
        }
        
        for intent, phrases in exact_matches.items():
            if any(phrase in question_lower for phrase in phrases):
                return intent
        
        # Pattern-based matching with scoring
        intent_scores = {}
        
        for intent, patterns in self.intent_patterns.items():
            score = 0
            for pattern in patterns:
                matches = re.findall(pattern, question, re.IGNORECASE)
                if matches:
                    score += len(matches) * 2  # Weight for pattern matches
            
            # Keyword boosting
            keywords = {
                'teacher_schedule': ['schedule', 'classes', 'teaching', 'teaches'],
                'section_schedule': ['section', 'grade', 'class schedule'],
                'room_availability': ['room', 'available', 'free', 'vacant'],
                'conflict_check': ['conflict', 'clash', 'overlap', 'double'],
                'teacher_load': ['load', 'hours', 'workload', 'teaching time']
            }
            
            if intent in keywords:
                for keyword in keywords[intent]:
                    if keyword in question_lower:
                        score += 1
            
            if score > 0:
                intent_scores[intent] = score
        
        if intent_scores:
            return max(intent_scores.items(), key=lambda x: x[1])[0]
        
        return 'unknown'

# =============================================================================
# ENHANCED CHATBOT ORCHESTRATOR
# =============================================================================

class EnhancedSchedulerChatbot:
    """
    Enhanced deterministic scheduler chatbot with comprehensive coverage
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.entity_extractor = EnhancedDeterministicEntityExtractor()
        self.intent_classifier = EnhancedDeterministicIntentClassifier()
        self.expert_system = EnhancedSchedulerExpertSystem(db)
        self.conversation_context = {}
    
    def process_question(self, question: str) -> Dict[str, Any]:
        """
        Process user question and return deterministic response
        """
        try:
            # Extract entities
            entities = self.entity_extractor.extract_entities(question)
            
            # Classify intent
            intent = self.intent_classifier.classify_intent(question)
            
            # Update context
            self._update_context(question, intent, entities)
            
            # Prepare fact for expert system
            fact_data = {'intent': intent, **entities}
            
            # Reset expert system
            self.expert_system.reset()
            
            # Set context in expert system
            self.expert_system.set_context(self.conversation_context)
            
            # Declare facts and run
            self.expert_system.declare(UserQuery(**fact_data))
            self.expert_system.run()
            
            # Prepare response
            response = {
                "answer": self.expert_system.response,
                "intent": intent,
                "entities": entities,
                "rule_fired": self.expert_system.rule_fired,
                "relevant_data": self.expert_system.relevant_data,
                "reasoning": self._generate_reasoning_summary(intent, entities, self.expert_system.rule_fired)
            }
            
            return response
        except Exception as e:
            # Return error response if anything fails
            return {
                "answer": f"🤖 I encountered an error while processing your question: {str(e)}\n\nPlease try again with a different question or check if the data exists in the system.",
                "intent": "error",
                "entities": {},
                "rule_fired": "error_handler",
                "relevant_data": {"error": str(e)},
                "reasoning": f"Error processing question: {str(e)}"
            }
    
    def _update_context(self, question: str, intent: str, entities: Dict):
        """Update conversation context for follow-up questions"""
        # Store last question and entities
        self.conversation_context['last_question'] = question
        self.conversation_context['last_intent'] = intent
        self.conversation_context['last_entities'] = entities
        
        # Update context based on current entities
        for key, value in entities.items():
            if value:
                self.conversation_context[key] = value
    
    def _generate_reasoning_summary(self, intent: str, entities: Dict, rule_fired: str) -> str:
        """Generate explainable reasoning summary"""
        reasoning = f"**Reasoning Process:**\n\n"
        reasoning += f"• **Detected Intent:** {intent}\n"
        
        if entities:
            reasoning += "• **Extracted Entities:**\n"
            for key, value in entities.items():
                reasoning += f"  - {key}: {value}\n"
        
        reasoning += f"• **Rule Applied:** {rule_fired}\n"
        reasoning += f"• **Data Sources:** Schedule database, Teacher records, Room assignments\n"
        reasoning += f"• **Logic:** Deterministic rule-based inference using Experta engine\n"
        
        return reasoning

# =============================================================================
# CHATBOT SERVICE WRAPPER (for main.py compatibility)
# =============================================================================

class ChatbotService:
    """Wrapper class for EnhancedSchedulerChatbot to maintain API compatibility"""
    
    def __init__(self, db: Session):
        self.chatbot = EnhancedSchedulerChatbot(db)
    
    def process_query(self, query) -> Dict[str, Any]:
        """Process chatbot query - compatible with main.py expectations"""
        response = self.chatbot.process_question(query.question)
        
        # Transform response to match expected schema
        return {
            "answer": response["answer"],
            "intent": response["intent"],
            "entities": response["entities"],
            "reasoning": response["reasoning"],
            "relevant_data": response["relevant_data"]
        }