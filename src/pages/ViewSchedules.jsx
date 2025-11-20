// ViewSchedules.jsx - CLEANED VERSION
import React, { useState, useEffect, useRef, useMemo } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import apiClient from '../utils/apiClient';
import './SchedulePDFViewer.css';

const SchedulePDFViewer = () => {
  const [activeTab, setActiveTab] = useState(() => {
    return localStorage.getItem('activeTab') || 'sections';
  });
  const [sections, setSections] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [selectedSection, setSelectedSection] = useState(null);
  const [selectedTeacher, setSelectedTeacher] = useState(null);
  const [sectionSchedules, setSectionSchedules] = useState([]);
  const [teacherSchedules, setTeacherSchedules] = useState([]);
  const [academicYear, setAcademicYear] = useState(null);
  const [semesters, setSemesters] = useState([]);
  const [selectedSemester, setSelectedSemester] = useState(null);
  const [filteredTeachers, setFilteredTeachers] = useState([]);
  const [filteredSections, setFilteredSections] = useState([]);
  const [selectedLevel, setSelectedLevel] = useState('');
  const [levels, setLevels] = useState([]);
  const [selectedSchedule, setSelectedSchedule] = useState(null);
  const [teacherSearch, setTeacherSearch] = useState('');
  const [showWarning, setShowWarning] = useState(false);
  const [pendingReject, setPendingReject] = useState(null);
  const [showAutocomplete, setShowAutocomplete] = useState(false);
  const [autocompleteTeachers, setAutocompleteTeachers] = useState([]);
  const [highlightedIndex, setHighlightedIndex] = useState(-1);
  const [showPrintModal, setShowPrintModal] = useState(false);
  
  const contentRef = useRef();
  const scheduleContainerRef = useRef();
  const searchInputRef = useRef();
  const cardsContainerRef = useRef();

  const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
  
  const colorPalette = [
    { bg: 'rgba(99, 102, 241, 0.3)', border: 'rgba(99, 102, 241, 0.5)', text: '#e0e7ff' },
    { bg: 'rgba(16, 185, 129, 0.3)', border: 'rgba(16, 185, 129, 0.5)', text: '#dcfce7' },
    { bg: 'rgba(139, 92, 246, 0.3)', border: 'rgba(139, 92, 246, 0.5)', text: '#ede9fe' },
    { bg: 'rgba(245, 158, 11, 0.3)', border: 'rgba(245, 158, 11, 0.5)', text: '#fef3c7' },
    { bg: 'rgba(236, 72, 153, 0.3)', border: 'rgba(236, 72, 153, 0.5)', text: '#fce7f3' },
    { bg: 'rgba(6, 182, 212, 0.3)', border: 'rgba(6, 182, 212, 0.5)', text: '#cffafe' },
  ];

  useEffect(() => {
    localStorage.setItem('activeTab', activeTab);
  }, [activeTab]);

  useEffect(() => {
    if (semesters.length > 0 && !selectedSemester) {
      setSelectedSemester(semesters[0].id);
    }
  }, [semesters]);

  const handleTabChange = (newTab) => {
    if (newTab === activeTab) return;
    setActiveTab(newTab);
  };

  const handleSectionSelect = (section) => {
    if (activeTab !== 'sections') {
      setActiveTab('sections');
    }
    setSelectedSection(section);
    setSelectedTeacher(null);
    loadSectionSchedules(section);
  };

  const handleTeacherSelect = (teacher) => {
    if (activeTab !== 'teachers') {
      setActiveTab('teachers');
    }
    setSelectedTeacher(teacher);
    setSelectedSection(null);
    setFilteredTeachers([teacher]);
    setAutocompleteTeachers([]);
    setShowAutocomplete(false);
    loadTeacherSchedules(teacher);
  };

  const handleSearchChange = (value) => {
    setTeacherSearch(value);
    setHighlightedIndex(-1);
    
    if (!value) {
      setAutocompleteTeachers([]);
      setShowAutocomplete(false);
      if (!selectedTeacher) {
        setFilteredTeachers([]);
      }
      return;
    }
    
    const searchLower = value.toLowerCase();
    const filtered = teachers.filter(teacher => 
      teacher.name.toLowerCase().includes(searchLower) ||
      (teacher.email && teacher.email.toLowerCase().includes(searchLower)) ||
      (teacher.type && teacher.type.toLowerCase().includes(searchLower))
    ).slice(0, 5);
    
    setAutocompleteTeachers(filtered);
    setShowAutocomplete(true);
    
    if (activeTab !== 'teachers') {
      setActiveTab('teachers');
    }
    
    setTimeout(() => {
      if (searchInputRef.current) {
        searchInputRef.current.focus();
      }
    }, 0);
  };

  const handleSearch = () => {
    if (activeTab !== 'teachers') {
      setActiveTab('teachers');
    }

    if (!teacherSearch.trim()) {
      setFilteredTeachers([]);
      setShowAutocomplete(false);
      return;
    }
    
    const searchLower = teacherSearch.toLowerCase();
    const filtered = teachers.filter(teacher => 
      teacher.name.toLowerCase().includes(searchLower) ||
      (teacher.email && teacher.email.toLowerCase().includes(searchLower)) ||
      (teacher.type && teacher.type.toLowerCase().includes(searchLower))
    );
    
    setFilteredTeachers(filtered);
    setShowAutocomplete(false);
    
    setTimeout(() => {
      if (searchInputRef.current) {
        searchInputRef.current.focus();
      }
    }, 0);
  };

  const handleClearSearch = () => {
    setTeacherSearch('');
    setFilteredTeachers([]);
    setAutocompleteTeachers([]);
    setShowAutocomplete(false);
    setSelectedTeacher(null);
    setHighlightedIndex(-1);
    
    if (activeTab !== 'teachers') {
      setActiveTab('teachers');
    }
    
    setTimeout(() => {
      if (searchInputRef.current) {
        searchInputRef.current.focus();
      }
    }, 0);
  };

  const handleAutocompleteSelect = (teacher) => {
    if (activeTab !== 'teachers') {
      setActiveTab('teachers');
    }
    
    setTeacherSearch(teacher.name);
    setFilteredTeachers([teacher]);
    setShowAutocomplete(false);
    setAutocompleteTeachers([]);
    setHighlightedIndex(-1);
    
    setTimeout(() => {
      if (searchInputRef.current) {
        searchInputRef.current.focus();
      }
    }, 0);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter') {
      if (showAutocomplete && highlightedIndex >= 0) {
        e.preventDefault();
        handleAutocompleteSelect(autocompleteTeachers[highlightedIndex]);
      } else {
        handleSearch();
      }
    }
    
    if (!showAutocomplete || autocompleteTeachers.length === 0) return;

    switch (e.key) {
      case 'ArrowDown':
        e.preventDefault();
        setHighlightedIndex((prev) => (prev + 1) % autocompleteTeachers.length);
        break;
      case 'ArrowUp':
        e.preventDefault();
        setHighlightedIndex((prev) => (prev - 1 + autocompleteTeachers.length) % autocompleteTeachers.length);
        break;
      case 'Escape':
        setShowAutocomplete(false);
        setHighlightedIndex(-1);
        break;
      default:
        break;
    }
  };

  const subjectColors = useMemo(() => {
    const colors = {};
    [...sections.flatMap(s => s.schedules || []), ...teachers.flatMap(t => t.schedules || [])]
      .forEach(schedule => {
        if (schedule.subject && !colors[schedule.subject.id]) {
          const colorIndex = schedule.subject.id % colorPalette.length;
          colors[schedule.subject.id] = colorPalette[colorIndex];
        }
      });
    return colors;
  }, [sections, teachers]);

  const getColorForSubject = (subject) => {
    if (!subject) return colorPalette[0];
    return subjectColors[subject.id] || colorPalette[subject.id % colorPalette.length];
  };

  const emptyCellColor = { 
    bg: 'rgba(255, 255, 255, 0.05)', 
    border: 'rgba(255, 255, 255, 0.1)', 
    text: 'rgba(255, 255, 255, 0.6)' 
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  useEffect(() => {
    filterSections();
  }, [selectedLevel, sections]);

  useEffect(() => {
    if (selectedSection) {
      loadSectionSchedules();
    }
    if (selectedTeacher) {
      loadTeacherSchedules();
    }
  }, [selectedSemester]);

  const loadInitialData = async () => {
    try {
      const [sectionsRes, teachersRes, academicYearRes, semestersRes, levelsRes] = await Promise.all([
        apiClient.getSections(),
        apiClient.getTeachers(),
        apiClient.getActiveAcademicYear(),
        apiClient.getSemesters(),
        apiClient.getLevels()
      ]);

      if (sectionsRes.ok) setSections(sectionsRes.data);
      if (teachersRes.ok) setTeachers(teachersRes.data);
      if (academicYearRes.ok) setAcademicYear(academicYearRes.data);
      if (semestersRes.ok) setSemesters(semestersRes.data);
      if (levelsRes.ok) setLevels(levelsRes.data);
    } catch (error) {
      console.error('Error loading initial data:', error);
    }
  };

  const filterSections = () => {
    let filtered = sections;
    
    if (selectedLevel) {
      filtered = filtered.filter(section => section.level_id === parseInt(selectedLevel));
    }
    
    setFilteredSections(filtered);
  };

  const loadSectionSchedules = async (section = selectedSection) => {
    if (!section) return;
    
    try {
      const res = await apiClient.getSchedules({
        section_id: section.id,
        academic_year_id: academicYear?.id
      });
      
      if (res.ok) {
        let schedules = res.data;
        if (section.level?.has_semesters && selectedSemester) {
          schedules = schedules.filter(schedule => 
            schedule.subject?.semester_id === selectedSemester
          );
        }
        setSectionSchedules(schedules);
      }
    } catch (error) {
      console.error('Error loading section schedules:', error);
    }
  };

  const loadTeacherSchedules = async (teacher = selectedTeacher) => {
    if (!teacher) return;
    
    try {
      const res = await apiClient.getTeacherSchedulesSemesterAware(
        teacher.id, 
        academicYear?.id,
        selectedSemester
      );
      
      if (res.ok) {
        setTeacherSchedules(res.data);
      } else {
        console.error('Failed to load teacher schedules:', res.error);
        setTeacherSchedules([]);
      }
    } catch (error) {
      console.error('Error loading teacher schedules:', error);
      setTeacherSchedules([]);
    }
  };

  const handleScheduleClick = (schedule) => {
    setSelectedSchedule(schedule);
  };

  const handlePreview = () => {
    setShowPrintModal(true);
  };

  const handlePrint = () => {
    window.print();
  };

  const handleApprove = async () => {
    if (!selectedSection) return;
    
    try {
      const fileName = generateProperFileName();
      
      const exportResult = await apiClient.exportSchedulesPdf({
        academic_year_id: academicYear?.id,
        section_id: selectedSection.id
      });
      
      if (exportResult.ok) {
        alert(`Schedule approved and exported as ${fileName}`);
      }
    } catch (error) {
      console.error('Error approving schedule:', error);
    }
  };

  const handleReject = () => {
    if (!selectedSection) return;
    
    setPendingReject(selectedSection);
    setShowWarning(true);
  };

  const confirmReject = async () => {
    if (!pendingReject) return;
    
    try {
      const schedules = await apiClient.getSchedules({
        section_id: pendingReject.id,
        academic_year_id: academicYear?.id
      });
      
      if (schedules.ok) {
        for (const schedule of schedules.data) {
          await apiClient.deleteSchedule(schedule.id);
        }
        setSectionSchedules([]);
        alert(`All schedules for ${pendingReject.name} have been rejected and removed.`);
      }
    } catch (error) {
      console.error('Error rejecting schedules:', error);
      alert('Error rejecting schedules. Please try again.');
    } finally {
      setShowWarning(false);
      setPendingReject(null);
    }
  };

  const cancelReject = () => {
    setShowWarning(false);
    setPendingReject(null);
  };

  const handleExportPDF = async () => {
    if (!getCurrentEntity()) return;
    
    try {
      const entity = getCurrentEntity();
      const fileName = generateProperFileName();
      
      let exportResult;
      if (activeTab === 'sections') {
        exportResult = await apiClient.exportSchedulesPdf({
          academic_year_id: academicYear?.id,
          section_id: entity.id
        });
      } else {
        exportResult = await apiClient.exportTeacherSchedule(entity.id, {
          academic_year_id: academicYear?.id
        });
      }
      
      if (exportResult.ok) {
        alert(`Schedule exported as ${fileName}`);
      }
    } catch (error) {
      console.error('Error exporting schedule:', error);
      alert('Error exporting schedule. Please try again.');
    }
  };

  const generateProperFileName = () => {
    const entity = getCurrentEntity();
    const year = academicYear ? `_${academicYear.start_date.split('-')[0]}-${academicYear.end_date.split('-')[0]}` : '';
    const semester = selectedSemester ? `_${semesters.find(s => s.id === selectedSemester)?.name}` : '';
    const type = activeTab === 'sections' ? 'ClassSchedule' : 'TeacherSchedule';
    
    return `DWCB_${entity.name}_${type}${semester}${year}_${new Date().toISOString().split('T')[0]}.pdf`;
  };

  const getTimeSlots = () => {
    return [
      '7:30-8:30', '8:30-9:30', '9:30-10:30', 
      '10:30-11:00', // BREAK
      '11:00-12:00', '12:00-1:00', // LUNCH
      '1:30-2:30', '2:30-3:30', '3:30-4:30', '4:30-5:30', '5:30-6:30' // AFTERNOON
    ];
  };

  const getScheduleForTimeSlot = (schedules, day, timeSlot) => {
    if (timeSlot.includes('10:30-11:00') || timeSlot === '12:00-1:00') {
      return null;
    }

    const [slotStart, slotEnd] = timeSlot.split('-');
    
    const convertTo24Hour = (time12h) => {
      let [time, modifier] = time12h.split(' ');
      let [hours, minutes] = time.split(':');
      
      if (modifier === 'PM' && hours !== '12') {
        hours = parseInt(hours, 10) + 12;
      }
      if (modifier === 'AM' && hours === '12') {
        hours = '00';
      }
      
      hours = hours.toString().padStart(2, '0');
      minutes = minutes.toString().padStart(2, '0');
      
      return `${hours}:${minutes}:00`;
    };

    const normalizeTime = (timeStr) => {
      if (!timeStr) return '';
      
      if (timeStr.includes(':') && timeStr.split(':').length === 3) {
        return timeStr;
      }
      
      let time = timeStr.toString().trim();
      time = time.replace(/\s*(AM|PM|am|pm)\s*/gi, '');
      
      const parts = time.split(':');
      let hours = parts[0];
      let minutes = parts[1] || '00';
      
      if (minutes.length > 2) minutes = minutes.substring(0, 2);
      
      hours = hours.padStart(2, '0');
      minutes = minutes.padStart(2, '0');
      
      return `${hours}:${minutes}:00`;
    };

    const normalizedSlotStart = convertTo24Hour(`${slotStart} ${parseInt(slotStart.split(':')[0]) < 12 ? 'AM' : 'PM'}`);
    const normalizedSlotEnd = convertTo24Hour(`${slotEnd} ${parseInt(slotEnd.split(':')[0]) < 12 ? 'AM' : 'PM'}`);

    return schedules.find(schedule => {
      if (!schedule.time_start || !schedule.time_end || schedule.day !== day) {
        return false;
      }
      
      const scheduleStart = normalizeTime(schedule.time_start);
      const scheduleEnd = normalizeTime(schedule.time_end);
      
      return scheduleStart === normalizedSlotStart && scheduleEnd === normalizedSlotEnd;
    });
  };

  const getScheduleForTimeSlotDirect = (schedules, day, timeSlot) => {
    if (timeSlot.includes('10:30-11:00') || timeSlot === '12:00-1:00') {
      return null;
    }

    const timeSlotMap = {
      '7:30-8:30': { start: '07:30:00', end: '08:30:00' },
      '8:30-9:30': { start: '08:30:00', end: '09:30:00' },
      '9:30-10:30': { start: '09:30:00', end: '10:30:00' },
      '11:00-12:00': { start: '11:00:00', end: '12:00:00' },
      '12:00-1:00': { start: '12:00:00', end: '13:00:00' },
      '1:30-2:30': { start: '13:30:00', end: '14:30:00' },
      '2:30-3:30': { start: '14:30:00', end: '15:30:00' },
      '3:30-4:30': { start: '15:30:00', end: '16:30:00' },
      '4:30-5:30': { start: '16:30:00', end: '17:30:00' },
      '5:30-6:30': { start: '17:30:00', end: '18:30:00' }
    };

    const slotTimes = timeSlotMap[timeSlot];
    if (!slotTimes) return null;

    return schedules.find(schedule => {
      if (!schedule.time_start || !schedule.time_end || schedule.day !== day) {
        return false;
      }
      
      return schedule.time_start === slotTimes.start && schedule.time_end === slotTimes.end;
    });
  };

  const getAllSchedulesForDay = (schedules, day) => {
    return schedules.filter(schedule => schedule.day === day);
  };

  const getCurrentSchedules = () => {
    return activeTab === 'sections' ? sectionSchedules : teacherSchedules;
  };

  const getCurrentEntity = () => {
    return activeTab === 'sections' ? selectedSection : selectedTeacher;
  };

  const calculateDuration = (start, end) => {
    if (!start || !end) return 'N/A';
    const startTime = new Date(`2000-01-01T${start}`);
    const endTime = new Date(`2000-01-01T${end}`);
    const diff = (endTime - startTime) / (1000 * 60);
    return `${Math.floor(diff / 60)}h ${diff % 60}m`;
  };

  const calculateTeacherLoad = () => {
    if (activeTab !== 'teachers' || !teacherSchedules.length) return 0;
    
    let totalMinutes = 0;
    teacherSchedules.forEach(schedule => {
      if (schedule.time_start && schedule.time_end) {
        const start = new Date(`2000-01-01T${schedule.time_start}`);
        const end = new Date(`2000-01-01T${schedule.time_end}`);
        const diff = (end - start) / (1000 * 60);
        totalMinutes += diff;
      }
    });
    
    return Math.round(totalMinutes / 60);
  };

  const ScheduleGrid = ({ schedules }) => {
    const timeSlots = getTimeSlots();
    
    return (
      <div 
        ref={scheduleContainerRef}
        className="schedule-container"
      >
        <motion.div 
          className="schedule-grid"
          initial={{ opacity: 0, x: -50 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.3, ease: "easeOut" }}
        >
          <div className="grid-header">
            <div className="time-header">Time</div>
            {days.map(day => (
              <div key={day} className="day-header">
                {day.substring(0, 3)}
              </div>
            ))}
          </div>
          
          <div className="grid-body">
            {timeSlots.map(timeSlot => {
              const isBreak = timeSlot.includes('10:30-11:00');
              const isLunch = timeSlot === '12:00-1:00';
              
              return (
                <div key={timeSlot} className="time-row">
                  <div className="time-slot">{timeSlot}</div>
                  {days.map(day => {
                    if (isBreak || isLunch) {
                      return (
                        <div key={day} className="break-cell">
                          {isLunch ? 'LUNCH' : 'BREAK'}
                        </div>
                      );
                    }

                    const schedule = getScheduleForTimeSlotDirect(schedules, day, timeSlot) || 
                                    getScheduleForTimeSlot(schedules, day, timeSlot);
                    const colorScheme = schedule ? getColorForSubject(schedule.subject) : emptyCellColor;
                    
                    return (
                      <div
                        key={day}
                        className={`schedule-cell ${schedule ? 'has-schedule' : ''}`}
                        style={{ 
                          backgroundColor: colorScheme.bg,
                          border: `1px solid ${colorScheme.border}`,
                          color: colorScheme.text
                        }}
                        onClick={() => schedule && handleScheduleClick(schedule)}
                      >
                        {schedule && (
                          <div className="schedule-content">
                            <div className="subject-name">
                              {schedule.subject?.name || 'Unknown Subject'}
                            </div>
                            <div className="teacher-name">
                              {activeTab === 'sections' 
                                ? (schedule.teacher?.name || 'No Teacher') 
                                : (schedule.section?.name || 'No Section')
                              }
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              );
            })}
          </div>
        </motion.div>
      </div>
    );
  };

  const generateTimetableHTML = () => {
    const entity = getCurrentEntity();
    const schedules = getCurrentSchedules();
    const timeSlots = getTimeSlots();
    const totalLoad = calculateTeacherLoad();

    const formatTimeForDisplay = (time24h) => {
      if (!time24h) return '';
      const [hours, minutes] = time24h.split(':');
      const hour = parseInt(hours, 10);
      const ampm = hour >= 12 ? 'PM' : 'AM';
      const displayHour = hour % 12 || 12;
      return `${displayHour}:${minutes} ${ampm}`;
    };

    return (
      <div className="timetable-container" style={{ width: '100%', margin: 0, padding: 0 }}>
        <table className="timetable" aria-label={`${entity?.name} Class Program`}>
          <caption style={{ 
            textAlign: 'center', 
            marginBottom: '20px',
            padding: '10px 0',
            borderBottom: '2px solid #e1e4ea'
          }}>
            <div className="school">
              <div className="school-title">DIVINE WORD COLLEGE OF BANGUED</div>
              <div className="school-sub">High School Department — Rizal Street, Zone 6, Bangued, Abra</div>
              <div className="program-title">
                {activeTab === 'sections' ? 'CLASS PROGRAM' : 'TEACHER SCHEDULE'} — School Year {academicYear ? `${academicYear.start_date.split('-')[0]} – ${academicYear.end_date.split('-')[0]}` : '2025 – 2026'} — {selectedSemester ? semesters.find(s => s.id === selectedSemester)?.name : 'First Semester'}
              </div>
              <div className="meta">
                {activeTab === 'sections' ? (
                  `${entity?.level?.name || 'Grade'} — ${entity?.name} • Adviser: ${entity?.adviser?.name || 'Not assigned'}`
                ) : (
                  `Teacher: ${entity?.name} • Total Load: ${totalLoad} hours`
                )}
              </div>
            </div>
          </caption>
          <thead>
            <tr>
              <th scope="col" className="time-col">TIME</th>
              <th scope="col">MONDAY</th>
              <th scope="col">TUESDAY</th>
              <th scope="col">WEDNESDAY</th>
              <th scope="col">THURSDAY</th>
              <th scope="col">FRIDAY</th>
            </tr>
          </thead>
          <tbody>
            {timeSlots.map((timeSlot, index) => {
              const isBreak = timeSlot.includes('10:30-11:00');
              const isLunch = timeSlot === '12:00-1:00';
              
              if (isBreak) {
                return (
                  <tr key={timeSlot} className="break-row">
                    <th className="time-col" scope="row">{timeSlot}</th>
                    <td colSpan="5" className="break">BREAK</td>
                  </tr>
                );
              }
              
              if (isLunch) {
                return (
                  <tr key={timeSlot} className="break-row">
                    <th className="time-col" scope="row">{timeSlot}</th>
                    <td colSpan="5" className="break">LUNCH</td>
                  </tr>
                );
              }
              
              return (
                <tr key={timeSlot}>
                  <th className="time-col" scope="row">{timeSlot}</th>
                  {days.map(day => {
                    const schedule = getScheduleForTimeSlotDirect(schedules, day, timeSlot) || 
                                    getScheduleForTimeSlot(schedules, day, timeSlot);
                    
                    if (schedule) {
                      return (
                        <td key={day}>
                          <div className="subject">
                            {schedule.subject?.name || 'Unknown Subject'}
                            <div className="teacher">
                              {activeTab === 'sections' 
                                ? schedule.teacher?.name || 'No Teacher'
                                : schedule.section?.name || 'No Section'
                              }
                            </div>
                          </div>
                        </td>
                      );
                    }
                    
                    return (
                      <td key={day}>
                        <div className="subject empty">—</div>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    );
  };

  const SimpleToggleTab = () => (
    <div className="simple-tabs">
      <button 
        className={`simple-tab-button ${activeTab === 'sections' ? 'active' : ''}`}
        onClick={() => handleTabChange('sections')}
      >
        📚 Sections
      </button>
      <button 
        className={`simple-tab-button ${activeTab === 'teachers' ? 'active' : ''}`}
        onClick={() => handleTabChange('teachers')}
      >
        👨‍🏫 Teachers
      </button>
    </div>
  );

  const SectionCard = ({ section }) => (
    <motion.div
      className={`section-card ${selectedSection?.id === section.id ? 'selected' : ''}`}
      onClick={() => handleSectionSelect(section)}
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
    >
      <div className="card-header">
        <h4>{section.name}</h4>
        <span className="level-badge">{section.level?.name}</span>
      </div>
      <div className="card-details">
        <div className="detail-item">
          <span className="label">Strand:</span>
          <span className="value">{section.strand?.code || 'N/A'}</span>
        </div>
        <div className="detail-item">
          <span className="label">Adviser:</span>
          <span className="value">{section.adviser?.name || 'Not assigned'}</span>
        </div>
        <div className="detail-item">
          <span className="label">Students:</span>
          <span className="value">{section.student_count || 0}</span>
        </div>
      </div>
    </motion.div>
  );

  const TeacherCard = ({ teacher }) => (
    <motion.div
      className={`teacher-card ${selectedTeacher?.id === teacher.id ? 'selected' : ''}`}
      onClick={() => handleTeacherSelect(teacher)}
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
    >
      <div className="card-header">
        <h4>{teacher.name}</h4>
        <span className="type-badge">{teacher.type}</span>
      </div>
      <div className="card-details">
        <div className="detail-item">
          <span className="label">Email:</span>
          <span className="value">{teacher.email || 'N/A'}</span>
        </div>
        <div className="detail-item">
          <span className="label">Status:</span>
          <span className="value">{teacher.status || 'Active'}</span>
        </div>
      </div>
    </motion.div>
  );

  const AutocompleteItem = ({ teacher, index, onSelect }) => (
    <div 
      className={`autocomplete-item ${index === highlightedIndex ? 'highlighted' : ''}`}
      onMouseDown={() => onSelect(teacher)}
    >
      <div className="autocomplete-name">{teacher.name}</div>
      <div className="autocomplete-details">
        <span className="autocomplete-email">{teacher.email}</span>
        <span className="autocomplete-type">{teacher.type}</span>
      </div>
    </div>
  );

  const FilterPanel = () => (
    <motion.div 
      className="filter-panel"
      layout
    >
      <div className="panel-header">
        <h2>Filter Options</h2>
        <p>Select {activeTab === 'sections' ? 'sections' : 'teachers'} to view schedules</p>
      </div>

      <SimpleToggleTab />

      <div className="selection-section scrollable" ref={cardsContainerRef}>
        {activeTab === 'sections' ? (
          <>
            <div className="filter-group">
              <label>Filter by Level</label>
              <select 
                value={selectedLevel}
                onChange={(e) => setSelectedLevel(e.target.value)}
                className="filter-select"
              >
                <option value="">All Levels</option>
                {levels.map(level => (
                  <option key={level.id} value={level.id}>
                    {level.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="filter-group">
              <label>Select Semester</label>
              <select 
                value={selectedSemester || ''}
                onChange={(e) => setSelectedSemester(e.target.value ? parseInt(e.target.value) : null)}
                className="filter-select"
              >
                <option value="">All Semesters</option>
                {semesters.map(semester => (
                  <option key={semester.id} value={semester.id}>
                    {semester.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="cards-container">
              {filteredSections.map(section => (
                <SectionCard key={section.id} section={section} />
              ))}
              {filteredSections.length === 0 && selectedLevel && (
                <div className="no-results">
                  <p>No sections found for the selected level</p>
                </div>
              )}
              {filteredSections.length === 0 && !selectedLevel && (
                <div className="no-results">
                  <p>Select a level to view sections</p>
                </div>
              )}
            </div>
          </>
        ) : (
          <>
            <div className="filter-group">
              <label>Select Semester</label>
              <select 
                value={selectedSemester || ''}
                onChange={(e) => setSelectedSemester(e.target.value ? parseInt(e.target.value) : null)}
                className="filter-select"
              >
                <option value="">All Semesters</option>
                {semesters.map(semester => (
                  <option key={semester.id} value={semester.id}>
                    {semester.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="search-section">
              <div className="search-input-group">
                <input
                  ref={searchInputRef}
                  type="text"
                  placeholder="Search teachers by name, email, or type..."
                  value={teacherSearch}
                  onChange={(e) => handleSearchChange(e.target.value)}
                  onKeyDown={handleKeyDown}
                  className="search-input autocomplete-input"
                />
                <button 
                  onClick={handleSearch}
                  className="search-button"
                  title="Search Teachers"
                >
                  🔍
                </button>
                {teacherSearch && (
                  <button 
                    onClick={handleClearSearch}
                    className="clear-button"
                    title="Clear Search"
                  >
                    ✕
                  </button>
                )}
              </div>

              <AnimatePresence>
                {showAutocomplete && autocompleteTeachers.length > 0 && (
                  <motion.div 
                    className="autocomplete-dropdown"
                    initial={{ opacity: 0, y: -10 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -10 }}
                  >
                    {autocompleteTeachers.map((teacher, index) => (
                      <AutocompleteItem 
                        key={teacher.id} 
                        teacher={teacher}
                        index={index}
                        onSelect={handleAutocompleteSelect}
                      />
                    ))}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            <div className="cards-container">
              {filteredTeachers.length > 0 ? (
                filteredTeachers.map(teacher => (
                  <TeacherCard key={teacher.id} teacher={teacher} />
                ))
              ) : selectedTeacher ? (
                <TeacherCard key={selectedTeacher.id} teacher={selectedTeacher} />
              ) : teacherSearch && filteredTeachers.length === 0 ? (
                <div className="no-results">
                  <p>No teachers found matching "{teacherSearch}"</p>
                  <button 
                    onClick={handleClearSearch}
                    className="clear-search-btn"
                  >
                    Clear Search
                  </button>
                </div>
              ) : !teacherSearch && !selectedTeacher ? (
                <div className="no-results">
                  <p>Use the search bar above to find teachers</p>
                </div>
              ) : null}
            </div>
          </>
        )}
      </div>
    </motion.div>
  );

  const PrintModal = () => (
    <motion.div
      className="print-modal-overlay"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      onClick={() => setShowPrintModal(false)}
    >
      <motion.div
        className="print-modal-content"
        initial={{ scale: 0.8, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.8, opacity: 0 }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="print-modal-header">
          <h3>📄 Schedule Preview</h3>
          <button onClick={() => setShowPrintModal(false)} className="close-btn">×</button>
        </div>
        <div className="print-modal-body">
          {generateTimetableHTML()}
        </div>
        <div className="print-actions">
          <button onClick={() => setShowPrintModal(false)} className="close-print-btn">
            Close
          </button>
          <button onClick={handlePrint} className="print-btn">
            🖨️ Print
          </button>
          {selectedSection && (
            <>
              <button onClick={handleReject} className="close-print-btn" style={{background: 'rgba(239, 68, 68, 0.8)'}}>
                ❌ Reject
              </button>
              <button onClick={handleApprove} className="print-btn" style={{background: 'rgba(34, 197, 94, 0.8)'}}>
                ✅ Approve
              </button>
            </>
          )}
        </div>
      </motion.div>
    </motion.div>
  );

  const WarningModal = () => (
    <motion.div
      className="warning-modal"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
    >
      <motion.div
        className="warning-content"
        initial={{ scale: 0.8, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 0.8, opacity: 0 }}
      >
        <div className="warning-header">
          <h3>⚠️ Reject Schedule Confirmation</h3>
        </div>
        <div className="warning-body">
          <p>You are about to reject ALL schedules for <strong>{pendingReject?.name}</strong>. This action cannot be undone.</p>
          
          <div className="warning-details">
            <p><strong>This will permanently delete:</strong></p>
            <ul>
              <li>All class schedules for this section</li>
              <li>Teacher assignments for this section</li>
              <li>Time slot reservations</li>
              <li>All associated schedule data</li>
            </ul>
          </div>
          
          <p>Are you sure you want to proceed?</p>
        </div>
        <div className="warning-actions">
          <button onClick={cancelReject} className="warning-cancel">
            Cancel
          </button>
          <button onClick={confirmReject} className="warning-confirm">
            Yes, Reject All Schedules
          </button>
        </div>
      </motion.div>
    </motion.div>
  );

  const ScheduleModal = ({ schedule, onClose }) => {
    const colorScheme = schedule?.subject ? getColorForSubject(schedule.subject) : colorPalette[0];
    
    return (
      <motion.div
        className="modal-overlay"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
      >
        <motion.div
          className="modal-content"
          initial={{ scale: 0.8, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          exit={{ scale: 0.8, opacity: 0 }}
          onClick={(e) => e.stopPropagation()}
          style={{
            backgroundColor: colorScheme.bg,
            border: `2px solid ${colorScheme.border}`,
            color: colorScheme.text
          }}
        >
          <div className="modal-header">
            <h3>📚 Schedule Details</h3>
            <button onClick={onClose} className="close-btn">×</button>
          </div>
          <div className="modal-body">
            <div className="modal-section">
              <h4>Class Information</h4>
              <div className="detail-grid">
                <div className="detail-item">
                  <label>Subject:</label>
                  <span>{schedule?.subject?.name || 'N/A'}</span>
                </div>
                <div className="detail-item">
                  <label>Teacher:</label>
                  <span>{schedule?.teacher?.name || 'N/A'}</span>
                </div>
                <div className="detail-item">
                  <label>Section:</label>
                  <span>{schedule?.section?.name || 'N/A'}</span>
                </div>
              </div>
            </div>
            
            <div className="modal-section">
              <h4>Schedule Information</h4>
              <div className="detail-grid">
                <div className="detail-item">
                  <label>Day:</label>
                  <span>{schedule?.day || 'N/A'}</span>
                </div>
                <div className="detail-item">
                  <label>Time:</label>
                  <span>{schedule?.time_start} - {schedule?.time_end}</span>
                </div>
                <div className="detail-item">
                  <label>Duration:</label>
                  <span>{calculateDuration(schedule?.time_start, schedule?.time_end)}</span>
                </div>
              </div>
            </div>
          </div>
        </motion.div>
      </motion.div>
    );
  };

  const PreviewButton = () => (
    <div className="controls-section">
      <button onClick={handlePreview} className="preview-btn" disabled={!getCurrentEntity()}>
        👁️ Preview Schedule
      </button>
    </div>
  );

  return (
    <div className="schedule-viewer-container">
      <div className="viewer-title">
        <h1>Schedule Viewer</h1>
      </div>
      
      <div className="viewer-layout">
        <FilterPanel />
        
        <AnimatePresence mode="wait">
          {(selectedSection || selectedTeacher || activeTab === 'teachers') && (
            <motion.div 
              className="schedule-viewer-panel"
              initial={{ opacity: 0, x: 50 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -50 }}
              transition={{ type: "spring", stiffness: 300, damping: 30 }}
            >
              <PreviewButton />

              <div ref={contentRef}>
                <div className="viewer-header">
                  <h3>
                    {selectedSection ? `${selectedSection.name} Schedule` : 
                     selectedTeacher ? `${selectedTeacher.name} Schedule` : 
                     activeTab === 'teachers' ? 'Teacher Schedule' : 'Select a Schedule'}
                  </h3>
                  {(selectedSection || selectedTeacher) && (
                    <div className="selection-info">
                      <span className="selection-badge">
                        {selectedSection ? '📚 Section' : '👨‍🏫 Teacher'}: 
                        {selectedSection?.name || selectedTeacher?.name}
                      </span>
                      {selectedTeacher && (
                        <span className="selection-badge">
                          Load: {calculateTeacherLoad()} hours
                        </span>
                      )}
                    </div>
                  )}
                </div>
                
                {getCurrentSchedules().length > 0 ? (
                  <ScheduleGrid schedules={getCurrentSchedules()} />
                ) : (
                  <div className="no-schedules">
                    <div className="no-schedules-icon">📅</div>
                    <h3>No schedules found</h3>
                    <p>There are no scheduled classes for the selected criteria.</p>
                    {selectedTeacher && (
                      <p style={{ fontSize: '0.9rem', marginTop: '10px' }}>
                        Teacher: {selectedTeacher.name} | Semester: {semesters.find(s => s.id === selectedSemester)?.name} | Academic Year: {academicYear?.start_date?.split('-')[0]}-{academicYear?.end_date?.split('-')[0]}
                      </p>
                    )}
                  </div>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <AnimatePresence>
        {selectedSchedule && (
          <ScheduleModal 
            schedule={selectedSchedule} 
            onClose={() => setSelectedSchedule(null)} 
          />
        )}
      </AnimatePresence>

      <AnimatePresence>
        {showWarning && <WarningModal />}
      </AnimatePresence>

      <AnimatePresence>
        {showPrintModal && <PrintModal />}
      </AnimatePresence>
    </div>
  );
};

export default SchedulePDFViewer;