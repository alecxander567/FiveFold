import { request, toQuery } from "../../lib/http";
import type { Paginated } from "../../lib/types";
import type { CurrentUser } from "../auth/types";

export interface CalendarItem {
  id: string;
  source: string;
  title: string;
  details: string;
  project: string | null;
  project_name: string;
  start: string;
  end: string;
  all_day: boolean;
  cancelled: boolean;
  can_manage: boolean;
}

export interface EventPayload {
  title: string;
  details: string;
  project: string | null;
  starts_at: string;
  ends_at: string;
  all_day: boolean;
}

export interface WorkspaceOverview {
  project_count: number;
  task_count: number;
  task_statistics: Record<string, number>;
  projects: { id: string; name: string; summary: string; status: string }[];
  upcoming: CalendarItem[];
  activity: {
    id: string;
    project_name: string;
    summary: string;
    action: string;
    created_at: string;
  }[];
}

export const workspaceApi = {
  overview: () => request<WorkspaceOverview>("/workspace/overview/"),
  calendar: (start: string, end: string) =>
    request<{ items: CalendarItem[]; truncated: boolean; timezone: string }>(
      `/calendar/${toQuery({ start, end })}`,
    ),
  createEvent: (payload: EventPayload) =>
    request<CalendarItem>("/calendar/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateEvent: (
    id: string,
    payload: Partial<EventPayload> & { cancelled?: boolean },
  ) =>
    request<CalendarItem>(`/calendar/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  profile: () => request<CurrentUser>("/members/me/"),
  saveProfile: (payload: Record<string, string>) =>
    request<CurrentUser>("/members/me/", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  changePassword: (payload: {
    current_password: string;
    password: string;
    confirm_password: string;
  }) =>
    request<{ message: string }>("/auth/password-change/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};

export async function allPages<T>(
  fetchPage: (page: number) => Promise<Paginated<T>>,
): Promise<T[]> {
  const rows: T[] = [];
  for (let page = 1; page <= 100; page += 1) {
    const result = await fetchPage(page);
    rows.push(...result.results);
    if (!result.next) return rows;
  }
  throw new Error("Too many results. Narrow the project selection.");
}

export const manilaDate = (value = new Date()) =>
  new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Manila",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(value);

export const manilaTime = (value: string) =>
  new Intl.DateTimeFormat("en-PH", {
    timeZone: "Asia/Manila",
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));

export const fieldClass =
  "mt-1 w-full min-w-0 rounded-lg border border-border bg-white px-3 py-2 text-sm outline-none focus:border-gold";
