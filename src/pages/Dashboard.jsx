import React, { useEffect, useState } from 'react'
import apiClient from '../utils/apiClient'

function Dashboard() {
  const [dashboardData, setDashboardData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [activeView, setActiveView] = useState('overview')
  const [showWelcome, setShowWelcome] = useState(false)

  useEffect(() => {
    // Debug: Check if welcome flag exists
    const welcomeFlag = sessionStorage.getItem('showDashboardWelcome')
    console.log('Dashboard mounted - welcome flag:', welcomeFlag)
    
    if (welcomeFlag === 'true') {
      console.log('Showing welcome screen')
      setShowWelcome(true)
      
      // Clear the flag immediately
      sessionStorage.removeItem('showDashboardWelcome')
      
      // Show welcome for 3 seconds, then load dashboard
      const timer = setTimeout(() => {
        console.log('Transitioning to dashboard')
        setShowWelcome(false)
        loadDashboardData()
      }, 7000)
      
      return () => clearTimeout(timer)
    } else {
      console.log('Loading dashboard directly')
      loadDashboardData()
    }
  }, [])

  const loadDashboardData = async () => {
    console.log('Loading dashboard data...')
    try {
      const response = await apiClient.getComprehensiveDashboard()
      if (response.ok) {
        setDashboardData(response.data)
      } else {
        console.error('Failed to load dashboard:', response.error)
      }
    } catch (error) {
      console.error('Dashboard loading error:', error)
    } finally {
      setLoading(false)
    }
  }

  const quickActions = [
    { 
      label: 'Add Academic Year', 
      path: '/entries', 
      icon: '📅',
      description: 'Create new academic year'
    },
    { 
      label: 'Open Scheduler', 
      path: '/scheduler', 
      icon: '⚡',
      description: 'Start scheduling classes'
    },
    { 
      label: 'Export Master Schedule', 
      path: '/exports', 
      icon: '📤',
      description: 'Generate PDF reports'
    },
    { 
      label: 'Manage Teachers', 
      path: '/teachers', 
      icon: '👨‍🏫',
      description: 'View and edit teachers'
    },
    { 
      label: 'View Sections', 
      path: '/sections', 
      icon: '🏫',
      description: 'Manage class sections'
    },
    { 
      label: 'Auto Schedule', 
      path: '/auto-schedule', 
      icon: '🤖',
      description: 'Generate schedules automatically'
    }
  ]

  // Show welcome screen
  if (showWelcome) {
    return (
      <div className="welcome-screen">
        <div className="welcome-content">
          <h1 className="welcome-title">Welcome Admin</h1>
          {dashboardData?.overview?.active_academic_year && (
            <p className="welcome-subtitle">
              Academic Year: {
                (() => {
                  const name = dashboardData.overview.active_academic_year.name || "";
                  const [start, end] = name.split(" to ");
                  const startYear = start?.slice(0, 4);
                  const endYear = end?.slice(0, 4);
                  return endYear ? `${startYear} - ${endYear}` : startYear;
                })()
              }
            </p>
          )}
          <div className="welcome-loader">
            <div className="welcome-spinner"></div>
            <span className="welcome-loading-text">Loading Dashboard...</span>
          </div>
        </div>
      </div>
    )
  }

  // Show loading skeleton if still loading
  if (loading && !dashboardData) {
    return <DashboardSkeleton />
  }

  const { overview, actions, breakdowns, system_status } = dashboardData || {}

  return (
    <div className="dashboard-container">
      {/* Header */}
      <div className="flex-between mb-6">
        <div>
          <h1>Dashboard</h1>
          {overview?.active_academic_year && (
            <p className="caption" style={{ 
              fontFamily: "'Inter', 'SF Pro Display', system-ui, -apple-system, sans-serif",
              fontSize: "20px",
              fontWeight: "600",
              marginTop: "0"
            }}>
              Academic Year: {
                  (() => {
                    const name = overview?.active_academic_year?.name || "";
                    const [start, end] = name.split(" to ");
                    const startYear = start?.slice(0, 4);
                    const endYear = end?.slice(0, 4);
                    return endYear ? `${startYear} - ${endYear}` : startYear;
                  })()
                }
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <a href="../Master">
            <button className="btn btn-primary">
              Export Master Schedule
            </button>
          </a>
          <button 
            className="btn btn-secondary"
            onClick={loadDashboardData}
            disabled={loading}
          >
            {loading ? 'Refreshing...' : 'Refresh'}
          </button>
        </div>
      </div>

      {/* View Toggle */}
      <div className="card mb-4">
        <div className="flex gap-4">
          {['overview', 'actions', 'analytics'].map(view => (
            <button
              key={view}
              className={`btn small ${activeView === view ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setActiveView(view)}
            >
              {view.charAt(0).toUpperCase() + view.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {/* Main Content based on active view */}
      {activeView === 'overview' && (
        <OverviewView 
          overview={overview} 
          breakdowns={breakdowns}
          loading={loading}
        />
      )}

      {activeView === 'actions' && (
        <ActionsView 
          actions={actions}
          loading={loading}
        />
      )}

      {activeView === 'analytics' && (
        <AnalyticsView 
          breakdowns={breakdowns}
          overview={overview}
          loading={loading}
        />
      )}

      {/* Quick Actions - Always visible */}
      <div className="card mt-6">
        <h3>Quick Actions</h3>
        <div className="grid-3">
          {quickActions.map((action, index) => (
            <a 
              key={index} 
              href={action.path} 
              className="quick-action-card"
            >
              <div className="quick-action-icon">{action.icon}</div>
              <div className="quick-action-content">
                <div className="quick-action-title">{action.label}</div>
                <div className="quick-action-desc">{action.description}</div>
              </div>
            </a>
          ))}
        </div>
      </div>
    </div>
  )
}

// Sub-components for different views
function OverviewView({ overview, breakdowns, loading }) {
  if (loading && !overview) return <OverviewSkeleton />
  
  return (
    <div>
      {/* Enhanced Stats Grid */}
      <div className="grid-4 mb-6">
        <StatCard
          title="Total Sections"
          value={overview?.total_sections}
          subtitle={`${overview?.scheduled_sections} scheduled`}
          icon="🏫"
          color="var(--neon-primary)"
          trend={breakdowns?.by_level ? calculateCoverageTrend(breakdowns.by_level) : null}
        />
        <StatCard
          title="Coverage"
          value={overview?.coverage_percentage ? `${overview.coverage_percentage}%` : 'N/A'}
          subtitle={`${overview?.unscheduled_sections} remaining`}
          icon="📊"
          color="var(--neon-success)"
        />
        <StatCard
          title="Total Teachers"
          value={overview?.total_teachers}
          subtitle={`${breakdowns?.teacher_load_distribution ? getHighLoadTeachers(breakdowns.teacher_load_distribution) : 0} near capacity`}
          icon="👨‍🏫"
          color="var(--neon-warning)"
        />
        <StatCard
          title="Classes Scheduled"
          value={overview?.total_classes}
          subtitle={`${breakdowns?.by_day ? getBusiestDay(breakdowns.by_day) : 'N/A'} busiest`}
          icon="📚"
          color="var(--neon-cyan)"
        />
      </div>

      {/* Level Breakdown */}
      <div className="grid-2 gap-4">
        <div className="card">
          <h3>Coverage by Level</h3>
          <LevelBreakdown breakdown={breakdowns?.by_level} />
        </div>
        
        <div className="card">
          <h3>Recent Activity</h3>
          <RecentActivity />
        </div>
      </div>
    </div>
  )
}

function ActionsView({ actions, loading }) {
  if (loading && !actions) return <ActionsSkeleton />
  
  const hasCriticalActions = actions?.critical?.length > 0
  const hasWarningActions = actions?.warning?.length > 0
  const hasInfoActions = actions?.info?.length > 0

  if (!hasCriticalActions && !hasWarningActions && !hasInfoActions) {
    return (
      <div className="card text-center p-8">
        <div style={{fontSize: '48px', marginBottom: '16px'}}>🎉</div>
        <h3>All Caught Up!</h3>
        <p className="caption">No action items requiring attention.</p>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {/* Critical Actions */}
      {hasCriticalActions && (
        <div className="card border-l-4 border-l-red-500">
          <h3 className="text-error">🚨 Critical Issues</h3>
          <div className="space-y-3">
            {actions.critical.map((action, index) => (
              <ActionItem key={index} action={action} severity="critical" />
            ))}
          </div>
        </div>
      )}

      {/* Warning Actions */}
      {hasWarningActions && (
        <div className="card border-l-4 border-l-yellow-500">
          <h3 className="text-warning">⚠️ Warnings</h3>
          <div className="space-y-3">
            {actions.warning.map((action, index) => (
              <ActionItem key={index} action={action} severity="warning" />
            ))}
          </div>
        </div>
      )}

      {/* Info Actions */}
      {hasInfoActions && (
        <div className="card">
          <h3>📝 Recent Activity</h3>
          <div className="space-y-3">
            {actions.info.map((action, index) => (
              <ActionItem key={index} action={action} severity="info" />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function AnalyticsView({ breakdowns, overview, loading }) {
  if (loading && !breakdowns) return <AnalyticsSkeleton />
  
  return (
    <div className="space-y-6">
      {/* Smart Insights Row */}
      <div className="grid-3 gap-4">
        <PredictiveInsights 
          breakdowns={breakdowns} 
          overview={overview} 
        />
        <TeacherWorkloadIntelligence 
          distribution={breakdowns?.teacher_load_distribution} 
        />
        <SmartProgressTracker 
          overview={overview} 
          breakdowns={breakdowns} 
        />
      </div>

      {/* Enhanced Analytics Row */}
      <div className="grid-2 gap-4">
        <EnhancedCoverageAnalytics 
          overview={overview} 
          breakdowns={breakdowns} 
        />
        <EnhancedDayDistribution 
          data={breakdowns?.by_day} 
        />
      </div>

      {/* Existing components */}
      <div className="grid-2 gap-4">
        <div className="card">
          <h3>System Status</h3>
          <SystemStatus />
        </div>
        <div className="card">
          <h3>Coverage Details</h3>
          <CoverageDetails overview={overview} />
        </div>
      </div>
    </div>
  )
}

// Smart Analytics Components
function PredictiveInsights({ breakdowns, overview }) {
  const getSchedulingPredictions = () => {
    const unscheduled = overview?.unscheduled_sections || 0;
    const scheduledPerDay = Object.values(breakdowns?.by_day || {});
    const avgDailyCapacity = scheduledPerDay.length ? 
      scheduledPerDay.reduce((sum, count) => sum + count, 0) / scheduledPerDay.length : 0;
    
    const estimatedDays = avgDailyCapacity ? Math.ceil(unscheduled / avgDailyCapacity) : 'N/A';
    
    return {
      estimatedCompletion: estimatedDays,
      recommendedFocus: getRecommendedFocusDay(breakdowns?.by_day),
      capacityUtilization: calculateCapacityUtilization(breakdowns?.by_day)
    };
  };

  const predictions = getSchedulingPredictions();

  return (
    <div className="card">
      <h3>🔮 Scheduling Predictions</h3>
      <div className="space-y-3">
        <div className="prediction-item">
          <span>Estimated Completion:</span>
          <span>{predictions.estimatedCompletion} days</span>
        </div>
        <div className="prediction-item">
          <span>Recommended Focus:</span>
          <span className="text-accent">{predictions.recommendedFocus}</span>
        </div>
        <div className="prediction-item">
          <span>Capacity Utilization:</span>
          <span className={`text-${predictions.capacityUtilization > 80 ? 'success' : 'warning'}`}>
            {predictions.capacityUtilization}%
          </span>
        </div>
      </div>
    </div>
  );
}

function TeacherWorkloadIntelligence({ distribution }) {
  const analyzeWorkload = () => {
    if (!distribution) return null;
    
    const totalTeachers = Object.values(distribution).reduce((sum, count) => sum + count, 0);
    const overloaded = (distribution['31-40'] || 0) + (distribution['41+'] || 0);
    const optimal = distribution['21-30'] || 0;
    const underutilized = (distribution['1-10'] || 0) + (distribution['11-20'] || 0);
    
    return {
      overloadedPercent: ((overloaded / totalTeachers) * 100).toFixed(1),
      optimalPercent: ((optimal / totalTeachers) * 100).toFixed(1),
      underutilizedPercent: ((underutilized / totalTeachers) * 100).toFixed(1),
      recommendations: generateWorkloadRecommendations(overloaded, underutilized)
    };
  };

  const workload = analyzeWorkload();

  if (!workload) return null;

  return (
    <div className="card">
      <h3>👨‍🏫 Workload Optimization</h3>
      <div className="space-y-4">
        <div className="workload-distribution">
          <div className="workload-bar">
            <div 
              className="workload-segment underutilized" 
              style={{ width: `${workload.underutilizedPercent}%` }}
              title={`${workload.underutilizedPercent}% Underutilized`}
            ></div>
            <div 
              className="workload-segment optimal" 
              style={{ width: `${workload.optimalPercent}%` }}
              title={`${workload.optimalPercent}% Optimal`}
            ></div>
            <div 
              className="workload-segment overloaded" 
              style={{ width: `${workload.overloadedPercent}%` }}
              title={`${workload.overloadedPercent}% Overloaded`}
            ></div>
          </div>
        </div>
        
        <div className="workload-recommendations">
          <h4>Recommendations:</h4>
          <ul className="recommendation-list">
            {workload.recommendations.map((rec, index) => (
              <li key={index}>{rec}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function SmartProgressTracker({ overview, breakdowns }) {
  const calculateProgressMetrics = () => {
    const total = overview?.total_sections || 1;
    const scheduled = overview?.scheduled_sections || 0;
    const progress = (scheduled / total) * 100;
    
    const dailyProgress = calculateDailyProgressRate();
    const estimatedFinish = dailyProgress > 0 ? Math.ceil((100 - progress) / dailyProgress) : 'N/A';
    
    return {
      progress,
      dailyProgress,
      estimatedFinish,
      paceStatus: progress > 70 ? 'ahead' : progress > 40 ? 'on-track' : 'behind'
    };
  };

  const metrics = calculateProgressMetrics();

  return (
    <div className="card">
      <h3>🚀 Progress Intelligence</h3>
      <div className="progress-metrics">
        <div className="progress-circle">
          <div 
            className="progress-ring"
            style={{ 
              background: `conic-gradient(
                var(--neon-success) ${metrics.progress * 3.6}deg,
                rgba(255,255,255,0.1) 0deg
              )` 
            }}
          >
            <div className="progress-inner">
              <span className="progress-value">{metrics.progress.toFixed(1)}%</span>
            </div>
          </div>
        </div>
        
        <div className="progress-details">
          <div className="progress-item">
            <span>Daily Progress:</span>
            <span>{metrics.dailyProgress.toFixed(1)}%</span>
          </div>
          <div className="progress-item">
            <span>Estimated Finish:</span>
            <span>{metrics.estimatedFinish} days</span>
          </div>
          <div className="progress-item">
            <span>Pace:</span>
            <span className={`text-${metrics.paceStatus === 'ahead' ? 'success' : metrics.paceStatus === 'on-track' ? 'warning' : 'error'}`}>
              {metrics.paceStatus.replace('-', ' ')}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

function EnhancedCoverageAnalytics({ overview, breakdowns }) {
  const calculateTrends = () => {
    const levels = Object.entries(breakdowns?.by_level || {});
    const avgCoverage = levels.reduce((sum, [_, data]) => sum + data.coverage, 0) / levels.length;
    const bestLevel = levels.reduce((best, current) => 
      current[1].coverage > best[1].coverage ? current : best
    );
    const worstLevel = levels.reduce((worst, current) => 
      current[1].coverage < worst[1].coverage ? current : worst
    );
    
    return { avgCoverage, bestLevel, worstLevel };
  };

  const trends = calculateTrends();

  return (
    <div className="card">
      <h3>📈 Coverage Intelligence</h3>
      <div className="space-y-3">
        <div className="intelligence-item">
          <span>Average Coverage:</span>
          <span className={`text-${trends.avgCoverage > 80 ? 'success' : trends.avgCoverage > 60 ? 'warning' : 'error'}`}>
            {trends.avgCoverage.toFixed(1)}%
          </span>
        </div>
        <div className="intelligence-item">
          <span>Best Performing:</span>
          <span className="text-success">
            {trends.bestLevel[0]} ({trends.bestLevel[1].coverage}%)
          </span>
        </div>
        <div className="intelligence-item">
          <span>Needs Attention:</span>
          <span className="text-warning">
            {trends.worstLevel[0]} ({trends.worstLevel[1].coverage}%)
          </span>
        </div>
      </div>
    </div>
  );
}

function EnhancedDayDistribution({ data }) {
  const getDistributionInsights = () => {
    if (!data) return null;
    
    const entries = Object.entries(data);
    const total = Object.values(data).reduce((sum, count) => sum + count, 0);
    const average = total / entries.length;
    const deviation = entries.map(([_, count]) => Math.abs(count - average));
    const balanceScore = 100 - (Math.max(...deviation) / average * 100);
    
    return {
      mostScheduledDay: entries.reduce((a, b) => a[1] > b[1] ? a : b)[0],
      leastScheduledDay: entries.reduce((a, b) => a[1] < b[1] ? a : b)[0],
      balanceScore: Math.max(0, balanceScore).toFixed(1),
      recommendations: generateSchedulingRecommendations(data)
    };
  };

  const insights = getDistributionInsights();

  return (
    <div className="card">
      <h3>📅 Distribution Intelligence</h3>
      <div className="space-y-4">
        <div className="distribution-insights">
          <div className="insight-item">
            <span>Peak Day:</span>
            <span className="text-warning">{insights?.mostScheduledDay}</span>
          </div>
          <div className="insight-item">
            <span>Lightest Day:</span>
            <span className="text-success">{insights?.leastScheduledDay}</span>
          </div>
          <div className="insight-item">
            <span>Balance Score:</span>
            <span className={`text-${insights?.balanceScore > 80 ? 'success' : insights?.balanceScore > 60 ? 'warning' : 'error'}`}>
              {insights?.balanceScore}%
            </span>
          </div>
        </div>
        
        <DayDistributionChart data={data} />
      </div>
    </div>
  );
}

// Existing components
function RecentActivity() {
  const [activities, setActivities] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    loadRecentActivity()
  }, [])

  const loadRecentActivity = async () => {
    try {
      const response = await apiClient.getNotifications({ limit: 5 })
      if (response.ok) {
        setActivities(response.data)
      }
    } catch (error) {
      console.error('Failed to load recent activity:', error)
    } finally {
      setLoading(false)
    }
  }

  if (loading) return <div className="skeleton" style={{height: '100px'}}></div>

  return (
    <div className="space-y-3">
      {activities.slice(0, 5).map((activity, index) => (
        <div key={index} className="activity-item">
          <div className="activity-message">{activity.message}</div>
          <div className="activity-time caption">
            {new Date(activity.created_at).toLocaleDateString()}
          </div>
        </div>
      ))}
      {activities.length === 0 && (
        <div className="text-center caption">No recent activity</div>
      )}
    </div>
  )
}

function DayDistributionChart({ data }) {
  if (!data) return <div className="caption">No data available</div>
  
  const maxValue = Math.max(...Object.values(data))
  
  return (
    <div className="space-y-2">
      {Object.entries(data).map(([day, count]) => (
        <div key={day} className="chart-row">
          <div className="chart-label">{day.slice(0, 3)}</div>
          <div className="chart-bar">
            <div 
              className="chart-bar-fill"
              style={{ width: `${(count / maxValue) * 100}%` }}
            ></div>
          </div>
          <div className="chart-value">{count}</div>
        </div>
      ))}
    </div>
  )
}

function SystemStatus() {
  return (
    <div className="space-y-2">
      <div className="status-item">
        <span className="status-dot online"></span>
        <span>Database</span>
        <span className="status-text online">Connected</span>
      </div>
      <div className="status-item">
        <span className="status-dot online"></span>
        <span>API</span>
        <span className="status-text online">Operational</span>
      </div>
      <div className="status-item">
        <span className="status-dot online"></span>
        <span>Authentication</span>
        <span className="status-text online">Active</span>
      </div>
    </div>
  )
}

function CoverageDetails({ overview }) {
  if (!overview) return <div className="caption">No data available</div>
  
  return (
    <div className="space-y-3">
      <div className="coverage-item">
        <span>Total Sections:</span>
        <span>{overview.total_sections}</span>
      </div>
      <div className="coverage-item">
        <span>Scheduled:</span>
        <span className="text-success">{overview.scheduled_sections}</span>
      </div>
      <div className="coverage-item">
        <span>Unscheduled:</span>
        <span className="text-warning">{overview.unscheduled_sections}</span>
      </div>
      <div className="coverage-item">
        <span>Coverage:</span>
        <span className="text-accent">{overview.coverage_percentage}%</span>
      </div>
    </div>
  )
}

// Helper Components
function StatCard({ title, value, subtitle, icon, color, trend }) {
  return (
    <div className="card text-center stat-card">
      <div className="stat-icon" style={{ color }}>{icon}</div>
      <div className="stat-value">{value || 0}</div>
      <div className="stat-title">{title}</div>
      {subtitle && <div className="stat-subtitle">{subtitle}</div>}
      {trend && <div className={`stat-trend ${trend.direction}`}>{trend.value}</div>}
    </div>
  )
}

function ActionItem({ action, severity }) {
  const severityIcons = {
    critical: '🚨',
    warning: '⚠️',
    info: '📝'
  }

  return (
    <div className={`action-item action-item-${severity}`}>
      <div className="action-header">
        <span className="action-icon">{severityIcons[severity]}</span>
        <div className="action-title">
          {action.title} <span className="action-count">({action.count})</span>
        </div>
        {action.action_url && (
          <a href={action.action_url} className="btn small ml-auto">
            View
          </a>
        )}
      </div>
      
      {action.items && action.items.length > 0 && (
        <div className="action-items">
          {action.items.slice(0, 3).map((item, index) => (
            <div key={index} className="action-item-detail">
              {item.name || item.title}
            </div>
          ))}
          {action.items.length > 3 && (
            <div className="action-more">
              +{action.items.length - 3} more...
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function LevelBreakdown({ breakdown }) {
  if (!breakdown) return <div className="caption">No data available</div>
  
  return (
    <div className="space-y-3">
      {Object.entries(breakdown).map(([level, data]) => (
        <div key={level} className="level-breakdown-item">
          <div className="flex-between">
            <span className="level-name">{level}</span>
            <span className="level-coverage">{data.coverage}%</span>
          </div>
          <div className="level-bar">
            <div 
              className="level-bar-fill"
              style={{ width: `${data.coverage}%` }}
            ></div>
          </div>
          <div className="level-stats caption">
            {data.scheduled}/{data.total} sections scheduled
          </div>
        </div>
      ))}
    </div>
  )
}

// Skeleton Loaders
function DashboardSkeleton() {
  return (
    <div className="dashboard-container">
      <div className="flex-between mb-6">
        <div className="skeleton" style={{height: '32px', width: '200px'}}></div>
        <div className="skeleton" style={{height: '40px', width: '180px'}}></div>
      </div>
      
      <div className="grid-4 mb-6">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="card">
            <div className="skeleton" style={{height: '60px'}}></div>
          </div>
        ))}
      </div>
      
      <div className="grid-2 gap-4">
        <div className="card">
          <div className="skeleton" style={{height: '200px'}}></div>
        </div>
        <div className="card">
          <div className="skeleton" style={{height: '200px'}}></div>
        </div>
      </div>
    </div>
  )
}

function OverviewSkeleton() {
  return <div className="skeleton" style={{height: '400px'}}></div>
}

function ActionsSkeleton() {
  return <div className="skeleton" style={{height: '300px'}}></div>
}

function AnalyticsSkeleton() {
  return <div className="skeleton" style={{height: '400px'}}></div>
}

// Utility functions
function calculateCoverageTrend(breakdown) {
  if (!breakdown) return null
  const totalCoverage = Object.values(breakdown).reduce((sum, level) => sum + level.coverage, 0)
  const averageCoverage = totalCoverage / Object.keys(breakdown).length
  return {
    value: `${Math.round(averageCoverage)}% avg`,
    direction: averageCoverage > 80 ? 'positive' : averageCoverage > 60 ? 'neutral' : 'negative'
  }
}

function getHighLoadTeachers(distribution) {
  if (!distribution) return 0
  return (distribution['31-40'] || 0) + (distribution['41+'] || 0)
}

function getBusiestDay(dayDistribution) {
  if (!dayDistribution) return 'N/A'
  const busiest = Object.entries(dayDistribution).reduce((a, b) => a[1] > b[1] ? a : b)
  return busiest[0].slice(0, 3)
}

// Smart Analytics Utility Functions
function getRecommendedFocusDay(dayDistribution) {
  if (!dayDistribution) return 'N/A';
  const minDay = Object.entries(dayDistribution).reduce((a, b) => a[1] < b[1] ? a : b)[0];
  return minDay;
}

function calculateCapacityUtilization(dayDistribution) {
  if (!dayDistribution) return 0;
  const values = Object.values(dayDistribution);
  const max = Math.max(...values);
  const avg = values.reduce((a, b) => a + b, 0) / values.length;
  return (avg / max * 100).toFixed(1);
}

function generateWorkloadRecommendations(overloaded, underutilized) {
  const recommendations = [];
  
  if (overloaded > 0) {
    recommendations.push(`Consider redistributing ${overloaded} overloaded teachers`);
  }
  
  if (underutilized > 0) {
    recommendations.push(`${underutilized} teachers available for additional assignments`);
  }
  
  if (overloaded === 0 && underutilized === 0) {
    recommendations.push('Workload distribution is well balanced');
  }
  
  return recommendations.slice(0, 3);
}

function calculateDailyProgressRate() {
  return 5.0;
}

function generateSchedulingRecommendations(data) {
  if (!data) return ['No data available'];
  
  const entries = Object.entries(data);
  const maxDay = entries.reduce((a, b) => a[1] > b[1] ? a : b);
  const minDay = entries.reduce((a, b) => a[1] < b[1] ? a : b);
  
  return [
    `Consider moving classes from ${maxDay[0]} to ${minDay[0]}`,
    'Balance distribution across all days'
  ];
}

export default Dashboard