import React, { useState, useRef } from 'react';

// Section Selector Component
export const SectionSelector = ({ sections, selectedSections, onSectionSelect }) => {
  const [searchTerm, setSearchTerm] = useState('');

  const filteredSections = sections.filter(section =>
    section.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    section.level?.name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const handleSectionToggle = (sectionId) => {
    const newSelection = selectedSections.includes(sectionId)
      ? selectedSections.filter(id => id !== sectionId)
      : [...selectedSections, sectionId];
    
    onSectionSelect(newSelection);
  };

  return (
    <div className="section-selector">
      <div className="selector-header">
        <h2>Select Sections to Schedule</h2>
        <input
          type="text"
          placeholder="Search sections..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="search-input"
        />
      </div>
      
      <div className="sections-grid">
        {filteredSections.map(section => (
          <div
            key={section.id}
            className={`section-card ${selectedSections.includes(section.id) ? 'selected' : ''}`}
            onClick={() => handleSectionToggle(section.id)}
          >
            <div className="section-info">
              <h3>{section.name}</h3>
              <p>{section.level?.name} • {section.strand?.name || 'No Strand'}</p>
              {section.adviser && (
                <p className="adviser">Adviser: {section.adviser.name}</p>
              )}
            </div>
            <div className="section-status">
              <span className="status-indicator"></span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

// Time Grid Component
export const TimeGrid = ({ days, timeSlots, schedules, onDrop, onResize, selectedSection }) => {
  const [draggingOver, setDraggingOver] = useState(null);

  const handleDragOver = (e, day, timeSlot) => {
    e.preventDefault();
    setDraggingOver({ day, timeSlot });
  };

  const handleDragLeave = () => {
    setDraggingOver(null);
  };

  const handleDrop = (e, day, timeSlot) => {
    e.preventDefault();
    if (draggingOver) {
      onDrop(day, timeSlot, 1); // Default 1 unit duration
      setDraggingOver(null);
    }
  };

  const getSchedulesForSlot = (day, timeSlot) => {
    return schedules.filter(schedule => 
      schedule.day === day && 
      schedule.time_start <= timeSlot && 
      schedule.time_end > timeSlot
    );
  };

  const calculateDuration = (startTime, endTime) => {
    const start = new Date(`2000-01-01T${startTime}`);
    const end = new Date(`2000-01-01T${endTime}`);
    return (end - start) / (60 * 60 * 1000); // Duration in hours
  };

  return (
    <div className="time-grid">
      {/* Grid Header */}
      <div className="grid-header">
        <div className="time-label"></div>
        {days.map(day => (
          <div key={day} className="day-header">{day}</div>
        ))}
      </div>

      {/* Time Slots */}
      {timeSlots.map((timeSlot, index) => (
        <div key={timeSlot} className="time-row">
          <div className="time-label">{timeSlot}</div>
          
          {days.map(day => {
            const slotSchedules = getSchedulesForSlot(day, timeSlot);
            const isDraggingOver = draggingOver?.day === day && draggingOver?.timeSlot === timeSlot;
            
            return (
              <div
                key={`${day}-${timeSlot}`}
                className={`time-slot ${isDraggingOver ? 'drag-over' : ''}`}
                onDragOver={(e) => handleDragOver(e, day, timeSlot)}
                onDragLeave={handleDragLeave}
                onDrop={(e) => handleDrop(e, day, timeSlot)}
              >
                {slotSchedules.map(schedule => (
                  <ScheduleCard
                    key={schedule.id}
                    schedule={schedule}
                    duration={calculateDuration(schedule.time_start, schedule.time_end)}
                    onResize={onResize}
                  />
                ))}
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
};

// Subject Dock Component
export const SubjectDock = ({ subjects, scheduledSubjects, onDragStart, onTeacherSelect, sectionId }) => {
  const [filter, setFilter] = useState('all'); // all, scheduled, unscheduled

  const filteredSubjects = subjects.filter(subject => {
    const isScheduled = scheduledSubjects.includes(subject.id);
    
    switch (filter) {
      case 'scheduled': return isScheduled;
      case 'unscheduled': return !isScheduled;
      default: return true;
    }
  });

  const handleDragStart = (e, subject) => {
    onDragStart(subject, sectionId);
    e.dataTransfer.setData('text/plain', JSON.stringify(subject));
  };

  return (
    <div className="subject-dock">
      <div className="dock-header">
        <h3>Subjects</h3>
        <div className="filter-controls">
          <button 
            className={filter === 'all' ? 'active' : ''}
            onClick={() => setFilter('all')}
          >
            All
          </button>
          <button 
            className={filter === 'scheduled' ? 'active' : ''}
            onClick={() => setFilter('scheduled')}
          >
            Scheduled
          </button>
          <button 
            className={filter === 'unscheduled' ? 'active' : ''}
            onClick={() => setFilter('unscheduled')}
          >
            Unscheduled
          </button>
        </div>
      </div>

      <div className="subjects-list">
        {filteredSubjects.map(subject => {
          const isScheduled = scheduledSubjects.includes(subject.id);
          
          return (
            <div
              key={subject.id}
              className={`subject-item ${isScheduled ? 'scheduled' : 'unscheduled'}`}
              draggable={!isScheduled}
              onDragStart={(e) => !isScheduled && handleDragStart(e, subject)}
              onClick={() => onTeacherSelect(subject)}
            >
              <div className="subject-info">
                <h4>{subject.name}</h4>
                <p>Load: {subject.load} units • {subject.core_subject?.name}</p>
                {subject.preferred_sessions_per_week && (
                  <p>Preferred: {subject.preferred_sessions_per_week} sessions/week</p>
                )}
              </div>
              
              <div className="subject-actions">
                {isScheduled ? (
                  <span className="status-badge">Scheduled</span>
                ) : (
                  <button className="assign-teacher-btn">
                    Assign Teacher
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

// Schedule Card Component (Draggable and Resizable)
export const ScheduleCard = ({ schedule, duration, onResize }) => {
  const [isResizing, setIsResizing] = useState(false);
  const cardRef = useRef(null);

  const handleResizeStart = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsResizing(true);
    
    const startY = e.clientY;
    const startHeight = duration;

    const handleResizeMove = (moveEvent) => {
      const deltaY = moveEvent.clientY - startY;
      const newDuration = Math.max(0.5, startHeight + deltaY / 50); // Adjust sensitivity
      
      // Update visual height
      if (cardRef.current) {
        cardRef.current.style.height = `${newDuration * 60}px`;
      }
    };

    const handleResizeEnd = () => {
      setIsResizing(false);
      const finalHeight = parseFloat(cardRef.current?.style.height || '0') / 60;
      onResize(schedule.id, Math.max(0.5, Math.round(finalHeight * 2) / 2)); // Round to nearest 0.5
      
      document.removeEventListener('mousemove', handleResizeMove);
      document.removeEventListener('mouseup', handleResizeEnd);
    };

    document.addEventListener('mousemove', handleResizeMove);
    document.addEventListener('mouseup', handleResizeEnd);
  };

  return (
    <div
      ref={cardRef}
      className="schedule-card"
      style={{ height: `${duration * 60}px` }}
      data-schedule-id={schedule.id}
    >
      <div className="card-content">
        <div className="subject-name">{schedule.subject?.name}</div>
        <div className="teacher-name">{schedule.teacher?.name}</div>
        <div className="time-display">
          {schedule.time_start} - {schedule.time_end}
        </div>
      </div>
      
      <div 
        className="resize-handle"
        onMouseDown={handleResizeStart}
      >
        ⋮
      </div>
    </div>
  );
};

// Teacher Popup Component
export const TeacherPopup = ({ subject, onTeacherSelect, onClose }) => {
  const [teachers, setTeachers] = useState([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    loadTeachers();
  }, []);

  const loadTeachers = async () => {
    try {
      const response = await apiClient.getTeachers();
      if (response.ok) {
        setTeachers(response.data);
      }
    } catch (error) {
      console.error('Failed to load teachers:', error);
    } finally {
      setLoading(false);
    }
  };

  const filteredTeachers = teachers.filter(teacher =>
    teacher.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    teacher.specialization?.name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const handleTeacherSelect = (teacher) => {
    onTeacherSelect(teacher);
    onClose();
  };

  return (
    <div className="modal-overlay">
      <div className="teacher-popup">
        <div className="popup-header">
          <h3>Assign Teacher for {subject?.name}</h3>
          <button className="close-btn" onClick={onClose}>×</button>
        </div>
        
        <div className="popup-content">
          <input
            type="text"
            placeholder="Search teachers..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="search-input"
          />
          
          {loading ? (
            <div className="loading">Loading teachers...</div>
          ) : (
            <div className="teachers-list">
              {filteredTeachers.map(teacher => (
                <div
                  key={teacher.id}
                  className="teacher-item"
                  onClick={() => handleTeacherSelect(teacher)}
                >
                  <div className="teacher-info">
                    <h4>{teacher.name}</h4>
                    <p>{teacher.specialization?.name} • {teacher.type}</p>
                    <p className="teacher-email">{teacher.email}</p>
                  </div>
                  <div className="teacher-availability">
                    <span className="availability-dot available"></span>
                    Available
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// Conflict Alert Component
export const ConflictAlert = ({ conflicts, onClose }) => {
  const getSeverityColor = (severity) => {
    switch (severity) {
      case 'high': return '#ff6b6b';
      case 'medium': return '#ffa94d';
      case 'low': return '#51cf66';
      default: return '#868e96';
    }
  };

  return (
    <div className="conflict-alert">
      <div className="alert-header">
        <h3>Schedule Conflicts Detected</h3>
        <button className="close-btn" onClick={onClose}>×</button>
      </div>
      
      <div className="conflicts-list">
        {conflicts.map((conflict, index) => (
          <div key={index} className="conflict-item">
            <div 
              className="severity-indicator"
              style={{ backgroundColor: getSeverityColor(conflict.severity) }}
            ></div>
            <div className="conflict-details">
              <p className="conflict-message">{conflict.message}</p>
              {conflict.conflicting_schedule && (
                <p className="conflicting-schedule">
                  Conflict with: {conflict.conflicting_schedule.subject?.name} - 
                  {conflict.conflicting_schedule.teacher?.name}
                </p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

// Progress Indicator Component
export const ProgressIndicator = ({ progress }) => {
  const completionPercentage = progress.completion_percentage || 0;
  
  return (
    <div className="progress-indicator">
      <div className="progress-header">
        <h4>Scheduling Progress</h4>
        <span className="percentage">{completionPercentage.toFixed(1)}%</span>
      </div>
      
      <div className="progress-bar">
        <div 
          className="progress-fill"
          style={{ width: `${completionPercentage}%` }}
        ></div>
      </div>
      
      <div className="progress-stats">
        <span>{progress.scheduled_subjects_count || 0} of {progress.total_required_subjects || 0} subjects scheduled</span>
      </div>
    </div>
  );
};

export default {
  SectionSelector,
  TimeGrid,
  SubjectDock,
  ScheduleCard,
  TeacherPopup,
  ConflictAlert,
  ProgressIndicator
};