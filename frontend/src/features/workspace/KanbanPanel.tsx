import { useEffect, useState } from "react";
import Modal from "../../components/ui/Modal";
import type { CurrentUser } from "../auth/types";
import { projectsApi } from "../projects/api";
import type { ProjectSummary } from "../projects/types";
import { tasksApi } from "../tasks/api";
import type { TaskDetail, TaskStatus, TaskSummary } from "../tasks/types";
import { allPages, fieldClass } from "./api";

const columns: { id: TaskStatus; label: string }[] = [
  { id: "backlog", label: "Backlog" },
  { id: "todo", label: "To Do" },
  { id: "in_progress", label: "In Progress" },
  { id: "blocked", label: "Blocked" },
  { id: "in_review", label: "In Review" },
  { id: "done", label: "Done" },
  { id: "cancelled", label: "Cancelled" },
];

export default function KanbanPanel({
  user,
  onReady,
}: {
  user: CurrentUser;
  onReady?: () => void;
}) {
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [project, setProject] = useState("");
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState<TaskDetail | null>(null);
  const [notes, setNotes] = useState("");
  const [reviewNotes, setReviewNotes] = useState("");
  const isAdmin = user.role === "admin" || user.role === "co_admin";
  useEffect(() => {
    let active = true;
    Promise.all([
      allPages((page) => tasksApi.list({ project, page })),
      allPages((page) => projectsApi.list({ page })),
    ])
      .then(([rows, options]) => {
        if (active) {
          setTasks(rows);
          setProjects(options);
          setError("");
        }
      })
      .catch((err: unknown) => {
        if (active)
          setError(
            err instanceof Error ? err.message : "Could not load Kanban.",
          );
      })
      .finally(() => {
        if (active) onReady?.();
      });
    return () => {
      active = false;
    };
  }, [project, revision, onReady]);
  async function open(task: TaskSummary) {
    setError("");
    setNotes("");
    setReviewNotes("");
    try {
      setSelected(await tasksApi.get(task.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open task.");
    }
  }
  async function move(task: TaskSummary, status: TaskStatus) {
    if (busy || task.status === status) return;
    if (status === "in_review") {
      if (task.assignee !== user.id) {
        setError("Only the assignee can submit completion notes.");
        return;
      }
      await open(task);
      return;
    }
    if (status === "done") {
      if (!isAdmin || task.status !== "in_review") {
        setError(
          "Done requires completion notes and Administrator or Co-Administrator approval.",
        );
        return;
      }
      await open(task);
      return;
    }
    setBusy(true);
    setError("");
    try {
      await tasksApi.changeStatus(task.id, status);
      setRevision((value) => value + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not move task.");
    } finally {
      setBusy(false);
    }
  }
  async function complete(action: "submit" | "approve" | "decline") {
    if (!selected) return;
    const pending = selected.completions.find(
      (row) => row.status === "pending",
    );
    setBusy(true);
    setError("");
    try {
      if (action === "submit")
        await tasksApi.submitCompletion(selected.id, notes.trim());
      else if (pending && action === "approve")
        await tasksApi.approveCompletion(selected.id, pending.id);
      else if (pending)
        await tasksApi.declineCompletion(
          selected.id,
          pending.id,
          reviewNotes.trim(),
        );
      setSelected(null);
      setRevision((value) => value + 1);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not update completion.",
      );
    } finally {
      setBusy(false);
    }
  }
  const pending = selected?.completions.find((row) => row.status === "pending");
  return (
    <div className="min-w-0 space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="block text-sm font-semibold">
          Project
          <select
            className={fieldClass}
            value={project}
            onChange={(event) => setProject(event.target.value)}
          >
            <option value="">All visible projects</option>
            {projects.map((row) => (
              <option key={row.id} value={row.id}>
                {row.name}
              </option>
            ))}
          </select>
        </label>
        <button
          className="btn-primary px-4 py-2 text-xs"
          onClick={() => setRevision((value) => value + 1)}
        >
          Refresh board
        </button>
      </div>
      <p className="text-sm text-secondary">
        Drag cards or use Move task. In Review requires completion notes; Done
        requires approval.
      </p>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">
          {error}
        </p>
      )}
      <div
        className="max-w-full overflow-x-auto pb-3"
        aria-label="Task Kanban board"
      >
        <div className="flex w-max items-start gap-4">
          {columns.map((column) => (
            <section
              key={column.id}
              aria-label={column.label}
              className="w-64 shrink-0 rounded-xl border border-border bg-light p-3"
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault();
                const id = event.dataTransfer.getData("text/plain");
                const task = tasks.find((row) => row.id === id);
                if (task) void move(task, column.id);
              }}
            >
              <h3 className="mb-3 flex justify-between text-sm font-bold">
                {column.label}
                <span>
                  {tasks.filter((row) => row.status === column.id).length}
                </span>
              </h3>
              <div className="space-y-3">
                {tasks
                  .filter((row) => row.status === column.id)
                  .map((task) => (
                    <article
                      key={task.id}
                      draggable={!busy}
                      onDragStart={(event) =>
                        event.dataTransfer.setData("text/plain", task.id)
                      }
                      className="rounded-lg border border-border bg-white p-3 shadow-sm"
                    >
                      <button
                        className="w-full break-words text-left text-sm font-bold underline-offset-4 hover:underline"
                        onClick={() => void open(task)}
                      >
                        {task.title}
                      </button>
                      <p className="mt-2 break-words text-xs text-secondary">
                        {task.project_name}
                      </p>
                      <p className="mt-1 text-xs">
                        {task.assignee_name ||
                          task.assignee_email ||
                          "Unassigned"}{" "}
                        · {task.priority}
                      </p>
                      <p className="mt-1 text-xs">
                        Due {task.due_date || "not set"}
                      </p>
                      <label className="mt-2 block text-xs">
                        Move task
                        <select
                          aria-label={`Move ${task.title}`}
                          className={fieldClass}
                          disabled={busy}
                          value={task.status}
                          onChange={(event) =>
                            void move(task, event.target.value as TaskStatus)
                          }
                        >
                          {columns.map((target) => (
                            <option key={target.id} value={target.id}>
                              {target.label}
                            </option>
                          ))}
                        </select>
                      </label>
                    </article>
                  ))}
                {!tasks.some((row) => row.status === column.id) && (
                  <p className="py-5 text-center text-xs text-secondary">
                    No tasks
                  </p>
                )}
              </div>
            </section>
          ))}
        </div>
      </div>
      {selected && (
        <Modal
          title={selected.title}
          eyebrow="Kanban task"
          onClose={() => setSelected(null)}
        >
          <p className="text-sm text-secondary">
            {selected.project_name} · {selected.status.replaceAll("_", " ")} ·
            Due {selected.due_date || "not set"}
          </p>
          <p className="mt-4 whitespace-pre-wrap text-sm">
            {selected.description || "No description."}
          </p>
          <ul className="mt-5 space-y-3">
            {selected.completions.map((row) => (
              <li className="rounded-lg bg-cream p-3 text-sm" key={row.id}>
                <p className="font-semibold capitalize">
                  {row.status.replaceAll("_", " ")}
                </p>
                <p className="whitespace-pre-wrap">{row.documentation}</p>
                {row.review_notes && (
                  <p className="mt-2">Review: {row.review_notes}</p>
                )}
              </li>
            ))}
          </ul>
          {selected.assignee === user.id &&
            ["backlog", "todo", "in_progress", "blocked"].includes(
              selected.status,
            ) && (
              <form
                className="mt-5"
                onSubmit={(event) => {
                  event.preventDefault();
                  void complete("submit");
                }}
              >
                <label className="text-sm font-semibold">
                  Completion notes
                  <textarea
                    className={fieldClass}
                    required
                    value={notes}
                    onChange={(event) => setNotes(event.target.value)}
                  />
                </label>
                <button
                  disabled={busy || !notes.trim()}
                  className="btn-primary mt-3"
                >
                  Submit for review
                </button>
              </form>
            )}
          {isAdmin && pending && (
            <div className="mt-5 space-y-3">
              <label className="text-sm font-semibold">
                Review notes
                <textarea
                  className={fieldClass}
                  value={reviewNotes}
                  onChange={(event) => setReviewNotes(event.target.value)}
                />
              </label>
              <div className="flex flex-wrap gap-3">
                <button
                  disabled={busy}
                  onClick={() => void complete("approve")}
                  className="btn-primary"
                >
                  Approve completion
                </button>
                <button
                  disabled={busy || !reviewNotes.trim()}
                  onClick={() => void complete("decline")}
                  className="btn-secondary"
                >
                  Decline with notes
                </button>
              </div>
            </div>
          )}
          {selected.status === "in_review" && !isAdmin && (
            <p className="mt-4 text-sm text-secondary">
              Awaiting Administrator or Co-Administrator approval.
            </p>
          )}
          {error && (
            <p role="alert" className="mt-3 text-sm text-red-700">
              {error}
            </p>
          )}
        </Modal>
      )}
    </div>
  );
}
