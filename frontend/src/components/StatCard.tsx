import type { ComponentType, ReactNode } from "react";

// Full class names so Tailwind can see them
const STAT_COLORS = {
  primary: {
    text: "text-theme-primary",
    hover: "hover:border-theme-primary/50 hover:bg-theme-primary/10",
  },
  green: {
    text: "text-emerald-500",
    hover: "hover:border-emerald-500/50 hover:bg-emerald-500/10",
  },
  blue: {
    text: "text-blue-400",
    hover: "hover:border-blue-400/50 hover:bg-blue-400/10",
  },
  red: {
    text: "text-red-500",
    hover: "hover:border-red-500/50 hover:bg-red-500/10",
  },
  purple: {
    text: "text-purple-400",
    hover: "hover:border-purple-400/50 hover:bg-purple-400/10",
  },
};

export type StatColor = keyof typeof STAT_COLORS;

interface StatCardProps {
  label: string;
  value: ReactNode;
  icon?: ComponentType<{ className?: string }>;
  color?: StatColor;
  className?: string;
}

// Admin-panel "metric" card: icon tile, muted label above a monospace value
export default function StatCard({
  label,
  value,
  icon: Icon,
  color = "primary",
  className = "",
}: StatCardProps) {
  const c = STAT_COLORS[color];
  return (
    <div
      className={`adm-metric relative overflow-hidden bg-theme-card border rounded-lg px-4 py-3.5 transition-all ${c.hover} ${className}`}
    >
      <div className="relative flex items-center gap-3 text-left">
        {Icon ? (
          <span className={`adm-metric-icon ${c.text}`}>
            <Icon className="w-[18px] h-[18px]" />
          </span>
        ) : null}
        <div className="min-w-0 flex-1">
          <p className="adm-label truncate whitespace-nowrap h-4 leading-4">
            {label}
          </p>
          <p
            className={`adm-num text-xl sm:text-2xl font-semibold h-8 leading-8 mt-0.5 ${c.text} truncate whitespace-nowrap`}
          >
            {value}
          </p>
        </div>
      </div>
    </div>
  );
}
