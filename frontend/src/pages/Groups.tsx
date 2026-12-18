import { useEffect, useState } from "react";
import {
  Users,
  Moon,
  Pause,
  Play,
  Languages,
  ShieldCheck,
  Activity,
  Clock,
  RefreshCw,
} from "lucide-react";
import api from "@/lib/api";
import { useCache } from "@/contexts/CacheContext";
import LoadingSpinner from "@/components/LoadingSpinner";
import PageHeader from "@/components/PageHeader";
import Panel from "@/components/Panel";
import StatCard from "@/components/StatCard";

interface GroupStats {
  member_count: number;
  admin_count: number;
  created_at?: string;
  last_activity?: string;
}

interface GroupItem {
  id: number;
  group_chat_id: number;
  group_name?: string;
  language?: string;
  night_mode_enabled: boolean;
  pause_active: boolean;
  stats?: GroupStats;
}

interface NightModeSettings {
  NIGHTMODE_START: string;
  NIGHTMODE_END: string;
}

const CACHE_TTL = 2 * 60 * 1000; // 2 minutes

export default function Groups() {
  const cache = useCache();
  const [groups, setGroups] = useState<GroupItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [nightModeSettings, setNightModeSettings] =
    useState<NightModeSettings | null>(null);

  useEffect(() => {
    fetchGroups();
    fetchNightModeSettings();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fetchNightModeSettings = async () => {
    try {
      const response = await api.get("/settings/");
      if (response.data.nightmode) {
        setNightModeSettings(response.data.nightmode);
      }
    } catch (error) {
      console.error("Failed to fetch night mode settings:", error);
    }
  };

  const fetchGroups = async () => {
    const cachedGroups = cache.get<GroupItem[]>("groups");

    if (cachedGroups && !cache.isStale("groups", CACHE_TTL)) {
      setGroups(cachedGroups);
      setLoading(false);
      return;
    }

    try {
      const response = await api.get("/groups/");
      const groupsData = response.data.groups;
      setGroups(groupsData);
      cache.set("groups", groupsData, CACHE_TTL);
    } catch (error) {
      console.error("Failed to fetch groups:", error);
    } finally {
      setLoading(false);
    }
  };

  const updateGroups = (updated: GroupItem[]) => {
    setGroups(updated);
    cache.set("groups", updated, CACHE_TTL);
  };

  const toggleNightMode = async (group: GroupItem) => {
    try {
      await api.post("/groups/update", {
        group_chat_id: group.group_chat_id,
        field: "night_mode_enabled",
        value: !group.night_mode_enabled,
      });
      updateGroups(
        groups.map((g) =>
          g.id === group.id
            ? { ...g, night_mode_enabled: !g.night_mode_enabled }
            : g,
        ),
      );
    } catch (error) {
      console.error("Failed to update group:", error);
    }
  };

  const togglePause = async (group: GroupItem) => {
    try {
      await api.post("/groups/pause", {
        group_chat_id: group.group_chat_id,
        pause: !group.pause_active,
      });
      updateGroups(
        groups.map((g) =>
          g.id === group.id ? { ...g, pause_active: !g.pause_active } : g,
        ),
      );
    } catch (error) {
      console.error("Failed to toggle pause:", error);
    }
  };

  const refreshMemberCounts = async () => {
    setRefreshing(true);
    try {
      await api.post("/groups/refresh");
      // Wait a bit for the background task to complete, then refetch
      setTimeout(async () => {
        cache.remove("groups");
        await fetchGroups();
        setRefreshing(false);
      }, 3000);
    } catch (error) {
      console.error("Failed to refresh:", error);
      setRefreshing(false);
    }
  };

  if (loading) {
    return <LoadingSpinner message="Loading groups..." />;
  }

  return (
    <>
      <PageHeader
        icon={Users}
        title="Groups"
        subtitle="Manage your Telegram groups"
        actions={
          <button
            onClick={refreshMemberCounts}
            disabled={refreshing}
            className="adm-btn w-full sm:w-auto"
            title="Refresh member counts from Telegram"
          >
            <RefreshCw className={refreshing ? "animate-spin" : ""} />
            {refreshing ? "Refreshing..." : "Refresh"}
          </button>
        }
      />

      {groups.length === 0 ? (
        <Panel>
          <div className="flex flex-col items-center text-center py-10 text-theme-text-muted">
            <Users className="w-14 h-14 mb-4 opacity-40" />
            <h3 className="text-theme-text">No groups configured yet</h3>
            <p className="text-sm mt-1">
              Set Group Chat ID in Settings (or use /set_group_id in the group)
            </p>
          </div>
        </Panel>
      ) : (
        groups.map((group) => {
          const status = group.pause_active
            ? { label: "Paused", color: "red" as const }
            : group.night_mode_enabled
              ? { label: "Auto Night Mode", color: "primary" as const }
              : { label: "Active", color: "green" as const };

          return (
            <Panel
              key={group.id}
              title={group.group_name || `Group ${group.group_chat_id}`}
              actions={
                <>
                  <button
                    onClick={() => togglePause(group)}
                    className={`adm-btn ${group.pause_active ? "adm-btn-danger" : ""}`}
                    title={group.pause_active ? "Resume group" : "Pause group"}
                  >
                    {group.pause_active ? <Play /> : <Pause />}
                    {group.pause_active ? "Resume" : "Pause"}
                  </button>
                  <button
                    onClick={() => toggleNightMode(group)}
                    className={`adm-btn ${group.night_mode_enabled ? "adm-btn-warn" : ""}`}
                    title={
                      group.night_mode_enabled
                        ? "Disable auto night mode"
                        : "Enable auto night mode"
                    }
                  >
                    <Moon />
                    {group.night_mode_enabled ? "Auto" : "Manual"}
                  </button>
                </>
              }
            >
              <p className="adm-num text-xs text-theme-text-muted -mt-2">
                ID: {group.group_chat_id}
              </p>

              {group.stats && (
                <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-3">
                  <StatCard
                    label="Members"
                    value={group.stats.member_count}
                    icon={Users}
                  />
                  <StatCard
                    label="Admins"
                    value={group.stats.admin_count}
                    icon={ShieldCheck}
                    color="blue"
                  />
                  <StatCard
                    label="TMDB Language"
                    value={(group.language || "en").toUpperCase()}
                    icon={Languages}
                    color="purple"
                  />
                  <StatCard
                    label="Status"
                    value={status.label}
                    icon={Activity}
                    color={status.color}
                  />
                </div>
              )}

              {group.night_mode_enabled &&
                nightModeSettings &&
                !group.pause_active && (
                  <p className="flex items-center gap-2 text-xs text-theme-text-muted">
                    <Clock className="w-4 h-4 text-theme-primary" />
                    Night mode{" "}
                    <span className="adm-num text-theme-text">
                      {nightModeSettings.NIGHTMODE_START} -{" "}
                      {nightModeSettings.NIGHTMODE_END}
                    </span>
                  </p>
                )}
            </Panel>
          );
        })
      )}
    </>
  );
}
