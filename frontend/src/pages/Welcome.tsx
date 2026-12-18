import { useEffect, useRef, useState } from "react";
import {
  MessageSquare,
  Save,
  Loader2,
  Bold,
  Italic,
  Link as LinkIcon,
  RotateCcw,
  Send,
  Image as ImageIcon,
} from "lucide-react";
import api from "@/lib/api";
import { useCache } from "@/contexts/CacheContext";
import LoadingSpinner from "@/components/LoadingSpinner";
import PageHeader from "@/components/PageHeader";
import Panel from "@/components/Panel";
import type { SettingsData } from "@/pages/Settings";
import {
  escapeHtml,
  renderTelegramHtml,
  visibleLength,
} from "@/lib/telegramHtml";

// Same default as the bot (bot.py: DEFAULT_WELCOME_MESSAGE)
const DEFAULT_MESSAGE =
  "🎉 Howdy, <b>{full_name}</b>!\n\n" +
  "Vielen Dank, dass du diesen <b>Service</b> ausgewählt hast ❤️.\n\n" +
  "Username: <b>{username}</b>\n" +
  "Beitritt: <b>{date_time}</b>\n\n" +
  "Wir hoffen, du hast eine gute Unterhaltung mit <b>StreamNet TV</b>.\n\n" +
  "Bei Fragen einfach in den verschiedenen <b>Kategorien</b> schreiben.\n\n" +
  "Happy streamnet-ing 📺";

const PLACEHOLDERS: [string, string][] = [
  ["{full_name}", "Max Mustermann"],
  ["{first_name}", "Max"],
  ["{username}", "@maxmuster"],
  ["{date_time}", ""],
  ["{group_name}", "StreamNet TV"],
];

function sampleValues(): Record<string, string> {
  const values: Record<string, string> = {};
  PLACEHOLDERS.forEach(([token, sample]) => {
    values[token] = sample;
  });
  values["{date_time}"] = new Date().toLocaleString("de-DE");
  return values;
}

