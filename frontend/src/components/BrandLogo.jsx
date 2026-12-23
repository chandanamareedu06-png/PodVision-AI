export function BrandLogo({ variant = 'dark', className = '' }) {
  const lightClass = variant === 'light' ? 'pv-brand--light' : '';

  return (
    <span className={`pv-brand ${lightClass} ${className}`.trim()}>
      <span className="pv-brand__mark" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <rect x="2.5" y="9" width="2.8" height="6" rx="1.4" fill="#fff" fillOpacity="0.88" />
          <rect x="7.5" y="5" width="2.8" height="14" rx="1.4" fill="#fff" />
          <rect x="12.5" y="7.5" width="2.8" height="9" rx="1.4" fill="#fff" fillOpacity="0.92" />
          <rect x="17.5" y="3" width="2.8" height="18" rx="1.4" fill="#A5F3FC" />
        </svg>
      </span>
      <span>
        PodVision <span className="pv-brand__accent">AI</span>
      </span>
    </span>
  );
}
