import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  ArrowLeft,
  Bell,
  BookOpen,
  Building2,
  CalendarDays,
  ChevronDown,
  CircleAlert,
  ClipboardCheck,
  ClipboardList,
  CreditCard,
  GraduationCap,
  LayoutDashboard,
  LoaderCircle,
  LogOut,
  Menu,
  NotebookPen,
  Settings,
  ShieldCheck,
  Users,
  Wallet,
  X,
} from 'lucide-react';

import {
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
  useParams,
} from 'react-router-dom';

import { useAuth } from '../../hooks/useAuth';
import schoolService from '../../services/schoolService';

import logo from '../../assets/balora_logo.png';

import '../../pages/SchoolWorkspacePage/SchoolWorkspacePage.css';

const navigationItems = [
  {
    label: 'Overview',
    icon: LayoutDashboard,
    path: '',
    description: 'School dashboard',
  },
  {
    label: 'Students',
    icon: GraduationCap,
    path: 'students',
    description: 'Student records',
  },
  {
    label: 'Class Enrollment',
    icon: ClipboardList,
    path: 'enrollments',
    description: 'Student class enrollment',
  },
  {
    label: 'Parents',
    icon: Users,
    path: 'parents',
    description: 'Parent records',
  },
  {
    label: 'Staff',
    icon: Users,
    path: 'staff',
    description: 'Teachers and staff',
  },
  {
    label: 'Applications',
    icon: ClipboardCheck,
    path: 'applications',
    description: 'School applications',
  },
  {
    label: 'Academics',
    icon: BookOpen,
    path: 'academics',
    description: 'Classes and subjects',
  },
  {
    label: 'Assignments',
    icon: NotebookPen,
    path: 'assignments',
    description: 'Share assignments with students',
  },
  {
    label: 'Timetable',
    icon: CalendarDays,
    path: 'timetable/builder',
    description: 'School schedules',
  },
  {
    label: 'Calendar',
    icon: CalendarDays,
    path: 'calendar',
    description: 'Holidays, school events and instructional days',
  },
  {
    label: 'Attendance',
    icon: Activity,
    path: 'attendance',
    description: 'Attendance records',
  },
  {
    label: 'Finance',
    icon: Wallet,
    path: 'finance',
    description: 'Fees and payments',
  },
  {
    label: 'Subscriptions',
    icon: CreditCard,
    path: 'subscription',
    description: 'School subscription',
  },
  {
    label: 'Settings',
    icon: Settings,
    path: 'settings',
    description: 'School configuration',
  },
];

function getErrorMessage(error) {
  const data = error.response?.data;

  if (data?.detail) {
    return data.detail;
  }

  if (error.response?.status === 403) {
    return 'You do not have permission to access this school workspace.';
  }

  if (error.response?.status === 404) {
    return 'This school could not be found.';
  }

  return 'Unable to load this school workspace. Please try again.';
}

