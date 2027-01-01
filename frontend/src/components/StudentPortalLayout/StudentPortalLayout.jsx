
import { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  BookOpen,
  CalendarDays,
  ClipboardCheck,
  NotebookPen,
  Wallet,
  Megaphone,
  UserRound,
  LogOut,
  Menu,
  X,
  Bell,
  ChevronRight,
  GraduationCap,
} from 'lucide-react';

import { useAuth } from '../../hooks/useAuth';
import { useLocation, useNavigate } from 'react-router-dom';
import schoolService from '../../services/schoolService';

import logo from '../../assets/balora_logo.png';

import './StudentPortalLayout.css';

const navigationItems = [
  {
    label: 'Dashboard',
    icon: LayoutDashboard,
    path: 'student',
  },
  {
    label: 'My Academics',
    icon: BookOpen,
    comingSoon: true,
  },
  {
    label: 'Timetable',
    icon: CalendarDays,
    path: 'student/timetable',
  },
  {
    label: 'Attendance',
    icon: ClipboardCheck,
    path: 'student/attendance',
  },
  {
    label: 'Assignments',
    icon: NotebookPen,
    path: 'student/assignments',
  },
  {
    label: 'Fees & Payments',
    icon: Wallet,
    comingSoon: true,
  },
  {
    label: 'Announcements',
    icon: Megaphone,
    comingSoon: true,
  },
  {
    label: 'My Profile',
    icon: UserRound,
    path: 'student/profile',
  },
];

function StudentPortalLayout({ children, schoolId }) {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, logout } = useAuth();

  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [schoolBranding, setSchoolBranding] = useState(null);

  useEffect(() => {
    let isMounted = true;

    const loadSchoolBranding = async () => {
      try {
        const data = await schoolService.getStudentSchoolBranding(
          schoolId
        );

        if (isMounted) {
          setSchoolBranding(data);
        }
      } catch (error) {
        console.error('Failed to load school branding:', error);

        if (isMounted) {
          setSchoolBranding(null);
        }
      }
    };

    if (schoolId) {
      loadSchoolBranding();
    }

    return () => {
      isMounted = false;
    };
  }, [schoolId]);

  const displayName =
    user?.first_name ||
    user?.full_name ||
    user?.email?.split('@')[0] ||
    'Student';

  const currentPage = location.pathname.endsWith('/attendance')
    ? 'Attendance'
    : location.pathname.endsWith('/timetable')
      ? 'Timetable'
      : location.pathname.endsWith('/assignments')
        ? 'Assignments'
        : location.pathname.endsWith('/profile')
          ? 'My Profile'
          : 'Dashboard';

  const handleLogout = async () => {
    try {
      setLoggingOut(true);
      await logout();
    } finally {
      setLoggingOut(false);
    }
  };

  const handleNavigation = (item) => {
    if (!item.path) return;

    navigate(`/schools/${schoolId}/${item.path}`);
    setSidebarOpen(false);
  };

  const schoolLogo = schoolBranding?.logo || logo;
  const schoolName = schoolBranding?.name || 'BaloraEdu';

  return (
    <div className="student-portal-layout">
      {sidebarOpen && (
        <button
          type="button"
          className="student-sidebar-overlay"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`student-sidebar ${
          sidebarOpen ? 'student-sidebar-open' : ''
        }`}
      >
        <div className="student-sidebar-brand">
          <img
            src={schoolLogo}
            alt={schoolName}
            onError={(event) => {
              event.currentTarget.onerror = null;
              event.currentTarget.src = logo;
            }}
          />

          <button
            type="button"
            className="student-sidebar-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={20} />
          </button>
        </div>

        <div className="student-sidebar-identity">
          <div className="student-sidebar-identity-icon">
            <GraduationCap size={22} />
          </div>

          <div>
            <strong>Student Portal</strong>
            <span>Learning workspace</span>
          </div>
        </div>

        <div className="student-sidebar-label">
          MAIN MENU
        </div>

        <nav className="student-sidebar-navigation">
          {navigationItems.map((item) => {
            const Icon = item.icon;
            const active = item.label === currentPage;

            return (
              <button
                type="button"
                key={item.label}
                disabled={item.comingSoon}
                className={`student-sidebar-nav-item ${
                  active ? 'student-sidebar-nav-active' : ''
                } ${
                  item.comingSoon ? 'student-sidebar-nav-disabled' : ''
                }`}
                title={
                  item.comingSoon
                    ? `${item.label} - Coming soon`
                    : item.label
                }
                onClick={() => handleNavigation(item)}
              >
                <Icon size={19} />

                <span>{item.label}</span>

                {item.comingSoon && (
                  <small>Soon</small>
                )}

                {active && (
                  <ChevronRight size={16} />
                )}
              </button>
            );
          })}
        </nav>

        <div className="student-sidebar-bottom">
          <div className="student-sidebar-help">
            <GraduationCap size={21} />

            <div>
              <strong>Keep learning!</strong>
              <span>Your academic journey starts here.</span>
            </div>
          </div>

          <button
            type="button"
            className="student-sidebar-logout"
            onClick={handleLogout}
            disabled={loggingOut}
          >
            <LogOut size={18} />
            <span>
              {loggingOut ? 'Signing out...' : 'Sign out'}
            </span>
          </button>
        </div>
      </aside>

      <div className="student-portal-main">
        <header className="student-portal-topbar">
          <div className="student-portal-topbar-left">
            <button
              type="button"
              className="student-portal-menu-button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
              aria-expanded={sidebarOpen}
            >
              <Menu size={22} />
            </button>

            <div className="student-portal-breadcrumb">
              <span>Student Portal</span>
              <ChevronRight size={15} />
              <strong>{currentPage}</strong>
            </div>
          </div>

          <div className="student-portal-topbar-right">
            <button
              type="button"
              className="student-portal-notification"
              aria-label="Notifications"
              title="Notifications"
            >
              <Bell size={19} />
            </button>

            <div className="student-portal-account">
              <span className="student-portal-account-avatar">
                {displayName.charAt(0).toUpperCase()}
              </span>

              <div>
                <strong>{displayName}</strong>
                <small>Student</small>
              </div>
            </div>
          </div>
        </header>

        <main className="student-portal-content">
          {children}
        </main>

        <footer className="student-portal-footer">
          <span>
            © {new Date().getFullYear()} BaloraEdu. All rights reserved.
          </span>

          <span>
            Designed & Developed by <strong>Balora</strong>
          </span>
        </footer>
      </div>
    </div>
  );
}

export default StudentPortalLayout;
