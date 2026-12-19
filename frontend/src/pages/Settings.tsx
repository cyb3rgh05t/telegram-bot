import { useEffect, useState } from "react";
import {
  Settings as SettingsIcon,
  Save,
  Eye,
  EyeOff,
  Loader2,
  Bot,
  Tv,
  Film,
  Clapperboard,
  Moon,
} from "lucide-react";
import type { ReactNode } from "react";
import api from "@/lib/api";
import { useCache } from "@/contexts/CacheContext";
import LoadingSpinner from "@/components/LoadingSpinner";
import PageHeader from "@/components/PageHeader";
import Panel from "@/components/Panel";

export interface SettingsData {
  bot: Record<string, string | number | boolean | string[]>;
  commands: Record<string, string>;
  welcome: Record<string, string>;
  nightmode: Record<string, string>;
  tmdb: Record<string, string>;
  sonarr: Record<string, string>;
  radarr: Record<string, string>;
  web: Record<string, string | number | boolean>;
}

type Section = keyof SettingsData;

const CACHE_TTL = 10 * 60 * 1000; // 10 minutes

const LANGUAGES = [
  ["de", "Deutsch (de)"],
  ["en", "English (en)"],
  ["es", "Español (es)"],
  ["fr", "Français (fr)"],
  ["it", "Italiano (it)"],
  ["pt", "Português (pt)"],
  ["ru", "Русский (ru)"],
  ["ja", "日本語 (ja)"],
  ["ko", "한국어 (ko)"],
  ["zh", "中文 (zh)"],
];

function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div>
      <label className="adm-form-label">{label}</label>
      {children}
      {hint && <p className="adm-hint">{hint}</p>}
    </div>
  );
}

