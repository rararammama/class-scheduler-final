import React, { useState, useEffect, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAppState } from '../state/AppState';
import './Login.css';

const Login = () => {
  const [credentials, setCredentials] = useState({
    username: '',
    password: ''
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [showError, setShowError] = useState(false);
  
  const { state, actions } = useAppState();
  const navigate = useNavigate();
  const location = useLocation();
  
  const particlesRef = useRef(null);
  const connectionsRef = useRef([]);
  const orbsRef = useRef([]);
  const wavesRef = useRef([]);

  // Redirect if already logged in
  useEffect(() => {
    if (state.token) {
      const from = location.state?.from?.pathname || '/dashboard';
      navigate(from, { replace: true });
    }
  }, [state.token, navigate, location]);

  // Quantum particle animation
  useEffect(() => {
    if (!particlesRef.current) return;

    const createParticle = () => {
      const particle = document.createElement('div');
      particle.className = 'quantum-particle';
      
      const size = Math.random() * 4 + 2;
      const posX = Math.random() * 100;
      const posY = Math.random() * 100;
      
      particle.style.width = `${size}px`;
      particle.style.height = `${size}px`;
      particle.style.left = `${posX}%`;
      particle.style.top = `${posY}%`;
      
      particlesRef.current.appendChild(particle);
      
      // Animate particle
      const animation = particle.animate(
        [
          { opacity: 0, transform: 'scale(0)' },
          { opacity: 1, transform: 'scale(1)' },
          { opacity: 0, transform: 'scale(0)' }
        ],
        {
          duration: Math.random() * 3000 + 2000,
          easing: 'cubic-bezier(0.4, 0, 0.2, 1)'
        }
      );
      
      animation.onfinish = () => {
        particle.remove();
      };
      
      return particle;
    };

    // Create initial particles
    for (let i = 0; i < 15; i++) {
      setTimeout(() => createParticle(), i * 200);
    }

    const particleInterval = setInterval(() => {
      if (Math.random() > 0.7) {
        createParticle();
      }
    }, 500);

    return () => {
      clearInterval(particleInterval);
    };
  }, []);

  // Particle connections animation
  useEffect(() => {
    const createConnection = (particles) => {
      if (particles.length < 2) return;

      const particle1 = particles[Math.floor(Math.random() * particles.length)];
      const particle2 = particles[Math.floor(Math.random() * particles.length)];
      
      if (particle1 === particle2) return;

      const rect1 = particle1.getBoundingClientRect();
      const rect2 = particle2.getBoundingClientRect();
      
      const distance = Math.sqrt(
        Math.pow(rect2.left - rect1.left, 2) + 
        Math.pow(rect2.top - rect1.top, 2)
      );
      
      if (distance > 200) return;

      const connection = document.createElement('div');
      connection.className = 'particle-connection';
      
      const angle = Math.atan2(rect2.top - rect1.top, rect2.left - rect1.left);
      const length = distance;
      
      connection.style.width = `${length}px`;
      connection.style.left = `${rect1.left + rect1.width / 2}px`;
      connection.style.top = `${rect1.top + rect1.height / 2}px`;
      connection.style.transform = `rotate(${angle}rad)`;
      
      document.querySelector('.quantum-field').appendChild(connection);
      connectionsRef.current.push(connection);
      
      // Animate connection
      connection.animate(
        [
          { opacity: 0, transform: `rotate(${angle}rad) scaleX(0)` },
          { opacity: 0.6, transform: `rotate(${angle}rad) scaleX(1)` },
          { opacity: 0, transform: `rotate(${angle}rad) scaleX(0)` }
        ],
        {
          duration: 1500,
          easing: 'ease-out'
        }
      ).onfinish = () => {
        connection.remove();
        connectionsRef.current = connectionsRef.current.filter(conn => conn !== connection);
      };
    };

    const connectionInterval = setInterval(() => {
      const particles = document.querySelectorAll('.quantum-particle');
      if (particles.length >= 2) {
        createConnection(Array.from(particles));
      }
    }, 800);

    return () => {
      clearInterval(connectionInterval);
    };
  }, []);

  // Orb animation
  useEffect(() => {
    const createOrb = () => {
      const orb = document.createElement('div');
      orb.className = 'quantum-orb';
      
      const size = Math.random() * 100 + 50;
      const posX = Math.random() * 100;
      const posY = Math.random() * 100;
      
      orb.style.width = `${size}px`;
      orb.style.height = `${size}px`;
      orb.style.left = `${posX}%`;
      orb.style.top = `${posY}%`;
      
      document.querySelector('.quantum-field').appendChild(orb);
      orbsRef.current.push(orb);
      
      // Gentle floating animation
      orb.animate(
        [
          { transform: 'translate(0, 0)' },
          { transform: `translate(${Math.random() * 20 - 10}px, ${Math.random() * 20 - 10}px)` },
          { transform: 'translate(0, 0)' }
        ],
        {
          duration: Math.random() * 20000 + 10000,
          iterations: Infinity,
          easing: 'ease-in-out'
        }
      );
    };

    // Create initial orbs
    for (let i = 0; i < 3; i++) {
      createOrb();
    }
  }, []);

  // Energy waves animation
  useEffect(() => {
    const createWave = () => {
      const wave = document.createElement('div');
      wave.className = 'energy-wave';
      
      const size = Math.random() * 200 + 100;
      const posX = Math.random() * 100;
      const posY = Math.random() * 100;
      
      wave.style.width = `${size}px`;
      wave.style.height = `${size}px`;
      wave.style.left = `${posX}%`;
      wave.style.top = `${posY}%`;
      
      document.querySelector('.quantum-field').appendChild(wave);
      wavesRef.current.push(wave);
      
      // Wave expansion animation
      wave.animate(
        [
          { opacity: 0.3, transform: 'scale(0)' },
          { opacity: 0, transform: 'scale(3)' }
        ],
        {
          duration: Math.random() * 4000 + 2000,
          easing: 'ease-out'
        }
      ).onfinish = () => {
        wave.remove();
        wavesRef.current = wavesRef.current.filter(w => w !== wave);
      };
    };

    const waveInterval = setInterval(() => {
      if (Math.random() > 0.5) {
        createWave();
      }
    }, 3000);

    return () => {
      clearInterval(waveInterval);
    };
  }, []);

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setCredentials(prev => ({
      ...prev,
      [name]: value
    }));
    
    // Clear error when user starts typing
    if (error) {
      setError('');
      setShowError(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!credentials.username || !credentials.password) {
      setError('Please enter both username and password');
      setShowError(true);
      return;
    }

    setLoading(true);
    setError('');

    try {
      // Simulate API call - replace with your actual authentication
      const response = await mockLoginAPI(credentials);
      
      if (response.success) {
        // Store token in global state
        actions.login(response.token);
        
        // Set session storage flag for welcome screen
        sessionStorage.setItem('showDashboardWelcome', 'true');
        
        // Redirect to dashboard
        navigate('/dashboard', { replace: true });
      } else {
        throw new Error(response.message || 'Login failed');
      }
    } catch (err) {
      setError(err.message || 'An error occurred during login');
      setShowError(true);
    } finally {
      setLoading(false);
    }
  };

  // Mock login API - replace with your actual authentication
  const mockLoginAPI = async (creds) => {
    // Simulate API delay
    await new Promise(resolve => setTimeout(resolve, 1500));
    
    // Mock authentication - replace with real validation
    if (creds.username === 'admin' && creds.password === 'password') {
      return {
        success: true,
        token: 'mock-jwt-token-' + Date.now(),
        user: { username: 'admin', role: 'administrator' }
      };
    } else {
      return {
        success: false,
        message: 'Invalid username or password'
      };
    }
  };

  return (
    <div className="login-container">
      {/* Animated Background Elements */}
      <div className="login-background">
        <div className="bg-glow bg-glow-1"></div>
        <div className="bg-glow bg-glow-2"></div>
        <div className="bg-glow bg-glow-3"></div>
      </div>
      
      {/* Quantum Field Animation */}
      <div 
        ref={particlesRef}
        className="quantum-field"
      ></div>
      
      {/* Login Content */}
      <div className="login-content">
        <div className="login-form-panel">
          <div className={`login-card ${showError ? 'error-flash' : ''}`}>
            <h1 className="login-title">
              Class Scheduling System
            </h1>
            
            <p className="subtitle">
              Enter your credentials to access the scheduling system
            </p>

            <form className="login-form" onSubmit={handleSubmit}>
              <div className="form-group">
                <label className="input-label">Username</label>
                <input
                  type="text"
                  name="username"
                  className="input-field"
                  placeholder="Enter your username"
                  value={credentials.username}
                  onChange={handleInputChange}
                  disabled={loading}
                  autoComplete="username"
                />
              </div>

              <div className="form-group">
                <label className="input-label">Password</label>
                <input
                  type="password"
                  name="password"
                  className="input-field"
                  placeholder="Enter your password"
                  value={credentials.password}
                  onChange={handleInputChange}
                  disabled={loading}
                  autoComplete="current-password"
                />
              </div>

              {error && (
                <div className="error-message">
                  {error}
                </div>
              )}

              <button 
                type="submit" 
                className="login-button"
                disabled={loading}
              >
                {loading ? (
                  <div className="button-loading">
                    <div className="spinner"></div>
                    <span>Authenticating...</span>
                  </div>
                ) : (
                  'Sign In'
                )}
              </button>
            </form>

          </div>
        </div>
      </div>
    </div>
  );
};

export default Login;