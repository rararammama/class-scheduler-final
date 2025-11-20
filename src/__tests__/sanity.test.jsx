import { render, screen } from '@testing-library/react'
import App from '../App.jsx'
import { AppStateProvider } from '../state/AppState'
import { MemoryRouter } from 'react-router-dom'

test('renders nav brand', ()=>{
  render(<AppStateProvider><MemoryRouter><App/></MemoryRouter></AppStateProvider>)
  expect(screen.getByText(/DWCB Scheduler/i)).toBeInTheDocument()
})
