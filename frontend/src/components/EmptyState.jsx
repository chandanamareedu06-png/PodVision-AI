export function EmptyState({ icon: Icon, title, description, actions, className = '' }) {
  return (
    <div className={`pv-empty ${className}`.trim()}>
      {Icon && (
        <div className="pv-empty__icon" aria-hidden="true">
          <Icon size={26} />
        </div>
      )}
      <h3 className="pv-empty__title">{title}</h3>
      {description && <p className="pv-empty__description">{description}</p>}
      {actions && <div className="pv-empty__actions">{actions}</div>}
    </div>
  );
}
