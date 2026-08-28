interface PanelHeaderProps {
  title: string;
  summary?: string;
  collapsed: boolean;
  onToggle: () => void;
  bodyId: string;
}

/** Shared collapse toggle row used by every collapsible sidebar panel. */
export default function PanelHeader({ title, summary, collapsed, onToggle, bodyId }: PanelHeaderProps) {
  return (
    <button
      className="panel__toggle"
      onClick={onToggle}
      aria-expanded={!collapsed}
      aria-controls={bodyId}
    >
      <span className="panel__title panel__title--flush">{title}</span>
      {summary !== undefined && <span className="panel__summary">{summary}</span>}
      <span className="panel__chevron" data-collapsed={collapsed}>
        ▾
      </span>
    </button>
  );
}
