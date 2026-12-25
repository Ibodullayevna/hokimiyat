export interface RatingRow {
  place: number;
  unit_id: string;
  name: string;
  percent: number;
  tasks: number;
  completed_at: string | null;
  number: string;
  task_id: string;
}

export interface Rating {
  rows: RatingRow[];
  /** The first unit that reached 100%. */
  first: RatingRow | null;
  not_started: number;
  average: number;
}

export interface TaskProtocol {
  id: string;
  number: string;
  date: string;
  unit_name: string;
  summary: string;
  recognized: boolean | null;
  status: "QUEUED" | "RUNNING" | "CONFIRM" | "DONE" | "REJECTED" | "FAILED";
  status_label: string;
  method_label: string;
  note: string;
  confirmed: boolean;
  items: {
    text: string;
    quantity: string | null;
    unit: string;
    linked_by_label: string;
    confirmed: boolean;
  }[];
  files: { name: string; url: string }[];
}

export interface TaskMonitoring {
  percent: number;
  quantity_text: string;
  protocol_problem: string;
  can_confirm: boolean;
  protocols: TaskProtocol[];
  portfolio: {
    status: TaskProtocol["status"];
    status_label: string;
    pages: number;
    built_at: string | null;
    url: string | null;
  } | null;
}
