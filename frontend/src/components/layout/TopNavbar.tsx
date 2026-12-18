import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { User } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import api from "@/lib/api";

function LiveClock() {
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <time className="adm-num adm-clock hidden sm:inline-block">
      {now.toLocaleTimeString([], { hour12: false })}
    </time>
  );
}

// "/groups" -> "Groups"
function humanize(segment: string) {
  return decodeURIComponent(segment)
    .replace(/[-_]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function TopNavbar() {
  const { user, authEnabled } = useAuth();
  const { pathname } = useLocation();
  const [online, setOnline] = useState(false);

  useEffect(() => {
    const fetchStatus = async () => {
      try {
        const response = await api.get("/dashboard/bot-status");
        setOnline(!!response.data?.online);
      } catch {
        setOnline(false);
      }
    };
    fetchStatus();
    const id = setInterval(fetchStatus, 5000);
    return () => clearInterval(id);
  }, []);

  const crumbs = pathname.split("/").filter(Boolean).map(humanize);
  if (crumbs.length === 0) crumbs.push("Dashboard");

  return (
    <header className="sticky top-0 z-20 adm-topbar">
      <div className="flex items-center justify-between px-3 sm:px-6 py-2.5 gap-2 sm:gap-3">
        <nav
          aria-label="Breadcrumb"
          className="flex items-center gap-2.5 min-w-0 pl-12 md:pl-14 2xl:pl-0 text-sm"
        >
          <span className="hidden sm:inline text-xs font-medium uppercase text-theme-text-muted">
            Telegram Bot
          </span>
          {crumbs.map((crumb, i) => (
            <span key={`${crumb}-${i}`} className="flex items-center gap-2.5 min-w-0">
              <span className="text-xs text-theme-text-muted hidden sm:inline">/</span>
              <span
                className={`truncate ${
                  i === crumbs.length - 1
                    ? "text-theme-primary font-bold text-[15px]"
                    : "text-theme-text-muted text-xs font-medium uppercase"
                }`}
              >
                {crumb}
              </span>
            </span>
          ))}
        </nav>

        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          <span className={`adm-pill ${online ? "" : "is-offline"}`}>
            {online ? "Online" : "Offline"}
          </span>
          <LiveClock />
          {authEnabled && user && (
            <span className="hidden sm:inline-flex items-center gap-2 text-sm text-theme-text">
              <User className="w-4 h-4 text-theme-text-muted" />
              {user.username}
            </span>
          )}
        </div>
      </div>
    </header>
  );
}
