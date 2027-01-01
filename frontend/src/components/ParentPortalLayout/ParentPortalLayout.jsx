
import { useEffect, useState } from 'react';
import {
  LayoutDashboard,
  Users,
  CalendarDays,
  ClipboardCheck,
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
import { ParentChildProvider } from '../../context/ParentChildContext';

import logo from '../../assets/balora_logo.png';

import './ParentPortalLayout.css';

const navigationItems = [
  {
    label: 'Dashboard',
    icon: LayoutDashboard,
    path: 'parent',
  },
  {
    label: 'My Children',
    icon: Users,
    path: 'parent/children',
  },
  {
    label: 'Attendance',
    icon: ClipboardCheck,
    path: 'parent/attendance',
  },
  {
    label: 'Timetable',
    icon: CalendarDays,
    path: 'parent/timetable',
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
    path: 'parent/profile',
  },
];

function ParentPortalLayout({ children, schoolId }) {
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
        const data = await schoolService.getSchoolBranding(schoolId);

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
    'Parent';

  const currentPage = location.pathname.endsWith('/parent')
    ? 'Dashboard'
    : navigationItems.find(
        (item) =>
          item.path &&
          location.pathname.endsWith(`/${item.path}`)
      )?.label || 'Dashboard';

  const handleLogout = async () => {
    try {
      setLoggingOut(true);
      await logout();
    } finally {
      setLoggingOut(false);
    }
  };

  const handleNavigation = (item) => {
    if (!item.path || item.comingSoon) return;

    navigate(`/schools/${schoolId}/${item.path}`);
    setSidebarOpen(false);
  };

  const schoolLogo = schoolBranding?.logo || logo;
  const schoolName = schoolBranding?.name || 'BaloraEdu';

  return (
    <ParentChildProvider schoolId={schoolId}>
      <div className="parent-portal-layout">
      {sidebarOpen && (
        <button
          type="button"
          className="parent-sidebar-overlay"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`parent-sidebar ${
          sidebarOpen ? 'parent-sidebar-open' : ''
        }`}
      >
        <div className="parent-sidebar-brand">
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
            className="parent-sidebar-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X size={20} />
          </button>
        </div>

        <div className="parent-sidebar-identity">
          <div className="parent-sidebar-identity-icon">
            <Users size={22} />
          </div>

          <div>
            <strong>Parent Portal</strong>
            <span>Family workspace</span>
          </div>
        </div>

        <div className="parent-sidebar-label">
          MAIN MENU
        </div>

        <nav className="parent-sidebar-navigation">
          {navigationItems.map((item) => {
            const Icon = item.icon;
            const active = item.label === currentPage;

            return (
              <button
                type="button"
                key={item.label}
                disabled={item.comingSoon}
                className={`parent-sidebar-nav-item ${
                  active ? 'parent-sidebar-nav-active' : ''
                } ${
                  item.comingSoon
                    ? 'parent-sidebar-nav-disabled'
                    : ''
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

                {item.comingSoon && <small>Soon</small>}

                {active && <ChevronRight size={16} />}
              </button>
            );
          })}
        </nav>

        <div className="parent-sidebar-bottom">
          <div className="parent-sidebar-help">
            <GraduationCap size={21} />

            <div>
              <strong>Stay connected!</strong>
              <span>Keep up with your children's progress.</span>
            </div>
          </div>

          <button
            type="button"
            className="parent-sidebar-logout"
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

      <div className="parent-portal-main">
        <header className="parent-portal-topbar">
          <div className="parent-portal-topbar-left">
            <button
              type="button"
              className="parent-portal-menu-button"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
              aria-expanded={sidebarOpen}
            >
              <Menu size={22} />
            </button>

            <div className="parent-portal-breadcrumb">
              <span>Parent Portal</span>
              <ChevronRight size={15} />
              <strong>{currentPage}</strong>
            </div>
          </div>

          <div className="parent-portal-topbar-right">
            <button
              type="button"
              className="parent-portal-notification"
              aria-label="Notifications"
              title="Notifications"
            >
              <Bell size={19} />
            </button>

            <div className="parent-portal-account">
              <span className="parent-portal-account-avatar">
                {displayName.charAt(0).toUpperCase()}
              </span>

              <div>
                <strong>{displayName}</strong>
                <small>Parent</small>
              </div>
            </div>
          </div>
        </header>

        <main className="parent-portal-content">
          {children}
        </main>

        <footer className="parent-portal-footer">
          <span>
            © {new Date().getFullYear()} BaloraEdu. All rights reserved.
          </span>

          <span>
            Designed & Developed by <strong>Balora</strong>
          </span>
        </footer>
      </div>
    </div>
  </ParentChildProvider>
  );
}

export default ParentPortalLayout;
