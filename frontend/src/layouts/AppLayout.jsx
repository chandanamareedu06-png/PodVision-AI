import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Download,
  FileAudio,
  FileText,
  HelpCircle,
  Image as ImageIcon,
  LayoutDashboard,
  Library,
  LogOut,
  Menu,
  Presentation,
  Settings,
  Share2,
  Sparkles,
  Upload,
  X,
} from 'lucide-react';
import { BrandLogo, Button } from '../components/index.js';
import { useAuth } from '../hooks/useAuth.js';
import { useToast } from '../hooks/useToast.js';

const NAV_GROUPS = [
  {
    label: 'Core',
    items: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard, end: true },
      { to: '/my-podcasts', label: 'My Podcasts', icon: Library },
      { to: '/upload', label: 'Upload Podcast', icon: Upload },
    ],
  },
  {
    label: 'Podcast Workspace',
    items: [
      { to: '/transcript', label: 'Transcript', icon: FileText },
      { to: '/summary', label: 'Summary', icon: Sparkles },
      { to: '/insights', label: 'Insights', icon: BarChart3 },
      { to: '/visual-studio', label: 'Visual Studio', icon: ImageIcon },
      { to: '/social-media', label: 'Social Media', icon: Share2 },
      { to: '/presentation', label: 'Presentation', icon: Presentation },
      { to: '/quiz', label: 'Quiz', icon: HelpCircle },
      { to: '/exports', label: 'Export Center', icon: Download },
    ],
  },
  {
    label: 'Account',
    items: [{ to: '/settings', label: 'Settings', icon: Settings }],
  },
];

const ROUTE_TITLES = [
  { prefix: '/dashboard', title: 'Dashboard' },
  { prefix: '/my-podcasts', title: 'My Podcasts' },
  { prefix: '/upload', title: 'Upload Podcast' },
  { prefix: '/podcasts', title: 'Podcast Workspace' },
  { prefix: '/transcript', title: 'Transcript' },
  { prefix: '/summary', title: 'Summary' },
  { prefix: '/insights', title: 'Insights' },
  { prefix: '/visual-studio', title: 'Visual Studio' },
  { prefix: '/social-media', title: 'Social Media' },
  { prefix: '/presentation', title: 'Presentation' },
  { prefix: '/quiz', title: 'Quiz' },
  { prefix: '/exports', title: 'Export Center' },
  { prefix: '/settings', title: 'Settings' },
];

function getInitials(user) {
  const source = user?.name || user?.full_name || user?.email || 'U';
  const parts = String(source).trim().split(/\s+/);
  if (parts.length >= 2) {
    return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
  }
  return source.slice(0, 2).toUpperCase();
}

function getDisplayName(user) {
  return user?.name || user?.full_name || user?.username || user?.email?.split('@')[0] || 'Creator';
}

export function AppLayout() {
  const { user, logout } = useAuth();
  const toast = useToast();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [isLoggingOut, setIsLoggingOut] = useState(false);

  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  const currentTitle =
    ROUTE_TITLES.find((item) => location.pathname.startsWith(item.prefix))?.title || 'Workspace';

  const displayName = getDisplayName(user);
  const initials = getInitials(user);

  async function handleLogout() {
    setIsLoggingOut(true);
    try {
      await logout();
      toast.success('Signed out', 'You have been logged out securely.');
      navigate('/login', { replace: true });
    } finally {
      setIsLoggingOut(false);
    }
  }

  return (
    <div className="pv-shell">
      <div
        className={`pv-shell__backdrop ${sidebarOpen ? 'pv-shell__backdrop--open' : ''}`.trim()}
        onClick={() => setSidebarOpen(false)}
        aria-hidden="true"
      />

      <aside
        className={`pv-sidebar ${sidebarOpen ? 'pv-sidebar--open' : ''}`.trim()}
        aria-label="Sidebar navigation"
      >
        <div className="pv-sidebar__header">
          <Link to="/dashboard" aria-label="PodVision AI dashboard">
            <BrandLogo variant="light" />
          </Link>
          <button
            type="button"
            className="pv-sidebar__close"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        </div>

        <nav className="pv-sidebar__nav">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="pv-sidebar__group-label">{group.label}</div>
              <ul className="pv-sidebar__list">
                {group.items.map(({ to, label, icon: Icon, end }) => (
                  <li key={to}>
                    <NavLink
                      to={to}
                      end={end}
                      className={({ isActive }) =>
                        `pv-sidebar__link ${isActive ? 'pv-sidebar__link--active' : ''}`.trim()
                      }
                    >
                      <Icon size={17} aria-hidden="true" />
                      <span className="pv-sidebar__link-text">{label}</span>
                    </NavLink>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="pv-sidebar__footer">
          <div className="pv-sidebar__user">
            <div className="pv-avatar" aria-hidden="true">
              {initials}
            </div>
            <div className="pv-sidebar__user-meta">
              <div className="pv-sidebar__user-name" title={displayName}>
                {displayName}
              </div>
              {user?.email && (
                <div className="pv-sidebar__user-email" title={user.email}>
                  {user.email}
                </div>
              )}
            </div>
          </div>

          <button
            type="button"
            className="pv-sidebar__logout"
            onClick={handleLogout}
            disabled={isLoggingOut}
          >
            <LogOut size={15} aria-hidden="true" />
            <span>{isLoggingOut ? 'Signing out...' : 'Sign out'}</span>
          </button>
        </div>
      </aside>

      <div className="pv-shell__main">
        <header className="pv-topbar">
          <div className="pv-topbar__left">
            <button
              type="button"
              className="pv-topbar__menu-btn"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={sidebarOpen}
            >
              <Menu size={20} />
            </button>
            <h1 className="pv-topbar__title">{currentTitle}</h1>
          </div>

          <div className="pv-topbar__right">
            <Link to="/upload">
              <Button variant="primary" size="sm" icon={FileAudio}>
                <span className="pv-topbar__cta-label">Upload Podcast</span>
              </Button>
            </Link>
            <div className="pv-topbar__user">
              <span className="pv-topbar__user-name">{displayName}</span>
              <div className="pv-avatar" style={{ width: 32, height: 32, fontSize: '0.75rem' }} aria-hidden="true">
                {initials}
              </div>
            </div>
          </div>
        </header>

        <main className="pv-shell__content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
