export interface Batch {
  id: string;
  number: string;
  title: string;
  description: string;
  creator_name: string;
  direction: string;
  direction_name: string;
  due_at: string;
  created_at: string;
  total: number;
  completed: number;
  in_review: number;
  rejected: number;
  overdue: number;
  percent: number;
}
