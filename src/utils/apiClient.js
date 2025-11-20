class ApiClient {
  constructor(){
    this.baseUrl = window.location.hostname === 'localhost' ? 'http://localhost:8000' : ''
    this.token = localStorage.getItem('token')
  }

  setToken(t){ 
    this.token = t 
    if(t) localStorage.setItem('token', t)
    else localStorage.removeItem('token')
  }
  
  clearToken(){ 
    this.token = null
    localStorage.removeItem('token')
  }

  async request(endpoint, options = {}){
    const url = this.baseUrl + endpoint
    const config = {
      headers: {
        'Content-Type': 'application/json',
        ...(this.token && { Authorization: `Bearer ${this.token}` }),
        ...options.headers
      },
      ...options
    }

    if(options.body && typeof options.body === 'object'){
      config.body = JSON.stringify(options.body)
    }

    try {
      const response = await fetch(url, config)
      const data = await response.json()
      return { ok: response.ok, data, error: !response.ok ? data : null }
    } catch(error){
      return { ok: false, error: { message: error.message } }
    }
  }

  async login(credentials){ return this.request('/auth/login', { method: 'POST', body: credentials }) }
  async register(userData){ return this.request('/auth/register', { method: 'POST', body: userData }) }
  async createAdminAccount(username = 'admin', password = 'admin123', email = 'admin@school.edu') {
    return this.request(`/auth/create-admin?username=${username}&password=${password}&email=${email}`, { method: 'POST' })
  }

  async getDashboardStats(){ return this.request('/dashboard/stats') }
  async getComprehensiveDashboard(){ return this.request('/dashboard/comprehensive') }
  async getQuickStats(){ return this.request('/dashboard/quick-stats') }
  async getActionItems(){ return this.request('/dashboard/action-items') }
  async getSchedulingCoverage(academicYearId = null, semesterId = null) {
    let url = '/analytics/scheduling-coverage'
    const params = {}
    if (academicYearId) params.academic_year_id = academicYearId
    if (semesterId) params.semester_id = semesterId
    const query = new URLSearchParams(params).toString()
    return this.request(query ? `${url}?${query}` : url)
  }
  async apiInfo(){ return this.request('/api/info') }
  async healthCheck(){ return this.request('/health') }

  async getAcademicYears(){ return this.request('/academic-years') }
  async getAcademicYearsLazy(skip = 0, limit = 100) {
    return this.request(`/academic-years/lazy?skip=${skip}&limit=${limit}`)
  }
  async getAcademicYear(id){ return this.request(`/academic-years/${id}`) }
  async getActiveAcademicYear(){ return this.request('/academic-years/active') }
  async createAcademicYear(data){ return this.request('/academic-years', { method: 'POST', body: data }) }
  async updateAcademicYear(id, data){ return this.request(`/academic-years/${id}`, { method: 'PUT', body: data }) }
  async activateAcademicYear(id){ return this.request(`/academic-years/${id}/activate`, { method: 'PUT' }) }
  async deleteAcademicYear(id){ return this.request(`/academic-years/${id}`, { method: 'DELETE' }) }

  async getLevels(){ return this.request('/levels') }
  async getSemesters(){ return this.request('/semesters') }
  async getCoreSubjects(){ return this.request('/core-subjects') }

  async getTeachers(){ return this.request('/teachers') }
  async getTeachersLazy(params){ 
    const query = new URLSearchParams(params).toString()
    return this.request(`/teachers/lazy?${query}`) 
  }
  async getTeacher(id){ return this.request(`/teachers/${id}`) }
  async createTeacher(data){ return this.request('/teachers', { method: 'POST', body: data }) }
  async updateTeacher(id, data){ return this.request(`/teachers/${id}`, { method: 'PUT', body: data }) }
  async deleteTeacher(id){ return this.request(`/teachers/${id}`, { method: 'DELETE' }) }
  async getTeacherActualLoad(teacherId, academicYearId = null) {
    let url = `/teachers/${teacherId}/actual-load`
    if (academicYearId) url += `?academic_year_id=${academicYearId}`
    return this.request(url)
  }
  async getTeacherLoadBreakdown(teacherId, academicYearId = null) {
    let url = `/teachers/${teacherId}/load-breakdown`
    if (academicYearId) url += `?academic_year_id=${academicYearId}`
    return this.request(url)
  }
  async getTeacherLoadInfo(teacherId, academicYearId = null) {
    let url = `/teachers/${teacherId}/load-info`
    if (academicYearId) url += `?academic_year_id=${academicYearId}`
    return this.request(url)
  }
  
  async getTeacherAvailability(id){ return this.request(`/teachers/${id}/availability`) }
  async createTeacherAvailability(data){ return this.request('/teacher-availability', { method: 'POST', body: data }) }
  async deleteTeacherAvailability(id){ return this.request(`/teacher-availability/${id}`, { method: 'DELETE' }) }
  async createFullTimeAvailability(teacherId, data){ 
    return this.request(`/teachers/${teacherId}/availability/full-time`, { method: 'POST', body: data }) 
  }
  async createPartTimeAvailability(teacherId, data){ 
    return this.request(`/teachers/${teacherId}/availability/part-time`, { method: 'POST', body: data }) 
  }
  async createTeacherWithAvailability(data){ 
    return this.request('/teachers/with-availability', { method: 'POST', body: data }) 
  }
  async getTeacherAvailabilitySummary(teacherId) {
    return this.request(`/teachers/${teacherId}/availability/summary`)
  }
  async clearTeacherAvailability(teacherId) {
    return this.request(`/teachers/${teacherId}/availability/clear`, { method: 'DELETE' })
  }

  async getTeacherSchedulesSemesterAware(teacherId, academicYearId = null, semesterId = null) {
  let url = `/teachers/${teacherId}/schedules-semester-aware`
  const params = {}
  if (academicYearId) params.academic_year_id = academicYearId
  if (semesterId !== null && semesterId !== undefined) params.semester_id = semesterId
  const query = new URLSearchParams(params).toString()
  return this.request(query ? `${url}?${query}` : url)
}

  async getSections(params = {}){ 
    const query = new URLSearchParams(params).toString()
    return this.request(`/sections?${query}`) 
  }
  async getSectionsLazy(params){ 
    const query = new URLSearchParams(params).toString()
    return this.request(`/sections/lazy?${query}`) 
  }
  async getSection(id){ return this.request(`/sections/${id}`) }
  async createSection(data){ return this.request('/sections', { method: 'POST', body: data }) }
  async updateSection(id, data){ return this.request(`/sections/${id}`, { method: 'PUT', body: data }) }
  async deleteSection(id){ return this.request(`/sections/${id}`, { method: 'DELETE' }) }
  async getSchedulingProgress(sectionId, academicYearId = null, semesterId = null) {
    let url = `/sections/${sectionId}/scheduling-progress`;
    const params = {};
    if (academicYearId) params.academic_year_id = academicYearId;
    if (semesterId) params.semester_id = semesterId;
    const query = new URLSearchParams(params).toString();
    return this.request(query ? `${url}?${query}` : url);
  }
  async getUnscheduledSubjects(sectionId, academicYearId = null) {
    let url = `/sections/${sectionId}/unscheduled-subjects`
    if (academicYearId) url += `?academic_year_id=${academicYearId}`
    return this.request(url)
  }
  async getCurriculumRequirements(sectionId) {
    return this.request(`/sections/${sectionId}/curriculum-requirements`)
  }
  async getSectionSemesterInfo(sectionId) {
    return this.request(`/sections/${sectionId}/semester-info`)
  }
  async validateSubjectForSection(sectionId, subjectId) {
    return this.request(`/sections/${sectionId}/validate-subject/${subjectId}`)
  }

  async setSectionAdviser(sectionId, teacherId) {
    return this.request(`/sections/${sectionId}/adviser/${teacherId}`, { method: 'PUT' })
  }
  async removeSectionAdviser(sectionId) {
    return this.request(`/sections/${sectionId}/adviser`, { method: 'DELETE' })
  }
  async getTeacherAdvisorySections(teacherId) {
    return this.request(`/teachers/${teacherId}/advisory-sections`)
  }
  async getSectionsWithoutAdviser() {
    return this.request('/sections-without-adviser')
  }
  async getSectionsWithAdviser() {
    return this.request('/sections?adviser_id=exists')
  }

  async getSubjects(params = {}){ 
    const query = new URLSearchParams(params).toString()
    return this.request(`/subjects?${query}`) 
  }
  async getSubjectsLazy(params){ 
    const query = new URLSearchParams(params).toString()
    return this.request(`/subjects/lazy?${query}`) 
  }
  async getSubject(id){ return this.request(`/subjects/${id}`) }
  async createSubject(data){ return this.request('/subjects', { method: 'POST', body: data }) }
  async updateSubject(id, data){ return this.request(`/subjects/${id}`, { method: 'PUT', body: data }) }
  async deleteSubject(id){ return this.request(`/subjects/${id}`, { method: 'DELETE' }) }
  async getSubjectProgress(sectionId, subjectId, academicYearId = null) {
    let url = `/sections/${sectionId}/subjects/${subjectId}/progress`
    if (academicYearId) url += `?academic_year_id=${academicYearId}`
    return this.request(url)
  }
  async checkSubjectLoadCompliance(sectionId, subjectId, academicYearId = null) {
    let url = `/sections/${sectionId}/subjects/${subjectId}/load-compliance`
    if (academicYearId) url += `?academic_year_id=${academicYearId}`
    return this.request(url)
  }

  async getStrands(){ return this.request('/strands') }
  async getStrandsLazy(skip = 0, limit = 100) {
    return this.request(`/strands/lazy?skip=${skip}&limit=${limit}`)
  }
  async getStrand(id){ return this.request(`/strands/${id}`) }
  async getStrandByCode(code){ return this.request(`/strands/code/${code}`) }
  async createStrand(data){ return this.request('/strands', { method: 'POST', body: data }) }
  async updateStrand(id, data){ return this.request(`/strands/${id}`, { method: 'PUT', body: data }) }
  async deleteStrand(id){ return this.request(`/strands/${id}`, { method: 'DELETE' }) }
  async getStrandsByLevel(levelId) {
    return this.request(`/levels/${levelId}/strands`)
  }

  async getSchedules(params = {}){ 
    const query = new URLSearchParams(params).toString()
    return this.request(`/schedules?${query}`) 
  }
  async getSchedule(id){ return this.request(`/schedules/${id}`) }
  async getSchedulesWithDuration(params = {}) {
    const query = new URLSearchParams(params).toString()
    return this.request(`/schedules/with-duration?${query}`)
  }
  async getSchedulesSemesterAware(params = {}) {
    const query = new URLSearchParams(params).toString()
    return this.request(`/schedules/semester-aware?${query}`)
  }
  async createSchedule(data){ return this.request('/schedules', { method: 'POST', body: data }) }
  async createScheduleWithValidation(data){ return this.request('/schedules/with-validation', { method: 'POST', body: data }) }
  async createScheduleSemesterAware(data){ return this.request('/schedules/semester-aware', { method: 'POST', body: data }) }
  async updateSchedule(id, data){ return this.request(`/schedules/${id}`, { method: 'PUT', body: data }) }
  async deleteSchedule(id){ return this.request(`/schedules/${id}`, { method: 'DELETE' }) }

  async autoSchedule(options){ return this.request('/auto-schedule', { method: 'POST', body: options }) }
  
  async previewSchedule(data){ 
    return this.request('/schedules/preview', { method: 'POST', body: data }) 
  }
  async validateMove(data){ return this.request('/schedules/validate-move', { method: 'POST', body: data }) }
  
  async validateDragOperation(data){ 
    return this.request('/schedules/validate-drag', { method: 'POST', body: data }) 
  }
  async executeDragOperation(data){ 
    return this.request('/schedules/execute-drag', { method: 'POST', body: data }) 
  }  
  async bulkUpdateSchedules(data){ return this.request('/schedules/bulk-update', { method: 'PUT', body: data }) }
  async bulkCreateSchedules(data){ return this.request('/schedules/bulk-create', { method: 'POST', body: data }) }
  async bulkMoveSchedules(data){ return this.request('/schedules/bulk-move', { method: 'POST', body: data }) }

  async clearOperationHistory() { return this.request('/schedules/clear-history', { method: 'POST' }) }

  async saveScheduleDraft(data) { return this.request('/schedules/drafts', { method: 'POST', body: data }) }
  async getScheduleDraft(sectionId, academicYearId) {
    const query = new URLSearchParams({ academic_year_id: academicYearId }).toString()
    return this.request(`/sections/${sectionId}/drafts?${query}`)
  }
  async deleteScheduleDraft(sectionId, academicYearId) {
    const query = new URLSearchParams({ academic_year_id: academicYearId }).toString()
    return this.request(`/sections/${sectionId}/drafts?${query}`, { method: 'DELETE' })
  }

  async scheduleSectionHomeroom(sectionId, data) {
    return this.request(`/sections/${sectionId}/schedule-homeroom`, { method: 'POST', body: data })
  }
  async bulkScheduleHomeroom(data) {
    return this.request('/sections/bulk-schedule-homeroom', { method: 'POST', body: data })
  }
  async getSectionHomeroomInfo(sectionId) {
    return this.request(`/sections/${sectionId}/homeroom-info`)
  }
  async getHomeroomCoreSubject() {
    return this.request('/homeroom/core-subject')
  }

  async getMasterScheduleData(academicYearId = null, semesterId = null) {
    const params = {}
    if (academicYearId) params.academic_year_id = academicYearId
    if (semesterId !== null && semesterId !== undefined) params.semester_id = semesterId
    const query = new URLSearchParams(params).toString()
    return this.request(query ? `/schedules/master-view?${query}` : '/schedules/master-view')
  }

  async debugScheduleTimes(academicYearId = null) {
    const params = {}
    if (academicYearId) params.academic_year_id = academicYearId
    const query = new URLSearchParams(params).toString()
    return this.request(query ? `/debug/schedule-times?${query}` : '/debug/schedule-times')
  }

  async exportMasterSchedulePdf(academicYearId = null, semesterId = null) {
    const params = {}
    if (academicYearId) params.academic_year_id = academicYearId
    if (semesterId !== null && semesterId !== undefined) params.semester_id = semesterId
    const query = new URLSearchParams(params).toString()
    return this.request(query ? `/export/master-schedule/pdf?${query}` : '/export/master-schedule/pdf')
  }
  async downloadFile(filename) {
    const url = this.baseUrl + `/download/${filename}`
    try {
      const response = await fetch(url, {
        headers: {
          ...(this.token && { Authorization: `Bearer ${this.token}` }),
        },
      })
      
      if (!response.ok) {
        throw new Error(`Download failed: ${response.status}`)
      }
      
      const blob = await response.blob()
      return { ok: true, blob, filename }
    } catch (error) {
      return { ok: false, error: { message: error.message } }
    }
  }

  async getNotifications(params = {}){ 
    const query = new URLSearchParams(params).toString()
    return this.request(`/notifications?${query}`) 
  }
  async markNotificationRead(id){ return this.request(`/notifications/${id}/read`, { method: 'PUT' }) }
  async deleteNotification(id){ return this.request(`/notifications/${id}`, { method: 'DELETE' }) }

  async chatbotQuery(data){ 
    return this.request('/chatbot/query', { 
      method: 'POST', 
      body: { question: data.content || data.question || data } 
    }) 
  }

  async searchTeachers(query){ 
    return this.request(`/search/teachers?query=${encodeURIComponent(query)}`) 
  }
  async searchSections(query){ 
    return this.request(`/search/sections?query=${encodeURIComponent(query)}`) 
  }
  async searchStrands(query){ 
    return this.request(`/search/strands?query=${encodeURIComponent(query)}`) 
  }
  async searchSubjects(query, levelId = null, semesterId = null){ 
    let url = `/search/subjects?query=${encodeURIComponent(query)}`
    if (levelId) url += `&level_id=${levelId}`
    if (semesterId) url += `&semester_id=${semesterId}`
    return this.request(url) 
  }

async validateTeacherEmail(email){ 
    // Skip validation for empty/null emails
    if (!email || email.trim() === '') {
        return { ok: true, data: { available: true, message: "Email is optional" } }
    }
    return this.request(`/teachers/validate-email?email=${encodeURIComponent(email)}`) 
}
  async validateSectionName(name){ 
    return this.request(`/sections/validate-name?name=${encodeURIComponent(name)}`) 
  }
  async validateTeacherAdviser(teacherId) {
    return this.request(`/teachers/${teacherId}/validate-adviser`)
  }

  async bulkCreateTeachers(data){ 
    return this.request('/teachers/bulk-create', { 
      method: 'POST', 
      body: { teachers: data } 
    }) 
  }
  async bulkUpdateTeachers(data) {
    return this.request('/teachers/bulk-update', {
      method: 'PUT',
      body: data
    })
  }
  async bulkCreateSections(data){ 
    return this.request('/sections/bulk-create', { 
      method: 'POST', 
      body: { sections: data } 
    }) 
  }
  async bulkCreateSubjects(data){ 
    return this.request('/subjects/bulk-create', { 
      method: 'POST', 
      body: { subjects: data } 
    }) 
  }
  async bulkCreateStrands(data){ 
    return this.request('/strands/bulk-create', { 
      method: 'POST', 
      body: { strands: data } 
    }) 
  }

  async getSchedulingConfig() {
    return this.request('/config/scheduling')
  }
  async updateSchedulingConfig(data) {
    return this.request('/config/scheduling', { method: 'PUT', body: data })
  }

  async getUsers() {
    return this.request('/users')
  }
  async getUsersLazy(skip = 0, limit = 100) {
    return this.request(`/users/lazy?skip=${skip}&limit=${limit}`)
  }
  async getUser(id) {
    return this.request(`/users/${id}`)
  }
  async updateUser(id, data) {
    return this.request(`/users/${id}`, { method: 'PUT', body: data })
  }
  async deleteUser(id) {
    return this.request(`/users/${id}`, { method: 'DELETE' })
  }

  async get(endpoint, params = {}) {
    const query = new URLSearchParams(params).toString()
    return this.request(query ? `${endpoint}?${query}` : endpoint)
  }
  async post(endpoint, data) {
    return this.request(endpoint, { method: 'POST', body: data })
  }
  async put(endpoint, data) {
    return this.request(endpoint, { method: 'PUT', body: data })
  }
  async delete(endpoint) {
    return this.request(endpoint, { method: 'DELETE' })
  }

  // In ApiClient class - add if missing
async previewSchedule(data) {
  return this.request('/schedules/preview', { 
    method: 'POST', 
    body: data 
  });
}

async validateDragOperation(data) {
  return this.request('/schedules/validate-drag', { 
    method: 'POST', 
    body: data 
  });
}

  getSchedulingErrorType(error) {
    if (!error) return 'UNKNOWN'
    const detail = error.detail || error.message || ''
    if (detail.includes('conflict')) return 'CONFLICT'
    if (detail.includes('curriculum')) return 'CURRICULUM'
    if (detail.includes('semester')) return 'SEMESTER'
    if (detail.includes('availability')) return 'AVAILABILITY'
    if (detail.includes('load')) return 'LOAD_LIMIT'
    if (detail.includes('time')) return 'TIME_CONFLICT'
    if (detail.includes('teacher')) return 'TEACHER_CONFLICT'
    return 'GENERAL'
  }

  async validateMultipleSchedules(schedules) {
    return this.request('/schedules/validate-batch', {
      method: 'POST',
      body: { schedules }
    })
  }

  async getBatchSchedulingProgress(sectionIds, academicYearId = null) {
    const params = { section_ids: sectionIds.join(',') }
    if (academicYearId) params.academic_year_id = academicYearId
    const query = new URLSearchParams(params).toString()
    return this.request(`/schedules/batch-progress?${query}`)
  }


}

export default new ApiClient()