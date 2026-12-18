import { useState, useEffect } from "react";
import {
  Info,
  GitBranch,
  Package,
  RefreshCw,
  Bot,
  Clock,
  Signal,
  Send,
  Users,
  Server,
  Monitor,
  Cpu,
  MemoryStick,
  LifeBuoy,
  Bug,
  BookOpen,
  Heart,
  Github,
  Code,
  CheckCircle,
  AlertCircle,
  XCircle,
  Loader2,
  Download,
} from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import api from "@/lib/api";
import LoadingSpinner from "@/components/LoadingSpinner";
import PageHeader from "@/components/PageHeader";
import Panel from "@/components/Panel";
import StatCard from "@/components/StatCard";

interface AboutData {
  version: string;
  bot_status: { online: boolean };
  bot_stats: {
    uptime: string;
    latency: string;
    groups: number;
    members: number;
  };
  system_info: {
    os: string;
    os_version: string;
    python_version: string;
    cpu_count: number;
    total_memory: number;
  };
}

interface VersionInfo {
  local: string;
  remote: string;
  is_update_available: boolean;
  error?: string;
}

const REPO = "https://github.com/cyb3rgh05t/telegram-bot";

function InfoRow({
  icon: Icon,
  label,
  children,
}: {
  icon: ComponentType<{ className?: string }>;
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="flex items-center gap-3 py-3 border-b border-theme last:border-b-0">
      <Icon className="w-4 h-4 text-theme-primary shrink-0" />
      <span className="flex-1 text-theme-text-muted text-sm">{label}</span>
      <span className="adm-num text-sm text-theme-text">{children}</span>
    </div>
  );
}

const links = [
  { href: REPO, icon: Github, title: "GitHub Repository", text: "View source code" },
  { href: `${REPO}/issues`, icon: Bug, title: "Report Issues", text: "Submit bug reports" },
  { href: `${REPO}/wiki`, icon: BookOpen, title: "Documentation", text: "Read the docs" },
  { href: "https://ko-fi.com/cyb3rgh05t", icon: Heart, title: "Support on Ko-fi", text: "Buy me a coffee" },
];

