import React, { useState } from 'react'
import apiClient from '../utils/apiClient'

export default function Exports(){
  const [res, setRes] = useState(null)
  async function exportTeacher(){
    const r = await apiClient.exportTeacherPdf(1, { academic_year_id:1 })
    setRes(r)
  }
  return (
    <div>
      <h1>Exports</h1>
      <div className="card">
        <button className="btn" onClick={()=>apiClient.exportSchedulesPdf({ academic_year_id:1 }).then(r=>setRes(r))}>Export all schedules</button>
        <button className="btn" onClick={exportTeacher}>Export teacher schedule (id=1)</button>
        <pre>{res ? JSON.stringify(res, null, 2) : ''}</pre>
      </div>
    </div>
  )
}
