import { useEffect, useState } from 'react';
import { Link, Outlet, useLocation } from 'react-router-dom';
import { Menu, X } from 'lucide-react';
import { BrandLogo, Button } from '../components/index.js';
import { useAuth } from '../hooks/useAuth.js';

export function PublicLayout() {
  const { isAuthenticated } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();

  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname, location.hash]);

  return (
    <div className="pv-public">
      <header className="pv-public-header">
        <div className="container pv-public-header__inner">
          <Link to="/" aria-label="PodVision AI home">
            <BrandLogo />
          </Link>

          <nav className="pv-public-nav" aria-label="Primary navigation">
            <a href="/#features" className="pv-public-nav__link">
              Features
            </a>
            <a href="/#workflow" className="pv-public-nav__link">
              How it works
            </a>
            <a href="/#reliability" className="pv-public-nav__link">
              Architecture
            </a>
          </nav>

          <div className="pv-public-header__actions">
            {isAuthenticated ? (
              <Link to="/dashboard">
                <Button variant="primary">Go to Dashboard</Button>
              </Link>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="ghost">Sign in</Button>
                </Link>
                <Link to="/register">
                  <Button variant="primary">Get started</Button>
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            className="pv-public-header__menu-btn"
            onClick={() => setMenuOpen((prev) => !prev)}
            aria-label={menuOpen ? 'Close menu' : 'Open menu'}
            aria-expanded={menuOpen}
          >
            {menuOpen ? <X size={20} /> : <Menu size={20} />}
          </button>
        </div>
      </header>

      <div className={`pv-public-mobile-menu ${menuOpen ? 'pv-public-mobile-menu--open' : ''}`.trim()}>
        <div className="pv-public-mobile-menu__links">
          <a href="/#features" onClick={() => setMenuOpen(false)}>
            Features
          </a>
          <a href="/#workflow" onClick={() => setMenuOpen(false)}>
            How it works
          </a>
          <a href="/#reliability" onClick={() => setMenuOpen(false)}>
            Architecture
          </a>
        </div>
        <div className="pv-public-mobile-menu__actions">
          {isAuthenticated ? (
            <Link to="/dashboard">
              <Button variant="primary" fullWidth>
                Go to Dashboard
              </Button>
            </Link>
          ) : (
            <>
              <Link to="/login">
                <Button variant="secondary" fullWidth>
                  Sign in
                </Button>
              </Link>
              <Link to="/register">
                <Button variant="primary" fullWidth>
                  Create account
                </Button>
              </Link>
            </>
          )}
        </div>
      </div>

      <main className="pv-public-main">
        <Outlet />
      </main>

      <footer className="pv-footer">
        <div className="container">
          <div className="pv-footer__grid">
            <div>
              <BrandLogo variant="light" />
              <p className="pv-footer__desc">
                Audio-to-visual podcast creation workspace. Convert real podcast recordings into
                transcripts, summaries, insights, visual cards, presentations, and quizzes.
              </p>
            </div>
            <div className="pv-footer__links">
              <div className="pv-footer__col">
                <h4>Product</h4>
                <ul>
                  <li>
                    <a href="/#features">Features</a>
                  </li>
                  <li>
                    <a href="/#workflow">Workflow</a>
                  </li>
                  <li>
                    <a href="/#reliability">Architecture</a>
                  </li>
                </ul>
              </div>
              <div className="pv-footer__col">
                <h4>Account</h4>
                <ul>
                  <li>
                    <Link to="/register">Register</Link>
                  </li>
                  <li>
                    <Link to="/login">Sign in</Link>
                  </li>
                  <li>
                    <Link to="/dashboard">Dashboard</Link>
                  </li>
                </ul>
              </div>
            </div>
          </div>
          <div className="pv-footer__bottom">
            <span>&copy; {new Date().getFullYear()} PodVision AI</span>
            <span>Built with React, Vite, Flask &amp; MongoDB Atlas</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