export default function Settings() {
  const cache = useCache();
  const [settings, setSettings] = useState<SettingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [restarting, setRestarting] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(
    null,
  );
  const [shown, setShown] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const fetchSettings = async () => {
      const cached = cache.get<SettingsData>("settings");
      if (cached && !cache.isStale("settings", CACHE_TTL)) {
        setSettings(cached);
        setLoading(false);
        return;
      }
      try {
        const response = await api.get<SettingsData>("/settings/");
        setSettings(response.data);
        cache.set("settings", response.data, CACHE_TTL);
      } catch (error) {
        console.error("Failed to fetch settings:", error);
      } finally {
        setLoading(false);
      }
    };
    fetchSettings();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSave = async () => {
    if (!settings) return;
    setSaving(true);
    setMessage(null);

    try {
      const response = await api.post("/settings/save", settings);
      cache.set("settings", settings, CACHE_TTL);

      if (response.data.restarting) {
        setRestarting(true);
        setMessage({ ok: true, text: "Settings saved! Bot is restarting..." });
        setTimeout(() => window.location.reload(), 5000);
      } else {
        setMessage({ ok: true, text: "Settings saved successfully!" });
        setTimeout(() => setMessage(null), 3000);
      }
    } catch {
      setMessage({ ok: false, text: "Failed to save settings" });
    } finally {
      setSaving(false);
    }
  };

  const update = (
    section: Section,
    key: string,
    value: string | number | boolean,
  ) => {
    if (!settings) return;
    setSettings({
      ...settings,
      [section]: { ...settings[section], [key]: value },
    });
  };

  if (loading || !settings) {
    return <LoadingSpinner message="Loading settings..." />;
  }

  const text = (section: Section, key: string, placeholder?: string) => (
    <input
      type="text"
      className="adm-field"
      placeholder={placeholder}
      value={String((settings[section] as Record<string, unknown>)[key] ?? "")}
      onChange={(e) => update(section, key, e.target.value)}
    />
  );

  const secret = (section: Section, key: string) => {
    const id = `${section}.${key}`;
    return (
      <div className="relative">
        <input
          type={shown[id] ? "text" : "password"}
          className="adm-field !pr-11"
          value={String((settings[section] as Record<string, unknown>)[key] ?? "")}
          onChange={(e) => update(section, key, e.target.value)}
          autoComplete="off"
        />
        <button
          type="button"
          onClick={() => setShown({ ...shown, [id]: !shown[id] })}
          className="absolute inset-y-0 right-0 px-3 text-theme-text-muted hover:text-theme-text"
          title={shown[id] ? "Hide" : "Show"}
        >
          {shown[id] ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
        </button>
      </div>
    );
  };

  const adminIds = Array.isArray(settings.bot.ADMIN_IDS)
    ? settings.bot.ADMIN_IDS.join(", ")
    : String(settings.bot.ADMIN_IDS ?? "");

  return (
    <>
      <PageHeader
        icon={SettingsIcon}
        title="Settings"
        subtitle="Configure your Telegram bot"
        actions={
          <button
            onClick={handleSave}
            disabled={saving || restarting}
            className="adm-btn adm-btn-primary w-full sm:w-auto"
          >
            {saving || restarting ? <Loader2 className="animate-spin" /> : <Save />}
            {restarting ? "Restarting..." : saving ? "Saving..." : "Save Settings"}
          </button>
        }
      />

      {message && (
        <div
          className={`px-4 py-3 rounded-lg border text-sm font-semibold ${
            message.ok
              ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-400"
              : "bg-red-500/10 border-red-500/30 text-red-400"
          }`}
        >
          {message.text}
        </div>
      )}

      <Panel title="Bot Configuration" icon={Bot}>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Field label="Bot Token">{secret("bot", "TOKEN")}</Field>
          <Field label="Timezone">{text("bot", "TIMEZONE", "Europe/Berlin")}</Field>
          <Field
            label="Group Chat ID"
            hint="Takes precedence over /set_group_id. Night mode and admin commands only apply to this group."
          >
            {text("bot", "GROUP_CHAT_ID", "-1001234567890")}
          </Field>
          <Field
            label="Admin IDs"
            hint="Comma separated Telegram user IDs. These users may use the admin commands in the private chat with the bot."
          >
            <input
              type="text"
              className="adm-field"
              placeholder="123456789, 987654321"
              value={adminIds}
              onChange={(e) => update("bot", "ADMIN_IDS", e.target.value)}
            />
          </Field>
          <Field label="Log Level">
            <select
              className="adm-field"
              value={String(settings.bot.LOG_LEVEL || "INFO")}
              onChange={(e) => update("bot", "LOG_LEVEL", e.target.value)}
            >
              {["DEBUG", "INFO", "WARNING", "ERROR"].map((level) => (
                <option key={level} value={level}>
                  {level}
                </option>
              ))}
            </select>
          </Field>
        </div>
      </Panel>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 sm:gap-6">
        <Panel title="Sonarr Configuration" icon={Tv}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field label="Sonarr URL">{text("sonarr", "URL", "http://sonarr:8989")}</Field>
            <Field label="API Key">{secret("sonarr", "API_KEY")}</Field>
            <Field label="Quality Profile">{text("sonarr", "QUALITY_PROFILE_NAME")}</Field>
            <Field label="Root Folder Path">{text("sonarr", "ROOT_FOLDER_PATH", "/tv")}</Field>
          </div>
        </Panel>

        <Panel title="Radarr Configuration" icon={Film}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field label="Radarr URL">{text("radarr", "URL", "http://radarr:7878")}</Field>
            <Field label="API Key">{secret("radarr", "API_KEY")}</Field>
            <Field label="Quality Profile">{text("radarr", "QUALITY_PROFILE_NAME")}</Field>
            <Field label="Root Folder Path">{text("radarr", "ROOT_FOLDER_PATH", "/movies")}</Field>
          </div>
        </Panel>

        <Panel title="TMDB Configuration" icon={Clapperboard}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field label="TMDB API Key">{secret("tmdb", "API_KEY")}</Field>
            <Field label="Default Language">
              <select
                className="adm-field"
                value={settings.tmdb.DEFAULT_LANGUAGE || "en"}
                onChange={(e) => update("tmdb", "DEFAULT_LANGUAGE", e.target.value)}
              >
                {LANGUAGES.map(([code, name]) => (
                  <option key={code} value={code}>
                    {name}
                  </option>
                ))}
              </select>
            </Field>
          </div>
        </Panel>

        <Panel title="Night Mode Configuration" icon={Moon}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Field label="Start Time">
              <input
                type="time"
                className="adm-field adm-num"
                value={settings.nightmode.NIGHTMODE_START || "00:00"}
                onChange={(e) => update("nightmode", "NIGHTMODE_START", e.target.value)}
              />
            </Field>
            <Field label="End Time">
              <input
                type="time"
                className="adm-field adm-num"
                value={settings.nightmode.NIGHTMODE_END || "08:00"}
                onChange={(e) => update("nightmode", "NIGHTMODE_END", e.target.value)}
              />
            </Field>
          </div>
        </Panel>
      </div>
    </>
  );
}
