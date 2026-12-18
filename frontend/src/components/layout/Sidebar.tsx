import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  Film,
  Users,
  MessageSquare,
  Settings,
  Info,
  LogOut,
  Menu,
  X,
  Send,
  AlertCircle,
  CheckCircle,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import api from "@/lib/api";

interface NavItem {
  label: string;
  path: string;
  icon: LucideIcon;
}

const sections: { label: string; items: NavItem[] }[] = [
  {
    label: "Bot",
    items: [
      { label: "Dashboard", path: "/dashboard", icon: LayoutDashboard },
      { label: "Media", path: "/media", icon: Film },
      { label: "Groups", path: "/groups", icon: Users },
      { label: "Welcome", path: "/welcome", icon: MessageSquare },
    ],
  },
  {
    label: "System",
    items: [
      { label: "Settings", path: "/settings", icon: Settings },
      { label: "About", path: "/about", icon: Info },
    ],
  },
];

const RELEASES_URL = "https://github.com/cyb3rgh05t/telegram-bot/releases/latest";

function VersionBadge() {
  const [version, setVersion] = useState<{
    local: string;
    is_update_available: boolean;
  } | null>(null);

  useEffect(() => {
    api
      .get("/about/version")
      .then((r) => setVersion(r.data))
      .catch(() => setVersion(null));
  }, []);

  if (!version) return null;
  const outdated = version.is_update_available;

  return (
    <a href={RELEASES_URL} target="_blank" rel="noopener noreferrer" className="block">
      <div
        className={`flex flex-col gap-2 px-3 py-2 rounded-lg transition-all ${
          outdated
            ? "bg-orange-500/20 border border-orange-500/40"
            : "bg-theme-card border border-theme"
        }`}
      >
        <span
          className={`text-xs font-medium ${outdated ? "text-orange-300" : "text-theme-muted"}`}
        >
          Telegram Bot
        </span>
        <div className="flex items-center gap-2">
          <span className="adm-num text-sm font-semibold text-theme-text">
            v{version.local}
          </span>
          {outdated ? (
            <span className="px-2 py-0.5 bg-orange-500/20 text-orange-300 rounded-full text-xs font-medium border border-orange-500/40 flex items-center gap-1">
              <AlertCircle className="w-3 h-3" />
              Update
            </span>
          ) : (
            <span className="px-2 py-0.5 bg-green-500/20 text-green-400 rounded-full text-xs font-medium border border-green-500/30 flex items-center gap-1">
              <CheckCircle className="w-3 h-3" />
              Up to date
            </span>
          )}
        </div>
      </div>
    </a>
  );
}

export default function Sidebar() {
  const location = useLocation();
  const { logout, authEnabled } = useAuth();
  const [isOpen, setIsOpen] = useState(false);

  const isActive = (path: string) => location.pathname === path;

  return (
    <>
      {/* Mobile menu button */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="md:hidden fixed top-4 left-4 z-50 p-2 bg-theme-card rounded-lg border border-theme text-theme-text"
      >
        {isOpen ? <X size={24} /> : <Menu size={24} />}
      </button>

      {/* Tablet toggle: shows on md and up, hides on 2xl+ */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className={`hidden md:block 2xl:hidden fixed z-50 p-2 bg-theme-card rounded-lg border border-theme text-theme-text hover:bg-theme-hover transition-colors ${
          isOpen ? "top-4 left-4" : "top-[10px] left-[14px]"
        }`}
        title={isOpen ? "Collapse sidebar" : "Expand sidebar"}
      >
        {isOpen ? <X size={20} /> : <Menu size={20} />}
      </button>

      {isOpen && (
        <div
          className="2xl:hidden fixed inset-0 bg-black/50 z-30"
          onClick={() => setIsOpen(false)}
        />
      )}

      {/* Collapsed on tablet (md-2xl), expanded on large desktop (2xl+) */}
      <aside
        className={`
          fixed md:sticky top-0 left-0 h-screen z-40 adm-sidebar
          transition-all duration-300 ease-in-out
          ${
            isOpen
              ? "w-60 translate-x-0"
              : "-translate-x-full md:translate-x-0 md:w-16 2xl:w-60"
          }
        `}
      >
        <div className="flex flex-col h-full">
          {/* Logo */}
          <div
            className={`flex items-start justify-start overflow-hidden transition-all ${
              isOpen
                ? "pl-3.5 pt-[22px] pb-[34px]"
                : "md:p-0 md:h-14 2xl:pl-3.5 2xl:pt-[22px] 2xl:pb-[34px] 2xl:h-auto"
            }`}
          >
            <div
              className={`flex items-center gap-2.5 ${
                isOpen ? "" : "md:hidden 2xl:flex"
              }`}
            >
              <span className="grid place-items-center w-9 h-9 rounded-lg bg-theme-primary text-[#141414]">
                <Send className="w-5 h-5" />
              </span>
              <div className="leading-tight">
                <p className="text-[15px] font-bold text-theme-text">
                  Telegram Bot
                </p>
                <p className="text-[11px] text-theme-text-muted">Manager</p>
              </div>
            </div>
          </div>

          {/* Navigation */}
          <nav
            className={`flex-1 overflow-y-auto overflow-x-hidden transition-all ${
              isOpen ? "px-2.5 pb-4" : "md:p-2 2xl:pt-0 2xl:px-2.5 2xl:pb-4"
            }`}
          >
            <ul>
              {sections.map((section, sectionIndex) => (
                <div key={section.label}>
                  <div
                    className={`text-theme-primary text-[11px] leading-[14px] font-bold uppercase tracking-[0.14em] px-3 mb-1 ${
                      sectionIndex === 0 ? "mt-0" : "mt-[14px]"
                    } ${isOpen ? "" : "md:hidden 2xl:block"}`}
                  >
                    {section.label}
                  </div>
                  <ul className="space-y-1">
                    {section.items.map((item) => {
                      const Icon = item.icon;
                      const active = isActive(item.path);
                      return (
                        <li key={item.path} className="relative group">
                          <Link
                            to={item.path}
                            onClick={() => setIsOpen(false)}
                            className={`flex items-center gap-3 rounded-lg transition-all duration-200 ${
                              isOpen
                                ? "px-3 py-2"
                                : "md:px-2 md:py-3 md:justify-center 2xl:px-3 2xl:py-2 2xl:justify-start"
                            } ${
                              active
                                ? "adm-nav-active"
                                : "text-theme-text-muted"
                            }`}
                            title={!isOpen ? item.label : ""}
                          >
                            <Icon size={18} className="flex-shrink-0" />
                            <span
                              className={`flex-1 overflow-hidden whitespace-nowrap text-sm ${
                                isOpen ? "" : "md:hidden 2xl:block"
                              }`}
                            >
                              {item.label}
                            </span>
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ))}
            </ul>
          </nav>

          {/* Footer */}
          <div
            className={`transition-all overflow-hidden space-y-2 ${
              isOpen
                ? "mx-2.5 mb-4 px-3 pt-[18px] border-t"
                : "md:p-0 md:h-0 2xl:mx-2.5 2xl:mb-4 2xl:px-3 2xl:pt-[18px] 2xl:h-auto 2xl:border-t"
            } border-theme`}
          >
            <VersionBadge />
            {authEnabled && (
              <button
                onClick={logout}
                className="w-full flex items-center gap-2 px-3 py-2 text-theme-text-muted hover:text-theme-text hover:bg-theme-hover rounded-lg text-sm"
              >
                <LogOut className="w-4 h-4" />
                <span>Logout</span>
              </button>
            )}
          </div>
        </div>
      </aside>
    </>
  );
}
