export interface StatsRow {
  id: string;
  name: string;
  deputy?: string | null;
  total: number;
  completed: number;
  not_completed: number;
  in_review: number;
  rejected: number;
  overdue: number;
  percent: number;
}

export interface Stats {
  totals: Omit<StatsRow, "id" | "name"> & {
    orders: number;
    new: number;
    in_progress: number;
    manual_review: number;
    completed_late: number;
  };
  reviews: {
    ai_approved: number;
    ai_rejected: number;
    human_approved: number;
    human_rejected: number;
    sent_to_manual: number;
    reports: number;
    wrong_reports: number;
    suspicious_files: number;
  };
  by_direction: StatsRow[];
  by_mahalla: StatsRow[];
  by_organization: StatsRow[];
  by_executor: StatsRow[];
  trend: { date: string; created: number; completed: number }[];
  generated_at: string;
}
