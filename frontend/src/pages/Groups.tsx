import { useEffect, useState } from "react";
import api from "@/lib/api";
import { useCache } from "@/contexts/CacheContext";
import LoadingSpinner from "@/components/LoadingSpinner";
import { FontAwesomeIcon } from "@fortawesome/react-fontawesome";
import {
  faUsers,
  faMoon,
  faPause,
  faPlay,
  faLanguage,
  faUserShield,
  faChartBar,
  faClock,
  faSync,
} from "@fortawesome/free-solid-svg-icons";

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
    // Check cache first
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

  const toggleNightMode = async (group: GroupItem) => {
    try {
      await api.post("/groups/update", {
        group_chat_id: group.group_chat_id,
        field: "night_mode_enabled",
        value: !group.night_mode_enabled,
      });

      const updatedGroups = groups.map((g) =>
        g.id === group.id
          ? { ...g, night_mode_enabled: !g.night_mode_enabled }
          : g,
      );

      setGroups(updatedGroups);
      // Update cache with new data
      cache.set("groups", updatedGroups, CACHE_TTL);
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

      const updatedGroups = groups.map((g) =>
        g.id === group.id ? { ...g, pause_active: !g.pause_active } : g,
      );

      setGroups(updatedGroups);
      // Update cache with new data
      cache.set("groups", updatedGroups, CACHE_TTL);
    } catch (error) {
      console.error("Failed to toggle pause:", error);
    }
  };

  const refreshMemberCounts = async () => {
    setRefreshing(true);
    try {
      await api.post("/groups/refresh");
      // Wait a bit for background task to complete, then refetch
      setTimeout(async () => {
        cache.remove("groups"); // Clear cache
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
    <div className="groups-page">
      <div className="page-header">
        <h1>
          <FontAwesomeIcon icon={faUsers} /> Groups
        </h1>
        <div className="header-actions">
          <button
            onClick={refreshMemberCounts}
            disabled={refreshing}
            className="btn btn-secondary"
            title="Refresh member counts from Telegram"
          >
            <FontAwesomeIcon icon={faSync} spin={refreshing} />
            {refreshing ? " Refreshing..." : " Refresh"}
          </button>
        </div>
      </div>
      <p className="subtitle">Manage your Telegram groups</p>

      <div className="card">
        <div className="card-body">
          {groups.length === 0 ? (
            <div className="empty-state">
              <FontAwesomeIcon icon={faUsers} className="text-6xl mb-4" />
              <h3>No groups configured yet</h3>
              <p>Set bot.GROUP_CHAT_ID in Settings (or use /set_group_id in the group)</p>
            </div>
          ) : (
            <div className="groups-list">
              {groups.map((group) => (
                <div key={group.id} className="group-card">
                  <div className="group-header">
                    <div className="group-info">
                      <h3 className="group-name">
                        {group.group_name || `Group ${group.group_chat_id}`}
                      </h3>
                      <p className="group-id">ID: {group.group_chat_id}</p>
                    </div>
                    <div className="group-actions">
                      <button
                        onClick={() => togglePause(group)}
                        className={`btn btn-sm ${
                          group.pause_active ? "btn-danger" : "btn-outline"
                        }`}
                        title={
                          group.pause_active ? "Resume group" : "Pause group"
                        }
                      >
                        <FontAwesomeIcon
                          icon={group.pause_active ? faPlay : faPause}
                        />
                        {group.pause_active ? "Resume" : "Pause"}
                      </button>
                      <button
                        onClick={() => toggleNightMode(group)}
                        className={`btn btn-sm ${
                          group.night_mode_enabled
                            ? "btn-warning"
                            : "btn-outline"
                        }`}
                        title={
                          group.night_mode_enabled
                            ? "Disable auto night mode"
                            : "Enable auto night mode"
                        }
                      >
                        <FontAwesomeIcon icon={faMoon} />
                        {group.night_mode_enabled ? "Auto" : "Manual"}
                      </button>
                    </div>
                  </div>

                  {/* Statistics */}
                  {group.stats && (
                    <div className="group-stats">
                      <div className="stat-item">
                        <FontAwesomeIcon icon={faUsers} className="stat-icon" />
                        <div className="stat-content">
                          <span className="stat-label">Members</span>
                          <span className="stat-value">
                            {group.stats.member_count}
                          </span>
                        </div>
                      </div>
                      <div className="stat-item">
                        <FontAwesomeIcon
                          icon={faUserShield}
                          className="stat-icon"
                        />
                        <div className="stat-content">
                          <span className="stat-label">Admins</span>
                          <span className="stat-value">
                            {group.stats.admin_count}
                          </span>
                        </div>
                      </div>
                      <div className="stat-item">
                        <FontAwesomeIcon
                          icon={faLanguage}
                          className="stat-icon"
                        />
                        <div className="stat-content">
                          <span className="stat-label">TMDB Language</span>
                          <span className="stat-value">
                            {group.language || "en"}
                          </span>
                        </div>
                      </div>
                      <div className="stat-item">
                        <FontAwesomeIcon
                          icon={faChartBar}
                          className="stat-icon"
                        />
                        <div className="stat-content">
                          <span className="stat-label">Status</span>
                          <span
                            className={`stat-value ${
                              group.pause_active
                                ? "text-danger"
                                : group.night_mode_enabled
                                  ? "text-warning"
                                  : "text-success"
                            }`}
                          >
                            {group.pause_active
                              ? "Paused"
                              : group.night_mode_enabled
                                ? "Auto Night Mode"
                                : "Active"}
                          </span>
                          {group.night_mode_enabled &&
                            nightModeSettings &&
                            !group.pause_active && (
                              <span className="stat-time">
                                <FontAwesomeIcon icon={faClock} />{" "}
                                {nightModeSettings.NIGHTMODE_START} -{" "}
                                {nightModeSettings.NIGHTMODE_END}
                              </span>
                            )}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
