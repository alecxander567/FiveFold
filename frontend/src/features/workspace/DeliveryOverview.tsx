import { useEffect, useState } from "react";
import { workspaceApi, manilaTime, type WorkspaceOverview } from "./api";

export default function DeliveryOverview() {
  const [data, setData] = useState<WorkspaceOverview | null>(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    workspaceApi
      .overview()
      .then((result) => {
        if (active) {
          setData(result);
          setError("");
        }
      })
      .catch((err: unknown) => {
        if (active)
          setError(
            err instanceof Error
              ? err.message
              : "Could not load delivery overview.",
          );
      });
    return () => {
      active = false;
    };
  }, [revision]);
  return (
    <section className="mb-6 space-y-4" aria-label="Delivery overview">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-xl font-bold">Delivery overview</h3>
        <button
          className="btn-secondary px-3 py-2 text-xs"
          onClick={() => setRevision((value) => value + 1)}
        >
          Refresh overview
        </button>
      </div>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-700">
          {error}
        </p>
      )}
      {!data && !error && <p role="status">Loading delivery data…</p>}
      {data && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-border bg-light p-4">
              <p className="text-2xl font-bold">{data.project_count}</p>
              <p className="text-sm text-secondary">Visible projects</p>
            </div>
            <div className="rounded-xl border border-border bg-light p-4">
              <p className="text-2xl font-bold">{data.task_count}</p>
              <p className="text-sm text-secondary">Visible tasks</p>
            </div>
            {["in_progress", "in_review"].map((status) => (
              <div
                key={status}
                className="rounded-xl border border-border bg-light p-4"
              >
                <p className="text-2xl font-bold">
                  {data.task_statistics[status] || 0}
                </p>
                <p className="text-sm capitalize text-secondary">
                  {status.replaceAll("_", " ")}
                </p>
              </div>
            ))}
          </div>
          <div className="rounded-xl border border-border bg-light p-4">
            <h4 className="font-bold">Tasks by status</h4>
            <div className="mt-3 flex flex-wrap gap-2">
              {[
                "backlog",
                "todo",
                "in_progress",
                "blocked",
                "in_review",
                "done",
                "cancelled",
              ].map((status) => (
                <span
                  className="rounded-full bg-cream px-3 py-1 text-xs capitalize"
                  key={status}
                >
                  {status.replaceAll("_", " ")}:{" "}
                  <strong>{data.task_statistics[status] || 0}</strong>
                </span>
              ))}
            </div>
          </div>
          <div className="grid min-w-0 gap-4 xl:grid-cols-3">
            <div className="min-w-0 rounded-xl border border-border bg-light p-4">
              <h4 className="font-bold">Project summaries</h4>
              <ul className="mt-3 space-y-3">
                {data.projects.map((row) => (
                  <li
                    key={row.id}
                    className="break-words border-b border-border pb-3"
                  >
                    <p className="font-semibold">{row.name}</p>
                    <p className="text-xs capitalize text-secondary">
                      {row.status.replaceAll("_", " ")}
                    </p>
                    <p className="mt-1 text-sm">
                      {row.summary || "No summary yet."}
                    </p>
                  </li>
                ))}
              </ul>
              {!data.projects.length && (
                <p className="mt-3 text-sm text-secondary">
                  No visible projects yet.
                </p>
              )}
            </div>
            <div className="min-w-0 rounded-xl border border-border bg-light p-4">
              <h4 className="font-bold">Upcoming deadlines</h4>
              <p className="text-xs text-secondary">
                Next 30 days · Asia/Manila
              </p>
              <ul className="mt-3 space-y-3">
                {data.upcoming.map((row) => (
                  <li
                    key={row.id}
                    className="break-words border-b border-border pb-3"
                  >
                    <p className="font-semibold">{row.title}</p>
                    <p className="text-xs text-secondary">
                      {row.start} · {row.project_name}
                    </p>
                  </li>
                ))}
              </ul>
              {!data.upcoming.length && (
                <p className="mt-3 text-sm text-secondary">
                  No upcoming deadlines.
                </p>
              )}
            </div>
            <div className="min-w-0 rounded-xl border border-border bg-light p-4">
              <h4 className="font-bold">Recent activity</h4>
              <ul className="mt-3 space-y-3">
                {data.activity.map((row) => (
                  <li
                    key={row.id}
                    className="break-words border-b border-border pb-3"
                  >
                    <p className="text-sm">{row.summary || row.action}</p>
                    <p className="text-xs text-secondary">
                      {row.project_name} · {manilaTime(row.created_at)}
                    </p>
                  </li>
                ))}
              </ul>
              {!data.activity.length && (
                <p className="mt-3 text-sm text-secondary">
                  No project activity yet.
                </p>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
