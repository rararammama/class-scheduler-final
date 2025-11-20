import React from 'react'
import { useAppState } from '../state/AppState'
import { Navigate } from 'react-router-dom'

export default function Protected({ children }){
  const { state } = useAppState()
  if(!state.token) return <Navigate to="/login" replace />
  return children
}
