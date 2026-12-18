import { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Send,
  Users,
  Film,
  Tv,
  Cpu,
  MemoryStick,
  HardDrive,
  Server,
  CheckCircle,
  Clock,
  Activity,
} from "lucide-react";
import api from "@/lib/api";
import LoadingSpinner from "@/components/LoadingSpinner";
import PageHeader from "@/components/PageHeader";
import Panel from "@/components/Panel";
import StatCard from "@/components/StatCard";

interface BotStatus {
  online: boolean;
  name: string;
  uptime: string;
  groups: number;
  users: number;
  latency?: number;
}

interface MediaStats {
  sonarr_total: number;
  radarr_total: number;
  pending_requests: number;
}

interface GroupStats {
  total: number;
  night_mode_enabled: number;
}

interface ResourceItem {
  percent: number;
  label: string;
}

interface ServiceItem {
  name: string;
  status: string;
  icon: string;
}

interface DashboardData {
  bot_status: BotStatus;
  media_stats: MediaStats;
  group_stats: GroupStats;
  resources: { cpu: ResourceItem; memory: ResourceItem; disk: ResourceItem };
  services: ServiceItem[];
}

function barColor(percent: number) {
  if (percent > 80) return "bg-red-500";
  if (percent > 60) return "bg-amber-500";
  return "bg-emerald-500";
}

export default function Dashboard() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        const response = await api.get<DashboardData>("/dashboard/");
        setData(response.data);
      } catch (error) {
        console.error("Failed to fetch dashboard data:", error);
      } finally {
        setLoading(false);
      }
    };
    fetchDashboardData();
    const interval = setInterval(fetchDashboardData, 5000);
    return () => clearInterval(interval);
  }, []);

  if (loading || !data) {
    return <LoadingSpinner message="Loading dashboard..." />;
  }

  const running = data.services.filter((s) => s.status === "running").length;
  const resources = [
    { label: "CPU", icon: Cpu, item: data.resources.cpu },
    { label: "Memory", icon: MemoryStick, item: data.resources.memory },
    { label: "Disk", icon: HardDrive, item: data.resources.disk },
  ];

  return (
    <>
      <PageHeader
        icon={LayoutDashboard}
        title="Dashboard"
        subtitle="Overview of your Telegram bot"
      />

      {/* Bot status */}
      <Panel>
        <div className="flex flex-col items-center gap-1 py-1">
          <div className="flex items-center gap-3">
            <span
              className={`w-3 h-3 rounded-full ${
                data.bot_status.online ? "bg-emerald-500" : "bg-red-500"
              }`}
            />
            <h2
              className={`!text-2xl ${
                data.bot_status.online ? "text-emerald-500" : "text-red-500"
              }`}
            >
              {data.bot_status.name}
            </h2>
          </div>
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <StatCard label="Uptime" value={data.bot_status.uptime} icon={Clock} />
          <StatCard
            label="Latency"
            value={
              data.bot_status.latency
                ? `${data.bot_status.latency.toFixed(0)} ms`
                : "N/A"
            }
            icon={Activity}
            color="blue"
          />
          <StatCard
            label="Groups"
            value={data.bot_status.groups}
            icon={Send}
            color="purple"
          />
          <StatCard
            label="Members"
            value={data.bot_status.users}
            icon={Users}
            color="green"
          />
        </div>
      </Panel>

      {/* Quick stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
        <StatCard label="Total Groups" value={data.group_stats.total} icon={Users} />
        <StatCard
          label="Sonarr Series"
          value={data.media_stats.sonarr_total}
          icon={Tv}
          color="blue"
        />
        <StatCard
          label="Radarr Movies"
          value={data.media_stats.radarr_total}
          icon={Film}
          color="purple"
        />
        <StatCard
          label="Services Running"
          value={`${running}/${data.services.length}`}
          icon={CheckCircle}
          color={running === data.services.length ? "green" : "red"}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 sm:gap-6">
        <Panel title="System Resources" icon={Cpu}>
          <div className="space-y-4">
            {resources.map(({ label, icon: Icon, item }) => (
              <div key={label}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="flex items-center gap-2 text-sm text-theme-text">
                    <Icon className="w-4 h-4 text-theme-primary" /> {label}
                  </span>
                  <span className="adm-num text-sm text-theme-text-muted">
                    {item.percent.toFixed(1)}%
                  </span>
                </div>
                <div className="h-2 rounded-full bg-theme-bg-dark overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${barColor(item.percent)}`}
                    style={{ width: `${Math.min(item.percent, 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Services" icon={Server}>
          <div className="space-y-2">
            {data.services.map((service) => {
              const ok = service.status === "running";
              return (
                <div
                  key={service.name}
                  className="flex items-center justify-between gap-3 px-3 py-2.5 rounded-lg border border-theme bg-theme-bg"
                >
                  <span className="flex items-center gap-2 text-sm text-theme-text">
                    <Send className="w-4 h-4 text-theme-primary" />
                    {service.name}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                      ok
                        ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                        : "bg-red-500/10 text-red-400 border-red-500/30"
                    }`}
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-current" />
                    {service.status.charAt(0).toUpperCase() +
                      service.status.slice(1)}
                  </span>
                </div>
              );
            })}
          </div>
        </Panel>
      </div>
    </>
  );
}
