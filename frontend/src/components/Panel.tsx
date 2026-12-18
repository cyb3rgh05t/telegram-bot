import type { ComponentType, ReactNode } from "react";

interface PanelProps {
  title?: string;
  icon?: ComponentType<{ className?: string }>;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}

// Card with an accent edge on the left, used for every content block
export default function Panel({
  title,
  icon: Icon,
  actions,
  children,
  className = "",
}: PanelProps) {
  return (
    <section
      className={`adm-panel bg-theme-card border border-theme rounded-lg p-4 sm:p-5 space-y-4 ${className}`}
    >
      {(title || actions) && (
        <div className="flex items-center justify-between gap-3">
          {title && (
            <h2 className="text-theme-text flex items-center gap-2 min-w-0">
              {Icon && <Icon className="w-5 h-5 text-theme-primary shrink-0" />}
              <span className="truncate">{title}</span>
            </h2>
          )}
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  );
}
