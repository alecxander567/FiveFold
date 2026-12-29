// src/features/dashboard/navigation.ts

import {
  Bell,
  Building2,
  FolderKanban,
  Globe,
  Inbox,
  LayoutDashboard,
  ListChecks,
  ShieldCheck,
  Users,
  Wallet,
  CalendarDays,
  Columns3,
  Settings,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type SectionId =
  | "overview"
  | "clients"
  | "members"
  | "client-requests"
  | "projects"
  | "tasks"
  | "finance"
  | "notifications"
  | "portfolio"
  | "audit"
  | "kanban"
  | "calendar"
  | "settings";

export type NavGroup = "Workspace" | "Delivery" | "Operations";

export interface NavItem {
  id: SectionId;
  label: string;
  icon: LucideIcon;
  group: NavGroup;
  description: string;
  phase?: string;
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: "kanban",
    label: "Kanban",
    icon: Columns3,
    group: "Delivery",
    description: "Task status board and completion review.",
  },
  {
    id: "calendar",
    label: "Calendar",
    icon: CalendarDays,
    group: "Delivery",
    description: "Schedules, deadlines and team events in Asia/Manila.",
  },
  {
    id: "settings",
    label: "Profile & Settings",
    icon: Settings,
    group: "Operations",
    description: "Your profile, password and email preferences.",
  },
  {
    id: "overview",
    label: "Overview",
    icon: LayoutDashboard,
    group: "Workspace",
    description: "Workspace summary and module navigator.",
  },
  {
    id: "clients",
    label: "Clients",
    icon: Building2,
    group: "Workspace",
    description: "Client records, contacts, private notes, and activity.",
  },
  {
    id: "members",
    label: "Members",
    icon: Users,
    group: "Workspace",
    description: "Team directory, approvals, invitations, and join requests.",
  },
  {
    id: "client-requests",
    label: "Client requests",
    icon: Inbox,
    group: "Workspace",
    description: "Secure public request forms, submissions, and review.",
    phase: "Phase 3",
  },
  {
    id: "projects",
    label: "Projects",
    icon: FolderKanban,
    group: "Delivery",
    description: "Projects, membership, milestones, and delivery timeline.",
    phase: "Phase 4",
  },
  {
    id: "tasks",
    label: "Tasks",
    icon: ListChecks,
    group: "Delivery",
    description: "Assignments, completion review, comments, and notifications.",
    phase: "Phase 5",
  },
  {
    id: "finance",
    label: "Finance",
    icon: Wallet,
    group: "Operations",
    description: "Budgets, expenses, payments, and member allocations.",
    phase: "Phase 6",
  },
  {
    id: "notifications",
    label: "Notifications",
    icon: Bell,
    group: "Operations",
    description: "In-app notifications, email delivery, and preferences.",
    phase: "Phase 5",
  },
  {
    id: "portfolio",
    label: "Portfolio",
    icon: Globe,
    group: "Operations",
    description: "Project and member showcases with public publishing.",
    phase: "Phase 7",
  },
  {
    id: "audit",
    label: "Audit",
    icon: ShieldCheck,
    group: "Operations",
    description: "Security and accountability event log.",
    phase: "Phase 8",
  },
];

export const NAV_GROUPS: NavGroup[] = ["Workspace", "Delivery", "Operations"];

export function getNavItem(id: SectionId): NavItem {
  return NAV_ITEMS.find((item) => item.id === id) ?? NAV_ITEMS[0];
}
