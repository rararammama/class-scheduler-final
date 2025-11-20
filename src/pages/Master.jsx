// frontend/src/pages/Master.jsx - Updated version
import React, { useState, useEffect } from 'react';
import { Download, Calendar, Users, BookOpen, Loader2, Filter, Search, Zap, FileText, School, Layers, Clock, AlertCircle, RefreshCw } from 'lucide-react';
import apiClient from '../utils/apiClient';
import './Master.css';

const MasterSchedule = () => {
  const [academicYears, setAcademicYears] = useState([]);
  const [selectedYear, setSelectedYear] = useState('');
  const [semesters, setSemesters] = useState([]);
  const [selectedSemester, setSelectedSemester] = useState(null);
  const [masterData, setMasterData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState(null);
  const [debugInfo, setDebugInfo] = useState(null);
  
  const [jhsSchedule, setJhsSchedule] = useState([]);
  const [shsSchedule, setShsSchedule] = useState([]);

  useEffect(() => {
    loadInitialData();
  }, []);

  const loadInitialData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      const [yearsRes, semestersRes, activeYearRes] = await Promise.all([
        apiClient.getAcademicYears(),
        apiClient.getSemesters(),
        apiClient.getActiveAcademicYear()
      ]);

      if (yearsRes.ok) {
        setAcademicYears(yearsRes.data);
        if (activeYearRes.ok && activeYearRes.data) {
          setSelectedYear(activeYearRes.data.id);
        } else if (yearsRes.data.length > 0) {
          setSelectedYear(yearsRes.data[0].id);
        }
      }

      if (semestersRes.ok) {
        setSemesters(semestersRes.data);
        setSelectedSemester(1); // Default to semester 1
      }

    } catch (error) {
      console.error('Error loading initial data:', error);
      setError('Failed to load initial data');
    } finally {
      setLoading(false);
    }
  };

  const loadMasterData = async (yearId, semesterId) => {
    if (!yearId) return;
    
    setLoading(true);
    setError(null);
    setJhsSchedule([]);
    setShsSchedule([]);
    
    try {
      console.log(`🔄 Loading master data for year ${yearId}, semester ${semesterId}`);
      
      const res = await apiClient.getMasterScheduleData(yearId, semesterId);
      
      if (res.ok && res.data) {
        console.log('✅ Master data loaded:', res.data);
        setMasterData(res.data);
        setJhsSchedule(res.data.jhs_schedule || []);
        setShsSchedule(res.data.shs_schedule || []);
      } else {
        throw new Error(res.error?.detail || 'Failed to load schedule data');
      }
    } catch (error) {
      console.error('❌ Error loading master data:', error);
      setError(error.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedYear) {
      loadMasterData(selectedYear, selectedSemester);
    }
  }, [selectedYear, selectedSemester]);

  const handleYearChange = (e) => {
    const yearId = e.target.value;
    setSelectedYear(yearId);
  };

  const handleSemesterChange = (e) => {
    const semesterId = e.target.value ? parseInt(e.target.value) : null;
    setSelectedSemester(semesterId);
  };

  const debugScheduleTimes = async () => {
    try {
      const res = await apiClient.debugScheduleTimes(selectedYear);
      if (res.ok) {
        setDebugInfo(res.data);
        console.log('🔍 Debug info:', res.data);
      }
    } catch (error) {
      console.error('Debug failed:', error);
    }
  };

  const generateSubjectColor = (subjectName) => {
    const colors = [
      '#4f46e5', '#7c3aed', '#dc2626', '#059669', '#d97706', 
      '#4338ca', '#db2777', '#0d9488', '#ea580c', '#65a30d'
    ];
    if (!subjectName) return colors[0];
    
    let hash = 0;
    for (let i = 0; i < subjectName.length; i++) {
      hash = subjectName.charCodeAt(i) + ((hash << 5) - hash);
    }
    return colors[Math.abs(hash) % colors.length];
  };

  const renderScheduleTable = (scheduleData, title = '', type = '') => {
    if (!scheduleData || scheduleData.length === 0) {
      return (
        <div className="empty-state">
          <BookOpen className="empty-state-icon" />
          <h3 className="empty-state-title">No {title} Schedule Data</h3>
          <p className="empty-state-description">
            No classes scheduled for the selected criteria.
            {type === 'JHS' ? ' JHS schedules may use different time slots.' : ' SHS schedules may be filtered by semester.'}
          </p>
        </div>
      );
    }

    const days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];

    return (
      <div className="schedule-section">
        {title && (
          <div className="schedule-section-header">
            <h3 className="schedule-section-title">{title}</h3>
            <div className="schedule-section-subtitle">
              {type === 'JHS' ? 'JHS Timing • Recess: 10:00-10:30 • Lunch: 12:30-13:30' : 
               'SHS Timing • Recess: 10:30-11:00 • Lunch: 13:00-14:00'}
            </div>
          </div>
        )}
        
        <div className="schedule-table-container">
          <table className="schedule-table">
            <thead className="schedule-table-header">
              <tr>
                <th className="time-column-header">
                  <div className="header-content">
                    <Clock className="header-icon" />
                    Time
                  </div>
                </th>
                {days.map(day => (
                  <th key={day} className="day-column-header">
                    {day.substring(0, 3)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="schedule-table-body">
              {scheduleData.map((slot, index) => (
                <tr key={index} className="schedule-table-row">
                  <td className="time-column-cell">
                    <div className="time-slot-info">
                      <div className="time-slot-time">{slot.time_slot}</div>
                      <div className="time-slot-label">{slot.label}</div>
                    </div>
                  </td>
                  {days.map(day => (
                    <td key={day} className="day-column-cell">
                      <div className="class-container">
                        {slot.days[day]?.map((classItem, classIndex) => (
                          <div
                            key={classIndex}
                            className="class-card"
                            style={{ 
                              borderLeftColor: generateSubjectColor(classItem.subject),
                            }}
                            title={`${classItem.section}: ${classItem.subject} with ${classItem.teacher}`}
                          >
                            <div className="class-section">{classItem.section}</div>
                            <div className="class-subject">
                              {classItem.subject_abbr || classItem.subject}
                              {classItem.semester_id && (
                                <span className="semester-badge">Sem {classItem.semester_id}</span>
                              )}
                            </div>
                            <div className="class-teacher">{classItem.teacher_lastname}</div>
                          </div>
                        ))}
                        {(!slot.days[day] || slot.days[day].length === 0) && (
                          <div className="no-classes">-</div>
                        )}
                      </div>
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  };

  const handleExportMaster = async () => {
    if (!selectedYear) return;
    
    setExporting(true);
    try {
      const res = await apiClient.exportMasterSchedulePdf(selectedYear, selectedSemester);
      
      if (res.ok && res.data) {
        // Open PDF in new tab
        window.open(`http://localhost:8000${res.data.download_url}`, '_blank');
      } else {
        setError('Export failed: ' + (res.error?.detail || 'Unknown error'));
      }
    } catch (error) {
      setError('Export failed: ' + error.message);
    } finally {
      setExporting(false);
    }
  };

  const refreshData = () => {
    loadMasterData(selectedYear, selectedSemester);
  };

  if (loading && !masterData) {
    return (
      <div className="dashboard-container">
        <div className="loading-container">
          <div className="spinner"></div>
          <div className="loading-text">Loading Master Schedule...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="dashboard-container">
      {/* Header */}
      <div className="page-header">
        <div className="header-content">
          <h1 className="page-title">Master Schedule</h1>
          <div className="page-subtitle">
            Complete school schedule overview with semester-based SHS filtering
          </div>
        </div>
        <div className="header-actions">
          <button onClick={refreshData} className="refresh-button" disabled={loading}>
            <RefreshCw className={`button-icon ${loading ? 'spinning' : ''}`} />
            Refresh
          </button>
          {masterData && (
            <div className="view-badge">
              <Zap className="badge-icon" />
              Semester View
            </div>
          )}
        </div>
      </div>

      {/* Error Display */}
      {error && (
        <div className="error-card">
          <AlertCircle className="error-icon" />
          <div className="error-content">
            <h3>Error Loading Schedule</h3>
            <p>{error}</p>
            <button onClick={debugScheduleTimes} className="debug-button">
              Debug Time Slots
            </button>
          </div>
        </div>
      )}

        {/* Controls */}
        <div className="controls-card">
          <div className="controls-grid">
            <div className="control-group">
              <div className="control-item">
                <label className="control-label">Academic Year</label>
                <div className="select-wrapper">
                  <select
                    value={selectedYear}
                    onChange={handleYearChange}
                    className="control-select"
                    disabled={loading}
                  >
                    <option value="">Select academic year</option>
                    {academicYears.map(year => (
                      <option key={year.id} value={year.id}>
                        {year.start_date} - {year.end_date} {year.status === 'active' && '(Active)'}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              
              <div className="control-item">
                <label className="control-label">SHS Semester</label>
                <div className="select-wrapper">
                  <select
                    value={selectedSemester || ''}
                    onChange={handleSemesterChange}
                    className="control-select"
                    disabled={loading}
                  >
                    <option value="">All Semesters</option>
                    {semesters.map(semester => (
                      <option key={semester.id} value={semester.id}>
                        {semester.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>

            <div className="export-group">
              <button
                onClick={handleExportMaster}
                disabled={!selectedYear || exporting || loading}
                className="export-button"
              >
                {exporting ? (
                  <Loader2 className="button-icon spinning" />
                ) : (
                  <Download className="button-icon" />
                )}
                Export PDF
              </button>
            </div>
          </div>
        </div>

      {/* Statistics */}
      {masterData && (
        <div className="stats-grid">
          <div className="stat-card">
            <Calendar className="stat-icon" />
            <div className="stat-value">{masterData.total_classes || 0}</div>
            <div className="stat-label">Total Classes</div>
          </div>
          
          <div className="stat-card">
            <School className="stat-icon" />
            <div className="stat-value">{masterData.jhs_classes || 0}</div>
            <div className="stat-label">JHS Classes</div>
          </div>
          
          <div className="stat-card">
            <Layers className="stat-icon" />
            <div className="stat-value">{masterData.shs_classes || 0}</div>
            <div className="stat-label">SHS Classes</div>
          </div>

          <div className="stat-card">
            <FileText className="stat-icon" />
            <div className="stat-value">
              {selectedSemester ? `Sem ${selectedSemester}` : 'All'}
            </div>
            <div className="stat-label">SHS Semester</div>
          </div>
        </div>
      )}

      {/* Debug Info */}
      {debugInfo && (
        <div className="debug-card">
          <h4>Debug Information</h4>
          <pre>{JSON.stringify(debugInfo, null, 2)}</pre>
          <button onClick={() => setDebugInfo(null)} className="close-debug">
            Close
          </button>
        </div>
      )}

      {/* Main Content */}
      <div className="content-card">
        <div className="content-header">
          <h2 className="content-title">
            Master Schedule - {selectedYear && academicYears.find(y => y.id === parseInt(selectedYear))?.start_date} to {selectedYear && academicYears.find(y => y.id === parseInt(selectedYear))?.end_date}
            {selectedSemester && ` - Semester ${selectedSemester}`}
          </h2>
        </div>

        <div className="schedule-content">
          {renderScheduleTable(jhsSchedule, 'Junior High School (JHS)', 'JHS')}
          {renderScheduleTable(shsSchedule, `Senior High School ${selectedSemester ? `- Semester ${selectedSemester}` : ''}`, 'SHS')}
          
          {jhsSchedule.length === 0 && shsSchedule.length === 0 && masterData && (
            <div className="empty-state">
              <BookOpen className="empty-state-icon" />
              <h3 className="empty-state-title">No Schedule Data Available</h3>
              <p className="empty-state-description">
                No classes scheduled for the selected academic year and semester.
                This could mean:
              </p>
              <ul className="empty-state-list">
                <li>No schedules have been created yet</li>
                <li>Schedules use different time slots</li>
                <li>Data filtering is too restrictive</li>
              </ul>
              <button onClick={debugScheduleTimes} className="export-button">
                <AlertCircle className="button-icon" />
                Debug Schedule Times
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default MasterSchedule;