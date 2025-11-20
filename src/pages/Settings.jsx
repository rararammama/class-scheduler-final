import React, { useEffect, useState } from 'react'
import apiClient from '../utils/apiClient'
import { useAppState } from '../state/AppState'

export default function Settings(){
  const { state, actions } = useAppState()
  const [exportRes, setExportRes] = useState(null)
  async function testExport(){
    const r = await apiClient.exportSchedulesPdf({ academic_year_id: 1 })
    setExportRes(r)
  }
  return (
    <div>
      <h1>Settings</h1>
      <div className="card">
        <label>Theme <select value={state.theme} onChange={e=>actions.setTheme(e.target.value)}><option value="light">light</option><option value="dark">dark</option></select></label>
      </div>
      <div className="card">
        <h3>Export Test</h3>
        <button className="btn" onClick={testExport}>Export schedules PDF (academic_year_id=1)</button>
        <pre>{exportRes ? JSON.stringify(exportRes, null, 2) : ''}</pre>
      </div>
    </div>
  )
}
