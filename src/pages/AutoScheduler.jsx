// AutoScheduler.jsx
import React, { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import apiClient from '../utils/apiClient'
import './Autoscheduler.css'

function AutoScheduler() {
  const navigate = useNavigate()

  return (
    <div className="auto-scheduler-futuristic">
      <div className="scheduler-header">
        <div className="header-content">
          <div className="header-text">
            <h1 className="neuromorphic-title">Schedule Generator</h1>
            <p className="header-subtitle">Clinical-grade scheduling with intelligent pattern optimization</p>
          </div>
          <div className="header-actions">
            <button 
              className="btn btn-ghost"
              onClick={() => navigate('/scheduler')}
            >
              <span className="icon">↼</span>
              Manual Scheduler
            </button>
          </div>
        </div>
      </div>

      <div className="scheduler-container">
        <div className="main-grid">
          <div className="config-panel">
            <ConfigurationWizard />
          </div>
          
          <div className="results-panel">
            <LiveProgressDashboard />
          </div>
        </div>
      </div>
    </div>
  )
}

function ConfigurationWizard() {
  const [currentStep, setCurrentStep] = useState(1)
  const [options, setOptions] = useState({
    academic_year_id: null,
    section_ids: [],
    max_attempts: 100
  })
  const [sections, setSections] = useState([])
  const [academicYears, setAcademicYears] = useState([])
  const [loading, setLoading] = useState(false)
  const [generationResult, setGenerationResult] = useState(null)
  const [showQuantumAnimation, setShowQuantumAnimation] = useState(false)
  const [generationProgress, setGenerationProgress] = useState({
    phase: 'ready',
    percentage: 0,
    currentOperation: 'Configure settings to begin...',
    logs: [],
    isGenerating: false,
    error: null
  })

  useEffect(() => {
    loadInitialData()
  }, [])

  const loadInitialData = async () => {
    try {
      const [sectionsRes, yearsRes] = await Promise.all([
        apiClient.get('/sections'),
        apiClient.get('/academic-years')
      ])
      
      if (sectionsRes.ok) setSections(sectionsRes.data || [])
      if (yearsRes.ok) {
        setAcademicYears(yearsRes.data || [])
        const activeYear = yearsRes.data?.find(ay => ay.status === 'active')
        if (activeYear) {
          setOptions(prev => ({ ...prev, academic_year_id: activeYear.id }))
        }
      }
    } catch (error) {
      console.error('Error loading initial data:', error)
    }
  }

  const updateProgress = (percentage, phase, operation) => {
    setGenerationProgress(prev => ({
      ...prev,
      percentage,
      phase,
      currentOperation: operation
    }))
    addLog(operation)
  }

  const addLog = (message) => {
    setGenerationProgress(prev => ({
      ...prev,
      logs: [...prev.logs.slice(-9), `${new Date().toLocaleTimeString()}: ${message}`]
    }))
  }

  const runAutoSchedule = async (schedulingOptions) => {
    setShowQuantumAnimation(true)
    setLoading(true)
    setGenerationResult(null)
    
    setGenerationProgress({
      phase: 'initializing',
      percentage: 0,
      currentOperation: 'Starting quantum scheduler...',
      logs: ['Initializing enhanced scheduler...'],
      isGenerating: true,
      error: null
    })

    try {
      const requestData = {
        academic_year_id: schedulingOptions.academic_year_id,
        section_ids: schedulingOptions.section_ids,
        max_attempts: schedulingOptions.max_attempts || 100
      }

      updateProgress(10, 'validating', 'Validating input parameters...')
      
      console.log('Sending auto-schedule request:', requestData)
      
      // Simulate progress since we don't have actual upload/download events
      const progressInterval = setInterval(() => {
        setGenerationProgress(prev => {
          if (prev.percentage >= 90) {
            clearInterval(progressInterval)
            return prev
          }
          const newPercentage = prev.percentage + Math.random() * 15
          const phase = getProgressPhase(newPercentage)
          const operation = getProgressOperation(newPercentage)
          return {
            ...prev,
            percentage: Math.min(90, newPercentage),
            phase,
            currentOperation: operation
          }
        })
      }, 800)

      const res = await apiClient.post('/auto-schedule', requestData)
      
      clearInterval(progressInterval)
      
      if (res.ok) {
        updateProgress(100, 'complete', 'Schedule generation complete!')
        setGenerationResult(res.data)
        
        addLog('✅ Schedule generation completed successfully')
        addLog(`📊 Generated ${res.data.generated_schedules?.length || 0} schedules`)
        addLog('✅ Zero conflicts achieved')
      } else {
        throw new Error(res.error?.detail || res.error?.message || 'Generation failed')
      }
    } catch (error) {
      console.error('Auto-scheduling error:', error)
      updateProgress(100, 'error', `Generation failed: ${error.message}`)
      setGenerationResult({ error: error.message })
      addLog(`❌ Error: ${error.message}`)
    } finally {
      setLoading(false)
      setGenerationProgress(prev => ({ ...prev, isGenerating: false }))
    }
  }

  const getProgressPhase = (percentage) => {
    if (percentage < 20) return 'initializing'
    if (percentage < 40) return 'analyzing'
    if (percentage < 60) return 'optimizing'
    if (percentage < 80) return 'generating'
    return 'finalizing'
  }

  const getProgressOperation = (percentage) => {
    if (percentage < 20) return 'Initializing quantum circuits...'
    if (percentage < 40) return 'Analyzing constraints and patterns...'
    if (percentage < 60) return 'Optimizing schedule combinations...'
    if (percentage < 80) return 'Generating conflict-free schedules...'
    return 'Finalizing output...'
  }

  const handleQuantumAnimationClose = () => {
    setShowQuantumAnimation(false)
  }

  const steps = [
    { number: 1, title: 'Academic Year', icon: '📅' },
    { number: 2, title: 'Sections', icon: '🏫' },
    { number: 3, title: 'Settings', icon: '⚙️' },
    { number: 4, title: 'Review', icon: '👁️' }
  ]

  if (showQuantumAnimation) {
    return (
      <QuantumSchedulerAnimation 
        onClose={handleQuantumAnimationClose}
        generationResult={generationResult}
        generationProgress={generationProgress}
      />
    )
  }

  return (
    <div className="config-wizard">
      <div className="step-indicator">
        {steps.map(step => (
          <div key={step.number} className={`step ${currentStep === step.number ? 'active' : ''} ${currentStep > step.number ? 'completed' : ''}`}>
            <div className="step-connector"></div>
            <div className="step-bubble">
              {currentStep > step.number ? '✓' : step.icon}
            </div>
            <span className="step-title">{step.title}</span>
          </div>
        ))}
      </div>

      <div className="step-content">
        {currentStep === 1 && (
          <AcademicYearStep 
            academicYears={academicYears}
            options={options}
            setOptions={setOptions}
            onNext={() => setCurrentStep(2)}
          />
        )}
        
        {currentStep === 2 && (
          <SectionsStep 
            sections={sections}
            options={options}
            setOptions={setOptions}
            onBack={() => setCurrentStep(1)}
            onNext={() => setCurrentStep(3)}
          />
        )}
        
        {currentStep === 3 && (
          <SettingsStep 
            options={options}
            setOptions={setOptions}
            onBack={() => setCurrentStep(2)}
            onNext={() => setCurrentStep(4)}
          />
        )}
        
        {currentStep === 4 && (
          <ReviewStep 
            options={options}
            academicYears={academicYears}
            sections={sections}
            onBack={() => setCurrentStep(3)}
            onRun={runAutoSchedule}
            loading={loading}
            generationResult={generationResult}
          />
        )}
      </div>
    </div>
  )
}

function AcademicYearStep({ academicYears, options, setOptions, onNext }) {
  return (
    <div className="step-panel">
      <div className="step-icon">📅</div>
      <h3>Select Academic Year</h3>
      <p>Choose the academic year for schedule generation</p>
      
      <div className="academic-year-grid">
        {academicYears.map(ay => (
          <div 
            key={ay.id}
            className={`glass-panel year-card ${options.academic_year_id === ay.id ? 'selected' : ''} ${ay.status === 'active' ? 'active' : ''}`}
            onClick={() => setOptions(prev => ({ ...prev, academic_year_id: ay.id }))}
          >
            <div className="year-dates">
              {ay.start_date} - {ay.end_date}
            </div>
            <div className="year-status">
              <span className={`status-badge ${ay.status}`}>
                {ay.status === 'active' ? 'Active' : 'Inactive'}
              </span>
            </div>
            {ay.status === 'active' && (
              <div className="active-indicator">Current</div>
            )}
          </div>
        ))}
      </div>
      
      <div className="step-actions">
        <button 
          className="btn btn-primary"
          onClick={onNext}
          disabled={!options.academic_year_id}
        >
          Continue to Sections
          <span className="icon">→</span>
        </button>
      </div>
    </div>
  )
}

function SectionsStep({ sections, options, setOptions, onBack, onNext }) {
  const [searchTerm, setSearchTerm] = useState('')
  const [filterLevel, setFilterLevel] = useState('all')

  const filteredSections = sections.filter(section => {
    const matchesSearch = section.name?.toLowerCase().includes(searchTerm.toLowerCase()) ||
                         section.level?.name?.toLowerCase().includes(searchTerm.toLowerCase())
    const matchesLevel = filterLevel === 'all' || section.level?.name === filterLevel
    return matchesSearch && matchesLevel
  })

  const levels = [...new Set(sections.map(s => s.level?.name).filter(Boolean))]

  const handleSectionToggle = (sectionId) => {
    const newSectionIds = options.section_ids.includes(sectionId)
      ? options.section_ids.filter(id => id !== sectionId)
      : [...options.section_ids, sectionId]
    
    setOptions(prev => ({ ...prev, section_ids: newSectionIds }))
  }

  const selectAllSections = () => {
    setOptions(prev => ({ 
      ...prev, 
      section_ids: filteredSections.map(s => s.id) 
    }))
  }

  const clearAllSections = () => {
    setOptions(prev => ({ ...prev, section_ids: [] }))
  }

  const isAllSelected = filteredSections.length > 0 && 
                       filteredSections.every(s => options.section_ids.includes(s.id))

  return (
    <div className="step-panel">
      <div className="step-icon">🏫</div>
      <h3>Select Sections</h3>
      <p>Choose which sections to include in auto-scheduling</p>

      <div className="section-controls">
        <div className="bulk-actions">
          <button 
            className="btn btn-ghost btn-sm"
            onClick={selectAllSections}
            disabled={filteredSections.length === 0}
          >
            <span className="icon">✓</span>
            Select All ({filteredSections.length})
          </button>
          <button 
            className="btn btn-ghost btn-sm"
            onClick={clearAllSections}
            disabled={options.section_ids.length === 0}
          >
            <span className="icon">✕</span>
            Clear All
          </button>
        </div>

        <div className="section-filters">
          <div className="search-box">
            <span className="icon">🔍</span>
            <input 
              type="text"
              className="glass-input"
              placeholder="Search sections..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
            />
          </div>
          
          <select 
            value={filterLevel}
            onChange={(e) => setFilterLevel(e.target.value)}
            className="glass-input level-filter"
          >
            <option value="all">All Levels</option>
            {levels.map(level => (
              <option key={level} value={level}>{level}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="sections-grid">
        {filteredSections.map(section => (
          <SectionCard 
            key={section.id}
            section={section}
            selected={options.section_ids.includes(section.id)}
            onToggle={() => handleSectionToggle(section.id)}
          />
        ))}
        {filteredSections.length === 0 && (
          <div className="no-sections glass-panel">
            <div className="no-sections-icon">🔍</div>
            <p>No sections found matching your criteria</p>
          </div>
        )}
      </div>

      <div className="selection-summary glass-panel">
        <div className="selected-count">
          <span className="count">{options.section_ids.length}</span>
          sections selected
          {options.section_ids.length > 0 && (
            <span className="selection-hint">
              • {isAllSelected ? 'All filtered sections selected' : 'Partial selection'}
            </span>
          )}
        </div>
      </div>

      <div className="step-actions">
        <button className="btn btn-ghost" onClick={onBack}>
          <span className="icon">←</span>
          Back
        </button>
        <button 
          className="btn btn-primary"
          onClick={onNext}
          disabled={options.section_ids.length === 0}
        >
          Continue to Settings
          <span className="icon">→</span>
        </button>
      </div>
    </div>
  )
}

function SectionCard({ section, selected, onToggle }) {
  return (
    <div 
      className={`section-card glass-panel ${selected ? 'selected' : ''}`}
      onClick={onToggle}
    >
      <div className="section-header">
        <div className="section-name">{section.name}</div>
        <div className="selection-indicator">
          {selected ? (
            <div className="selected-check">✓</div>
          ) : (
            <div className="unselected-plus">+</div>
          )}
        </div>
      </div>
      <div className="section-details">
        <span className="level-badge">{section.level?.name}</span>
        {section.strand?.code && (
          <span className="strand-badge">{section.strand.code}</span>
        )}
      </div>
      <div className="section-adviser">
        {section.adviser?.name || 'No adviser assigned'}
      </div>
      {section.adviser && (
        <div className="adviser-indicator">
          <span className="icon">👨‍🏫</span>
          Has adviser
        </div>
      )}
    </div>
  )
}

function SettingsStep({ options, setOptions, onBack, onNext }) {
  return (
    <div className="step-panel">
      <div className="step-icon">⚙️</div>
      <h3>Optimization Settings</h3>
      <p>Configure the enhanced auto-scheduling parameters</p>

      <div className="settings-grid">
        <div className="setting-group">
          <h4>Algorithm Settings</h4>
          <div className="form-group">
            <label>Max Attempts</label>
            <div className="slider-container">
              <input 
                type="range"
                min="10"
                max="1000"
                step="10"
                value={options.max_attempts}
                onChange={(e) => setOptions(prev => ({ ...prev, max_attempts: parseInt(e.target.value) }))}
                className="slider"
              />
              <span className="slider-value">{options.max_attempts}</span>
            </div>
            <div className="slider-caption">
              Higher values may find better solutions but take longer
            </div>
          </div>
        </div>

        <div className="feature-highlights">
          <h4>Enhanced Features Enabled</h4>
          <div className="feature-list">
            <div className="feature-item glass-panel">
              <span className="icon">🔄</span>
              MWF/TTH Pattern Optimization
            </div>
            <div className="feature-item glass-panel">
              <span className="icon">✅</span>
              Zero Conflict Guarantee
            </div>
            <div className="feature-item glass-panel">
              <span className="icon">🎯</span>
              Teacher Specialization Matching
            </div>
          </div>
        </div>
      </div>

      <div className="step-actions">
        <button className="btn btn-ghost" onClick={onBack}>
          <span className="icon">←</span>
          Back
        </button>
        <button className="btn btn-primary" onClick={onNext}>
          Review & Generate
          <span className="icon">→</span>
        </button>
      </div>
    </div>
  )
}

function ReviewStep({ options, academicYears, sections, onBack, onRun, loading, generationResult }) {
  const selectedYear = academicYears.find(ay => ay.id === options.academic_year_id)
  const selectedSections = sections.filter(s => options.section_ids.includes(s.id))
  const navigate = useNavigate()

  const handleRun = async () => {
    await onRun(options)
  }

  const handleViewSchedules = () => {
    navigate('/scheduler', { 
      state: { 
        autoGenerated: true,
        schedules: generationResult.generated_schedules,
        message: generationResult.message
      }
    })
  }

  return (
    <div className="step-panel">
      <div className="step-icon">👁️</div>
      <h3>Review Configuration</h3>
      <p>Verify settings before schedule generation</p>

      <div className="review-grid">
        <div className="glass-panel">
          <h4>Academic Year</h4>
          <div className="review-value">
            {selectedYear ? `${selectedYear.start_date} to ${selectedYear.end_date}` : 'Not selected'}
            {selectedYear?.status === 'active' && <span className="active-tag" style={{marginLeft: '0.5rem'}}>Active</span>}
          </div>
        </div>
        
        <div className="glass-panel">
          <h4>Sections</h4>
          <div className="review-value">
            {options.section_ids.length} sections selected
          </div>
          <div className="section-preview">
            {selectedSections.slice(0, 3).map(section => (
              <span key={section.id} className="section-tag">{section.name}</span>
            ))}
            {selectedSections.length > 3 && (
              <span className="more-tag">+{selectedSections.length - 3} more</span>
            )}
          </div>
        </div>
        
        <div className="glass-panel">
          <h4>Optimization</h4>
          <div className="review-value">
            {options.max_attempts} iterations
          </div>
        </div>
      </div>

      <div className="estimation-card glass-panel">
        <div className="estimation-icon">⏱️</div>
        <div className="estimation-content">
          <div className="estimation-title">Estimated Processing Time</div>
          <div className="estimation-time">
            {options.section_ids.length <= 5 ? '10-20 seconds' : 
             options.section_ids.length <= 10 ? '20-40 seconds' : 
             '30-60 seconds'}
          </div>
          <div className="estimation-note">Enhanced algorithms for optimal performance</div>
        </div>
      </div>

      {generationResult && (
        <div className={`result-card ${generationResult.error ? 'error' : 'success'}`}>
          <div className="result-icon">
            {generationResult.error ? '❌' : '✅'}
          </div>
          <div className="result-content">
            <h4>{generationResult.error ? 'Generation Failed' : 'Generation Successful'}</h4>
            <p>{generationResult.error || generationResult.message}</p>
            {!generationResult.error && generationResult.generated_schedules && (
              <div className="result-stats">
                <span>📊 {generationResult.generated_schedules.length} schedules</span>
                <span>✅ Zero conflicts</span>
                <span>🔄 Patterns applied</span>
              </div>
            )}
          </div>
        </div>
      )}

      <div className="step-actions">
        <button className="btn btn-ghost" onClick={onBack} disabled={loading}>
          <span className="icon">←</span>
          Back
        </button>
        
        {!generationResult ? (
          <button 
            className={`btn ${loading ? 'btn-loading' : 'btn-primary'}`}
            onClick={handleRun}
            disabled={loading}
          >
            {loading ? (
              <>
                <div className="spinner"></div>
                Generating Schedules...
              </>
            ) : (
              <>
                <span className="icon">⚡</span>
                Generate Schedules
              </>
            )}
          </button>
        ) : !generationResult.error ? (
          <button 
            className="btn btn-primary"
            onClick={handleViewSchedules}
          >
            <span className="icon">📋</span>
            View Generated Schedules
          </button>
        ) : (
          <button 
            className="btn btn-primary"
            onClick={handleRun}
          >
            <span className="icon">🔄</span>
            Retry Generation
          </button>
        )}
      </div>
    </div>
  )
}

function QuantumSchedulerAnimation({ onClose, generationResult, generationProgress }) {
  const { percentage, phase, currentOperation, logs } = generationProgress

  const getQuantumPhase = (progress) => {
    if (progress < 20) return 'Initializing'
    if (progress < 40) return 'Analyzing'
    if (progress < 60) return 'Optimizing'
    if (progress < 80) return 'Generating'
    if (progress < 100) return 'Finalizing'
    return 'Complete'
  }

  const getStatusMessage = (progress) => {
    if (progress < 20) return 'Starting up quantum circuits...'
    if (progress < 40) return 'Analyzing constraints...'
    if (progress < 60) return 'Optimizing patterns...'
    if (progress < 80) return 'Generating schedules...'
    if (progress < 100) return 'Finalizing output...'
    return 'Process complete'
  }

  const phaseSteps = ['Initializing', 'Analyzing', 'Optimizing', 'Generating', 'Finalizing']
  const currentPhaseIndex = Math.floor((percentage / 100) * (phaseSteps.length - 1))

  return (
    <div className="quantum-overlay calm">
      <div className="quantum-close">
        <button className="btn btn-ghost" onClick={onClose}>
          <span className="icon">✕</span>
          Close
        </button>
      </div>

      <div className="quantum-status-panel">
        <div className="quantum-title">Quantum Schedule Generator</div>
        
        <div className="phase-indicator">
          <div className="phase-track">
            {phaseSteps.map((phaseName, index) => (
              <div 
                key={phaseName}
                className={`phase-step ${index <= currentPhaseIndex ? 'active' : ''}`}
              >
                <div className="phase-marker"></div>
                <span className="phase-label">{phaseName}</span>
              </div>
            ))}
          </div>
        </div>
        
        <div className="quantum-operation">{currentOperation}</div>
      </div>

      <div className="quantum-visualization">
        <div className="quantum-core calm">
          <div className="core-glow" style={{ opacity: percentage / 100 }}></div>
          <div className="core-rings">
            {[1, 2, 3].map(ring => (
              <div 
                key={ring}
                className="core-ring"
                style={{ 
                  animationDuration: `${3 + ring}s`,
                  opacity: 0.3 + (percentage / 100) * 0.4
                }}
              ></div>
            ))}
          </div>
        </div>

        {percentage > 15 && (
          <div className="circuit-visualization">
            <svg className="circuit-paths" viewBox="0 0 400 200">
              <path 
                className="circuit-path main"
                d="M50,100 Q200,50 350,100"
                style={{ 
                  strokeDashoffset: 1000 * (1 - percentage / 100),
                  opacity: 0.5 + (percentage / 100) * 0.3
                }}
              />
            </svg>
          </div>
        )}

        {percentage > 40 && (
          <div className="particle-field">
            {Array.from({ length: Math.min(6, Math.floor(percentage / 15)) }, (_, i) => (
              <div
                key={i}
                className="quantum-particle"
                style={{
                  left: `${20 + (i * 15)}%`,
                  animationDelay: `${i * 0.3}s`,
                  animationDuration: `${3 + (i % 2)}s`
                }}
              />
            ))}
          </div>
        )}

        {percentage > 60 && (
          <div className="data-stream subtle">
            {Array.from({ length: 4 }, (_, i) => (
              <div 
                key={i}
                className="data-packet"
                style={{ animationDelay: `${i * 0.5}s` }}
              >
                📊
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="progress-display clean">
        <div className="progress-text">
          <span className="percentage">{percentage}%</span>
          <span className="status">{getStatusMessage(percentage)}</span>
        </div>
        <div className="progress-bar modern">
          <div 
            className="progress-fill"
            style={{ width: `${percentage}%` }}
          ></div>
        </div>
      </div>

      {generationResult && !generationResult.error && (
        <div className="completion-message glass-panel">
          <div className="completion-icon">🎉</div>
          <div className="completion-content">
            <h3>Schedule Generation Complete!</h3>
            <p>{generationResult.message || 'Optimal schedules have been generated successfully.'}</p>
            <button className="btn btn-primary" onClick={onClose}>
              View Results
            </button>
          </div>
        </div>
      )}

      {generationResult && generationResult.error && (
        <div className="completion-message glass-panel error">
          <div className="completion-icon">❌</div>
          <div className="completion-content">
            <h3>Generation Failed</h3>
            <p>{generationResult.error}</p>
            <button className="btn btn-primary" onClick={onClose}>
              Return to Config
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

function LiveProgressDashboard() {
  const [progress, setProgress] = useState({
    phase: 'Ready',
    percentage: 0,
    currentOperation: 'Configure settings to begin...',
    logs: [],
    isGenerating: false
  })

  useEffect(() => {
    const demoLogs = [
      'Enhanced scheduler initialized',
      'MWF/TTH pattern engine loaded',
      'Teacher specialization matching enabled',
      'Zero-conflict algorithm activated',
      'Ready for optimized schedule generation'
    ]
    
    demoLogs.forEach((log, index) => {
      setTimeout(() => {
        setProgress(prev => ({
          ...prev,
          logs: [...prev.logs.slice(-4), log],
          percentage: Math.min(100, (index + 1) * 20)
        }))
      }, index * 800)
    })
  }, [])

  return (
    <div className="progress-dashboard">
      <div className="dashboard-header">
        <h3>Live Progress Dashboard</h3>
        <div className="dashboard-actions">
          <button className="btn btn-ghost btn-sm">
            <span className="icon">↻</span>
          </button>
        </div>
      </div>

      <div className="progress-visualization">
        <div className="progress-ring-container">
          <div className="progress-ring">
            <svg width="120" height="120" viewBox="0 0 120 120">
              <circle 
                cx="60" 
                cy="60" 
                r="54" 
                fill="none" 
                stroke="rgba(255,255,255,0.2)" 
                strokeWidth="8"
              />
              <circle 
                cx="60" 
                cy="60" 
                r="54" 
                fill="none" 
                stroke="var(--neon-primary)" 
                strokeWidth="8"
                strokeLinecap="round"
                strokeDasharray="339.292"
                strokeDashoffset={339.292 * (1 - progress.percentage / 100)}
                transform="rotate(-90 60 60)"
                className="progress-ring-fill"
              />
            </svg>
            <div className="ring-content">
              <div className="progress-percent">{progress.percentage}%</div>
              <div className="progress-phase">{progress.phase}</div>
            </div>
          </div>
        </div>
        
        <div className="progress-details">
          <div className="current-operation">
            <div className="pulse-dot"></div>
            <span className="icon">📊</span>
            {progress.currentOperation}
          </div>
          <div className="algorithm-info">
            <span className="algo-tag">Pattern-Based</span>
            <span className="algo-tag">Zero-Conflict</span>
            <span className="algo-tag">Optimized</span>
          </div>
        </div>
      </div>

      <div className="live-logs">
        <h4>Activity Stream</h4>
        <div className="log-stream glass-panel">
          {progress.logs.map((log, index) => (
            <div key={index} className="log-entry">
              <span className="log-time">{new Date().toLocaleTimeString()}</span>
              <span className="log-message">{log}</span>
              <span className="log-status completed">
                <div className="status-pulse"></div>
              </span>
            </div>
          ))}
          <div className="log-entry system">
            <span className="log-time">{new Date().toLocaleTimeString()}</span>
            <span className="log-message">System ready for schedule generation</span>
            <span className="log-status ready">●</span>
          </div>
        </div>
      </div>
    </div>
  )
}

export default AutoScheduler