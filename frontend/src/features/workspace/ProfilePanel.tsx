import { useEffect, useState, type FormEvent } from "react";
import type { CurrentUser } from "../auth/types";
import { notificationsApi } from "../requests/api";
import type { NotificationPreference } from "../requests/types";
import { fieldClass, workspaceApi } from "./api";

const labels: Record<string, string> = {
  first_name: "First name",
  last_name: "Last name",
  display_name: "Display name",
  phone: "Phone",
  job_title: "Job title",
  bio: "Bio",
};

export default function ProfilePanel({
  onUserChange,
  onReady,
}: {
  onUserChange: (user: CurrentUser) => void;
  onReady?: () => void;
}) {
  const [form, setForm] = useState<Record<string, string> | null>(null);
  const [preferences, setPreferences] = useState<NotificationPreference[]>([]);
  const [password, setPassword] = useState({
    current_password: "",
    password: "",
    confirm_password: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  useEffect(() => {
    let active = true;
    Promise.allSettled([workspaceApi.profile(), notificationsApi.listPreferences()])
      .then(([profileResult, preferencesResult]) => {
        if (!active) return;
        if (profileResult.status === "fulfilled") {
          const user = profileResult.value;
          setForm({
            first_name: user.first_name,
            last_name: user.last_name,
            display_name: user.profile?.display_name || "",
            phone: user.profile?.phone || "",
            job_title: user.profile?.job_title || "",
            bio: user.profile?.bio || "",
            availability_status: user.profile?.availability_status || "available",
          });
        } else {
          setForm(null);
        }
        setPreferences(preferencesResult.status === "fulfilled" ? preferencesResult.value : []);
        setError([
          profileResult.status === "rejected" && "Could not load your profile.",
          preferencesResult.status === "rejected" && "Could not load email preferences.",
        ].filter(Boolean).join(" "));
      })
      .finally(() => {
        if (active) onReady?.();
      });
    return () => {
      active = false;
    };
  }, [onReady]);
  async function save(event: FormEvent) {
    event.preventDefault();
    if (!form) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      onUserChange(await workspaceApi.saveProfile(form));
      setMessage("Profile saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile.");
    } finally {
      setBusy(false);
    }
  }
  async function changePassword(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await workspaceApi.changePassword(password);
      setPassword({ current_password: "", password: "", confirm_password: "" });
      setMessage(result.message);
    } catch (err) {
      setPassword({ current_password: "", password: "", confirm_password: "" });
      setError(
        err instanceof Error ? err.message : "Could not change password.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function toggleEmail(pref: NotificationPreference, enabled: boolean) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await notificationsApi.updatePreference(pref.event_type, {
        email_enabled: enabled,
      });
      setPreferences((rows) =>
        rows.map((row) =>
          row.event_type === pref.event_type
            ? { ...row, email_enabled: enabled }
            : row,
        ),
      );
      setMessage("Email preference saved.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not save preference.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="space-y-5">
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">
          {error}
        </p>
      )}
      {message && (
        <p
          role="status"
          className="rounded-lg bg-emerald-50 p-3 text-emerald-800"
        >
          {message}
        </p>
      )}
      {!form && !error && <p>Loading settings…</p>}
      {form && (
        <form
          onSubmit={save}
          className="rounded-2xl border border-border bg-light p-5"
        >
          <h3 className="mb-4 text-xl font-bold">Your profile</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            {Object.entries(labels).map(([key, label]) => (
              <label className="text-sm font-semibold" key={key}>
                {label}
                {key === "bio" ? (
                  <textarea
                    className={fieldClass}
                    maxLength={10000}
                    value={form[key]}
                    onChange={(event) =>
                      setForm({ ...form, [key]: event.target.value })
                    }
                  />
                ) : (
                  <input
                    className={fieldClass}
                    maxLength={key === "phone" ? 30 : 150}
                    value={form[key]}
                    onChange={(event) =>
                      setForm({ ...form, [key]: event.target.value })
                    }
                  />
                )}
              </label>
            ))}
            <label className="text-sm font-semibold">
              Availability
              <select
                className={fieldClass}
                value={form.availability_status}
                onChange={(event) =>
                  setForm({ ...form, availability_status: event.target.value })
                }
              >
                {["available", "busy", "unavailable"].map((value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <button disabled={busy} className="btn-primary mt-5">
            Save profile
          </button>
        </form>
      )}
      <form
        onSubmit={changePassword}
        className="rounded-2xl border border-border bg-light p-5"
      >
        <h3 className="mb-4 text-xl font-bold">Change password</h3>
        <div className="grid gap-4 sm:grid-cols-3">
          {(["current_password", "password", "confirm_password"] as const).map(
            (key) => (
              <label key={key} className="text-sm font-semibold">
                {key === "password"
                  ? "New password"
                  : key === "current_password"
                    ? "Current password"
                    : "Confirm new password"}
                <input
                  required
                  className={fieldClass}
                  type="password"
                  autoComplete={
                    key === "current_password"
                      ? "current-password"
                      : "new-password"
                  }
                  value={password[key]}
                  onChange={(event) =>
                    setPassword({ ...password, [key]: event.target.value })
                  }
                />
              </label>
            ),
          )}
        </div>
        <button disabled={busy} className="btn-primary mt-5">
          Change password
        </button>
      </form>
      <section className="rounded-2xl border border-border bg-light p-5">
        <h3 className="text-xl font-bold">Email preferences</h3>
        <p className="mt-1 text-sm text-secondary">
          Updates remain available in-app. Choose which types also send email.
        </p>
        <div className="mt-4 divide-y divide-border">
          {preferences.map((pref) => (
            <label
              key={pref.event_type}
              className="flex items-center justify-between gap-4 py-3 text-sm"
            >
              <span className="capitalize">
                {pref.event_type.replaceAll(".", " · ").replaceAll("_", " ")}
              </span>
              <input
                type="checkbox"
                aria-label={`${pref.event_type} email`}
                checked={pref.email_enabled}
                disabled={busy}
                onChange={(event) =>
                  void toggleEmail(pref, event.target.checked)
                }
              />
            </label>
          ))}
        </div>
      </section>
    </div>
  );
}