export default function Welcome() {
  const cache = useCache();
  const [settings, setSettings] = useState<SettingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(
    null,
  );
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    api
      .get<SettingsData>("/settings/")
      .then((response) => setSettings(response.data))
      .catch((error) => console.error("Failed to fetch settings:", error))
      .finally(() => setLoading(false));
  }, []);

  if (loading || !settings) {
    return <LoadingSpinner message="Loading welcome message..." />;
  }

  const welcome = settings.welcome || {};
  const template = welcome.MESSAGE ?? DEFAULT_MESSAGE;

  const setField = (key: string, value: string) =>
    setSettings({ ...settings, welcome: { ...welcome, [key]: value } });

  // Replace the current selection (or insert at the cursor) in the message text
  const edit = (build: (selected: string) => string) => {
    const el = textareaRef.current;
    if (!el) return;
    const { selectionStart: start, selectionEnd: end } = el;
    const inserted = build(template.slice(start, end));
    setField("MESSAGE", template.slice(0, start) + inserted + template.slice(end));
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(start + inserted.length, start + inserted.length);
    });
  };

  const wrap = (open: string, close: string) =>
    edit((selected) => `${open}${selected}${close}`);

  const handleSave = async () => {
    setSaving(true);
    setMessage(null);
    try {
      await api.post("/settings/save", settings);
      cache.remove("settings");
      setMessage({
        ok: true,
        text: "Saved! The bot is restarting, test it with /welcome in the private chat.",
      });
    } catch {
      setMessage({ ok: false, text: "Failed to save the welcome message" });
    } finally {
      setSaving(false);
    }
  };

  // Preview: placeholders replaced with escaped sample data (like bot.py does)
  let previewSource = template;
  Object.entries(sampleValues()).forEach(([token, value]) => {
    previewSource = previewSource.split(token).join(escapeHtml(value));
  });

  const length = visibleLength(previewSource);
  const buttons = [
    { text: welcome.BUTTON1_TEXT || "StreamNet TV Store", url: welcome.BUTTON_URL },
    { text: welcome.BUTTON2_TEXT || "StreamNet Club Spende", url: welcome.SUPPORT_URL },
  ].filter((b) => (b.url || "").trim() !== "");
  const imageUrl = (welcome.IMAGE_URL || "").trim();

  const toolButton = "adm-btn !min-h-[28px] !px-2.5";

  return (
    <>
      <PageHeader
        icon={MessageSquare}
        title="Welcome Message"
        subtitle="Sent to every new member. Preview it in Telegram with /welcome (admins, also in the private chat)."
        actions={
          <button
            onClick={handleSave}
            disabled={saving}
            className="adm-btn adm-btn-primary w-full sm:w-auto"
          >
            {saving ? <Loader2 className="animate-spin" /> : <Save />}
            {saving ? "Saving..." : "Save"}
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

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 sm:gap-6">
        <div className="space-y-4 sm:space-y-6">
          <Panel title="Message" icon={MessageSquare}>
            <div className="flex flex-wrap items-center gap-2">
              <button type="button" className={toolButton} onClick={() => wrap("<b>", "</b>")} title="Bold">
                <Bold />
              </button>
              <button type="button" className={toolButton} onClick={() => wrap("<i>", "</i>")} title="Italic">
                <Italic />
              </button>
              <button
                type="button"
                className={toolButton}
                onClick={() => wrap('<a href="https://">', "</a>")}
                title="Link"
              >
                <LinkIcon />
              </button>
              <span className="w-px h-5 bg-theme-border mx-1" />
              {PLACEHOLDERS.map(([token]) => (
                <button
                  key={token}
                  type="button"
                  className={`${toolButton} adm-num`}
                  onClick={() => edit(() => token)}
                  title="Insert placeholder"
                >
                  {token}
                </button>
              ))}
            </div>

            <textarea
              ref={textareaRef}
              rows={14}
              className="adm-field"
              value={template}
              onChange={(e) => setField("MESSAGE", e.target.value)}
            />

            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="adm-hint !mt-0">
                HTML: &lt;b&gt; &lt;i&gt; &lt;u&gt; &lt;s&gt; &lt;code&gt; &lt;a href="…"&gt;. Line breaks are kept.
              </p>
              <div className="flex items-center gap-3">
                <span
                  className={`adm-num text-xs ${length > 1024 ? "text-amber-400" : "text-theme-text-muted"}`}
                  title={
                    length > 1024
                      ? "Over 1024 characters: image and text are sent as two messages"
                      : "Characters (image caption limit: 1024)"
                  }
                >
                  {length}/1024
                </span>
                <button
                  type="button"
                  className={toolButton}
                  onClick={() => setField("MESSAGE", DEFAULT_MESSAGE)}
                >
                  <RotateCcw /> Default
                </button>
              </div>
            </div>
          </Panel>

          <Panel title="Image & Buttons" icon={ImageIcon}>
            <div>
              <label className="adm-form-label">Image URL</label>
              <input
                type="text"
                className="adm-field"
                placeholder="https://…/banner.png (empty = text only)"
                value={welcome.IMAGE_URL || ""}
                onChange={(e) => setField("IMAGE_URL", e.target.value)}
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="adm-form-label">Button 1 text</label>
                <input
                  type="text"
                  className="adm-field"
                  value={welcome.BUTTON1_TEXT ?? "StreamNet TV Store"}
                  onChange={(e) => setField("BUTTON1_TEXT", e.target.value)}
                />
              </div>
              <div>
                <label className="adm-form-label">Button 1 URL</label>
                <input
                  type="text"
                  className="adm-field"
                  placeholder="https://… (empty = no button)"
                  value={welcome.BUTTON_URL || ""}
                  onChange={(e) => setField("BUTTON_URL", e.target.value)}
                />
              </div>
              <div>
                <label className="adm-form-label">Button 2 text</label>
                <input
                  type="text"
                  className="adm-field"
                  value={welcome.BUTTON2_TEXT ?? "StreamNet Club Spende"}
                  onChange={(e) => setField("BUTTON2_TEXT", e.target.value)}
                />
              </div>
              <div>
                <label className="adm-form-label">Button 2 URL</label>
                <input
                  type="text"
                  className="adm-field"
                  placeholder="https://… (empty = no button)"
                  value={welcome.SUPPORT_URL || ""}
                  onChange={(e) => setField("SUPPORT_URL", e.target.value)}
                />
              </div>
            </div>
          </Panel>
        </div>

        <Panel title="Preview" icon={Send} className="self-start">
          <div className="rounded-xl bg-[#0e1621] p-4">
            <div className="max-w-md mx-auto rounded-2xl rounded-bl-sm bg-[#182533] overflow-hidden text-[14px] text-white">
              {imageUrl && (
                <img
                  src={imageUrl}
                  alt=""
                  className="w-full max-h-64 object-cover bg-black/30"
                  onError={(e) => (e.currentTarget.style.display = "none")}
                />
              )}
              <div className="px-3 py-2.5 whitespace-pre-wrap break-words leading-snug">
                {renderTelegramHtml(previewSource)}
              </div>
            </div>
            {buttons.length > 0 && (
              <div className="max-w-md mx-auto mt-1 space-y-1">
                {buttons.map((button) => (
                  <div
                    key={button.text}
                    className="rounded-lg bg-[#2b5278]/60 text-center text-sm text-white py-2"
                  >
                    {button.text}
                  </div>
                ))}
              </div>
            )}
          </div>
          <p className="adm-hint">
            Placeholders are replaced with sample data here. In Telegram they
            contain the real name and join time of the new member.
          </p>
        </Panel>
      </div>
    </>
  );
}