function StaffPortalLayout() {
  const { schoolId } = useParams();
  const navigate = useNavigate();
  const location = useLocation();

  const { user, logout } = useAuth();

  const [school, setSchool] = useState(null);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState('');

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const loadWorkspace = useCallback(async () => {
    try {
      setLoading(true);
      setPageError('');

      const response = await schoolService.getWorkspace(schoolId);

      setSchool(response);
    } catch (error) {
      setPageError(getErrorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [schoolId]);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  // Close the mobile sidebar whenever the user changes pages.
  useEffect(() => {
    setSidebarOpen(false);
    setAccountMenuOpen(false);
  }, [location.pathname]);

  const handleLogout = async () => {
    try {
      setLoggingOut(true);
      await logout();
    } finally {
      setLoggingOut(false);
    }
  };

  const displayName =
    user?.first_name ||
    user?.full_name ||
    user?.email?.split('@')[0] ||
    'Account';

  const currentPath = location.pathname.replace(/\/$/, '');

  const activeNavigationItem = navigationItems.find((item) => {
    if (!item.path) {
      return currentPath === `/schools/${schoolId}`;
    }

    if (item.path === 'timetable/builder') {
      return currentPath.startsWith(`/schools/${schoolId}/timetable`);
    }

    return currentPath === `/schools/${schoolId}/${item.path}`;
  });

  if (loading) {
    return (
      <div className="workspace-loading-page">
        <LoaderCircle size={32} className="workspace-spinner" />
        <p>Preparing your school workspace...</p>
      </div>
    );
  }

  if (pageError || !school) {
    return (
      <div className="workspace-error-page">
        <img
          src={school?.logo || logo}
          alt={school?.name || 'BaloraEdu'}
          onError={(event) => {
            event.currentTarget.onerror = null;
            event.currentTarget.src = logo;
          }}
        />

        <div className="workspace-error-content">
          <div className="workspace-error-icon">
            <CircleAlert size={30} />
          </div>

          <h1>Workspace unavailable</h1>

          <p>
            {pageError || 'We could not load this school workspace.'}
          </p>

          <div className="workspace-error-actions">
            <button type="button" onClick={loadWorkspace}>
              Try again
            </button>

            <button
              type="button"
              className="workspace-back-button"
              onClick={() => navigate('/schools')}
            >
              <ArrowLeft size={17} />
              Back to schools
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="workspace-page">
      {sidebarOpen && (
        <button
          type="button"
          className="workspace-sidebar-overlay"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`workspace-sidebar ${
          sidebarOpen ? 'workspace-sidebar-open' : ''
        }`}
      >
        <div className="workspace-brand">
          <img
            src={school.logo || logo}
            alt={school.name || 'BaloraEdu'}
            onError={(event) => {
              event.currentTarget.onerror = null;
              event.currentTarget.src = logo;
            }}
          />

          <button
            type="button"
            className="workspace-mobile-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={20} />
          </button>
        </div>

        <div className="workspace-school-identity">
          <div className="workspace-school-avatar">
            <Building2 size={23} />
          </div>

          <div className="workspace-school-identity-text">
            <strong>{school.name}</strong>
            <span>School workspace</span>
          </div>

          <ChevronDown size={16} />
        </div>

        <div className="workspace-nav-label">
          WORKSPACE
        </div>

        <nav className="workspace-navigation">
          {navigationItems.map((item) => {
            const Icon = item.icon;

            const destination = item.path
              ? `/schools/${schoolId}/${item.path}`
              : `/schools/${schoolId}`;

            const isActive = activeNavigationItem?.path === item.path;

            return (
              <NavLink
                to={destination}
                end
                key={item.path || 'overview'}
                className={`workspace-nav-item ${
                  isActive ? 'workspace-nav-active' : ''
                }`}
                title={item.description}
                onClick={() => setSidebarOpen(false)}
              >
                <Icon size={19} />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="workspace-sidebar-bottom">
          <div className="workspace-security-note">
            <ShieldCheck size={19} />

            <div>
              <strong>Secure workspace</strong>
              <span>Your school data is protected.</span>
            </div>
          </div>

          <button
            type="button"
            className="workspace-back-link"
            onClick={() => navigate('/schools')}
          >
            <ArrowLeft size={17} />
            All schools
          </button>
        </div>
      </aside>

      <div className="workspace-main-area">
        <header className="workspace-topbar">
          <div className="workspace-topbar-left">
            <button
              type="button"
              className="workspace-menu-button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={22} />
            </button>

            <div className="workspace-breadcrumb">
              <span>Schools</span>
              <span>/</span>
              <strong>{school.name}</strong>

              {activeNavigationItem?.label !== 'Overview' && (
                <>
                  <span>/</span>
                  <strong>{activeNavigationItem?.label}</strong>
                </>
              )}
            </div>
          </div>

          <div className="workspace-topbar-right">
            <button
              type="button"
              className="workspace-notification-button"
              aria-label="Notifications"
              title="Notifications"
            >
              <Bell size={19} />
            </button>

            <div className="workspace-account-wrapper">
              <button
                type="button"
                className="workspace-account-button"
                onClick={() =>
                  setAccountMenuOpen((previous) => !previous)
                }
                aria-expanded={accountMenuOpen}
              >
                <span className="workspace-account-avatar">
                  {displayName.charAt(0).toUpperCase()}
                </span>

                <span className="workspace-account-details">
                  <strong>{displayName}</strong>
                  <small>{user?.email}</small>
                </span>

                <ChevronDown size={16} />
              </button>

              {accountMenuOpen && (
                <div className="workspace-account-dropdown">
                  <button
                    type="button"
                    onClick={handleLogout}
                    disabled={loggingOut}
                  >
                    <LogOut size={17} />
                    {loggingOut ? 'Signing out...' : 'Sign out'}
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="workspace-content">
          <Outlet context={{ school, schoolId }} />
        </main>
      </div>
    </div>
  );
}

export default StaffPortalLayout;