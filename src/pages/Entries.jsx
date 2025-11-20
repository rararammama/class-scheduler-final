import React, { useEffect, useState } from 'react'
import apiClient from '../utils/apiClient'
import './Entries.css';

export default function Entries(){
  const [activeTab, setActiveTab] = useState('teachers')
  const [years, setYears] = useState([])
  const [strands, setStrands] = useState([])
  const [subjects, setSubjects] = useState([])
  const [sections, setSections] = useState([])
  const [teachers, setTeachers] = useState([])
  const [levels, setLevels] = useState([])
  const [semesters, setSemesters] = useState([])
  const [coreSubjects, setCoreSubjects] = useState([])
  const [loading, setLoading] = useState(false)
  const [editingItem, setEditingItem] = useState(null)
  const [showPopup, setShowPopup] = useState(false)
  const [formData, setFormData] = useState({})
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [searchTerm, setSearchTerm] = useState('')
  const [searchTimeout, setSearchTimeout] = useState(null)
  const [isSearching, setIsSearching] = useState(false)

  const [availabilityType, setAvailabilityType] = useState('full-time')
  const [selectedDays, setSelectedDays] = useState(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'])
  const [availabilityTime, setAvailabilityTime] = useState({
    start: '07:30',
    end: '17:00'
  })
  const [partTimeSlots, setPartTimeSlots] = useState([])
  const [existingAvailability, setExistingAvailability] = useState([])

  const [subjectFilter, setSubjectFilter] = useState({
    level_id: '',
    strand_id: '',
    semester_id: ''
  })
  const [sectionFilter, setSectionFilter] = useState({
    level_id: '',
    strand_id: ''
  })

  const [bulkEntries, setBulkEntries] = useState([])
  const [showBulkPopup, setShowBulkPopup] = useState(false)
  const [bulkLevelFilter, setBulkLevelFilter] = useState('')
  const [bulkStrandFilter, setBulkStrandFilter] = useState('')

  const [showConfirmDialog, setShowConfirmDialog] = useState(false)
  const [confirmAction, setConfirmAction] = useState(null)
  const [confirmMessage, setConfirmMessage] = useState('')

  useEffect(() => {
    if (success || error) {
      const timer = setTimeout(() => {
        setSuccess('')
        setError('')
      }, 5000)
      return () => clearTimeout(timer)
    }
  }, [success, error])

  useEffect(() => {
    loadAllData()
  }, [])

  useEffect(() => {
    loadTabData()
  }, [activeTab])

  useEffect(() => {
    if (activeTab === 'subjects') {
      loadFilteredSubjects()
    } else if (activeTab === 'sections') {
      loadFilteredSections()
    }
  }, [subjectFilter, sectionFilter])

  useEffect(() => {
    return () => {
      if (searchTimeout) {
        clearTimeout(searchTimeout)
      }
    }
  }, [searchTimeout])

  async function loadAllData(){
    setLoading(true)
    setError('')
    try {
      const [
        yearsRes, strandsRes, levelsRes, semestersRes, coreSubjectsRes
      ] = await Promise.all([
        apiClient.get('/academic-years'),
        apiClient.get('/strands'),
        apiClient.get('/levels'),
        apiClient.get('/semesters'),
        apiClient.get('/core-subjects')
      ])
      
      if(yearsRes.ok) setYears(yearsRes.data)
      if(strandsRes.ok) setStrands(strandsRes.data)
      if(levelsRes.ok) setLevels(levelsRes.data)
      if(semestersRes.ok) setSemesters(semestersRes.data)
      if(coreSubjectsRes.ok) setCoreSubjects(coreSubjectsRes.data)
    } catch (error) {
      setError('Failed to load data: ' + error.message)
    }
    setLoading(false)
  }

  async function loadTabData() {
    setLoading(true)
    try {
      switch(activeTab) {
        case 'subjects':
          await loadFilteredSubjects()
          break
        case 'sections':
          await loadFilteredSections()
          break
        case 'teachers':
          if (searchTerm.trim()) {
            // If there's a search term, perform search
            performSearch(searchTerm)
          } else {
            // Otherwise load all teachers
            loadAllTeachers()
          }
          break

          case 'academic-years':
            // Only load if we don't have data or if we're not in the middle of a toggle operation
            if (years.length === 0 || !years.some(y => y.isToggling)) {
              const yearsRes = await apiClient.get('/academic-years')
              if (yearsRes.ok) {
                // Sort by start_date descending (newest first)
                const sortedYears = yearsRes.data.sort((a, b) => new Date(b.start_date) - new Date(a.start_date))
                setYears(sortedYears)
              }
            }
            break
        case 'strands':
          const strandsRes = await apiClient.get('/strands')
          if (strandsRes.ok) setStrands(strandsRes.data)
          break
      }
    } catch (error) {
      setError('Failed to load data: ' + error.message)
    }
    setLoading(false)
  }

  // Debounced search function
const handleSearchChange = (value) => {
  setSearchTerm(value)
  
  // Clear existing timeout
  if (searchTimeout) {
    clearTimeout(searchTimeout)
  }
  
  // Set new timeout for debounced search
  const timeout = setTimeout(() => {
    performSearch(value)
  }, 300) // 300ms delay
  
  setSearchTimeout(timeout)
}

// Actual search function
const performSearch = async (query) => {
  if (!query.trim()) {
    // If search is empty, load all teachers
    await loadAllTeachers()
    setIsSearching(false)
    return
  }
  
  setIsSearching(true)
  try {
    const response = await apiClient.get(`/search/teachers?query=${encodeURIComponent(query)}`)
    if (response.ok) {
      // Enhance teachers with adviser info
      const teachersData = response.data
      const sectionsRes = await apiClient.get('/sections')
      if (sectionsRes.ok) {
        const sectionsWithAdvisers = sectionsRes.data.filter(s => s.adviser_id)
        const adviserTeacherIds = new Set(sectionsWithAdvisers.map(s => s.adviser_id))
        const enhancedTeachers = teachersData.map(teacher => ({
          ...teacher,
          is_adviser: adviserTeacherIds.has(teacher.id)
        }))
        setTeachers(enhancedTeachers)
      } else {
        setTeachers(teachersData)
      }
    }
  } catch (error) {
    setError('Search failed: ' + error.message)
  } finally {
    setIsSearching(false)
  }
}

// Function to load all teachers (used when search is cleared)
const loadAllTeachers = async () => {
  setIsSearching(true)
  try {
    const teachersRes = await apiClient.get('/teachers')
    if (teachersRes.ok) {
      const teachersData = teachersRes.data
      const sectionsRes = await apiClient.get('/sections')
      if (sectionsRes.ok) {
        const sectionsWithAdvisers = sectionsRes.data.filter(s => s.adviser_id)
        const adviserTeacherIds = new Set(sectionsWithAdvisers.map(s => s.adviser_id))
        const enhancedTeachers = teachersData.map(teacher => ({
          ...teacher,
          is_adviser: adviserTeacherIds.has(teacher.id)
        }))
        setTeachers(enhancedTeachers)
      } else {
        setTeachers(teachersData)
      }
    }
  } catch (error) {
    setError('Failed to load teachers: ' + error.message)
  } finally {
    setIsSearching(false)
  }
}

  async function loadFilteredSubjects() {
    if (!subjectFilter.level_id && !subjectFilter.strand_id && !subjectFilter.semester_id) {
      setSubjects([])
      return
    }

    setLoading(true)
    try {
      const params = {}
      if (subjectFilter.level_id) params.level_id = subjectFilter.level_id
      if (subjectFilter.strand_id) params.strand_id = subjectFilter.strand_id
      if (subjectFilter.semester_id) params.semester_id = subjectFilter.semester_id
      
      const response = await apiClient.get('/subjects', params)
      if (response.ok) setSubjects(response.data)
    } catch (error) {
      setError('Failed to load filtered subjects: ' + error.message)
    }
    setLoading(false)
  }

  async function loadFilteredSections() {
    if (!sectionFilter.level_id && !sectionFilter.strand_id) {
      setSections([])
      return
    }

    setLoading(true)
    try {
      const params = {}
      if (sectionFilter.level_id) params.level_id = sectionFilter.level_id
      if (sectionFilter.strand_id) params.strand_id = sectionFilter.strand_id
      
      const response = await apiClient.get('/sections', params)
      if (response.ok) setSections(response.data)
    } catch (error) {
      setError('Failed to load filtered sections: ' + error.message)
    }
    setLoading(false)
  }

  const tabs = [
    { id: 'teachers', label: 'Teachers', count: teachers.length },
    { id: 'academic-years', label: 'Academic Years', count: years.length },
    { id: 'strands', label: 'Strands', count: strands.length },
    { id: 'subjects', label: 'Subjects', count: subjects.length },
    { id: 'sections', label: 'Sections', count: sections.length }
  ]

  const bulkCapableTabs = ['teachers', 'sections', 'subjects', 'strands']

  const getFormConfigs = () => ({
    teachers: {
      title: 'Teacher',
      fields: [
        { key: 'name', label: 'Full Name', type: 'text', required: true },
        { 
          key: 'type', 
          label: 'Teacher Type', 
          type: 'select', 
          required: true,
          options: [
            { value: 'full-time', label: 'Full Time' },
            { value: 'part-time', label: 'Part Time' }
          ]
        },
        { 
          key: 'specialization_id', 
          label: 'Specialization', 
          type: 'autocomplete',
          required: true,
          options: coreSubjects,
          displayKey: 'name'
        },
      ],
      create: (data) => apiClient.post('/teachers', data),
      update: (id, data) => apiClient.put(`/teachers/${id}`, data),
      delete: (id) => apiClient.delete(`/teachers/${id}`),
      bulkCreate: (data) => apiClient.bulkCreateTeachers(data)
    },
    'academic-years': {
      title: 'Academic Year',
      fields: [
        { key: 'start_date', label: 'Start Date', type: 'date', required: true },
        { key: 'end_date', label: 'End Date', type: 'date', required: true },
        { 
          key: 'status', 
          label: 'Status', 
          type: 'select', 
          required: true,
          options: [
            { value: 'active', label: 'Active' },
            { value: 'inactive', label: 'Inactive' }
          ]
        }
      ],
      create: async (data) => {
        const response = await apiClient.post('/academic-years', data)
        if (response.ok && data.status === 'active') {
          await apiClient.put(`/academic-years/${response.data.id}/activate`)
        }
        return response
      },
      update: (id, data) => apiClient.put(`/academic-years/${id}`, data),
      delete: (id) => apiClient.delete(`/academic-years/${id}`)
    },
    strands: {
      title: 'Strand',
      fields: [
        { key: 'code', label: 'Code', type: 'text', required: true },
        { key: 'name', label: 'Name', type: 'text', required: true },
        { key: 'description', label: 'Description', type: 'textarea' }
      ],
      create: (data) => apiClient.post('/strands', data),
      update: (id, data) => apiClient.put(`/strands/${id}`, data),
      delete: (id) => apiClient.delete(`/strands/${id}`),
      bulkCreate: (data) => apiClient.bulkCreateStrands(data)
    },
    subjects: {
      title: 'Subject',
      fields: [
        { key: 'name', label: 'Subject Name', type: 'text', required: true },
        { key: 'load', label: 'Weekly Load (hours)', type: 'number', required: true },
        { 
          key: 'level_id', 
          label: 'Level', 
          type: 'autocomplete',
          required: true,
          options: levels,
          displayKey: 'name'
        },
        { 
          key: 'strand_id', 
          label: 'Strand', 
          type: 'autocomplete',
          options: getAvailableStrands(formData.level_id),
          displayKey: 'name',
          disabled: !shouldShowStrandField(formData.level_id)
        },
        { 
          key: 'semester_id', 
          label: 'Semester', 
          type: 'autocomplete',
          options: getAvailableSemesters(formData.level_id),
          displayKey: 'name',
          disabled: !shouldShowSemesterField(formData.level_id)
        },
        { 
          key: 'core_subject_id', 
          label: 'Core Subject', 
          type: 'autocomplete',
          required: true,
          options: coreSubjects,
          displayKey: 'name'
        }
      ],
      create: (data) => {
        const cleanData = {
          name: data.name,
          load: data.load,
          level_id: data.level_id,
          strand_id: data.strand_id || null,
          semester_id: data.semester_id || null,
          core_subject_id: data.core_subject_id
        }
        return apiClient.post('/subjects', cleanData)
      },
      update: (id, data) => {
        const cleanData = {
          name: data.name,
          load: data.load,
          level_id: data.level_id,
          strand_id: data.strand_id || null,
          semester_id: data.semester_id || null,
          core_subject_id: data.core_subject_id
        }
        return apiClient.put(`/subjects/${id}`, cleanData)
      },
      delete: (id) => apiClient.delete(`/subjects/${id}`),
      bulkCreate: (data) => apiClient.bulkCreateSubjects(data)
    },
    sections: {
      title: 'Section',
      fields: [
        { 
          key: 'name', 
          label: 'Section Name', 
          type: 'text', 
          required: true,
          validation: (value) => {
            if (!value || value.trim() === '') return 'Section name is required';
            return null;
          }
        },
        { 
          key: 'level_id', 
          label: 'Level', 
          type: 'autocomplete',
          required: true,
          options: levels,
          displayKey: 'name',
          onChange: (value, formData) => {
            const selectedLevel = levels.find(l => l.id == value);
            const updates = {};
            if (selectedLevel && !selectedLevel.has_semesters) {
              updates.strand_id = '';
            }
            return updates;
          }
        },
        { 
          key: 'strand_id', 
          label: 'Strand', 
          type: 'autocomplete',
          options: getAvailableStrands(formData.level_id),
          displayKey: 'name',
          disabled: !shouldShowStrandField(formData.level_id),
          required: shouldShowStrandField(formData.level_id)
        },
        { 
          key: 'adviser_id', 
          label: 'Adviser', 
          type: 'autocomplete',
          options: getAvailableAdvisers(),
          displayKey: 'name',
          validation: async (value, formData) => {
            if (!value) return null;
            try {
              const response = await apiClient.validateTeacherAdviser(value);
              if (response.ok && !response.data.available) {
                return response.data.message;
              }
            } catch (error) {
              console.error('Validation error:', error);
            }
            return null;
          }
        }
      ],
      create: (data) => apiClient.post('/sections', data),
      update: (id, data) => apiClient.put(`/sections/${id}`, data),
      delete: (id) => apiClient.delete(`/sections/${id}`),
      bulkCreate: (data) => apiClient.bulkCreateSections(data)
    }
  })

  function shouldShowStrandField(levelId) {
    if (!levelId) return false
    const level = levels.find(l => l.id == levelId)
    return level && level.has_semesters
  }

  function shouldShowSemesterField(levelId) {
    if (!levelId) return false
    const level = levels.find(l => l.id == levelId)
    return level && level.has_semesters
  }

  function getAvailableStrands(levelId) {
    if (!levelId) return []
    const level = levels.find(l => l.id == levelId)
    return level && level.has_semesters ? strands : []
  }

  function getAvailableSemesters(levelId) {
    if (!levelId) return []
    const level = levels.find(l => l.id == levelId)
    return level && level.has_semesters ? semesters : []
  }

  function getAvailableAdvisers() {
    const sectionsWithAdvisers = sections.filter(s => s.adviser_id);
    const existingAdviserIds = new Set(sectionsWithAdvisers.map(s => s.adviser_id));
    const availableAdvisers = teachers.filter(teacher => !existingAdviserIds.has(teacher.id));
    
    if (editingItem && editingItem.adviser_id) {
      const currentAdviser = teachers.find(t => t.id === editingItem.adviser_id);
      if (currentAdviser && !availableAdvisers.find(a => a.id === currentAdviser.id)) {
        availableAdvisers.push(currentAdviser);
      }
    }
    
    return availableAdvisers;
  }

  const daysOfWeek = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']

  function toggleDay(day) {
    if (selectedDays.includes(day)) {
      setSelectedDays(selectedDays.filter(d => d !== day))
    } else {
      setSelectedDays([...selectedDays, day])
    }
  }

  function addPartTimeSlot() {
    setPartTimeSlots([...partTimeSlots, { day: 'Monday', start: '09:00', end: '12:00' }])
  }

  function updatePartTimeSlot(index, field, value) {
    const updatedSlots = [...partTimeSlots]
    updatedSlots[index][field] = value
    setPartTimeSlots(updatedSlots)
  }

  function removePartTimeSlot(index) {
    setPartTimeSlots(partTimeSlots.filter((_, i) => i !== index))
  }

  const showConfirmation = (message, action) => {
    setConfirmMessage(message)
    setConfirmAction(() => action)
    setShowConfirmDialog(true)
  }

  const executeConfirmedAction = () => {
    if (confirmAction) {
      confirmAction()
    }
    setShowConfirmDialog(false)
    setConfirmAction(null)
    setConfirmMessage('')
  }



  async function handleSubmit(e){
    e.preventDefault()
    setError('')
    setSuccess('')
    
    const config = getFormConfigs()[activeTab]
    if (!config) {
      setError('Configuration not found for this tab')
      return
    }
    
    try {
      let response
      
      if (activeTab === 'teachers' && !editingItem) {
        const teacherWithAvailability = {
          teacher_data: formData,
          availability_type: availabilityType,
        }

        if (availabilityType === 'full-time') {
          teacherWithAvailability.full_time_days = selectedDays
          teacherWithAvailability.full_time_start = availabilityTime.start
          teacherWithAvailability.full_time_end = availabilityTime.end
        } else {
          teacherWithAvailability.availability_slots = partTimeSlots.map(slot => ({
            day: slot.day,
            time_start: slot.start,
            time_end: slot.end
          }))
        }
        
        response = await apiClient.post('/teachers/with-availability', teacherWithAvailability)
      } else {
        if (editingItem) {
          response = await config.update(editingItem.id, formData)
        } else {
          response = await config.create(formData)
        }
      }
      
      if(response.ok){
        setSuccess(`${config.title} ${editingItem ? 'updated' : 'created'} successfully!`)
        await loadTabData()
        closePopup()
      } else {
        setError(`Failed to ${editingItem ? 'update' : 'create'}: ${response.error?.detail || response.error || 'Unknown error'}`)
      }
    } catch (error) {
      setError('Error saving: ' + error.message)
    }
  }

  function openBulkPopup() {
    setBulkEntries([
      getEmptyBulkEntry(),
      getEmptyBulkEntry(),
      getEmptyBulkEntry()
    ])
    setBulkLevelFilter('')
    setBulkStrandFilter('')
    setShowBulkPopup(true)
    setError('')
    setSuccess('')
  }

  function getEmptyBulkEntry() {
    switch (activeTab) {
      case 'teachers':
        return {
          name: '',
          type: 'full-time',
          specialization_id: ''
        }
      case 'subjects':
        return {
          name: '',
          load: 5,
          level_id: bulkLevelFilter || '',
          strand_id: bulkStrandFilter || '',
          semester_id: '',
          core_subject_id: ''
        }
      case 'sections':
        return {
          name: '',
          level_id: bulkLevelFilter || '',
          strand_id: bulkStrandFilter || '',
          adviser_id: ''
        }
      case 'strands':
        return {
          code: '',
          name: '',
          description: ''
        }
      default:
        return {}
    }
  }

  function addBulkEntry() {
    setBulkEntries([...bulkEntries, getEmptyBulkEntry()])
  }

  function removeBulkEntry(index) {
    if (bulkEntries.length > 1) {
      setBulkEntries(bulkEntries.filter((_, i) => i !== index))
    }
  }

  function updateBulkEntry(index, field, value) {
    const updatedEntries = [...bulkEntries]
    updatedEntries[index][field] = value
    
    if (field === 'level_id' && !shouldShowStrandField(value)) {
      updatedEntries[index].strand_id = ''
    }
    
    if (field === 'level_id' && !shouldShowSemesterField(value)) {
      updatedEntries[index].semester_id = ''
    }
    
    setBulkEntries(updatedEntries)
  }

  async function handleBulkCreate() {
    setError('')
    setSuccess('')
    
    const config = getFormConfigs()[activeTab]
    if (!config || !config.bulkCreate) {
      setError('Bulk creation not supported for this entity')
      return
    }

    const validEntries = []
    const errors = []

    bulkEntries.forEach((entry, index) => {
      if (!entry.name || entry.name.trim() === '') {
        errors.push(`Row ${index + 1}: Name is required`)
        return
      }

      if (activeTab === 'teachers') {
        if (!entry.specialization_id) { // Only check specialization now
          errors.push(`Row ${index + 1}: Specialization is required`)
          return
        }
}

      if (activeTab === 'subjects' || activeTab === 'sections') {
        if (!entry.level_id) {
          errors.push(`Row ${index + 1}: Level is required`)
          return
        }
        
        const level = levels.find(l => l.id == entry.level_id)
        if (!level) {
          errors.push(`Row ${index + 1}: Invalid level selected`)
          return
        }

        if (activeTab === 'subjects') {
          if (level.has_semesters && !entry.semester_id) {
            errors.push(`Row ${index + 1}: Semester is required for SHS level "${level.name}"`)
          }
          if (!level.has_semesters && entry.semester_id) {
            errors.push(`Row ${index + 1}: Semester should not be set for JHS level "${level.name}"`)
          }
          
          if (level.has_semesters && !entry.strand_id) {
            errors.push(`Row ${index + 1}: Strand is required for SHS level "${level.name}"`)
          }
          if (!level.has_semesters && entry.strand_id) {
            errors.push(`Row ${index + 1}: Strand should not be set for JHS level "${level.name}"`)
          }
        } 
        else if (activeTab === 'sections') {
          if (level.has_semesters && !entry.strand_id) {
            errors.push(`Row ${index + 1}: Strand is required for SHS level "${level.name}"`)
          }
          if (!level.has_semesters && entry.strand_id) {
            errors.push(`Row ${index + 1}: Strand should not be set for JHS level "${level.name}"`)
          }

          if (entry.adviser_id) {
            const selectedTeacher = teachers.find(t => t.id == entry.adviser_id);
            if (selectedTeacher && selectedTeacher.is_adviser) {
              errors.push(`Row ${index + 1}: Teacher "${selectedTeacher.name}" is already an adviser for another section`);
            }
            
            const duplicateInBulk = bulkEntries
              .slice(0, index)
              .find(e => e.adviser_id === entry.adviser_id && e.adviser_id);
              
            if (duplicateInBulk) {
              errors.push(`Row ${index + 1}: Teacher is assigned as adviser in multiple rows within this bulk operation`);
            }
          }
        }
      }

      if (activeTab === 'subjects') {
        if (!entry.core_subject_id) {
          errors.push(`Row ${index + 1}: Core subject is required`)
          return
        }
      }

      if (activeTab === 'strands') {
        if (!entry.code) {
          errors.push(`Row ${index + 1}: Code is required`)
          return
        }
      }

      const cleanEntry = { ...entry }
      
      if (activeTab === 'subjects') {
        delete cleanEntry.min_session_duration
        delete cleanEntry.max_session_duration  
        delete cleanEntry.preferred_sessions_per_week
      }
      
      cleanEntry.strand_id = cleanEntry.strand_id || null
      cleanEntry.semester_id = cleanEntry.semester_id || null
      cleanEntry.adviser_id = cleanEntry.adviser_id || null

      validEntries.push(cleanEntry)
    })

    if (errors.length > 0) {
      setError(`Validation errors:\n${errors.join('\n')}`)
      return
    }

    if (validEntries.length === 0) {
      setError('No valid entries to create')
      return
    }

    try {
      const response = await config.bulkCreate(validEntries)
      
      if (response.ok) {
        setSuccess(`Bulk creation successful! Created: ${response.data.created_count}, Failed: ${response.data.failed_count}`)
        if (response.data.errors && response.data.errors.length > 0) {
          const errorMessages = response.data.errors.map(e => 
            typeof e === 'string' ? e : e.error || JSON.stringify(e)
          ).join('\n')
          setError(`Some entries failed:\n${errorMessages}`)
        }
        setShowBulkPopup(false)
        setBulkEntries([])
        await loadTabData()
      } else {
        console.log('Backend Error Response:', response)
        const errorDetail = response.error?.detail || 
                          response.error?.message || 
                          response.error?.error || 
                          JSON.stringify(response.error)
        setError(`Bulk creation failed: ${errorDetail}`)
      }
    } catch (error) {
      setError('Bulk creation error: ' + error.message)
    }
  }

  function closeBulkPopup() {
    setShowBulkPopup(false)
    setBulkEntries([])
  }

  function editItem(item){
    setEditingItem(item)
    setFormData({ ...item })
    setShowPopup(true)
    setError('')
    setSuccess('')
  }

  async function deleteItem(id){
    const config = getFormConfigs()[activeTab]
    if(!config) return
    
    let message = `Are you sure you want to delete this ${config.title.toLowerCase()}?`
    
    if (activeTab === 'academic-years') {
      message = '⚠️ WARNING: Deleting this academic year will also delete ALL schedules associated with it. This action cannot be undone.\n\nAre you sure you want to proceed?'
    }
  
    if (activeTab === 'teachers') {
      message = 'Class advisory of this teacher will be removed, proceed to change the section adviser.'
    }
    
    showConfirmation(message, async () => {
      setError('')
      try {
        const response = await config.delete(id)
        if(response.ok) {
          setSuccess(`${config.title} deleted successfully!`)
          await loadTabData()
        } else {
          setError(`Failed to delete: ${response.error?.detail || response.error}`)
        }
      } catch (error) {
        setError('Error deleting: ' + error.message)
      }
    })
  }

async function toggleAcademicYearActivation(year) {
  setError('')
  
  // If it's already active and we're trying to deactivate, show confirmation
  if (year.status === 'active') {
    showConfirmation(
      'Are you sure you want to deactivate this academic year?',
      async () => {
        await executeToggle(year)
      }
    )
  } else {
    // If activating a new year, no confirmation needed
    await executeToggle(year)
  }
}

async function executeToggle(year) {
  setLoading(true)
  
  try {
    // Show loading state on the toggle
    const updatedYears = years.map(y => ({
      ...y,
      isToggling: y.id === year.id
    }))
    setYears(updatedYears)

    if (year.status !== 'active') {
      // Activate the selected year - the backend should handle deactivating others
      const response = await apiClient.put(`/academic-years/${year.id}/activate`)
      
      if (response.ok) {
        setSuccess(`Academic year activated successfully!`)
        // Update local state without full reload
        const newYears = years.map(y => ({
          ...y,
          status: y.id === year.id ? 'active' : 'inactive',
          isToggling: false
        }))
        setYears(newYears)
      } else {
        setError(`Failed to activate: ${response.error?.detail || response.error}`)
        // Reset loading state on error
        const resetYears = years.map(y => ({
          ...y,
          isToggling: false
        }))
        setYears(resetYears)
      }
    } else {
      // Deactivating the currently active year
      const response = await apiClient.put(`/academic-years/${year.id}`, {
        ...year,
        status: 'inactive'
      })
      if (response.ok) {
        setSuccess(`Academic year deactivated successfully!`)
        // Update local state without full reload
        const newYears = years.map(y => ({
          ...y,
          status: 'inactive', // All become inactive
          isToggling: false
        }))
        setYears(newYears)
      } else {
        setError(`Failed to deactivate: ${response.error?.detail || response.error}`)
        // Reset loading state on error
        const resetYears = years.map(y => ({
          ...y,
          isToggling: false
        }))
        setYears(resetYears)
      }
    }
  } catch (error) {
    setError('Error toggling activation: ' + error.message)
    // Reset loading state on error
    const resetYears = years.map(y => ({
      ...y,
      isToggling: false
    }))
    setYears(resetYears)
  } finally {
    setLoading(false)
  }
}

  function openPopup(){
    setEditingItem(null)
    setFormData({ email: null })
    setAvailabilityType('full-time')
    setSelectedDays(['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'])
    setAvailabilityTime({ start: '07:30', end: '17:00' })
    setPartTimeSlots([])
    setExistingAvailability([])
    setShowPopup(true)
    setError('')
    setSuccess('')
  }

  function closePopup(){
    setShowPopup(false)
    setEditingItem(null)
    setFormData({})
  }

  function handleInputChange(field, value) {
    setFormData(prev => ({
      ...prev,
      [field]: value
    }))
  }

function clearSearch() {
  setSearchTerm('')
  if (searchTimeout) {
    clearTimeout(searchTimeout)
    setSearchTimeout(null)
  }
  loadAllTeachers()
}

  function clearFilters() {
    if (activeTab === 'subjects') {
      setSubjectFilter({ level_id: '', strand_id: '', semester_id: '' })
      setSubjects([])
    } else if (activeTab === 'sections') {
      setSectionFilter({ level_id: '', strand_id: '' })
      setSections([])
    }
  }


  function renderTeacherAvailabilityManager() {
    return (
      <div className="glass-panel">
        <h4>Manage Teacher Availability</h4>
        
        <div style={{marginBottom: '16px'}}>
          <h5>Current Availability</h5>
          {existingAvailability.length === 0 ? (
            <div className="no-data-message">
              No availability slots configured
            </div>
          ) : (
            <div className="slots-grid">
              {existingAvailability.map(slot => (
                <div key={slot.id} className="slot-item">
                  <span>
                    {slot.day}: {slot.time_start} - {slot.time_end}
                  </span>
                  <button
                    type="button"
                    className="btn small btn-danger"
                    onClick={() => deleteAvailabilitySlot(slot.id)}
                  >
                    Delete
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="add-availability-section">
          <h5>Add New Availability</h5>
          <div className="availability-input-grid">
            <select
              className="input"
              value={availabilityTime.day || 'Monday'}
              onChange={(e) => setAvailabilityTime({...availabilityTime, day: e.target.value})}
            >
              {daysOfWeek.map(day => (
                <option key={day} value={day}>{day}</option>
              ))}
            </select>
            <input
              type="time"
              className="input"
              value={availabilityTime.start}
              onChange={(e) => setAvailabilityTime({...availabilityTime, start: e.target.value})}
            />
            <input
              type="time"
              className="input"
              value={availabilityTime.end}
              onChange={(e) => setAvailabilityTime({...availabilityTime, end: e.target.value})}
            />
            <button
              type="button"
              className="btn small"
              onClick={() => addAvailabilitySlot({
                teacher_id: editingItem.id,
                day: availabilityTime.day || 'Monday',
                time_start: availabilityTime.start,
                time_end: availabilityTime.end
              })}
            >
              Add Slot
            </button>
          </div>
        </div>
      </div>
    )
  }

  async function addAvailabilitySlot(slot) {
    try {
      const response = await apiClient.createTeacherAvailability(slot)
      if (response.ok) {
        await loadTeacherAvailability(editingItem.id)
        setSuccess('Availability slot added successfully!')
      }
    } catch (error) {
      setError('Failed to add availability slot: ' + error.message)
    }
  }

  async function deleteAvailabilitySlot(slotId) {
    try {
      const response = await apiClient.delete(`/teacher-availability/${slotId}`)
      if (response.ok) {
        await loadTeacherAvailability(editingItem.id)
        setSuccess('Availability slot deleted successfully!')
      }
    } catch (error) {
      setError('Failed to delete availability slot: ' + error.message)
    }
  }

  async function loadTeacherAvailability(teacherId) {
    try {
      const response = await apiClient.get(`/teachers/${teacherId}/availability`)
      if (response.ok) {
        setExistingAvailability(response.data)
      }
    } catch (error) {
      console.error('Failed to load teacher availability:', error)
    }
  }

  function renderForm(){
    const config = getFormConfigs()[activeTab]
    if(!config) return null

    return (
      <form onSubmit={handleSubmit} className="form-container">
        {error && (
          <div className="alert alert-danger">
            {error.split('\n').map((line, i) => (
              <div key={i}>{line}</div>
            ))}
          </div>
        )}
        {success && (
          <div className="alert alert-success">
            {success}
          </div>
        )}

        {config.fields.map(field => {
          const value = formData[field.key] || ''
          const isDisabled = field.disabled || false
          
          if(field.type === 'select'){
            return (
              <div key={field.key} className="form-field">
                <label className="form-label">
                  {field.label}
                  {field.required && <span className="required-star"> *</span>}
                </label>
                <select
                  className="input"
                  value={value}
                  onChange={(e) => handleInputChange(field.key, e.target.value)}
                  required={field.required}
                  disabled={isDisabled}
                >
                  <option value="">Select {field.label}</option>
                  {field.options?.map(option => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>
            )
          }
          
          if(field.type === 'autocomplete'){
            const options = field.options || []
            const displayKey = field.displayKey || 'name'
            
            return (
              <div key={field.key} className="form-field">
                <label className="form-label">
                  {field.label}
                  {field.required && <span className="required-star"> *</span>}
                </label>
                <select
                  className="input"
                  value={value}
                  onChange={(e) => handleInputChange(field.key, e.target.value)}
                  required={field.required}
                  disabled={isDisabled}
                >
                  <option value="">Select {field.label}</option>
                  {options.map(option => (
                    <option key={option.id} value={option.id}>
                      {option[displayKey]}
                    </option>
                  ))}
                </select>
              </div>
            )
          }
          
          if(field.type === 'textarea'){
            return (
              <div key={field.key} className="form-field">
                <label className="form-label">
                  {field.label}
                  {field.required && <span className="required-star"> *</span>}
                </label>
                <textarea
                  className="input"
                  value={value}
                  onChange={(e) => handleInputChange(field.key, e.target.value)}
                  required={field.required}
                  rows="3"
                  disabled={isDisabled}
                />
              </div>
            )
          }
          
          return (
            <div key={field.key} className="form-field">
              <label className="form-label">
                {field.label}
                {field.required && <span className="required-star"> *</span>}
              </label>
              <input
                type={field.type || 'text'}
                className="input"
                value={value}
                onChange={(e) => handleInputChange(field.key, e.target.value)}
                required={field.required}
                disabled={isDisabled}
              />
            </div>
          )
        })}

        {activeTab === 'teachers' && !editingItem && (
          <div className="glass-panel">
            <h4>Teacher Availability</h4>
            
            <div className="form-field">
              <label className="form-label">
                Availability Type
              </label>
              <select
                className="input"
                value={availabilityType}
                onChange={(e) => setAvailabilityType(e.target.value)}
              >
                <option value="full-time">Full Time</option>
                <option value="part-time">Part Time</option>
              </select>
            </div>

            {availabilityType === 'full-time' ? (
              <>
                <div className="form-field">
                  <label className="form-label">
                    Available Days
                  </label>
                  <div className="days-grid">
                    {daysOfWeek.map(day => (
                      <button
                        key={day}
                        type="button"
                        className={`day-btn ${selectedDays.includes(day) ? 'active' : ''}`}
                        onClick={() => toggleDay(day)}
                      >
                        {day}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="time-range-grid">
                  <div className="form-field">
                    <label className="form-label">
                      Start Time
                    </label>
                    <input
                      type="time"
                      className="input"
                      value={availabilityTime.start}
                      onChange={(e) => setAvailabilityTime({...availabilityTime, start: e.target.value})}
                    />
                  </div>
                  <div className="form-field">
                    <label className="form-label">
                      End Time
                    </label>
                    <input
                      type="time"
                      className="input"
                      value={availabilityTime.end}
                      onChange={(e) => setAvailabilityTime({...availabilityTime, end: e.target.value})}
                    />
                  </div>
                </div>
              </>
            ) : (
              <>
                <div className="form-field">
                  <label className="form-label">
                    Availability Slots
                  </label>
                  {partTimeSlots.length === 0 ? (
                    <div className="no-data-message">
                      No slots added
                    </div>
                  ) : (
                    <div className="slots-container">
                      {partTimeSlots.map((slot, index) => (
                        <div key={index} className="slot-input-grid">
                          <select
                            className="input small"
                            value={slot.day}
                            onChange={(e) => updatePartTimeSlot(index, 'day', e.target.value)}
                          >
                            {daysOfWeek.map(day => (
                              <option key={day} value={day}>{day}</option>
                            ))}
                          </select>
                          <input
                            type="time"
                            className="input small"
                            value={slot.start}
                            onChange={(e) => updatePartTimeSlot(index, 'start', e.target.value)}
                          />
                          <input
                            type="time"
                            className="input small"
                            value={slot.end}
                            onChange={(e) => updatePartTimeSlot(index, 'end', e.target.value)}
                          />
                          <button
                            type="button"
                            className="btn small btn-danger"
                            onClick={() => removePartTimeSlot(index)}
                          >
                            Remove
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                  <button
                    type="button"
                    className="btn small"
                    onClick={addPartTimeSlot}
                  >
                    Add Time Slot
                  </button>
                </div>
              </>
            )}
          </div>
        )}

        {activeTab === 'teachers' && editingItem && renderTeacherAvailabilityManager()}

        <div className="form-actions">
          <button type="button" className="btn" onClick={closePopup}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary">
            {editingItem ? 'Update' : 'Create'} {config.title}
          </button>
        </div>
      </form>
    )
  }

  function renderFilters() {
    if (activeTab === 'subjects') {
      return (
        <div className="filters-container">
          <select
            className="input"
            value={subjectFilter.level_id}
            onChange={(e) => setSubjectFilter({...subjectFilter, level_id: e.target.value})}
          >
            <option value="">Select Level</option>
            {levels.map(level => (
              <option key={level.id} value={level.id}>{level.name}</option>
            ))}
          </select>

          <select
            className="input"
            value={subjectFilter.strand_id}
            onChange={(e) => setSubjectFilter({...subjectFilter, strand_id: e.target.value})}
            disabled={!subjectFilter.level_id || !shouldShowStrandField(subjectFilter.level_id)}
          >
            <option value="">Select Strand</option>
            {getAvailableStrands(subjectFilter.level_id).map(strand => (
              <option key={strand.id} value={strand.id}>{strand.name}</option>
            ))}
          </select>

          <select
            className="input"
            value={subjectFilter.semester_id}
            onChange={(e) => setSubjectFilter({...subjectFilter, semester_id: e.target.value})}
            disabled={!subjectFilter.level_id || !shouldShowSemesterField(subjectFilter.level_id)}
          >
            <option value="">Select Semester</option>
            {getAvailableSemesters(subjectFilter.level_id).map(semester => (
              <option key={semester.id} value={semester.id}>{semester.name}</option>
            ))}
          </select>

          {(subjectFilter.level_id || subjectFilter.strand_id || subjectFilter.semester_id) && (
            <button
              className="btn small"
              onClick={clearFilters}
            >
              Clear Filters
            </button>
          )}
        </div>
      )
    }

    if (activeTab === 'sections') {
      return (
        <div className="filters-container">
          <select
            className="input"
            value={sectionFilter.level_id}
            onChange={(e) => setSectionFilter({...sectionFilter, level_id: e.target.value})}
          >
            <option value="">Select Level</option>
            {levels.map(level => (
              <option key={level.id} value={level.id}>{level.name}</option>
            ))}
          </select>

          <select
            className="input"
            value={sectionFilter.strand_id}
            onChange={(e) => setSectionFilter({...sectionFilter, strand_id: e.target.value})}
            disabled={!sectionFilter.level_id || !shouldShowStrandField(sectionFilter.level_id)}
          >
            <option value="">Select Strand</option>
            {getAvailableStrands(sectionFilter.level_id).map(strand => (
              <option key={strand.id} value={strand.id}>{strand.name}</option>
            ))}
          </select>

          {(sectionFilter.level_id || sectionFilter.strand_id) && (
            <button
              className="btn small"
              onClick={clearFilters}
            >
              Clear Filters
            </button>
          )}
        </div>
      )
    }

    return null
  }

function renderSearch() {
  if (activeTab !== 'teachers') return null

  return (
    <div className="search-container">
      <div className="search-input-wrapper">
        <input
          type="text"
          className="input"
          placeholder="Search teachers by name..."
          value={searchTerm}
          onChange={(e) => handleSearchChange(e.target.value)}
          onKeyDown={(e) => {
            // Allow manual search with Enter key
            if (e.key === 'Enter') {
              if (searchTimeout) {
                clearTimeout(searchTimeout)
                setSearchTimeout(null)
              }
              performSearch(searchTerm)
            }
          }}
        />
        {isSearching && (
          <div className="search-loading">
            <div className="spinner"></div>
          </div>
        )}
        {searchTerm && !isSearching && (
          <button 
            onClick={clearSearch}
            className="clear-search-btn"
          >
            ✕
          </button>
        )}
      </div>
    </div>
  )
}

  function renderTable(){
    let data = []
    let columns = []
    
    switch(activeTab){
        case 'teachers':
          data = teachers
          columns = [
            { key: 'name', label: 'Name' },
            { key: 'type', label: 'Type' },
            { key: 'specialization', label: 'Specialization', render: (item) => item.specialization?.name || 'N/A' }
            // Email column removed
          ]
          break
        case 'academic-years':
          data = years
          columns = [
            { key: 'start_date', label: 'Start Date' },
            { key: 'end_date', label: 'End Date' },
            { 
              key: 'status', 
              label: 'Active Status',
              render: (item) => (
                <div className="toggle-switch-container">
                  <label className={`toggle-switch ${item.isToggling ? 'loading' : ''}`}>
                    <input
                      type="checkbox"
                      checked={item.status === 'active'}
                      onChange={() => toggleAcademicYearActivation(item)}
                      disabled={item.isToggling || loading}
                    />
                    <span className="toggle-slider"></span>
                    <span className="toggle-text">
                      {item.status === 'active' ? 'Active' : 'Inactive'}
                    </span>
                  </label>
                  {item.status === 'active' && (
                    <div className="active-badge">Current</div>
                  )}
                </div>
              )
            }
          ]
          break
      case 'strands':
        data = strands
        columns = [
          { key: 'code', label: 'Code' },
          { key: 'name', label: 'Name' },
          { key: 'description', label: 'Description' }
        ]
        break
      case 'subjects':
        data = subjects
        columns = [
          { key: 'name', label: 'Subject Name' },
          { key: 'load', label: 'Weekly Load' },
          { key: 'level', label: 'Level', render: (item) => item.level?.name || 'N/A' },
          { key: 'strand', label: 'Strand', render: (item) => item.strand?.name || 'N/A' },
          { key: 'semester', label: 'Semester', render: (item) => item.semester?.name || 'N/A' },
          { key: 'core_subject', label: 'Core Subject', render: (item) => item.core_subject?.name || 'N/A' }
        ]
        break
      case 'sections':
        data = sections
        columns = [
          { key: 'name', label: 'Section Name' },
          { key: 'level', label: 'Level', render: (item) => item.level?.name || 'N/A' },
          { key: 'strand', label: 'Strand', render: (item) => item.strand?.name || 'N/A' },
          { key: 'adviser', label: 'Adviser', render: (item) => item.adviser?.name || 'N/A' }
        ]
        break
      default:
        return <div>No data available</div>
    }

    if(data.length === 0){
      const noDataMessage = (activeTab === 'subjects' || activeTab === 'sections') 
        ? 'Apply filters to view data' 
        : `No ${activeTab} found`
      
      return (
        <div className="no-data-container">
          {noDataMessage}
        </div>
      )
    }

    return (
      <div className="table-container">
        <table className="table">
          <thead>
            <tr>
              {columns.map(col => (
                <th key={col.key}>{col.label}</th>
              ))}
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {data.map(item => (
              <tr key={item.id}>
                {columns.map(col => (
                  <td key={col.key}>
                    {col.render ? col.render(item) : item[col.key]}
                  </td>
                ))}
                  <td>
                    <div className="action-buttons">
                      <button 
                        className="btn small"
                        onClick={() => editItem(item)}
                      >
                        Edit
                      </button>
                      <button 
                        className="btn small btn-danger"
                        onClick={() => deleteItem(item.id)}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )
  }

  function renderBulkPopup() {
    if (!showBulkPopup) return null

    const config = getFormConfigs()[activeTab]
    if (!config) return null

    return (
      <div className="modal-overlay" onClick={closeBulkPopup}>
        <div className="modal-content bulk-modal" onClick={(e) => e.stopPropagation()}>
          <div className="modal-header">
            <h3>Bulk Create {config.title}s</h3>
            <button className="btn-close" onClick={closeBulkPopup}>×</button>
          </div>
          
          <div className="modal-body">
            {(activeTab === 'subjects' || activeTab === 'sections') && (
              <div className="bulk-settings-panel">
                <h4>Bulk Settings</h4>
                <div className="bulk-settings-grid">
                  <div className="form-field">
                    <label className="form-label">Year Level</label>
                    <select
                      className="input"
                      value={bulkLevelFilter}
                      onChange={(e) => {
                        const levelId = e.target.value
                        setBulkLevelFilter(levelId)
                        const updatedEntries = bulkEntries.map(entry => {
                          const level = levels.find(l => l.id == levelId)
                          return {
                            ...entry,
                            level_id: levelId,
                            strand_id: (level && level.has_semesters) ? entry.strand_id : '',
                            semester_id: (level && level.has_semesters) ? entry.semester_id : ''
                          }
                        })
                        setBulkEntries(updatedEntries)
                      }}
                      required
                    >
                      <option value="">Select Level</option>
                      {levels.map(level => (
                        <option key={level.id} value={level.id}>{level.name}</option>
                      ))}
                    </select>
                  </div>
                  <div className="form-field">
                    <label className="form-label">Strand</label>
                    <select
                      className="input"
                      value={bulkStrandFilter}
                      onChange={(e) => {
                        setBulkStrandFilter(e.target.value)
                        const updatedEntries = bulkEntries.map(entry => ({
                          ...entry,
                          strand_id: e.target.value
                        }))
                        setBulkEntries(updatedEntries)
                      }}
                      disabled={!bulkLevelFilter || !shouldShowStrandField(bulkLevelFilter)}
                    >
                      <option value="">All Strands</option>
                      {getAvailableStrands(bulkLevelFilter).map(strand => (
                        <option key={strand.id} value={strand.id}>{strand.name}</option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>
            )}

            <div className="bulk-entries-header">
              <h4>Entries ({bulkEntries.length})</h4>
              <button type="button" className="btn small" onClick={addBulkEntry}>
                + Add Row
              </button>
            </div>

            <div className="bulk-table-container">
              <table className="table bulk-table">
                <thead>
                  <tr>
                    <th>#</th>
                    {activeTab === 'teachers' && (
                      <>
                        <th>Name *</th>
                        <th>Type *</th>
                        <th>Specialization *</th>
                        {/* Email header removed */}
                      </>
                    )}
                    {activeTab === 'subjects' && (
                      <>
                        <th>Name *</th>
                        <th>Load *</th>
                        <th>Core Subject *</th>
                        {bulkLevelFilter && shouldShowSemesterField(bulkLevelFilter) && <th>Semester *</th>}
                        {bulkLevelFilter && shouldShowStrandField(bulkLevelFilter) && <th>Strand *</th>}
                      </>
                    )}
                    {activeTab === 'sections' && (
                      <>
                        <th>Name *</th>
                        <th>Adviser</th>
                      </>
                    )}
                    {activeTab === 'strands' && (
                      <>
                        <th>Code *</th>
                        <th>Name *</th>
                        <th>Description</th>
                      </>
                    )}
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {bulkEntries.map((entry, index) => (
                    <tr key={index}>
                      <td>{index + 1}</td>
                      
                      {activeTab === 'teachers' && (
                        <>
                          <td>
                            <input
                              type="text"
                              className="input small"
                              value={entry.name}
                              onChange={(e) => updateBulkEntry(index, 'name', e.target.value)}
                              placeholder="Full Name"
                            />
                          </td>
                          <td>
                            <select
                              className="input small"
                              value={entry.type}
                              onChange={(e) => updateBulkEntry(index, 'type', e.target.value)}
                            >
                              <option value="full-time">Full Time</option>
                              <option value="part-time">Part Time</option>
                            </select>
                          </td>
                          <td>
                            <select
                              className="input small"
                              value={entry.specialization_id}
                              onChange={(e) => updateBulkEntry(index, 'specialization_id', e.target.value)}
                            >
                              <option value="">Select Specialization</option>
                              {coreSubjects.map(subject => (
                                <option key={subject.id} value={subject.id}>{subject.name}</option>
                              ))}
                            </select>
                          </td>
                          {/* Email input removed */}
                        </>
                      )}

                      {activeTab === 'subjects' && (
                        <>
                          <td>
                            <input
                              type="text"
                              className="input small"
                              value={entry.name}
                              onChange={(e) => updateBulkEntry(index, 'name', e.target.value)}
                              placeholder="Subject Name"
                            />
                          </td>
                          <td>
                            <input
                              type="number"
                              className="input small"
                              value={entry.load}
                              onChange={(e) => updateBulkEntry(index, 'load', parseInt(e.target.value) || 5)}
                              min="1"
                              max="40"
                            />
                          </td>
                          <td>
                            <select
                              className="input small"
                              value={entry.core_subject_id}
                              onChange={(e) => updateBulkEntry(index, 'core_subject_id', e.target.value)}
                            >
                              <option value="">Select Core Subject</option>
                              {coreSubjects.map(subject => (
                                <option key={subject.id} value={subject.id}>{subject.name}</option>
                              ))}
                            </select>
                          </td>
                          {bulkLevelFilter && shouldShowSemesterField(bulkLevelFilter) && (
                            <td>
                              <select
                                className="input small"
                                value={entry.semester_id}
                                onChange={(e) => updateBulkEntry(index, 'semester_id', e.target.value)}
                                >
                                <option value="">Select Semester</option>
                                {getAvailableSemesters(bulkLevelFilter).map(semester => (
                                  <option key={semester.id} value={semester.id}>{semester.name}</option>
                                ))}
                              </select>
                            </td>
                          )}
                          {bulkLevelFilter && shouldShowStrandField(bulkLevelFilter) && (
                            <td>
                              <select
                                className="input small"
                                value={entry.strand_id}
                                onChange={(e) => updateBulkEntry(index, 'strand_id', e.target.value)}
                              >
                                <option value="">Select Strand</option>
                                {getAvailableStrands(bulkLevelFilter).map(strand => (
                                  <option key={strand.id} value={strand.id}>{strand.name}</option>
                                ))}
                              </select>
                            </td>
                          )}
                        </>
                      )}

                      {activeTab === 'sections' && (
                        <>
                          <td>
                            <input
                              type="text"
                              className="input small"
                              value={entry.name}
                              onChange={(e) => updateBulkEntry(index, 'name', e.target.value)}
                              placeholder="Section Name"
                            />
                          </td>
                          <td>
                            <select
                              className="input small"
                              value={entry.adviser_id}
                              onChange={(e) => updateBulkEntry(index, 'adviser_id', e.target.value)}
                            >
                              <option value="">Select Adviser</option>
                              {teachers.map(teacher => (
                                <option key={teacher.id} value={teacher.id}>{teacher.name}</option>
                              ))}
                            </select>
                          </td>
                        </>
                      )}

                      {activeTab === 'strands' && (
                        <>
                          <td>
                            <input
                              type="text"
                              className="input small"
                              value={entry.code}
                              onChange={(e) => updateBulkEntry(index, 'code', e.target.value)}
                              placeholder="STRAND"
                            />
                          </td>
                          <td>
                            <input
                              type="text"
                              className="input small"
                              value={entry.name}
                              onChange={(e) => updateBulkEntry(index, 'name', e.target.value)}
                              placeholder="Strand Name"
                            />
                          </td>
                          <td>
                            <input
                              type="text"
                              className="input small"
                              value={entry.description}
                              onChange={(e) => updateBulkEntry(index, 'description', e.target.value)}
                              placeholder="Description"
                            />
                          </td>
                        </>
                      )}

                      <td>
                        <button
                          type="button"
                          className="btn small btn-danger"
                          onClick={() => removeBulkEntry(index)}
                          disabled={bulkEntries.length <= 1}
                        >
                          ✕
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          
          <div className="modal-footer">
            <button 
              className="btn btn-primary" 
              onClick={handleBulkCreate}
            >
              Create {bulkEntries.length} {config.title}{bulkEntries.length !== 1 ? 's' : ''}
            </button>
            <button className="btn" onClick={closeBulkPopup}>
              Cancel
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="entries-container">
      <div className="page-header">
        <h1>Data Management</h1>
        <div className="header-actions">
          {bulkCapableTabs.includes(activeTab) && (
            <button className="btn" onClick={openBulkPopup}>
              Bulk Create
            </button>
          )}
          <button className="btn btn-primary" onClick={openPopup}>
            Add New
          </button>
        </div>
      </div>

      {error && (
        <div className="alert alert-danger">
          {error.split('\n').map((line, i) => (
            <div key={i}>{line}</div>
          ))}
        </div>
      )}
      {success && (
        <div className="alert alert-success">
          {success}
        </div>
      )}

      <div className="tabs-container">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label} ({tab.count})
          </button>
        ))}
      </div>

      {renderSearch()}

      {renderFilters()}

      {loading && (
        <div className="loading-container">
          Loading...
        </div>
      )}

      {!loading && renderTable()}

      {showPopup && (
        <div className="modal-overlay" onClick={closePopup}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>{editingItem ? `Edit ${getFormConfigs()[activeTab]?.title}` : `Add New ${getFormConfigs()[activeTab]?.title}`}</h3>
              <button className="btn-close" onClick={closePopup}>×</button>
            </div>
            
            <div className="modal-body">
              {renderForm()}
            </div>
          </div>
        </div>
      )}

      {showConfirmDialog && (
        <div className="modal-overlay">
          <div className="modal-content confirm-modal">
            <div className="modal-header">
              <h3>Confirm Action</h3>
            </div>
            <div className="modal-body">
              <p style={{whiteSpace: 'pre-line'}}>{confirmMessage}</p>
            </div>
            <div className="modal-footer">
              <button className="btn" onClick={() => setShowConfirmDialog(false)}>
                Cancel
              </button>
              <button className="btn btn-danger" onClick={executeConfirmedAction}>
                Confirm
              </button>
            </div>
          </div>
        </div>
      )}

      {renderBulkPopup()}
    </div>
  )
}