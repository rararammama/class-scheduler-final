import React, { useState, useEffect, useRef } from 'react'
import { BrowserRouter, Routes, Route, Link, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import Dashboard from './pages/Dashboard'
import Login from './pages/Login'
import Scheduler from './pages/Scheduler'
import AutoScheduler from './pages/AutoScheduler'
import Entries from './pages/Entries'
import ViewSchedules from './pages/ViewSchedules'
import MasterSchedule from './pages/Master'
import { useAppState } from './state/AppState'
import Protected from './components/Protected'
import logo from './img/LOGO.png'

// Water Droplet Navigation Component
function WaterDropletNav() {
  const { state, actions } = useAppState()
  const location = useLocation()
  const [scrolled, setScrolled] = useState(false)
  const [isCollapsed, setIsCollapsed] = useState(false)
  const navContainerRef = useRef(null)
  const itemRefs = useRef([])
  const [blobPosition, setBlobPosition] = useState({ left: 0, width: 0, opacity: 1 })

  // Updated navItems in the requested progression order
  const navItems = [
    { path: '/dashboard', label: 'Dashboard' },
    { path: '/entries', label: 'Entries' },
    { path: '/autoScheduler', label: 'Auto-Scheduling' },
    { path: '/scheduler', label: 'Manual Scheduling' },
    { path: '/view-schedules', label: 'View Schedules' },
    { path: '/master', label: 'Master Schedule' },
  ]

  useEffect(() => {
    const handleScroll = () => {
      const isScrolled = window.scrollY > 10
      setScrolled(isScrolled)
    }

    window.addEventListener('scroll', handleScroll)
    return () => window.removeEventListener('scroll', handleScroll)
  }, [])

  useEffect(() => {
    if (isCollapsed) {
      document.body.classList.add('nav-collapsed')
    } else {
      document.body.classList.remove('nav-collapsed')
    }
  }, [isCollapsed])

  const activeIndex = navItems.findIndex(item => item.path === location.pathname)
  const isActive = (path) => location.pathname === path

  // Update blob position
  const updateBlobPosition = () => {
    if (activeIndex === -1 || !itemRefs.current[activeIndex] || isCollapsed) {
      setBlobPosition({ left: 0, width: 0, opacity: 0 })
      return
    }

    const activeItem = itemRefs.current[activeIndex]
    const container = navContainerRef.current
    
    if (!activeItem || !container) {
      setBlobPosition({ left: 0, width: 0, opacity: 0 })
      return
    }

    const containerRect = container.getBoundingClientRect()
    const activeRect = activeItem.getBoundingClientRect()
    
    const textElement = activeItem.querySelector('.nav-item-text')
    const textWidth = textElement ? textElement.getBoundingClientRect().width : activeRect.width
    
    const itemCenter = activeRect.left + (activeRect.width / 2)
    const containerLeft = containerRect.left
    const blobLeft = (itemCenter - containerLeft) - (textWidth / 2) - 12
    
    setBlobPosition({
      left: Math.max(8, blobLeft),
      width: textWidth + 24,
      opacity: 1
    })
  }

  // Recalculate blob on route change and collapse state change
  useEffect(() => {
    const timer = setTimeout(() => {
      updateBlobPosition()
    }, 100)
    
    return () => clearTimeout(timer)
  }, [location.pathname, isCollapsed, activeIndex])

  // Recalculate blob on window resize
  useEffect(() => {
    const handleResize = () => {
      updateBlobPosition()
    }

    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [])

  return (
    <motion.header 
      className={`nav-enhanced ${scrolled ? 'scrolled' : ''} ${isCollapsed ? 'collapsed' : ''}`}
      layout
      transition={{ duration: 0.3, type: "spring", stiffness: 300, damping: 30 }}
    >
      {/* Collapse Toggle Blob - Fixed Top Left */}
      <motion.button
        className="nav-collapse-blob"
        onClick={() => setIsCollapsed(!isCollapsed)}
        whileHover={{ scale: 1.1 }}
        whileTap={{ scale: 0.9 }}
        animate={{
          rotate: isCollapsed ? 180 : 0
        }}
        transition={{ duration: 0.2 }}
      >
        <div className="blob-dots">
          <span></span>
          <span></span>
          <span></span>
        </div>
      </motion.button>
      
      {/* Brand Logo - Fixed nesting */}
      <motion.div 
        className="nav-brand"
        layout
        animate={{
          opacity: isCollapsed ? 0 : 1,
          scale: isCollapsed ? 0.8 : 1,
          x: isCollapsed ? -20 : 0
        }}
        transition={{ duration: 0.2 }}
      >
        <img src={logo} alt="logo" />
      </motion.div>

      {/* Water Droplet Navigation */}
      <nav className="nav-droplet-container">
        <motion.div 
          ref={navContainerRef} 
          className="nav-droplet-inner"
          layout
          animate={{
            opacity: isCollapsed ? 0 : 1,
            scale: isCollapsed ? 0.9 : 1,
            x: isCollapsed ? 50 : 0
          }}
          transition={{ duration: 0.2 }}
        >
          {/* Liquid Water Droplet Blob */}
          <motion.div
            className="nav-blob"
            initial={false}
            animate={{
              left: blobPosition.left,
              width: blobPosition.width,
              opacity: blobPosition.opacity,
            }}
            transition={{
              type: "spring",
              stiffness: 500,
              damping: 30,
              mass: 0.3,
              duration: 0.2
            }}
          />
          
          {/* Navigation Items */}
          {navItems.map((item, index) => (
            <div
              key={item.path}
              ref={el => itemRefs.current[index] = el}
              className="nav-item-wrapper"
            >
              <motion.div
                className="nav-item-container"
                whileHover={{ 
                  y: -1,
                  transition: { duration: 0.1 }
                }}
                whileTap={{ 
                  scale: 0.98,
                  transition: { duration: 0.05 }
                }}
              >
                <Link
                  to={item.path}
                  className={`nav-droplet-item ${isActive(item.path) ? 'active' : ''}`}
                >
                  <span className="nav-item-text">
                    {item.label}
                  </span>
                </Link>
              </motion.div>
            </div>
          ))}
        </motion.div>

        {/* Login/Logout Button */}
        <motion.div 
          className="nav-auth-section"
          layout
          animate={{
            opacity: isCollapsed ? 0 : 1,
            scale: isCollapsed ? 0.8 : 1,
            x: isCollapsed ? 20 : 0
          }}
          transition={{ duration: 0.2 }}
        >
          {state.token ? (
            <motion.button 
              className="btn-logout"
              onClick={() => actions.logout()}
              whileHover={{ scale: 1.02 }}
              whileTap={{ scale: 0.98 }}
              transition={{ duration: 0.1 }}
            >
              Logout
            </motion.button>
          ) : (
            <motion.div
              whileHover={{ y: -1 }}
              whileTap={{ y: 0 }}
              transition={{ duration: 0.1 }}
            >
              <Link 
                to="/login" 
                className={`nav-auth-link ${isActive('/login') ? 'active' : ''}`}
              >
                Login
              </Link>
            </motion.div>
          )}
        </motion.div>
      </nav>
    </motion.header>
  )
}

// Main App Component
function AppContent() {
  const location = useLocation()
  const showNavbar = location.pathname !== '/login'

  return (
    <div className="app-container">
      <AnimatePresence mode="wait">
        {showNavbar && (
          <motion.div
            key="navbar"
            className="navbar-container"
            initial={{ opacity: 0, y: -20 }}
            animate={{ 
              opacity: 1, 
              y: 0,
              transition: {
                duration: 0.2
              }
            }}
            exit={{ 
              opacity: 0, 
              y: -20,
              transition: { duration: 0.15 }
            }}
          >
            <WaterDropletNav />
          </motion.div>
        )}
      </AnimatePresence>
      
      <main className={`main-content ${!showNavbar ? 'login-page' : 'with-navbar'}`}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/" element={<Protected><Dashboard /></Protected>} />
          <Route path="/dashboard" element={<Protected><Dashboard /></Protected>} />
          <Route path="/entries" element={<Protected><Entries /></Protected>} />
          <Route path="/autoScheduler" element={<Protected><AutoScheduler /></Protected>} />
          <Route path="/scheduler" element={<Protected><Scheduler /></Protected>} />
          <Route path="/view-schedules" element={<Protected><ViewSchedules /></Protected>} />
          <Route path="/master" element={<Protected><MasterSchedule /></Protected>} />
        </Routes>
      </main>
    </div>
  )
}

export default function App(){
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  )
}

// ENHANCED NAVBAR STYLES
const enhancedNavStyles = `
/* Reset and Base Styles */
.app-container {
  min-height: 100vh;
  position: relative;
  background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
  overflow-x: hidden;
}

.navbar-container {
  position: sticky;
  top: 0;
  z-index: 1000;
  padding: 20px 10% 0 10%;
  background: transparent;
  max-width: 100%;
  transition: all 0.3s ease;
  display: flex;
  justify-content: flex-start;
}

body.nav-collapsed .navbar-container {
  padding: 10px 10% 0 10% !important;
  justify-content: flex-start;
}

.main-content.with-navbar {
  padding-top: 20px;
  width: 90%;
  margin: 0 auto;
  max-width: 100%;
  transition: padding-top 0.3s ease;
}

body.nav-collapsed .main-content.with-navbar {
  padding-top: 10px !important;
}

.main-content.login-page {
  padding-top: 0;
  min-height: 100vh;
  width: 100%;
}

/* Enhanced Navigation */
.nav-enhanced {
  display: flex !important;
  justify-content: space-between !important;
  align-items: center !important;
  padding: 1rem 1.5rem 1rem 4rem !important;
  background: linear-gradient(135deg, 
    rgba(255, 255, 255, 0.12) 0%, 
    rgba(255, 255, 255, 0.04) 100%) !important;
  backdrop-filter: blur(25px) saturate(180%) !important;
  border: 1px solid rgba(255, 255, 255, 0.15) !important;
  border-radius: 20px !important;
  box-shadow: 
    0 15px 35px rgba(0, 0, 0, 0.3),
    inset 0 1px 0 rgba(255, 255, 255, 0.12),
    inset 0 -1px 0 rgba(0, 0, 0, 0.2) !important;
  min-height: 70px !important;
  overflow: hidden !important;
  width: 100% !important;
  max-width: 100% !important;
  transition: all 0.3s ease !important;
  position: relative !important;
  margin-left: 0 !important;
  margin-right: auto !important;
}

.nav-enhanced.scrolled {
  backdrop-filter: blur(35px) saturate(200%) !important;
  border-color: rgba(255, 255, 255, 0.2) !important;
}

/* COLLAPSED STATE - Left aligned */
.nav-enhanced.collapsed {
  padding: 0.5rem 0.5rem 0.5rem 3rem !important;
  min-height: 50px !important;
  height: 50px !important;
  max-height: 50px !important;
  justify-content: flex-start !important;
  align-items: center !important;
  background: linear-gradient(135deg, 
    rgba(255, 255, 255, 0.08) 0%, 
    rgba(255, 255, 255, 0.02) 100%) !important;
  border-radius: 25px !important;
  width: 60px !important;
  margin-left: 0 !important;
  margin-right: auto !important;
}

.nav-enhanced.collapsed .nav-droplet-container,
.nav-enhanced.collapsed .nav-droplet-inner,
.nav-enhanced.collapsed .nav-auth-section,
.nav-enhanced.collapsed .nav-brand {
  display: none !important;
  opacity: 0 !important;
  visibility: hidden !important;
  pointer-events: none !important;
}

/* Collapse Toggle Blob - Fixed Top Left */
.nav-collapse-blob {
  position: absolute !important;
  left: 12px !important;
  top: 50% !important;
  transform: translateY(-50%) !important;
  width: 40px !important;
  height: 40px !important;
  border-radius: 50% !important;
  border: none !important;
  background: linear-gradient(135deg, 
    rgba(99, 102, 241, 0.3) 0%, 
    rgba(168, 85, 247, 0.25) 50%, 
    rgba(6, 182, 212, 0.2) 100%) !important;
  backdrop-filter: blur(10px) !important;
  cursor: pointer !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  z-index: 1001 !important;
  transition: all 0.2s ease !important;
  box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2) !important;
}

.nav-enhanced.collapsed .nav-collapse-blob {
  left: 10px !important;
  transform: translateY(-50%) !important;
}

.nav-collapse-blob:hover {
  background: linear-gradient(135deg, 
    rgba(99, 102, 241, 0.4) 0%, 
    rgba(168, 85, 247, 0.35) 50%, 
    rgba(6, 182, 212, 0.3) 100%) !important;
  box-shadow: 0 6px 20px rgba(99, 102, 241, 0.3) !important;
}

.blob-dots {
  display: flex !important;
  flex-direction: column !important;
  gap: 3px !important;
  width: 16px !important;
}

.blob-dots span {
  display: block !important;
  width: 100% !important;
  height: 2px !important;
  background: rgba(255, 255, 255, 0.8) !important;
  border-radius: 1px !important;
  transition: all 0.2s ease !important;
}

.nav-enhanced.collapsed .blob-dots span:nth-child(1) {
  transform: translateY(5px) rotate(45deg) !important;
  width: 70% !important;
  margin-left: 15% !important;
}

.nav-enhanced.collapsed .blob-dots span:nth-child(2) {
  opacity: 0 !important;
}

.nav-enhanced.collapsed .blob-dots span:nth-child(3) {
  transform: translateY(-5px) rotate(-45deg) !important;
  width: 70% !important;
  margin-left: 15% !important;
}

/* Brand Logo */
.nav-brand {
  font-size: 1.25rem !important;
  font-weight: 700 !important;
  background: linear-gradient(135deg, #ffffff 0%, #a5b4fc 100%) !important;
  -webkit-background-clip: text !important;
  -webkit-text-fill-color: transparent !important;
  background-clip: text !important;
  text-shadow: 0 0 25px rgba(99, 102, 241, 0.4) !important;
  padding: 0.5rem 0 !important;
  white-space: nowrap !important;
  flex-shrink: 0 !important;
  margin-right: 2rem !important;
  transition: all 0.3s ease !important;
  display: flex !important;
  align-items: center !important;
}

.nav-brand img {
  height: 70px !important;
  width: auto !important;
}

/* Nav Container */
.nav-droplet-container {
  display: flex !important;
  align-items: center !important;
  justify-content: space-between !important;
  flex: 1 !important;
  gap: 1.5rem !important;
  min-width: 0 !important;
  overflow: auto !important;
  transition: all 0.3s ease !important;
}

/* Nav Inner */
.nav-droplet-inner {
  position: relative !important;
  display: flex !important;
  align-items: center !important;
  padding: 0.5rem !important;
  border-radius: 16px !important;
  background: rgba(255, 255, 255, 0.02) !important;
  border: 1px solid rgba(255, 255, 255, 0.08) !important;
  backdrop-filter: blur(10px) !important;
  min-height: 50px !important;
  min-width: 500px !important;
  overflow: auto !important;
  gap: 0.5rem !important;
  -ms-overflow-style: none !important;
  scrollbar-width: none !important;
  transition: all 0.3s ease !important;
}

.nav-droplet-inner::-webkit-scrollbar {
  display: none !important;
}

/* Liquid Water Droplet Blob */
.nav-blob {
  position: absolute !important;
  top: 0.5rem !important;
  bottom: 0.5rem !important;
  height: calc(100% - 1rem) !important;
  border-radius: 10px !important;
  background: linear-gradient(135deg, 
    rgba(99, 102, 241, 0.5) 0%, 
    rgba(168, 85, 247, 0.45) 50%, 
    rgba(6, 182, 212, 0.4) 100%) !important;
  backdrop-filter: blur(20px) saturate(200%) !important;
  border: 1px solid rgba(255, 255, 255, 0.5) !important;
  box-shadow: 
    0 0 40px rgba(99, 102, 241, 0.6),
    inset 0 1px 0 rgba(255, 255, 255, 0.3),
    inset 0 -1px 0 rgba(0, 0, 0, 0.2) !important;
  z-index: 1 !important;
  transition: all 0.15s ease !important;
  pointer-events: none !important;
}

/* Nav Items */
.nav-item-wrapper {
  position: relative !important;
  z-index: 10 !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  flex-shrink: 0 !important;
}

.nav-item-container {
  display: flex !important;
  justify-content: center !important;
  width: 100% !important;
}

.nav-droplet-item {
  position: relative !important;
  display: flex !important;
  justify-content: center !important;
  align-items: center !important;
  padding: 0.75rem 1rem !important;
  border-radius: 10px !important;
  text-decoration: none !important;
  font-size: 0.85rem !important;
  font-weight: 500 !important;
  color: rgba(255, 255, 255, 0.7) !important;
  transition: all 0.15s ease !important;
  overflow: visible !important;
  white-space: nowrap !important;
  text-align: center !important;
  z-index: 2 !important;
  width: 100% !important;
}

.nav-droplet-item.active {
  color: white !important;
  font-weight: 600 !important;
}

.nav-droplet-item:hover {
  color: rgba(255, 255, 255, 0.9) !important;
}

.nav-item-text {
  position: relative !important;
  z-index: 10 !important;
  white-space: nowrap !important;
  overflow: visible !important;
  display: inline-block !important;
  text-align: center !important;
  transition: all 0.15s ease !important;
}

/* Auth Section */
.nav-auth-section {
  display: flex !important;
  align-items: center !important;
  flex-shrink: 0 !important;
  margin-left: auto !important;
  transition: all 0.3s ease !important;
}

.btn-logout {
  padding: 0.75rem 1.25rem !important;
  border-radius: 12px !important;
  border: 1px solid rgba(255, 255, 255, 0.2) !important;
  background: linear-gradient(135deg, 
    rgba(99, 102, 241, 0.25) 0%, 
    rgba(139, 92, 246, 0.15) 100%) !important;
  backdrop-filter: blur(10px) !important;
  color: white !important;
  font-size: 0.85rem !important;
  font-weight: 600 !important;
  cursor: pointer !important;
  transition: all 0.15s ease !important;
  white-space: nowrap !important;
}

.btn-logout:hover {
  border-color: rgba(99, 102, 241, 0.6) !important;
  box-shadow: 0 8px 25px rgba(99, 102, 241, 0.4) !important;
}

.nav-auth-link {
  padding: 0.75rem 1.25rem !important;
  border-radius: 12px !important;
  text-decoration: none !important;
  font-size: 0.85rem !important;
  font-weight: 500 !important;
  color: rgba(255, 255, 255, 0.7) !important;
  transition: all 0.15s ease !important;
  border: 1px solid transparent !important;
  white-space: nowrap !important;
}

.nav-auth-link:hover,
.nav-auth-link.active {
  color: white !important;
  background: rgba(255, 255, 255, 0.1) !important;
  border: 1px solid rgba(255, 255, 255, 0.2) !important;
}

/* Responsive Design */
@media (max-width: 1200px) {
  .nav-droplet-item {
    padding: 0.75rem 0.8rem !important;
    font-size: 0.8rem !important;
  }
  
  .nav-brand {
    font-size: 1.1rem !important;
    margin-right: 1.5rem !important;
  }
  
  .nav-droplet-inner {
    min-width: 450px !important;
  }
}

@media (max-width: 1024px) {
  .navbar-container {
    padding: 16px 5% 0 5% !important;
  }
  
  .main-content.with-navbar {
    width: 90% !important;
  }
  
  .nav-enhanced {
    padding: 1rem 1rem 1rem 3.5rem !important;
  }
  
  .nav-droplet-container {
    gap: 1rem !important;
  }
  
  .nav-droplet-inner {
    min-width: 400px !important;
  }
}

@media (max-width: 900px) {
  .nav-enhanced {
    flex-direction: column !important;
    gap: 1rem !important;
    padding: 1.5rem !important;
  }
  
  .nav-enhanced.collapsed {
    padding: 0.5rem !important;
    flex-direction: row !important;
    justify-content: flex-start !important;
    width: 60px !important;
  }
  
  .nav-droplet-inner {
    flex-wrap: wrap !important;
    justify-content: center !important;
    gap: 0.5rem !important;
    min-height: auto !important;
    min-width: auto !important;
  }
  
  .nav-blob {
    display: none !important;
  }
  
  .nav-brand {
    margin-right: 0 !important;
    margin-bottom: 0.5rem !important;
  }
  
  .nav-collapse-blob {
    display: none !important;
  }
}

@media (max-width: 768px) {
  .navbar-container {
    padding: 12px 5% 0 5% !important;
  }
  
  .main-content.with-navbar {
    width: 95% !important;
  }
  
  .nav-droplet-item {
    padding: 0.6rem 0.8rem !important;
    font-size: 0.75rem !important;
  }
  
  .nav-enhanced {
    padding: 1rem !important;
  }
  
  .nav-droplet-inner {
    min-width: 300px !important;
  }
}

@media (max-width: 640px) {
  .nav-droplet-inner {
    min-width: 250px !important;
    gap: 0.25rem !important;
  }
  
  .nav-droplet-item {
    padding: 0.5rem 0.6rem !important;
    font-size: 0.7rem !important;
  }
  
  .nav-brand img {
    height: 32px !important;
  }
}

/* Smooth transitions for all interactive elements */
* {
  box-sizing: border-box;
}

body {
  margin: 0;
  padding: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen',
    'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue',
    sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
  min-height: 100vh;
}
`

// Inject styles
const styleSheet = document.createElement('style')
styleSheet.innerText = enhancedNavStyles
document.head.appendChild(styleSheet)