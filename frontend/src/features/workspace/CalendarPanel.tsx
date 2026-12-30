import { useEffect, useState, type FormEvent } from "react";
import Modal from "../../components/ui/Modal";
import type { CurrentUser } from "../auth/types";
import { projectsApi } from "../projects/api";
import type { ProjectSummary } from "../projects/types";
import {
  allPages,
  fieldClass,
  manilaDate,
  manilaTime,
  workspaceApi,
  type CalendarItem,
} from "./api";

interface EventForm {
  title: string;
  details: string;
  project: string;
  start: string;
  end: string;
  all_day: boolean;
}
const datePart = (value: string) =>
  value.length === 10 ? value : manilaDate(new Date(value));
const localInput = (value: string) => {
  const date = new Date(new Date(value).getTime() + 8 * 60 * 60 * 1000);
  return date.toISOString().slice(0, 16);
};
const dayAfter = (value: string) => {
  const date = new Date(`${value}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + 1);
  return date.toISOString().slice(0, 10);
};
const dayBefore = (value: string) => {
  const date = new Date(value);
  date.setUTCDate(date.getUTCDate() - 1);
  return manilaDate(date);
};

export default function CalendarPanel({
  user,
  onReady,
}: {
  user: CurrentUser;
  onReady?: () => void;
}) {
  const [month, setMonth] = useState(() => manilaDate().slice(0, 7));
  const [items, setItems] = useState<CalendarItem[]>([]);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [selected, setSelected] = useState<CalendarItem | null>(null);
  const [form, setForm] = useState<EventForm | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [truncated, setTruncated] = useState(false);
  const [revision, setRevision] = useState(0);
  const [view, setView] = useState<"month" | "agenda">("month");
  const isAdmin = user.role === "admin" || user.role === "co_admin";
  const manageable = projects.filter(
    (project) => isAdmin || project.project_lead === user.id,
  );
  const [year, monthNumber] = month.split("-").map(Number);
  const days = new Date(year, monthNumber, 0).getDate();
  const start = `${month}-01`;
  const end = `${month}-${String(days).padStart(2, "0")}`;
  const firstWeekday = new Date(`${start}T12:00:00+08:00`).getUTCDay();
  useEffect(() => {
    let active = true;
    Promise.all([
      workspaceApi.calendar(start, end),
      allPages((page) => projectsApi.list({ page })),
    ])
      .then(([result, options]) => {
        if (active) {
          setItems(result.items);
          setTruncated(result.truncated);
          setProjects(options);
          setError("");
        }
      })
      .catch((err: unknown) => {
        if (active)
          setError(
            err instanceof Error ? err.message : "Could not load calendar.",
          );
      })
      .finally(() => {
        if (active) onReady?.();
      });
    return () => {
      active = false;
    };
  }, [start, end, revision, onReady]);
  function create() {
    const date = manilaDate();
    setError("");
    setEditingId(null);
    setSelected(null);
    setForm({
      title: "",
      details: "",
      project: isAdmin ? "" : manageable[0]?.id || "",
      start: `${date}T09:00`,
      end: `${date}T10:00`,
      all_day: false,
    });
  }
  function edit(item: CalendarItem) {
    setError("");
    setEditingId(item.id);
    setSelected(null);
    setForm({
      title: item.title,
      details: item.details,
      project: item.project || "",
      all_day: item.all_day,
      start: item.all_day ? datePart(item.start) : localInput(item.start),
      end: item.all_day ? dayBefore(item.end) : localInput(item.end),
    });
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    if (!form) return;
    setBusy(true);
    setError("");
    try {
      const payload = {
        title: form.title,
        details: form.details,
        project: form.project || null,
        all_day: form.all_day,
        starts_at: `${form.start}${form.all_day ? "T00:00:00" : ":00"}+08:00`,
        ends_at: `${form.all_day ? `${dayAfter(form.end)}T00:00:00` : `${form.end}:00`}+08:00`,
      };
      if (editingId) await workspaceApi.updateEvent(editingId, payload);
      else await workspaceApi.createEvent(payload);
      setForm(null);
      setRevision((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save event.");
    } finally {
      setBusy(false);
    }
  }
  async function cancel(item: CalendarItem) {
    setBusy(true);
    setError("");
    try {
      await workspaceApi.updateEvent(item.id, { cancelled: true });
      setSelected(null);
      setRevision((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not cancel event.");
    } finally {
      setBusy(false);
    }
  }
  const onDay = (date: string) =>
    items.filter((item) => {
      if (item.source !== "event") return item.start === date;
      const lower = new Date(`${date}T00:00:00+08:00`).getTime();
      return (
        new Date(item.start).getTime() < lower + 86400000 &&
        new Date(item.end).getTime() > lower
      );
    });
  const itemButton = (item: CalendarItem) => (
    <button
      key={item.id}
      onClick={() => {
        setSelected(item);
        setError("");
      }}
      className={`block w-full break-words rounded-md border border-border bg-white p-2 text-left text-xs hover:border-gold ${item.cancelled ? "line-through opacity-60" : ""}`}
    >
      <span className="font-semibold">{item.title}</span>
      <span className="mt-1 block text-secondary">
        {item.project_name}
        {item.cancelled ? " · Cancelled" : ""}
      </span>
    </button>
  );
  return (
    <div className="min-w-0 space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-sm font-semibold">
          Month
          <input
            type="month"
            required
            className={fieldClass}
            value={month}
            onChange={(event) => {
              if (event.target.value) setMonth(event.target.value);
            }}
          />
        </label>
        <button
          className="btn-primary px-4 py-2 text-xs"
          aria-pressed={view === "month"}
          onClick={() => setView("month")}
        >
          Month view
        </button>
        <button
          className="btn-primary px-4 py-2 text-xs"
          aria-pressed={view === "agenda"}
          onClick={() => setView("agenda")}
        >
          Agenda view
        </button>
        <button
          className="btn-primary px-4 py-2 text-xs"
          onClick={() => setRevision((value) => value + 1)}
        >
          Refresh calendar
        </button>
        {(isAdmin || manageable.length > 0) && (
          <button className="btn-primary" onClick={create}>
            Create event
          </button>
        )}
      </div>
      <p className="text-sm text-secondary">
        Asia/Manila · Project dates and task deadlines stay linked to their
        source records.
      </p>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">
          {error}
        </p>
      )}
      {truncated && (
        <p role="alert">
          This month has more than 1,000 entries. Some entries are not shown.
        </p>
      )}
      {view === "month" && (
        <div
          className="hidden min-w-0 grid-cols-7 gap-px overflow-hidden rounded-xl border border-border bg-border sm:grid"
          aria-label="Monthly calendar"
        >
          {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((day) => (
            <div
              key={day}
              className="bg-light p-2 text-center text-xs font-bold"
            >
              {day}
            </div>
          ))}
          {Array.from({ length: firstWeekday }, (_, index) => (
            <div key={`empty-${index}`} className="bg-cream" />
          ))}
          {Array.from({ length: days }, (_, index) => {
            const date = `${month}-${String(index + 1).padStart(2, "0")}`;
            return (
              <div key={date} className="min-w-0 bg-light p-1.5">
                <p className="mb-2 text-xs font-bold">{index + 1}</p>
                <div className="min-h-24 space-y-1">
                  {onDay(date).map(itemButton)}
                </div>
              </div>
            );
          })}
        </div>
      )}
      <div
        className={view === "month" ? "space-y-4 sm:hidden" : "space-y-4"}
        aria-label="Calendar agenda"
      >
        {Array.from({ length: days }, (_, index) => {
          const date = `${month}-${String(index + 1).padStart(2, "0")}`;
          const rows = onDay(date);
          return rows.length ? (
            <section
              key={date}
              className="rounded-xl border border-border bg-light p-4"
            >
              <h3 className="mb-3 text-sm font-bold">{date}</h3>
              <div className="space-y-2">{rows.map(itemButton)}</div>
            </section>
          ) : null;
        })}
        {items.length === 0 && (
          <p className="rounded-xl border border-border bg-light p-8 text-center text-secondary">
            No calendar entries this month.
          </p>
        )}
      </div>
      {selected && (
        <Modal
          title={selected.title}
          eyebrow={selected.project_name}
          onClose={() => setSelected(null)}
        >
          <p className="text-sm">
            {selected.all_day
              ? `${datePart(selected.start)} · All-day`
              : `${manilaTime(selected.start)} – ${manilaTime(selected.end)} · Asia/Manila`}
          </p>
          <p className="mt-4 whitespace-pre-wrap text-sm">{selected.details}</p>
          {selected.cancelled && (
            <p className="mt-4 font-semibold">Cancelled</p>
          )}
          {selected.source !== "event" && (
            <p className="mt-4 text-sm text-secondary">
              Manage this date in its project or task.
            </p>
          )}
          {selected.can_manage && !selected.cancelled && (
            <div className="mt-5 flex flex-wrap gap-3">
              <button className="btn-primary" onClick={() => edit(selected)}>
                Edit event
              </button>
              <button
                disabled={busy}
                className="btn-secondary"
                onClick={() => void cancel(selected)}
              >
                Cancel event
              </button>
            </div>
          )}
          {error && (
            <p role="alert" className="mt-3 text-red-700">
              {error}
            </p>
          )}
        </Modal>
      )}
      {form && (
        <Modal
          title={editingId ? "Edit event" : "Create event"}
          eyebrow="Asia/Manila"
          onClose={() => setForm(null)}
        >
          <form onSubmit={save} className="space-y-4">
            <label className="block text-sm font-semibold">
              Event title
              <input
                className={fieldClass}
                required
                maxLength={200}
                value={form.title}
                onChange={(event) =>
                  setForm({ ...form, title: event.target.value })
                }
              />
            </label>
            <label className="block text-sm font-semibold">
              Audience
              <select
                className={fieldClass}
                value={form.project}
                disabled={Boolean(editingId)}
                onChange={(event) =>
                  setForm({ ...form, project: event.target.value })
                }
              >
                {isAdmin && <option value="">Team-wide</option>}
                {manageable.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.all_day}
                onChange={(event) =>
                  setForm({
                    ...form,
                    all_day: event.target.checked,
                    start: event.target.checked
                      ? form.start.slice(0, 10)
                      : `${form.start}T09:00`,
                    end: event.target.checked
                      ? form.end.slice(0, 10)
                      : `${form.end}T10:00`,
                  })
                }
              />
              All-day event
            </label>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="text-sm font-semibold">
                Starts
                <input
                  className={fieldClass}
                  required
                  type={form.all_day ? "date" : "datetime-local"}
                  value={form.start}
                  onChange={(event) =>
                    setForm({ ...form, start: event.target.value })
                  }
                />
              </label>
              <label className="text-sm font-semibold">
                {form.all_day ? "Last day" : "Ends"}
                <input
                  className={fieldClass}
                  required
                  type={form.all_day ? "date" : "datetime-local"}
                  value={form.end}
                  onChange={(event) =>
                    setForm({ ...form, end: event.target.value })
                  }
                />
              </label>
            </div>
            <label className="block text-sm font-semibold">
              Details
              <textarea
                className={fieldClass}
                maxLength={10000}
                value={form.details}
                onChange={(event) =>
                  setForm({ ...form, details: event.target.value })
                }
              />
            </label>
            <p className="text-xs text-secondary">
              Creating, rescheduling or cancelling sends notifications to the
              audience, respecting email preferences.
            </p>
            {error && (
              <p role="alert" className="text-sm text-red-700">
                {error}
              </p>
            )}
            <button disabled={busy} className="btn-primary">
              Save event
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
}