export default function About() {
  const [aboutData, setAboutData] = useState<AboutData | null>(null);
  const [versionInfo, setVersionInfo] = useState<VersionInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);

  const fetchAboutData = async () => {
    try {
      const response = await api.get("/about/data");
      setAboutData(response.data);
    } catch (error) {
      console.error("Error fetching about data:", error);
    }
  };

  const checkVersion = async () => {
    setChecking(true);
    try {
      const response = await api.get("/about/version");
      setVersionInfo(response.data);
    } catch (error) {
      console.error("Error checking version:", error);
      setVersionInfo({
        local: "unknown",
        remote: "unknown",
        is_update_available: false,
        error: "Error checking for updates",
      });
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    const loadData = async () => {
      setLoading(true);
      await Promise.all([fetchAboutData(), checkVersion()]);
      setLoading(false);
    };
    loadData();
  }, []);

  if (loading || !aboutData) {
    return <LoadingSpinner message="Loading about information..." />;
  }

  const updateStatus = () => {
    if (checking) {
      return (
        <div className="flex items-center gap-2 px-3 py-2.5 rounded-lg border border-theme bg-theme-bg text-sm text-theme-text-muted">
          <Loader2 className="w-4 h-4 animate-spin" /> Checking for updates...
        </div>
      );
    }
    if (!versionInfo) return null;
    if (versionInfo.error) {
      return (
        <div className="flex items-center gap-2 px-3 py-2.5 rounded-lg border border-red-500/30 bg-red-500/10 text-sm text-red-400">
          <XCircle className="w-4 h-4" /> {versionInfo.error}
        </div>
      );
    }
    if (versionInfo.is_update_available) {
      return (
        <div className="flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg border border-orange-500/40 bg-orange-500/10 text-sm text-orange-300">
          <span className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4" />
            <strong>Update available</strong> v{versionInfo.remote}
          </span>
          <a
            href={`${REPO}/releases/latest`}
            target="_blank"
            rel="noopener noreferrer"
            className="adm-btn adm-btn-warn"
          >
            <Download /> Update
          </a>
        </div>
      );
    }
    return (
      <div className="flex items-center gap-2 px-3 py-2.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 text-sm text-emerald-400">
        <CheckCircle className="w-4 h-4" /> You are running the latest version
      </div>
    );
  };

  return (
    <>
      <PageHeader
        icon={Info}
        title="About Telegram Bot"
        subtitle="Version information, system details and support"
      />

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 sm:gap-6">
        <Panel
          title="Version Information"
          icon={GitBranch}
          actions={
            <button
              className="adm-btn"
              onClick={checkVersion}
              disabled={checking}
              title="Check for updates"
            >
              <RefreshCw className={checking ? "animate-spin" : ""} />
            </button>
          }
        >
          <div className="flex items-center gap-3">
            <span className="adm-metric-icon text-theme-primary">
              <Package className="w-[18px] h-[18px]" />
            </span>
            <div>
              <p className="adm-label">Current version</p>
              <p className="adm-num text-xl font-semibold text-theme-text">
                v{aboutData.version}
              </p>
            </div>
          </div>
          {updateStatus()}
          <div className="flex flex-wrap gap-2">
            <a
              href={`${REPO}/releases`}
              target="_blank"
              rel="noopener noreferrer"
              className="adm-btn"
            >
              <Github /> Releases
            </a>
            <a
              href={`${REPO}/releases/latest`}
              target="_blank"
              rel="noopener noreferrer"
              className="adm-btn adm-btn-primary"
            >
              <Download /> Latest Release
            </a>
          </div>
        </Panel>

        <Panel title="Bot Status" icon={Bot}>
          <div className="flex items-center gap-3">
            <span
              className={`w-3 h-3 rounded-full ${
                aboutData.bot_status.online ? "bg-emerald-500" : "bg-red-500"
              }`}
            />
            <div>
              <p className="text-theme-text font-bold">
                {aboutData.bot_status.online ? "Online" : "Offline"}
              </p>
              <p className="text-xs text-theme-text-muted">
                Bot is currently{" "}
                {aboutData.bot_status.online ? "running" : "not running"}
              </p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <StatCard label="Uptime" value={aboutData.bot_stats.uptime} icon={Clock} />
            <StatCard
              label="Latency"
              value={aboutData.bot_stats.latency}
              icon={Signal}
              color="blue"
            />
            <StatCard
              label="Groups"
              value={aboutData.bot_stats.groups}
              icon={Send}
              color="purple"
            />
            <StatCard
              label="Members"
              value={aboutData.bot_stats.members}
              icon={Users}
              color="green"
            />
          </div>
        </Panel>

        <Panel title="System Information" icon={Server}>
          <div>
            <InfoRow icon={Monitor} label="Operating System">
              {aboutData.system_info.os} {aboutData.system_info.os_version}
            </InfoRow>
            <InfoRow icon={Code} label="Python Version">
              {aboutData.system_info.python_version}
            </InfoRow>
            <InfoRow icon={Cpu} label="CPU Cores">
              {aboutData.system_info.cpu_count}
            </InfoRow>
            <InfoRow icon={MemoryStick} label="Total Memory">
              {aboutData.system_info.total_memory} GB
            </InfoRow>
          </div>
        </Panel>

        <Panel title="Support & Links" icon={LifeBuoy}>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {links.map(({ href, icon: Icon, title, text }) => (
              <a
                key={href}
                href={href}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 px-3 py-3 rounded-lg border border-theme bg-theme-bg hover:border-theme-primary"
              >
                <Icon className="w-5 h-5 text-theme-primary shrink-0" />
                <div className="min-w-0">
                  <p className="text-sm font-bold text-theme-text">{title}</p>
                  <p className="text-xs text-theme-text-muted">{text}</p>
                </div>
              </a>
            ))}
          </div>
        </Panel>
      </div>

      <Panel title="Credits & Technologies" icon={Code}>
        <div className="flex flex-col sm:flex-row gap-6 sm:gap-12">
          <div className="space-y-2">
            <p className="adm-eyebrow">Developer</p>
            <a
              href="https://github.com/cyb3rgh05t"
              target="_blank"
              rel="noopener noreferrer"
              className="adm-btn"
            >
              <Github /> cyb3rgh05t
            </a>
          </div>
          <div className="space-y-2">
            <p className="adm-eyebrow">Technologies</p>
            <div className="flex flex-wrap gap-2">
              {["Python", "python-telegram-bot", "FastAPI", "React", "SQLite"].map(
                (tech) => (
                  <span
                    key={tech}
                    className="px-3 py-1 rounded-full text-xs font-semibold border border-theme bg-theme-bg text-theme-text"
                  >
                    {tech}
                  </span>
                ),
              )}
            </div>
          </div>
        </div>
      </Panel>
    </>
  );
}
