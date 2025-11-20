import React, { useState, useRef, useEffect, useMemo, useCallback } from 'react';
import ApiClient from '../utils/apiClient';
import './Scheduler.css';

const Scheduler = () => {
  const [appState, setAppState] = useState({
    gradeLevels: [],
    strands: [],
    semesters: [],
    selectedLevelId: '',
    selectedStrandId: '',
    selectedSemesterId: '',
    selectedSection: null,
    sections: [],
    subjects: [],
    teachers: [],
    schedule: {},
    zoom: 1,
    showModal: false,
    showConflictModal: false,
    selectedSubject: null,
    dragConflictData: null,
    loading: false,
    error: null,
    schedulingProgress: {},
    activeAcademicYear: null,
    apiStatus: 'connecting',
    sectionSemesterInfo: {},
    teacherLoads: {},
    conflictPreview: null,
    subjectProgress: {},
    dragPreview: null,
    qualityMetrics: {},
    lastSubmissionTime: 0,
    pendingOperations: new Set(),
    apiCache: {},
    dragOverCell: null,
    subjectTeachers: {}
  });

  const updateAppState = (updates) => {
    setAppState(prev => ({ ...prev, ...updates }));
  };

  const {
    gradeLevels, strands, semesters, selectedLevelId, selectedStrandId, selectedSemesterId,
    selectedSection, sections, subjects, teachers, schedule, zoom, showModal, showConflictModal,
    selectedSubject, dragConflictData, loading, error, schedulingProgress, activeAcademicYear,
    apiStatus, sectionSemesterInfo, teacherLoads, conflictPreview, subjectProgress, dragPreview,
    qualityMetrics, lastSubmissionTime, pendingOperations, apiCache, dragOverCell, subjectTeachers
  } = appState;

  const timeGridRef = useRef(null);
  const dragPreviewRef = useRef(null);
  const teacherSelectRef = useRef(null);
  const durationSelectRef = useRef(null);

  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
  const timeSlots = useMemo(() => {
    const slots = [];
    for (let hour = 7; hour <= 17; hour++) {
      for (let minute = 0; minute < 60; minute += 30) {
        if (hour === 17 && minute > 0) break;
        const timeString = `${hour.toString().padStart(2, '0')}:${minute.toString().padStart(2, '0')}`;
        slots.push({
          time: timeString,
          hour,
          minute,
          display: `${hour > 12 ? hour - 12 : hour}:${minute.toString().padStart(2, '0')} ${hour >= 12 ? 'PM' : 'AM'}`
        });
      }
    }
    return slots;
  }, []);

  const formatDuration = useCallback((duration) => {
    if (duration === 1) return '1 hr';
    if (duration === 1.5) return '1.5 hrs';
    if (duration === 2) return '2 hrs';
    if (duration === 2.5) return '2.5 hrs';
    if (duration === 3) return '3 hrs';
    return `${duration} hrs`;
  }, []);

  const calculateEndTime = useCallback((startTime, duration) => {
    const [hours, minutes] = startTime.split(':').map(Number);
    const totalMinutes = hours * 60 + minutes + (duration * 60);
    const endHours = Math.floor(totalMinutes / 60);
    const endMinutes = totalMinutes % 60;
    return `${endHours.toString().padStart(2, '0')}:${endMinutes.toString().padStart(2, '0')}:00`;
  }, []);

  const generateSubjectColor = useCallback((subjectId) => {
    const colors = [
      '#6366f1', '#8b5cf6', '#06b6d4', '#a855f7', '#3b82f6',
      '#22d3ee', '#10b981', '#f59e0b', '#ef4444', '#84cc16',
      '#ec4899', '#14b8a6', '#f97316', '#8b5cf6', '#06b6d4'
    ];
    return colors[subjectId % colors.length];
  }, []);

  const getConflictColor = useCallback((severity) => {
    switch (severity) {
      case 'HIGH': return '#ef4444';
      case 'MEDIUM': return '#f59e0b';
      case 'LOW': return '#84cc16';
      default: return '#6b7280';
    }
  }, []);

  const getTeacherLoadColor = useCallback((utilization) => {
    if (utilization >= 100) return '#ef4444';
    if (utilization >= 80) return '#f59e0b';
    if (utilization >= 60) return '#84cc16';
    return '#10b981';
  }, []);

  const isSHSLevel = useCallback((levelId) => {
    const level = gradeLevels.find(l => l.id === levelId);
    return level ? level.has_semesters : false;
  }, [gradeLevels]);

  const getDragTarget = useCallback((element) => {
    return element.closest('.scheduler-time-slot');
  }, []);

  const getSubjectLoad = useCallback((subject) => {
    return subject.load || subject.load_units || subject.units || 0;
  }, []);

  const checkTeacherCompatibility = useCallback((teacher, subject) => {
    if (!teacher || !subject) return 'unknown';
    
    const specializationMatch = teacher.specialization?.name && 
                               subject.name?.toLowerCase().includes(teacher.specialization.name.toLowerCase());
    
    const coreSubjectMatch = teacher.specialization_id && subject.core_subject_id && 
                            teacher.specialization_id === subject.core_subject_id;
    
    if (coreSubjectMatch || specializationMatch) {
      return 'specialist';
    } else {
      return 'general';
    }
  }, []);

  const getCompatibilityScore = useCallback((compatibility) => {
    switch (compatibility) {
      case 'specialist': return 3;
      case 'general': return 1;
      default: return 0;
    }
  }, []);

  const getTeacherLoadInfo = useCallback((teacherId) => {
    return teacherLoads[teacherId] || null;
  }, [teacherLoads]);

  const checkTeacherAvailability = useCallback((teacher, day, timeSlot, duration) => {
    const isFullTimeTeacher = teacher?.isFullTime || 
                           !teacher?.availability || 
                           teacher.availability.length === 0;

    if (isFullTimeTeacher) {
      return { 
        available: true, 
        reason: 'Full-time teacher (available all working hours)',
        isFullTime: true
      };
    }

    const dayAvailability = teacher.availability.find(avail => 
      avail.day.toLowerCase() === day.toLowerCase()
    );
    
    if (!dayAvailability) {
      return { 
        available: false, 
        reason: 'Part-time teacher has no availability set for this day',
        isFullTime: false
      };
    }

    const slotStart = timeSlot;
    const slotEnd = calculateEndTime(timeSlot, duration);
    
    const isAvailable = slotStart >= dayAvailability.time_start?.slice(0, 5) && 
                     slotEnd <= dayAvailability.time_end?.slice(0, 5);

    return { 
      available: isAvailable,
      reason: isAvailable ? 'Available within scheduled hours' : 'Outside available hours',
      isFullTime: false
    };
  }, [calculateEndTime]);

  const getAvailableTeachers = useCallback((subject, day = null, timeSlot = null, duration = 1) => {
    if (!teachers || !teachers.length || !subject) return [];
    
    return teachers.map(teacher => {
      const compatibility = checkTeacherCompatibility(teacher, subject);
      const loadInfo = getTeacherLoadInfo(teacher.id);
      
      let available = true;
      let availabilityReason = 'Available';
      let requiresAvailabilityCheck = false;

      if (day && timeSlot) {
        if (teacher.isFullTime) {
          available = true;
          availabilityReason = 'Full-time teacher (all hours)';
          requiresAvailabilityCheck = false;
        } else {
          const availabilityCheck = checkTeacherAvailability(teacher, day, timeSlot, duration);
          available = availabilityCheck.available;
          availabilityReason = availabilityCheck.reason;
          requiresAvailabilityCheck = true;
        }
      }
      
      return {
        ...teacher,
        loadInfo,
        compatibility,
        compatibilityScore: getCompatibilityScore(compatibility),
        isSpecialist: compatibility === 'specialist',
        loadColor: loadInfo ? getTeacherLoadColor(loadInfo.utilization_percentage) : '#10b981',
        isOverloaded: loadInfo?.is_overloaded || false,
        isAvailable: available,
        availabilityReason: availabilityReason,
        requiresAvailabilityCheck: requiresAvailabilityCheck,
        isFullTime: teacher.isFullTime
      };
    })
    .filter(teacher => !teacher.isOverloaded && teacher.isAvailable)
    .sort((a, b) => {
      if (a.compatibilityScore !== b.compatibilityScore) {
        return b.compatibilityScore - a.compatibilityScore;
      }
      const aLoad = a.loadInfo?.utilization_percentage || 0;
      const bLoad = b.loadInfo?.utilization_percentage || 0;
      return aLoad - bLoad;
    });
  }, [teachers, checkTeacherCompatibility, getCompatibilityScore, getTeacherLoadColor, checkTeacherAvailability, getTeacherLoadInfo]);

  const TeacherCompatibilityBadge = useCallback(({ compatibility, showText = false }) => {
    const getBadgeConfig = () => {
      switch (compatibility) {
        case 'specialist':
          return { 
            label: 'Specialist', 
            color: 'rgba(16, 185, 129, 0.2)', 
            borderColor: '#10b981',
            icon: '⭐',
            textColor: '#10b981'
          };
        case 'general':
          return { 
            label: 'General', 
            color: 'rgba(107, 114, 128, 0.2)', 
            borderColor: '#6b7280',
            icon: '↷',
            textColor: '#6b7280'
          };
        default:
          return { 
            label: 'Unknown', 
            color: 'rgba(156, 163, 175, 0.2)', 
            borderColor: '#9ca3af',
            icon: '?',
            textColor: '#9ca3af'
          };
      }
    };
    
    const config = getBadgeConfig();
    
    return (
      <span 
        className="teacher-compatibility-badge"
        style={{ 
          backgroundColor: config.color,
          border: `1px solid ${config.borderColor}`,
          color: config.textColor
        }}
      >
        {config.icon}
        {showText && ` ${config.label}`}
      </span>
    );
  }, []);

  const cachedApiCall = useCallback(async (key, apiCall, ttl = 30000) => {
    if (apiCache[key] && Date.now() - apiCache[key].timestamp < ttl) {
      return apiCache[key].data;
    }
    const result = await apiCall();
    updateAppState({
      apiCache: { ...apiCache, [key]: { data: result, timestamp: Date.now() } }
    });
    return result;
  }, [apiCache]);

  const findExistingTeacherForSubject = useCallback((subjectId) => {
    if (!selectedSection || !schedule[selectedSection.id]) return null;
    
    let existingTeacher = null;
    
    days.forEach(day => {
      timeSlots.forEach(slot => {
        const subject = schedule[selectedSection.id][day][slot.time];
        if (subject && subject.id === subjectId && subject.teacherId) {
          existingTeacher = {
            id: subject.teacherId,
            name: subject.teacher
          };
        }
      });
    });
    
    return existingTeacher;
  }, [selectedSection, schedule, days, timeSlots]);

  const renderTeacherDropdown = useCallback((subject, assignedTeacher = null, day = null, timeSlot = null) => {
    const availableTeachers = getAvailableTeachers(subject, day, timeSlot, 1);
    
    const shouldLockTeacher = assignedTeacher !== null;
    
    return (
      <div className="scheduler-form-group">
        <label>Assign Teacher:</label>
        {shouldLockTeacher ? (
          <div className="scheduler-teacher-locked-display">
            <strong>{assignedTeacher.name}</strong>
            <span className="scheduler-teacher-locked-badge">🔒 Locked</span>
          </div>
        ) : (
          <select 
            ref={teacherSelectRef}
            className="scheduler-glass-select"
            defaultValue=""
          >
            <option value="">Select a teacher...</option>
            {availableTeachers.map(teacher => {
              const compatibilityIcon = teacher.compatibility === 'specialist' ? '⭐' : '↷';
              const compatibilityText = teacher.compatibility === 'specialist' ? 'Specialist' : 'General';
              
              return (
                <option key={teacher.id} value={teacher.id}>
                  {teacher.name} {compatibilityIcon} {compatibilityText}
                  {teacher.loadInfo && ` • ${teacher.loadInfo.utilization_percentage}% load`}
                  {teacher.isFullTime && ` • Full-time`}
                </option>
              );
            })}
          </select>
        )}
        
        {shouldLockTeacher && (
          <div className="scheduler-teacher-locked-notice">
            <small>
              ✅ This subject is already assigned to <strong>{assignedTeacher.name}</strong>. 
              Teacher assignment is locked to maintain consistency.
            </small>
          </div>
        )}
        
        <div className="compatibility-legend">
          <div className="legend-title">Teacher Compatibility:</div>
          <div className="legend-items">
            <div className="legend-item">
              <TeacherCompatibilityBadge compatibility="specialist" showText={true} />
              <span>Subject specialist (best match)</span>
            </div>
            <div className="legend-item">
              <TeacherCompatibilityBadge compatibility="general" showText={true} />
              <span>General assignment</span>
            </div>
          </div>
        </div>
      </div>
    );
  }, [getAvailableTeachers, TeacherCompatibilityBadge]);

  const calculateActualProgress = useCallback((progressInfo) => {
    if (!progressInfo) return 0;
    const progress = progressInfo.progress_percentage || 0;
    return Math.min(100, Math.max(0, progress));
  }, []);

  const getScheduledHours = useCallback((progressInfo) => {
    if (!progressInfo) return 0;
    return progressInfo.scheduled_hours || 0;
  }, []);

  const getRequiredHours = useCallback((subject, progressInfo) => {
    if (progressInfo?.required_hours) {
      return progressInfo.required_hours;
    }
    return getSubjectLoad(subject);
  }, [getSubjectLoad]);

  const getSessionCount = useCallback((progressInfo) => {
    if (!progressInfo) return 0;
    return progressInfo.sessions_count || 0;
  }, []);

  const getMissingHours = useCallback((progressInfo) => {
    if (!progressInfo) return 0;
    return progressInfo.missing_hours || 0;
  }, []);

  const calculateDurationHours = useCallback((startTime, endTime) => {
    const start = new Date(`2000-01-01T${startTime}`);
    const end = new Date(`2000-01-01T${endTime}`);
    return (end - start) / (1000 * 60 * 60);
  }, []);


  const initializeEmptySchedule = useCallback(() => {
    const emptySchedule = {};
    days.forEach(day => {
      emptySchedule[day] = {};
      timeSlots.forEach(slot => {
        emptySchedule[day][slot.time] = null;
      });
    });
    return emptySchedule;
  }, [days, timeSlots]);

const convertBackendToFrontendSchedule = useCallback((backendSchedules) => {
  const frontendSchedule = initializeEmptySchedule();
  const processedSchedules = new Set();
  const occupiedSlots = new Set();
  
  const validSchedules = [];
  backendSchedules.forEach(schedule => {
    if (processedSchedules.has(schedule.id)) {
      return;
    }
    processedSchedules.add(schedule.id);
    validSchedules.push(schedule);
  });
  
  validSchedules.forEach(schedule => {
    const day = schedule.day;
    const startTime = schedule.time_start.slice(0, 5);
    const duration = calculateDurationHours(schedule.time_start, schedule.time_end);
    const span = Math.round(duration * 2); // Convert hours to 30-minute slots
    const startIndex = timeSlots.findIndex(slot => slot.time === startTime);
    
    if (startIndex === -1) {
      return;
    }
    
    let canPlace = true;
    const requiredSlots = [];
    
    // Check if all required time slots are available
    for (let i = startIndex; i < startIndex + span && i < timeSlots.length; i++) {
      const slotTime = timeSlots[i].time;
      const slotKey = `${day}-${slotTime}`;
      requiredSlots.push(slotKey);
      
      if (occupiedSlots.has(slotKey)) {
        canPlace = false;
        break;
      }
    }
    
    if (canPlace) {
      // Mark all required slots as occupied
      requiredSlots.forEach(slotKey => {
        occupiedSlots.add(slotKey);
      });
      
      const subjectData = {
        id: schedule.subject.id,
        backendId: schedule.id,
        name: schedule.subject.name,
        color: generateSubjectColor(schedule.subject.id),
        teacher: schedule.teacher.name,
        teacherId: schedule.teacher.id,
        duration: duration,
        durationDisplay: formatDuration(duration),
        startTime: startTime,
        span: span, // This now properly represents the number of 30-minute slots
        instanceId: `backend-${schedule.id}`,
        day: day
      };
      
      // Only place the subject in the start time slot
      frontendSchedule[day][startTime] = subjectData;
      
      // Mark subsequent slots as occupied but don't place subjects there
      for (let i = startIndex + 1; i < startIndex + span && i < timeSlots.length; i++) {
        const slotTime = timeSlots[i].time;
        frontendSchedule[day][slotTime] = { 
          ...subjectData, 
          // Mark as continuation slot (not the start)
          isContinuation: true 
        };
      }
    }
  });
  
  return frontendSchedule;
}, [initializeEmptySchedule, calculateDurationHours, timeSlots, generateSubjectColor, formatDuration]);

  const updateLocalScheduleSafely = useCallback((backendSchedule) => {
    if (!selectedSection) return;
    
    const currentSchedule = schedule[selectedSection.id] || initializeEmptySchedule();
    const updatedSchedule = initializeEmptySchedule();
    
    days.forEach(day => {
      timeSlots.forEach(slot => {
        const existing = currentSchedule[day][slot.time];
        if (existing && existing.backendId !== backendSchedule.id) {
          updatedSchedule[day][slot.time] = existing;
        }
      });
    });
    
    const newSchedule = convertBackendToFrontendSchedule([backendSchedule]);
    days.forEach(day => {
      timeSlots.forEach(slot => {
        if (newSchedule[day][slot.time]) {
          updatedSchedule[day][slot.time] = newSchedule[day][slot.time];
        }
      });
    });
    
    updateAppState({
      schedule: { ...schedule, [selectedSection.id]: updatedSchedule }
    });
  }, [schedule, selectedSection, convertBackendToFrontendSchedule, initializeEmptySchedule, days, timeSlots]);

  const checkForExistingSchedule = useCallback((sectionId, day, timeSlot, duration, subjectId) => {
    const sectionSchedule = schedule[sectionId];
    if (!sectionSchedule) return false;
    
    const startIndex = timeSlots.findIndex(slot => slot.time === timeSlot);
    if (startIndex === -1) return false;
    
    const span = Math.round(duration * 2);
    
    for (let i = startIndex; i < startIndex + span && i < timeSlots.length; i++) {
      const slotTime = timeSlots[i].time;
      const existingSubject = sectionSchedule[day]?.[slotTime];
      
      if (existingSubject) {
        return true;
      }
    }
    
    return false;
  }, [schedule, timeSlots]);

  // =============================================================================
  // FRONTEND PROGRESS CALCULATION - REPLACING BACKEND TRACKER
  // =============================================================================

  const calculateFrontendProgress = useCallback((sectionId, subjects) => {
    if (!sectionId || !schedule[sectionId]) {
      return {};
    }

    const sectionSchedule = schedule[sectionId];
    const progressData = {};

    subjects.forEach(subject => {
      // Find all scheduled sessions for this subject
      const subjectSessions = [];
      let totalScheduledHours = 0;

      days.forEach(day => {
        timeSlots.forEach(slot => {
          const scheduledSubject = sectionSchedule[day]?.[slot.time];
          if (scheduledSubject && scheduledSubject.id === subject.id) {
            // Only count the start time of each session (avoid double-counting spans)
            if (scheduledSubject.startTime === slot.time) {
              subjectSessions.push({
                day: day,
                time_start: scheduledSubject.startTime,
                time_end: calculateEndTime(scheduledSubject.startTime, scheduledSubject.duration),
                duration: scheduledSubject.duration,
                teacher: scheduledSubject.teacher
              });
              totalScheduledHours += scheduledSubject.duration;
            }
          }
        });
      });

      const requiredHours = getSubjectLoad(subject);
      const progressPercentage = requiredHours > 0 ? Math.min(100, (totalScheduledHours / requiredHours) * 100) : 0;
      const missingHours = Math.max(0, requiredHours - totalScheduledHours);
      const isComplete = totalScheduledHours >= requiredHours;

      progressData[subject.id] = {
        subject_id: subject.id,
        subject_name: subject.name,
        required_hours: requiredHours,
        scheduled_hours: totalScheduledHours,
        progress_percentage: progressPercentage,
        is_complete: isComplete,
        missing_hours: missingHours,
        sessions_count: subjectSessions.length,
        sessions: subjectSessions,
        // Generate suggestions based on missing hours
        suggested_sessions: generateSessionSuggestions(subject, totalScheduledHours, requiredHours)
      };
    });

    console.log('🎯 Frontend Progress Calculation:', progressData);
    return progressData;
  }, [schedule, days, timeSlots, calculateEndTime, getSubjectLoad]);

  const generateSessionSuggestions = useCallback((subject, scheduledHours, requiredHours) => {
    const missingHours = requiredHours - scheduledHours;
    const suggestions = [];

    if (missingHours <= 0) return suggestions;

    // Pattern 1: Balanced distribution (MWF)
    if (missingHours >= 1.5) {
      const sessionCount = 3;
      const sessionDuration = missingHours / sessionCount;
      if (sessionDuration >= 0.5 && sessionDuration <= 2) {
        suggestions.push({
          pattern: "MWF",
          session_count: sessionCount,
          session_duration: Math.round(sessionDuration * 60),
          total_hours: missingHours,
          confidence_score: 0.8,
          reason: "Balanced distribution across week"
        });
      }
    }

    // Pattern 2: Concentrated (TTh)
    if (missingHours >= 1.0) {
      const sessionCount = 2;
      const sessionDuration = missingHours / sessionCount;
      if (sessionDuration >= 0.5 && sessionDuration <= 2) {
        suggestions.push({
          pattern: "TTh",
          session_count: sessionCount,
          session_duration: Math.round(sessionDuration * 60),
          total_hours: missingHours,
          confidence_score: 0.7,
          reason: "Concentrated sessions for deeper focus"
        });
      }
    }

    return suggestions;
  }, []);

  const getSubjectProgressInfo = useCallback((subjectId) => {
    if (!selectedSection) return null;
    
    // Use frontend calculation instead of backend
    const sectionSubjects = subjects.filter(subject => {
      if (isSHSLevel(selectedLevelId) && selectedSemesterId) {
        return subject.semester_id === selectedSemesterId;
      }
      return true;
    });
    
    const frontendProgress = calculateFrontendProgress(selectedSection.id, sectionSubjects);
    return frontendProgress[subjectId] || null;
  }, [selectedSection, subjects, selectedLevelId, selectedSemesterId, isSHSLevel, calculateFrontendProgress]);

  const refreshFrontendProgress = useCallback(() => {
    if (selectedSection) {
      console.log('🔄 Refreshing frontend progress calculation');
      // The progress is now calculated automatically in the memo
      // We just need to force a re-render if needed
    }
  }, [selectedSection]);

  // =============================================================================
  // SUBJECT PROGRESS DATA - USING FRONTEND CALCULATION
  // =============================================================================

  const subjectProgressData = useMemo(() => {
    if (!selectedSection) return [];

    // Get subjects that belong to this specific section with proper filtering
    const sectionSubjects = subjects.filter(subject => {
      if (isSHSLevel(selectedLevelId) && selectedSemesterId) {
        return subject.semester_id === selectedSemesterId;
      }
      return true;
    });

    // Use frontend calculation instead of backend
    const frontendProgress = calculateFrontendProgress(selectedSection.id, sectionSubjects);

    return sectionSubjects.map(subject => {
      const progressInfo = frontendProgress[subject.id] || {
        subject_id: subject.id,
        subject_name: subject.name,
        scheduled_hours: 0,
        required_hours: getSubjectLoad(subject),
        progress_percentage: 0,
        sessions_count: 0,
        missing_hours: getSubjectLoad(subject),
        is_complete: false,
        sessions: []
      };

      return {
        ...subject,
        progressInfo,
        requiredHours: progressInfo.required_hours,
        scheduledHours: progressInfo.scheduled_hours,
        sessionCount: progressInfo.sessions_count,
        missingHours: progressInfo.missing_hours,
        actualProgress: progressInfo.progress_percentage,
        subjectLoad: getSubjectLoad(subject),
        isComplete: progressInfo.is_complete
      };
    });
  }, [subjects, selectedSection, selectedLevelId, selectedSemesterId, isSHSLevel, calculateFrontendProgress, getSubjectLoad]);

  const initializeData = useCallback(async () => {
    try {
      updateAppState({ loading: true, apiStatus: 'connecting', error: null });

      const healthCheck = await ApiClient.healthCheck();
      if (!healthCheck.ok) {
        throw new Error('Backend server is not responding');
      }
      updateAppState({ apiStatus: 'connected' });

      const [
        academicYearRes, 
        teachersRes, 
        levelsRes, 
        strandsRes, 
        semestersRes
      ] = await Promise.all([
        ApiClient.getActiveAcademicYear(),
        ApiClient.getTeachers(),
        ApiClient.getLevels(),
        ApiClient.getStrands(),
        ApiClient.getSemesters()
      ]);

      const updates = {};
      if (academicYearRes.ok) updates.activeAcademicYear = academicYearRes.data;
      if (teachersRes.ok) updates.teachers = teachersRes.data;
      if (levelsRes.ok) updates.gradeLevels = levelsRes.data;
      if (strandsRes.ok) updates.strands = strandsRes.data;
      if (semestersRes.ok) {
        updates.semesters = semestersRes.data;
        if (semestersRes.data.length > 0) {
          updates.selectedSemesterId = semestersRes.data[0].id;
        }
      }

      updateAppState(updates);

    } catch (error) {
      console.error('Failed to initialize data:', error);
      updateAppState({
        error: { type: 'error', message: error.message },
        apiStatus: 'error'
      });
    } finally {
      updateAppState({ loading: false });
    }
  }, []);

  const loadTeacherData = useCallback(async () => {
    try {
      const cacheKey = `teachers-full-${activeAcademicYear?.id}`;
      const response = await cachedApiCall(cacheKey, async () => {
        const teachersRes = await ApiClient.getTeachers();
        if (!teachersRes.ok) return [];
        
        const teachersWithAvailability = await Promise.all(
          teachersRes.data.map(async (teacher) => {
            try {
              const availabilityRes = await ApiClient.getTeacherAvailability(teacher.id);
              const hasSpecificAvailability = availabilityRes.ok && 
                                           availabilityRes.data && 
                                           availabilityRes.data.length > 0;
              
              const isFullTime = !hasSpecificAvailability;
              
              return {
                ...teacher,
                availability: availabilityRes.ok ? availabilityRes.data : [],
                isFullTime: isFullTime,
                teacherType: isFullTime ? 'FULL_TIME' : 'PART_TIME'
              };
            } catch (error) {
              return { 
                ...teacher, 
                availability: [], 
                isFullTime: true,
                teacherType: 'FULL_TIME'
              };
            }
          })
        );
        
        return teachersWithAvailability;
      });
      
      updateAppState({ teachers: response });
    } catch (error) {
      console.error('Failed to load teacher data:', error);
    }
  }, [activeAcademicYear, cachedApiCall]);

  const loadTeacherLoads = useCallback(async (teachersToLoad) => {
    try {
      const cacheKey = `teacherLoads-${activeAcademicYear?.id}`;
      const cachedData = await cachedApiCall(cacheKey, async () => {
        const loadPromises = teachersToLoad.map(teacher => 
          ApiClient.getTeacherLoadBreakdown(teacher.id, activeAcademicYear?.id)
        );
        
        const results = await Promise.all(loadPromises);
        const loads = {};
        
        results.forEach((result, index) => {
          if (result.ok) {
            loads[teachersToLoad[index].id] = result.data;
          }
        });
        
        return loads;
      });
      
      updateAppState({ teacherLoads: cachedData });
    } catch (error) {
      console.error('Failed to load teacher loads:', error);
    }
  }, [activeAcademicYear, cachedApiCall]);

  const fetchSubjects = useCallback(async () => {
    if (!selectedLevelId) return;

    try {
      const params = { level_id: selectedLevelId };
      
      if (isSHSLevel(selectedLevelId) && selectedStrandId) {
        params.strand_id = selectedStrandId;
      }
      
      if (isSHSLevel(selectedLevelId) && selectedSemesterId) {
        params.semester_id = selectedSemesterId;
      }

      const cacheKey = `subjects-${JSON.stringify(params)}`;
      const response = await cachedApiCall(cacheKey, () => ApiClient.getSubjects(params));
      
      if (response.ok) {
        const configuredSubjects = response.data.map(subject => ({
          ...subject,
          color: generateSubjectColor(subject.id),
          instanceId: `subject-${subject.id}`,
          assignedTeacher: null,
          sessionDuration: null,
          remainingUnits: getSubjectLoad(subject),
          scheduledSessions: 0,
          isConfigured: false
        }));
        updateAppState({ subjects: configuredSubjects });
      }
    } catch (error) {
      console.error('Failed to fetch subjects:', error);
    }
  }, [selectedLevelId, selectedStrandId, selectedSemesterId, isSHSLevel, cachedApiCall, generateSubjectColor, getSubjectLoad]);

  const fetchSectionsByLevel = useCallback(async () => {
    try {
      updateAppState({ loading: true });
      const params = { level_id: selectedLevelId };
      
      if (isSHSLevel(selectedLevelId) && selectedStrandId) {
        params.strand_id = selectedStrandId;
      }

      const cacheKey = `sections-${JSON.stringify(params)}`;
      const response = await cachedApiCall(cacheKey, () => ApiClient.getSections(params));
      
      if (response.ok) {
        const sectionUpdates = { sections: response.data };
        
        const semesterInfoPromises = response.data.map(section =>
          ApiClient.getSectionSemesterInfo(section.id)
        );
        
        const semesterResults = await Promise.all(semesterInfoPromises);
        const semesterInfo = {};
        semesterResults.forEach((result, index) => {
          if (result.ok) {
            semesterInfo[response.data[index].id] = result.data;
          }
        });
        sectionUpdates.sectionSemesterInfo = semesterInfo;
        
        updateAppState(sectionUpdates);
      } else {
        throw new Error('Failed to load sections');
      }
    } catch (error) {
      console.error('Failed to fetch sections:', error);
      updateAppState({
        error: { type: 'error', message: error.message }
      });
    } finally {
      updateAppState({ loading: false });
    }
  }, [selectedLevelId, selectedStrandId, isSHSLevel, cachedApiCall]);

  const loadSectionData = useCallback(async (section) => {
    try {
      updateAppState({ loading: true, selectedSection: section });
      
      const scheduleResponse = await (sectionSemesterInfo[section.id]?.is_shs && selectedSemesterId 
        ? ApiClient.getSchedulesSemesterAware({
            section_id: section.id,
            semester_id: selectedSemesterId
          })
        : ApiClient.getSchedules({
            section_id: section.id,
            academic_year_id: activeAcademicYear?.id
          }));

      const updates = {};
      
      if (scheduleResponse.ok && Array.isArray(scheduleResponse.data)) {
        const uniqueSchedules = scheduleResponse.data.filter((schedule, index, self) =>
          index === self.findIndex(s => s.id === schedule.id)
        );
        
        const backendSchedule = convertBackendToFrontendSchedule(uniqueSchedules);
        updates.schedule = { ...schedule, [section.id]: backendSchedule };
      } else {
        updates.schedule = { ...schedule, [section.id]: initializeEmptySchedule() };
      }

      updateAppState(updates);

      await Promise.all([
        loadTeacherData(),
        loadTeacherLoads(teachers)
      ]);

      // Progress is now calculated automatically from frontend data
      refreshFrontendProgress();

    } catch (error) {
      console.error('Failed to load section data:', error);
      updateAppState({
        error: { type: 'error', message: 'Failed to load schedule data' },
        schedule: { ...schedule, [section.id]: initializeEmptySchedule() }
      });
    } finally {
      updateAppState({ loading: false });
    }
  }, [selectedSemesterId, activeAcademicYear, sectionSemesterInfo, schedule, teachers, convertBackendToFrontendSchedule, initializeEmptySchedule, loadTeacherData, loadTeacherLoads, refreshFrontendProgress]);

  const handleLevelChange = useCallback((e) => {
    const levelId = e.target.value ? parseInt(e.target.value) : '';
    updateAppState({
      selectedLevelId: levelId,
      selectedStrandId: '',
      selectedSection: null,
      schedule: {},
      schedulingProgress: {},
      subjectProgress: {}
    });
  }, []);

  const handleStrandChange = useCallback((e) => {
    const strandId = e.target.value ? parseInt(e.target.value) : '';
    updateAppState({
      selectedStrandId: strandId,
      selectedSection: null,
      schedule: {},
      schedulingProgress: {},
      subjectProgress: {}
    });
  }, []);

  const handleSemesterChange = useCallback((e) => {
    const semesterId = e.target.value ? parseInt(e.target.value) : '';
    updateAppState({ selectedSemesterId: semesterId });
    
    if (selectedLevelId && isSHSLevel(selectedLevelId)) {
      fetchSubjects();
      if (selectedSection) {
        loadSectionData(selectedSection);
      }
    }
  }, [selectedLevelId, selectedSection, isSHSLevel, fetchSubjects, loadSectionData]);

  const handleSectionSelect = useCallback((section) => {
    loadSectionData(section);
  }, [loadSectionData]);

const handleDragStart = useCallback((e, subject, source, existingSubject = null) => {
  if (source === 'dock' && selectedSection && sectionSemesterInfo[selectedSection.id]?.is_shs) {
    if (subject.semester_id !== selectedSemesterId) {
      e.preventDefault();
      updateAppState({
        error: {
          type: 'error',
          message: `Subject "${subject.name}" is not available for the selected semester`
        }
      });
      return;
    }
  }
  
  let assignedTeacher = null;
  if (source === 'dock' && selectedSection && schedule[selectedSection.id]) {
    assignedTeacher = findExistingTeacherForSubject(subject.id);
  }
  
  const dragData = {
    type: source,
    subject: subject,
    existingSubject: existingSubject,
    sourceDay: e.target.closest('.scheduler-time-slot')?.dataset?.day,
    sourceTime: e.target.closest('.scheduler-time-slot')?.dataset?.time,
    assignedTeacher: assignedTeacher
  };
  
  e.dataTransfer.setData('text/plain', JSON.stringify(dragData));
  e.dataTransfer.effectAllowed = source === 'dock' ? 'copy' : 'move';
  e.target.classList.add('dragging');

  updateAppState({
    conflictPreview: null,
    dragPreview: { 
      subject: source === 'dock' ? subject : existingSubject, 
      type: source === 'dock' ? 'new' : 'move', 
      span: source === 'dock' ? 2 : (existingSubject?.span || 2) 
    }
  });
}, [selectedSection, sectionSemesterInfo, selectedSemesterId, schedule, findExistingTeacherForSubject]);

const previewConflictForExistingSchedule = useCallback(async (subject, day, timeSlot) => {
  if (!selectedSection || !activeAcademicYear || !subject.backendId) return null;

  try {
    const updateData = {
      academic_year_id: activeAcademicYear.id,
      section_id: selectedSection.id,
      subject_id: subject.id,
      teacher_id: subject.teacherId,
      day: day,
      time_start: `${timeSlot}:00`,
      time_end: calculateEndTime(timeSlot, subject.duration)
    };

    // Add semester awareness for SHS
    if (sectionSemesterInfo[selectedSection.id]?.is_shs && selectedSemesterId) {
      updateData.semester_id = selectedSemesterId;
    }

    const previewResponse = await ApiClient.previewSchedule(updateData);
    
    if (previewResponse.ok) {
      return previewResponse.data;
    }
  } catch (error) {
    console.error('Conflict preview failed for existing schedule:', error);
  }
  
  return null;
}, [selectedSection, activeAcademicYear, calculateEndTime, sectionSemesterInfo, selectedSemesterId]);

const handleDragOver = useCallback(async (e) => {
  e.preventDefault();
  const timeSlotElement = getDragTarget(e.target);
  const day = timeSlotElement?.dataset?.day;
  const time = timeSlotElement?.dataset?.time;
  
  if (day && time) {
    updateAppState({ dragOverCell: { day, time } });

    const dragDataText = e.dataTransfer.getData('text/plain');
    if (!dragDataText) return;

    try {
      const data = JSON.parse(dragDataText);
      
      // ========== ADD SEMESTER VALIDATION HERE ==========
      // Check if dragging SHS subject to wrong semester
      if (data.type === 'dock' && sectionSemesterInfo[selectedSection.id]?.is_shs) {
        if (data.subject.semester_id !== selectedSemesterId) {
          updateAppState({ 
            conflictPreview: {
              has_conflicts: true,
              conflicts: [{ 
                type: 'semester_mismatch',
                severity: 'HIGH', 
                message: `Subject "${data.subject.name}" belongs to Semester ${data.subject.semester_id}, but current view is Semester ${selectedSemesterId}` 
              }]
            }
          });
          return;
        }
      }
      // ========== END SEMESTER VALIDATION ==========
      
      const isOccupied = checkForExistingSchedule(
        selectedSection.id, 
        day, 
        time, 
        data.type === 'dock' ? 1 : (data.existingSubject?.duration || 1),
        data.type === 'dock' ? data.subject.id : data.existingSubject?.id
      );
      
      if (isOccupied) {
        updateAppState({ 
          conflictPreview: {
            has_conflicts: true,
            conflicts: [{ 
              type: 'time_conflict',
              severity: 'HIGH', 
              message: 'Time slot already occupied' 
            }]
          }
        });
        return;
      }

      if (data.type === 'dock') {
        const teacherToUse = data.assignedTeacher || getAvailableTeachers(data.subject, day, time, 1)[0];
        
        if (!teacherToUse) {
          updateAppState({ 
            conflictPreview: {
              has_conflicts: true,
              conflicts: [{ 
                type: 'no_teacher',
                severity: 'HIGH', 
                message: 'No available teachers for this subject' 
              }]
            }
          });
          return;
        }
        
        const previewData = {
          academic_year_id: activeAcademicYear.id,
          section_id: selectedSection.id,
          subject_id: data.subject.id,
          teacher_id: teacherToUse.id,
          day: day,
          time_start: `${time}:00`,
          time_end: calculateEndTime(time, 1)
        };

        // Add semester awareness for SHS preview
        if (sectionSemesterInfo[selectedSection.id]?.is_shs && selectedSemesterId) {
          previewData.semester_id = selectedSemesterId;
        }
        
        const previewResponse = await ApiClient.previewSchedule(previewData);
        
        if (previewResponse.ok) {
          updateAppState({ conflictPreview: previewResponse.data });
        }
      } else if (data.type === 'timegrid' && data.existingSubject) {
        const validationData = {
          schedule_id: data.existingSubject.backendId,
          new_day: day,
          new_time_start: `${time}:00`,
          new_time_end: calculateEndTime(time, data.existingSubject.duration)
        };

        // Add semester awareness for SHS validation
        if (sectionSemesterInfo[selectedSection.id]?.is_shs && selectedSemesterId) {
          validationData.semester_id = selectedSemesterId;
        }
        
        try {
          const validationResponse = await ApiClient.validateDragOperation(validationData);
          
          if (validationResponse.ok) {
            if (validationResponse.data.valid) {
              updateAppState({ 
                conflictPreview: {
                  has_conflicts: false,
                  message: 'Move is valid',
                  conflicts: []
                }
              });
            } else {
              updateAppState({ 
                conflictPreview: {
                  has_conflicts: true,
                  conflicts: validationResponse.data.conflicts || [],
                  message: 'Drag operation has conflicts'
                }
              });
            }
          }
        } catch (apiError) {
          const conflictData = await previewConflictForExistingSchedule(data.existingSubject, day, time);
          if (conflictData) {
            updateAppState({ conflictPreview: conflictData });
          }
        }
      }
    } catch (error) {
      console.error('Conflict preview error:', error);
      updateAppState({ 
        conflictPreview: {
          has_conflicts: true,
          conflicts: [{ 
            type: 'system_error',
            severity: 'HIGH', 
            message: 'Error checking conflicts' 
          }]
        }
      });
    }
  }
}, [getDragTarget, selectedSection, activeAcademicYear, getAvailableTeachers, calculateEndTime, previewConflictForExistingSchedule, checkForExistingSchedule, sectionSemesterInfo, selectedSemesterId]);

  const handleDragLeave = useCallback((e) => {
    if (!e.currentTarget.contains(e.relatedTarget)) {
      updateAppState({ 
        dragOverCell: null,
        conflictPreview: null,
        dragPreview: null
      });
    }
  }, []);

  const handleDrop = useCallback(async (e, day, timeSlot) => {
    e.preventDefault();
    
    try {
      const dragDataText = e.dataTransfer.getData('text/plain');
      if (!dragDataText) return;
      
      const data = JSON.parse(dragDataText);
      
      if (data.type === 'dock') {
        const subject = subjects.find(s => s.id === data.subject.id);
        if (subject) {
          updateAppState({
            selectedSubject: {
              ...subject,
              day,
              timeSlot,
              instanceId: `instance-${Date.now()}`,
              needsConfiguration: true,
              conflictPreview: conflictPreview,
              assignedTeacher: data.assignedTeacher
            },
            showModal: true
          });
        }
      } else if (data.type === 'timegrid' && data.existingSubject) {
        const hasConflicts = conflictPreview?.has_conflicts;
        
        if (hasConflicts) {
          updateAppState({
            showConflictModal: true,
            dragConflictData: {
              subject: data.existingSubject,
              sourceDay: data.sourceDay,
              sourceTime: data.sourceTime,
              targetDay: day,
              targetTime: timeSlot,
              conflicts: conflictPreview.conflicts
            }
          });
        } else {
          await handleMoveSubjectWithValidation(
            data.existingSubject, 
            data.sourceDay, 
            data.sourceTime, 
            day, 
            timeSlot
          );
        }
      }
      
    } catch (error) {
      console.error('Drop error:', error);
      updateAppState({
        error: { type: 'error', message: 'Failed to process drop operation' }
      });
    }
    
    updateAppState({ 
      dragOverCell: null,
      conflictPreview: null,
      dragPreview: null
    });
    
    document.querySelectorAll('.dragging').forEach(el => {
      el.classList.remove('dragging');
    });
  }, [subjects, conflictPreview]);

  const handleDragEnd = useCallback((e) => {
    e.target.classList.remove('dragging');
    updateAppState({ 
      dragOverCell: null,
      conflictPreview: null,
      dragPreview: null
    });
  }, []);

  const updateLocalScheduleAfterMove = useCallback((subject, sourceDay, sourceTime, newDay, newTimeSlot) => {
    const sectionSchedule = JSON.parse(JSON.stringify(schedule[selectedSection.id] || initializeEmptySchedule()));
    
    const sourceStartIndex = timeSlots.findIndex(slot => slot.time === sourceTime);
    if (sourceStartIndex !== -1) {
      for (let i = sourceStartIndex; i < sourceStartIndex + subject.span && i < timeSlots.length; i++) {
        const slotTime = timeSlots[i].time;
        sectionSchedule[sourceDay][slotTime] = null;
      }
    }
    
    const newStartIndex = timeSlots.findIndex(slot => slot.time === newTimeSlot);
    if (newStartIndex !== -1) {
      sectionSchedule[newDay][newTimeSlot] = {
        ...subject,
        day: newDay,
        startTime: newTimeSlot
      };
    }
    
    updateAppState({
      schedule: { ...schedule, [selectedSection.id]: sectionSchedule }
    });
  }, [schedule, selectedSection, timeSlots, initializeEmptySchedule]);

  const handleMoveSubjectWithValidation = useCallback(async (subject, sourceDay, sourceTime, newDay, newTimeSlot) => {
    if (!selectedSection || !activeAcademicYear || !subject.backendId) return;

    const operationKey = `move-${subject.backendId}`;
    if (pendingOperations.has(operationKey)) {
      console.warn('Move operation already in progress:', operationKey);
      return;
    }

    const newPendingOperations = new Set(pendingOperations);
    newPendingOperations.add(operationKey);
    updateAppState({ pendingOperations: newPendingOperations });

    try {
      updateAppState({ loading: true });
      
      const updateData = {
        day: newDay,
        time_start: `${newTimeSlot}:00`,
        time_end: calculateEndTime(newTimeSlot, subject.duration),
        teacher_id: subject.teacherId,
        subject_id: subject.id,
        section_id: selectedSection.id,
        academic_year_id: activeAcademicYear.id
      };

      const updateResponse = await ApiClient.updateSchedule(subject.backendId, updateData);
      
      if (updateResponse.ok) {
        updateLocalScheduleAfterMove(subject, sourceDay, sourceTime, newDay, newTimeSlot);
        await loadTeacherLoads(teachers);
        updateAppState({ error: null });
      } else {
        throw new Error(updateResponse.data?.message || 'Move failed');
      }
      
    } catch (error) {
      console.error('Move operation failed:', error);
      updateAppState({
        error: { type: 'error', message: error.message }
      });
    } finally {
      updateAppState({ loading: false });
      const updatedPendingOperations = new Set(pendingOperations);
      updatedPendingOperations.delete(operationKey);
      updateAppState({ pendingOperations: updatedPendingOperations });
    }
  }, [selectedSection, activeAcademicYear, pendingOperations, calculateEndTime, updateLocalScheduleAfterMove, loadTeacherLoads, teachers]);

  const handleForceMove = useCallback(async () => {
    if (!dragConflictData) return;

    try {
      updateAppState({ loading: true, showConflictModal: false });
      
      await handleMoveSubjectWithValidation(
        dragConflictData.subject,
        dragConflictData.sourceDay,
        dragConflictData.sourceTime,
        dragConflictData.targetDay,
        dragConflictData.targetTime
      );
      
      updateAppState({ dragConflictData: null });
    } catch (error) {
      console.error('Force move failed:', error);
      updateAppState({
        error: { type: 'error', message: error.message }
      });
    }
  }, [dragConflictData, handleMoveSubjectWithValidation]);

  const getCurrentDuration = useCallback(() => {
    if (durationSelectRef.current) {
      return parseFloat(durationSelectRef.current.value) || 1;
    }
    return 1;
  }, []);

  const getCurrentTeacherId = useCallback(() => {
    if (teacherSelectRef.current && teacherSelectRef.current.value) {
      return teacherSelectRef.current.value;
    }
    
    if (selectedSubject?.assignedTeacher) {
      return selectedSubject.assignedTeacher.id.toString();
    }
    
    return '';
  }, [selectedSubject]);

  const handleSubjectAssignment = useCallback(async (duration, teacherId) => {
    const now = Date.now();
    if (now - lastSubmissionTime < 2000) {
      updateAppState({
        error: { type: 'error', message: 'Please wait before submitting again' }
      });
      return;
    }
    
    const operationKey = `${selectedSubject.id}-${selectedSubject.day}-${selectedSubject.timeSlot}`;
    
    if (pendingOperations.has(operationKey)) {
      console.warn('Operation already in progress:', operationKey);
      return;
    }
    
    const newPendingOperations = new Set(pendingOperations);
    newPendingOperations.add(operationKey);
    updateAppState({ 
      pendingOperations: newPendingOperations,
      lastSubmissionTime: now
    });

    if (selectedSubject && selectedSection && activeAcademicYear) {
      try {
        updateAppState({ loading: true });
        
        console.log('🔄 Starting schedule assignment for:', selectedSubject.name);
        
        let finalTeacherId;
        
        if (selectedSubject.assignedTeacher) {
          finalTeacherId = selectedSubject.assignedTeacher.id;
        } else if (teacherId) {
          finalTeacherId = parseInt(teacherId);
        } else if (teacherSelectRef.current && teacherSelectRef.current.value) {
          finalTeacherId = parseInt(teacherSelectRef.current.value);
        } else {
          const availableTeachers = getAvailableTeachers(selectedSubject, selectedSubject.day, selectedSubject.timeSlot, duration);
          if (availableTeachers.length > 0) {
            finalTeacherId = availableTeachers[0].id;
          }
        }

        if (!finalTeacherId) {
          throw new Error('Please select a teacher');
        }
      
        const scheduleData = {
          academic_year_id: activeAcademicYear.id,
          section_id: selectedSection.id,
          subject_id: selectedSubject.id,
          teacher_id: finalTeacherId,
          day: selectedSubject.day,
          time_start: `${selectedSubject.timeSlot}:00`,
          time_end: calculateEndTime(selectedSubject.timeSlot, duration)
        };

        console.log('📨 Sending schedule data:', scheduleData);

        const existingSchedule = checkForExistingSchedule(
          selectedSection.id, 
          selectedSubject.day, 
          selectedSubject.timeSlot, 
          duration,
          selectedSubject.id
        );
        
        if (existingSchedule) {
          updateAppState({
            error: { type: 'error', message: 'This schedule already exists in the same time slot' }
          });
          return;
        }

        let createResponse;
        
        if (sectionSemesterInfo[selectedSection.id]?.is_shs) {
          createResponse = await ApiClient.createScheduleSemesterAware(scheduleData);
        } else {
          createResponse = await ApiClient.createScheduleWithValidation(scheduleData);
        }
        
        console.log('📩 Backend response:', createResponse);
        
        if (createResponse.ok) {
          if (createResponse.data.success) {
            if (createResponse.data.schedule) {
              console.log('✅ Schedule created successfully');
              
              await updateLocalScheduleSafely(createResponse.data.schedule);
              
              if (createResponse.data.visualization_data) {
                updateAppState({
                  qualityMetrics: {
                    ...qualityMetrics,
                    [selectedSection.id]: createResponse.data.visualization_data.quality_metrics
                  }
                });
              }
              
              // Progress is now automatically calculated from frontend data
              refreshFrontendProgress();
              
              updateAppState({ 
                error: null,
                showModal: false,
                selectedSubject: null
              });
            } else {
              throw new Error('Schedule creation failed - no schedule returned');
            }
          } else {
            const conflictMessage = createResponse.data.conflicts?.[0]?.message || 
                                  createResponse.data.message || 
                                  'Scheduling conflicts detected';
            
            updateAppState({
              error: {
                type: 'conflict',
                message: conflictMessage,
                conflicts: createResponse.data.conflicts || [],
                visualization: createResponse.data.visualization_data
              }
            });
            
            if (selectedSubject) {
              updateAppState({
                selectedSubject: {
                  ...selectedSubject,
                  conflictPreview: createResponse.data.visualization_data
                }
              });
            }
          }
        } else {
          let errorMessage = 'Failed to create schedule';
          if (createResponse.data) {
            if (typeof createResponse.data === 'string') {
              errorMessage = createResponse.data;
            } else if (createResponse.data.message) {
              errorMessage = createResponse.data.message;
            } else if (createResponse.data.detail) {
              errorMessage = createResponse.data.detail;
            } else if (createResponse.data.error) {
              errorMessage = createResponse.data.error;
            }
          }
          throw new Error(errorMessage);
        }
        
      } catch (error) {
        console.error('❌ Schedule creation failed:', error);
        updateAppState({
          error: { type: 'error', message: `Schedule creation failed: ${error.message}` }
        });
      } finally {
        updateAppState({ loading: false });
        const updatedPendingOperations = new Set(pendingOperations);
        updatedPendingOperations.delete(operationKey);
        updateAppState({ pendingOperations: updatedPendingOperations });
      }
    }
  }, [selectedSubject, selectedSection, activeAcademicYear, lastSubmissionTime, pendingOperations, sectionSemesterInfo, checkForExistingSchedule, calculateEndTime, updateLocalScheduleSafely, qualityMetrics, refreshFrontendProgress, teachers, getAvailableTeachers]);

  const handleRemoveSubject = useCallback(async (day, timeSlot, e) => {
    e.stopPropagation();
    if (selectedSection) {
      const subject = schedule[selectedSection.id]?.[day]?.[timeSlot];
      
      if (subject && subject.backendId) {
        const operationKey = `delete-${subject.backendId}`;
        if (pendingOperations.has(operationKey)) {
          console.warn('Delete operation already in progress:', operationKey);
          return;
        }

        const newPendingOperations = new Set(pendingOperations);
        newPendingOperations.add(operationKey);
        updateAppState({ pendingOperations: newPendingOperations });

        try {
          updateAppState({ loading: true });
          
          const deleteResponse = await ApiClient.deleteSchedule(subject.backendId);
          
          if (deleteResponse.ok) {
            const sectionSchedule = JSON.parse(JSON.stringify(schedule[selectedSection.id]));
            const startIndex = timeSlots.findIndex(slot => slot.time === subject.startTime);
            
            for (let i = startIndex; i < startIndex + subject.span && i < timeSlots.length; i++) {
              const slotTime = timeSlots[i].time;
              sectionSchedule[day][slotTime] = null;
            }
            
            updateAppState({
              schedule: { ...schedule, [selectedSection.id]: sectionSchedule }
            });
            
            await Promise.all([
              loadSectionData(selectedSection),
              loadTeacherLoads(teachers)
            ]);
            
            updateAppState({ error: null });
          } else {
            throw new Error('Failed to remove subject');
          }
        } catch (error) {
          console.error('Remove failed:', error);
          updateAppState({
            error: { type: 'error', message: error.message }
          });
        } finally {
          updateAppState({ loading: false });
          const updatedPendingOperations = new Set(pendingOperations);
          updatedPendingOperations.delete(operationKey);
          updateAppState({ pendingOperations: updatedPendingOperations });
        }
      }
    }
  }, [selectedSection, schedule, pendingOperations, timeSlots, loadSectionData, loadTeacherLoads, teachers]);

  const handleZoomIn = useCallback(() => {
    updateAppState({ zoom: Math.min(zoom + 0.1, 2) });
  }, [zoom]);

  const handleZoomOut = useCallback(() => {
    updateAppState({ zoom: Math.max(zoom - 0.1, 0.5) });
  }, [zoom]);

  const isBreakTime = useCallback((timeSlot) => {
    const time = timeSlot.hour + timeSlot.minute / 100;
    
    if (!isSHSLevel(selectedLevelId)) {
      if (time >= 10.00 && time < 10.30) return 'recess';
    } else {
      if (time >= 10.30 && time < 11.00) return 'recess';
    }
    
    if (time >= 12.00 && time < 13.30) return 'lunch';
    
    return null;
  }, [selectedLevelId, isSHSLevel]);

  const isDragOver = useCallback((day, timeSlot) => {
    return dragOverCell && dragOverCell.day === day && dragOverCell.time === timeSlot;
  }, [dragOverCell]);


const getSubjectSpan = useCallback((day, timeSlot) => {
  if (!selectedSection || !schedule[selectedSection.id]) return 1;
  const subject = schedule[selectedSection.id][day][timeSlot];
  
  if (!subject) return 1;

  const calculatedSpan = Math.round(subject.duration * 2);
  
  return Math.max(1, calculatedSpan);
}, [selectedSection, schedule]);

    const isSubjectStart = useCallback((day, timeSlot) => {
      if (!selectedSection || !schedule[selectedSection.id]) return false;
      const subject = schedule[selectedSection.id][day][timeSlot];
  
  // This is the start if there's a subject AND it begins at this time slot
  return subject && subject.startTime === timeSlot;
}, [selectedSection, schedule]);

  const renderSubjectDock = useCallback(() => {
    return (
      <div className="scheduler-subject-dock-section">
        <div className="scheduler-dock-header">
          <h3>Subject Dock</h3>
          <div className="scheduler-dock-stats">
            <span>
              {subjectProgressData.filter(s => s.isComplete).length}/{subjectProgressData.length} completed
            </span>
            {selectedLevelId && isSHSLevel(selectedLevelId) && selectedSemesterId && (
              <span className="scheduler-dock-semester">
                Semester: {semesters.find(s => s.id === selectedSemesterId)?.name}
              </span>
            )}
          </div>
        </div>
        
        <div className="scheduler-subject-dock">
          {subjectProgressData.length === 0 ? (
            <div className="scheduler-no-subjects">
              <p>No subjects found for the current filters.</p>
              <p>Select a grade level{isSHSLevel(selectedLevelId) ? ', strand, and semester' : ''} to see available subjects.</p>
            </div>
          ) : (
            subjectProgressData.map(subject => (
              <div
                key={subject.instanceId}
                className={`scheduler-subject-card ${subject.isComplete ? 'scheduler-subject-complete' : ''}`}
                style={{ '--subject-color': subject.color }}
                draggable
                onDragStart={(e) => handleDragStart(e, subject, 'dock')}
                onDragEnd={handleDragEnd}
              >
                <div className="scheduler-subject-color-bar"></div>
                <div className="scheduler-subject-header">
                  <h4>{subject.name}</h4>
                  <span className="scheduler-hours-badge">
                    {subject.scheduledHours.toFixed(1)}h / {subject.requiredHours}h
                  </span>
                </div>
                
                {subject.semester_id && (
                  <div className="scheduler-subject-semester">
                    Semester {subject.semester_id}
                  </div>
                )}
                
                <div className="scheduler-subject-progress-mini">
                  <div className="scheduler-progress-mini-bar">
                    <div 
                      className="scheduler-progress-mini-fill"
                      style={{ width: `${subject.actualProgress}%` }}
                    ></div>
                  </div>
                  <div className="scheduler-progress-text">
                    <span>{Math.round(subject.actualProgress)}% complete</span>
                    {subject.missingHours > 0 && (
                      <small>Need {subject.missingHours.toFixed(1)}h more</small>
                    )}
                  </div>
                </div>

                <div className="scheduler-subject-sessions">
                  <div className="session-info">
                    <span>📚 {subject.sessionCount} sessions</span>
                    <span>⚖️ {subject.subjectLoad} units</span>
                  </div>
                  <div className="session-details">
                    <small>
                      {subject.scheduledHours.toFixed(1)}h of {subject.requiredHours}h scheduled
                      {subject.missingHours > 0 && (
                        <span> • {subject.missingHours.toFixed(1)}h needed</span>
                      )}
                    </small>
                  </div>
                </div>
                
                {subject.missingHours > 0 && (
                  <div className="scheduler-session-suggestions">
                    {subject.progressInfo?.suggested_sessions?.length > 0 ? (
                      <small>💡 Try: {subject.progressInfo.suggested_sessions[0].pattern} pattern</small>
                    ) : (
                      <small>💡 Try scheduling {subject.missingHours.toFixed(1)} more hours</small>
                    )}
                  </div>
                )}
                
                <p className="scheduler-drag-hint">Drag to schedule →</p>
              </div>
            ))
          )}
        </div>
      </div>
    );
  }, [subjectProgressData, selectedLevelId, isSHSLevel, selectedSemesterId, semesters, handleDragStart, handleDragEnd]);

  const renderConfigurationModal = useCallback(() => {
    if (!showModal || !selectedSubject) return null;
    
    const progressInfo = getSubjectProgressInfo(selectedSubject.id);
    const requiredHours = getRequiredHours(selectedSubject, progressInfo);
    const scheduledHours = getScheduledHours(progressInfo);
    const sessionCount = getSessionCount(progressInfo);
    const missingHours = getMissingHours(progressInfo);
    const actualProgress = calculateActualProgress(progressInfo);
    const subjectLoad = getSubjectLoad(selectedSubject);
    
    const currentDuration = getCurrentDuration();
    
    return (
      <div className="scheduler-modal-overlay">
        <div className="scheduler-modal-content glassmorphic-card">
          <h3>Schedule Subject</h3>
          <div className="scheduler-modal-subject-info">
            <div 
              className="scheduler-subject-color-bar"
              style={{ '--subject-color': selectedSubject.color }}
            ></div>
            <div className="subject-details">
              <strong>{selectedSubject.name}</strong>
              <div className="subject-meta">
                <span>{subjectLoad} units total • {requiredHours}h required</span>
                {selectedSubject.semester_id && (
                  <span> • Semester {selectedSubject.semester_id}</span>
                )}
              </div>
            </div>
            {selectedSubject.day && selectedSubject.timeSlot && (
              <div className="schedule-time">
                📅 {selectedSubject.day} at {timeSlots.find(s => s.time === selectedSubject.timeSlot)?.display}
              </div>
            )}
          </div>
          
          <div className="progress-overview">
            <div className="progress-header">
              <span>Current Progress: {actualProgress}%</span>
              <span>{scheduledHours.toFixed(1)}h / {requiredHours}h</span>
            </div>
            <div className="scheduler-progress-bar-container">
              <div className="scheduler-progress-bar">
                <div 
                  className="scheduler-progress-fill"
                  style={{ width: `${actualProgress}%` }}
                ></div>
              </div>
            </div>
            <div className="progress-details">
              <div className="progress-detail">
                <span>Sessions scheduled:</span>
                <strong>{sessionCount}</strong>
              </div>
              {missingHours > 0 && (
                <div className="progress-detail">
                  <span>Hours needed:</span>
                  <strong>{missingHours.toFixed(1)}h</strong>
                </div>
              )}
              {progressInfo?.is_complete && (
                <div className="progress-detail complete">
                  <span>Status:</span>
                  <strong>✅ Complete</strong>
                </div>
              )}
            </div>
          </div>
          
          {selectedSubject.conflictPreview && (
            <div className={`scheduler-modal-conflicts glassmorphic-panel ${selectedSubject.conflictPreview.has_conflicts ? 'has-conflicts' : 'no-conflicts'}`}>
              {selectedSubject.conflictPreview.has_conflicts ? (
                <div>
                  <strong>⚠️ Scheduling Conflicts Detected:</strong>
                  <ul>
                    {selectedSubject.conflictPreview.conflicts?.map((conflict, index) => (
                      <li key={index} style={{ color: getConflictColor(conflict.severity) }}>
                        {conflict.message}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <div className="scheduler-no-conflicts">
                  <strong>✅ No conflicts detected</strong>
                  {selectedSubject.conflictPreview.quality_metrics && (
                    <div className="scheduler-quality-preview">
                      <span>Quality Score: <strong>{selectedSubject.conflictPreview.quality_metrics.overall_score}%</strong></span>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
          
          <div className="scheduler-modal-controls">
            <div className="scheduler-form-group">
              <label>Session Duration (hours):</label>
              <select 
                ref={durationSelectRef}
                className="scheduler-glass-select" 
                defaultValue="1"
              >
                <option value="1">1 hour</option>
                <option value="1.5">1.5 hours</option>
                <option value="2">2 hours</option>
              </select>
              <small className="duration-help">
                This session: +{currentDuration}h to schedule • Remaining: {missingHours.toFixed(1)}h needed
              </small>
            </div>
            
            {renderTeacherDropdown(selectedSubject, selectedSubject.assignedTeacher, selectedSubject.day, selectedSubject.timeSlot)}
          </div>
          
          <div className="scheduler-modal-actions">
            <button 
              onClick={() => updateAppState({ showModal: false })}
              className="scheduler-btn-secondary glassmorphic-btn"
              disabled={loading}
            >
              Cancel
            </button>
            <button 
              onClick={() => {
                const duration = getCurrentDuration();
                const teacherId = getCurrentTeacherId();
                handleSubjectAssignment(duration, teacherId);
              }}
              className="scheduler-btn-primary glassmorphic-btn-primary"
              disabled={loading || (selectedSubject.conflictPreview?.has_conflicts && 
                selectedSubject.conflictPreview.conflicts?.some(c => c.severity === 'HIGH'))}
            >
              {loading ? 'Scheduling...' : `Schedule +${currentDuration} hour${currentDuration > 1 ? 's' : ''}`}
            </button>
          </div>
        </div>
      </div>
    );
  }, [showModal, selectedSubject, getSubjectProgressInfo, getRequiredHours, getScheduledHours, getSessionCount, getMissingHours, calculateActualProgress, getSubjectLoad, timeSlots, getConflictColor, renderTeacherDropdown, loading, handleSubjectAssignment, getCurrentDuration, getCurrentTeacherId]);

  const renderConflictModal = useCallback(() => {
    if (!showConflictModal || !dragConflictData) return null;

    return (
      <div className="scheduler-modal-overlay">
        <div className="scheduler-modal-content glassmorphic-card scheduler-conflict-modal">
          <h3>⚠️ Schedule Conflict Detected</h3>
          
          <div className="scheduler-modal-subject-info">
            <div 
              className="scheduler-subject-color-bar"
              style={{ '--subject-color': dragConflictData.subject.color }}
            ></div>
            <div className="subject-details">
              <strong>{dragConflictData.subject.name}</strong>
              <div className="subject-meta">
                <span>Moving from {dragConflictData.sourceDay} at {dragConflictData.sourceTime}</span>
                <span> to {dragConflictData.targetDay} at {dragConflictData.targetTime}</span>
              </div>
            </div>
          </div>

          <div className="scheduler-conflict-details">
            <strong>Conflicts Found:</strong>
            <ul className="scheduler-conflict-list">
              {dragConflictData.conflicts?.map((conflict, index) => (
                <li 
                  key={index} 
                  className="scheduler-conflict-item"
                  style={{ color: getConflictColor(conflict.severity) }}
                >
                  <span className="scheduler-conflict-severity">
                    {conflict.severity === 'HIGH' ? '🔴' : conflict.severity === 'MEDIUM' ? '🟡' : '🟢'}
                  </span>
                  {conflict.message}
                  {conflict.conflicting_schedule && (
                    <div className="scheduler-conflicting-schedule">
                      Conflicts with: {conflict.conflicting_schedule.subject_name} - {conflict.conflicting_schedule.teacher_name}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </div>

          <div className="scheduler-conflict-warning">
            <div className="scheduler-warning-icon">⚠️</div>
            <div className="scheduler-warning-content">
              <strong>Warning:</strong> Forcing this move may cause scheduling issues. 
              Consider choosing a different time slot or resolving conflicts first.
            </div>
          </div>

          <div className="scheduler-modal-actions">
            <button 
              onClick={() => updateAppState({ 
                showConflictModal: false, 
                dragConflictData: null 
              })}
              className="scheduler-btn-secondary glassmorphic-btn"
              disabled={loading}
            >
              Cancel Move
            </button>
            <button 
              onClick={handleForceMove}
              className="scheduler-btn-warning glassmorphic-btn-warning"
              disabled={loading}
            >
              {loading ? 'Moving...' : 'Force Move Anyway'}
            </button>
          </div>
        </div>
      </div>
    );
  }, [showConflictModal, dragConflictData, getConflictColor, loading, handleForceMove]);

  const clearError = useCallback(() => {
    updateAppState({ error: null });
  }, []);

  useEffect(() => {
    const handleDragScroll = (e) => {
      if (!timeGridRef.current || !dragOverCell) return;

      const timeGrid = timeGridRef.current;
      const rect = timeGrid.getBoundingClientRect();
      
      const scrollMargin = 50;
      const nearTop = e.clientY < rect.top + scrollMargin;
      const nearBottom = e.clientY > rect.bottom - scrollMargin;
      const scrollAmount = 30;

      if (nearTop) {
        timeGrid.scrollTop -= scrollAmount;
      } else if (nearBottom) {
        timeGrid.scrollTop += scrollAmount;
      }
    };

    document.addEventListener('dragover', handleDragScroll);
    
    return () => {
      document.removeEventListener('dragover', handleDragScroll);
    };
  }, [dragOverCell]);

  useEffect(() => {
    initializeData();
  }, [initializeData]);

  useEffect(() => {
    if (selectedLevelId) {
      fetchSectionsByLevel();
      fetchSubjects();
    } else {
      updateAppState({ sections: [], subjects: [] });
    }
  }, [selectedLevelId, selectedStrandId, fetchSectionsByLevel, fetchSubjects]);

return (
  <div className="scheduler">
    <div className={`scheduler-api-status ${apiStatus}`}>
      {apiStatus === 'connected' && '✅ Connected to Backend'}
      {apiStatus === 'connecting' && '🔄 Connecting...'}
      {apiStatus === 'error' && '❌ Backend Connection Failed'}
    </div>

    {loading && (
      <div className="scheduler-loading">
        <div className="scheduler-spinner"></div>
        <p>Loading schedule data...</p>
      </div>
    )}

    {error && (
      <div className={`scheduler-error ${error.type === 'conflict' ? 'scheduler-conflict-error' : 'scheduler-system-error'}`}>
        <div className="scheduler-error-header">
          {error.type === 'conflict' ? '⚠️ Scheduling Conflicts' : '❌ Error'}
          <button onClick={clearError} className="scheduler-error-close">×</button>
        </div>
        
        <p>{error.message}</p>
        
        {error.conflicts && error.conflicts.length > 0 && (
          <div className="scheduler-conflict-details">
            <strong>Detailed conflicts:</strong>
            <ul>
              {error.conflicts.map((conflict, index) => (
                <li key={index} style={{ color: getConflictColor(conflict.severity) }}>
                  {conflict.message}
                  {conflict.conflicting_schedule && (
                    <small> (Conflict with {conflict.conflicting_schedule.subject_name} - {conflict.conflicting_schedule.teacher_name})</small>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
        
        <div className="scheduler-error-actions">
          <button onClick={clearError} className="scheduler-btn-secondary">
            {error.type === 'conflict' ? 'Understand' : 'Dismiss'}
          </button>
        </div>
      </div>
    )}
  
    <div className="scheduler-filter-section">
      <h1>Manual Scheduler</h1>
      <div className="scheduler-filter-controls">
        <select 
          value={selectedLevelId} 
          onChange={handleLevelChange}
          className="scheduler-glass-select"
          disabled={loading}
        >
          <option value="">Select Grade Level</option>
          {gradeLevels.map(level => (
            <option key={level.id} value={level.id}>
              {level.name}
            </option>
          ))}
        </select>

        {selectedLevelId && isSHSLevel(selectedLevelId) && (
          <select 
            value={selectedStrandId} 
            onChange={handleStrandChange}
            className="scheduler-glass-select"
            disabled={loading}
          >
            <option value="">Select Strand</option>
            {strands.map(strand => (
              <option key={strand.id} value={strand.id}>
                {strand.name} ({strand.code})
              </option>
            ))}
          </select>
        )}

        {selectedLevelId && isSHSLevel(selectedLevelId) && (
          <select 
            value={selectedSemesterId} 
            onChange={handleSemesterChange}
            className="scheduler-glass-select"
            disabled={loading}
          >
            <option value="">Select Semester</option>
            {semesters.map(semester => (
              <option key={semester.id} value={semester.id}>
                {semester.name}
              </option>
            ))}
          </select>
        )}
      </div>

      <div className="scheduler-sections-scroll">
        {sections.map(section => (
          <div
            key={section.id}
            className={`scheduler-section-card ${selectedSection?.id === section.id ? 'scheduler-selected' : ''}`}
            onClick={() => !loading && handleSectionSelect(section)}
          >
            <h3>{section.name}</h3>
            <p>{section.students} students</p>
            <p>{section.room}</p>
            {section.strand && <span className="scheduler-strand-badge">{section.strand.name}</span>}
            {sectionSemesterInfo[section.id]?.is_shs && (
              <span className="scheduler-shs-badge">SHS</span>
            )}
          </div>
        ))}
      </div>
    </div>

    {selectedSection && (
      <div className="scheduler-main-content scheduler-slide-down">
        <div className="scheduler-desktop-layout">
          <div className="scheduler-timegrid-section">
            <div className="scheduler-timegrid-container">
              <div className="scheduler-timegrid-header">
                <h3>Weekly Schedule</h3>
                <div className="scheduler-zoom-controls">
                  <button onClick={handleZoomOut} className="scheduler-zoom-btn" disabled={loading}>-</button>
                  <span className="scheduler-zoom-level">{Math.round(zoom * 100)}%</span>
                  <button onClick={handleZoomIn} className="scheduler-zoom-btn" disabled={loading}>+</button>
                </div>
              </div>
              
              {conflictPreview && (
                <div className={`scheduler-conflict-preview scheduler-conflict-${conflictPreview.has_conflicts ? 'error' : 'success'}`}>
                  {conflictPreview.has_conflicts ? (
                    <div>
                      <strong>⚠️ Scheduling Conflicts Detected:</strong>
                      <ul>
                        {conflictPreview.conflicts?.map((conflict, index) => (
                          <li key={index} style={{ color: getConflictColor(conflict.severity) }}>
                            {conflict.message}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : (
                    <div>
                      <strong>✅ No conflicts detected</strong>
                      {conflictPreview.quality_metrics && (
                        <span> - Quality Score: {conflictPreview.quality_metrics.overall_score}%</span>
                      )}
                    </div>
                  )}
                </div>
              )}

              {dragPreview && dragOverCell && (
                <div 
                  ref={dragPreviewRef}
                  className={`scheduler-drag-preview ${conflictPreview?.has_conflicts ? 'has-conflicts' : 'no-conflicts'}`}
                  style={{
                    gridColumn: days.indexOf(dragOverCell.day) + 2,
                    gridRow: `span ${dragPreview.span}`,
                    top: `${timeSlots.findIndex(slot => slot.time === dragOverCell.time) * 40}px`
                  }}
                >
                  <div 
                    className="scheduler-preview-block"
                    style={{ 
                      '--subject-color': dragPreview.subject.color,
                      '--preview-type': dragPreview.type
                    }}
                  >
                    {dragPreview.subject.name}
                    <small>{formatDuration(dragPreview.span / 2)}</small>
                    {conflictPreview?.has_conflicts && (
                      <div className="scheduler-preview-conflict-alert">⚠️</div>
                    )}
                  </div>
                </div>
              )}
              
              <div 
                className="scheduler-timegrid"
                ref={timeGridRef}
                style={{ transform: `scale(${zoom})`, transformOrigin: 'top left' }}
              >
                <div className="scheduler-timegrid-header-row">
                  <div className="scheduler-time-header-cell scheduler-corner-cell">Time/Day</div>
                  {days.map(day => (
                    <div key={day} className="scheduler-day-header-cell">
                      {day}
                    </div>
                  ))}
                </div>

                {timeSlots.map((timeSlot, timeIndex) => (
                  <div key={timeSlot.time} className="scheduler-timegrid-row">
                    <div className="scheduler-time-cell">
                      {timeSlot.display}
                    </div>
                    
                    {days.map(day => {
                      const breakType = isBreakTime(timeSlot);
                      const isOver = isDragOver(day, timeSlot.time);
                      const isStart = isSubjectStart(day, timeSlot.time);
                      const subject = schedule[selectedSection.id]?.[day]?.[timeSlot.time];
                      const span = getSubjectSpan(day, timeSlot.time);
                      const subjectProgressInfo = subject ? getSubjectProgressInfo(subject.id) : null;
                      const isContinuation = subject && subject.isContinuation;
                      
                      return (
                        <div
                          key={`${day}-${timeSlot.time}`}
                        className={`scheduler-time-slot 
                          ${breakType ? `scheduler-break scheduler-${breakType}` : ''} 
                          ${isOver ? 'scheduler-drag-over' : ''}
                          ${subject ? 'scheduler-occupied' : ''}
                          ${isStart ? 'scheduler-subject-start' : ''}
                          ${isContinuation ? 'scheduler-subject-continuation' : ''}
                          ${conflictPreview?.has_conflicts && isOver ? 'scheduler-conflict-cell' : ''}
                        `}
                          data-day={day}
                          data-time={timeSlot.time}
                          data-span={isStart ? span : 1}
                          onDragOver={handleDragOver}
                          onDragLeave={handleDragLeave}
                          onDrop={(e) => !isContinuation && handleDrop(e, day, timeSlot.time)}
                        >
                          {breakType ? (
                            <div className="scheduler-break-label">
                              {breakType === 'recess' ? 'Recess' : 'Lunch'}
                            </div>
                          ) : subject && isStart ? (
                            <div 
                              className="scheduler-subject-block"
                              style={{ 
                                '--subject-color': subject.color,
                                '--subject-span': span
                              }}
                              draggable
                              onDragStart={(e) => handleDragStart(
                                e, 
                                subject, 
                                'timegrid',
                                subject
                              )}
                              onDragEnd={handleDragEnd}
                            >
                              {subject.teacherId && teacherLoads[subject.teacherId] && (
                                <div 
                                  className="scheduler-teacher-load-indicator"
                                  style={{ 
                                    backgroundColor: getTeacherLoadColor(teacherLoads[subject.teacherId].utilization_percentage)
                                  }}
                                  title={`Teacher Load: ${teacherLoads[subject.teacherId].utilization_percentage}%`}
                                ></div>
                              )}

                              <button 
                                className="scheduler-remove-btn"
                                onClick={(e) => handleRemoveSubject(day, timeSlot.time, e)}
                                title="Remove subject"
                                disabled={loading}
                              >
                                ×
                              </button>
                              <strong>{subject.name}</strong>
                              <small>{subject.teacher}</small>
                              <span>{subject.durationDisplay}</span>

                              {subjectProgressInfo && (
                                <div className="scheduler-subject-progress">
                                  <div className="scheduler-subject-progress-bar">
                                    <div style={{ width: `${subjectProgressInfo.progress_percentage}%` }}></div>
                                  </div>
                                  <span>{subjectProgressInfo.progress_percentage}%</span>
                                </div>
                              )}
                            </div>
                          ) : null}
                        </div>
                      );
                    })}
                  </div>
                ))}
              </div>
            </div>
          </div>

          {renderSubjectDock()}
        </div>
      </div>
    )}

    {renderConfigurationModal()}
    {renderConflictModal()}

    {!selectedSection && sections.length > 0 && (
      <div className="scheduler-empty-state">
        <div className="scheduler-empty-content">
          <h3>Select a Section to Start Scheduling</h3>
          <p>Choose a section from the list above to view and edit its schedule</p>
        </div>
      </div>
    )}

    {!selectedLevelId && (
      <div className="scheduler-empty-state">
        <div className="scheduler-empty-content">
          <h3>Welcome to Schedule Manager</h3>
          <p>Select a grade level to begin scheduling classes</p>
        </div>
      </div>
    )}
  </div>
);
};

export default Scheduler;