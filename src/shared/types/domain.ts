import type { Role } from "../constants/permissions";

export type TaskStatus =
  | "NEW"
  | "IN_PROGRESS"
  | "SUBMITTED"
  | "AI_PROCESSING"
  | "MANUAL_REVIEW"
  | "REJECTED"
  | "APPROVED"
  | "DEPUTY_REVIEW"
  | "FINAL_REVIEW"
  | "COMPLETED"
  | "RETURNED"
  | "CANCELLED";

export const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  NEW: "Yangi",
  IN_PROGRESS: "Ijroda",
  SUBMITTED: "Hisobot yuborildi",
  AI_PROCESSING: "AI tekshirmoqda",
  MANUAL_REVIEW: "Qo'lda tekshiruvda",
  REJECTED: "Rad etildi",
  APPROVED: "Tasdiqlandi",
  DEPUTY_REVIEW: "Zam imzosida",
  FINAL_REVIEW: "Yakuniy imzoda",
  COMPLETED: "Bajarildi",
  RETURNED: "Qaytarildi",
  CANCELLED: "Bekor qilindi",
};

/** The executor works on the task and may add files and send a report. */
export const EXECUTION_STATUSES: readonly TaskStatus[] = ["IN_PROGRESS", "RETURNED", "REJECTED"];
/** A report waits for the AI or a reviewer. */
export const REVIEW_STATUSES: readonly TaskStatus[] = ["SUBMITTED", "AI_PROCESSING", "MANUAL_REVIEW"];

export type ReviewMode = "SIGNATURE" | "AI";

export type DocumentRequirement =
  | "EXCEL"
  | "SIGNED_PDF"
  | "PHOTO"
  | "LIVE_PHOTO"
  | "DOCUMENT"
  | "TEXT_ONLY";

export interface User {
  id: string;
  fullName: string;
  role: Role;
  roleName: string;
  /** Effective permissions: role + personal changes. Empty for users other than the signed-in one. */
  permissions: string[];
  position: string;
  directionId?: string;
  mahallaId?: string;
  organizationId?: string;
  telegramId?: string;
  phone?: string;
  active: boolean;
}

export interface Direction {
  id: string;
  name: string;
  deputyId: string;
}

export interface TaskDocument {
  /** Signed link to the original (un-watermarked) live photo. */
  originalUrl?: string;
  capturedAt?: string;
  captureLocation?: string;
  livePhoto?: boolean;
  id: string;
  name: string;
  mimeType: string;
  size: number;
  version: number;
  uploadedBy: string;
  uploadedAt: string;
  channel: "TELEGRAM" | "WEB" | "TABLET";
  checksum: string;
  scanStatus: "PENDING" | "SAFE" | "REJECTED";
  url?: string;
  viewedBy: string[];
}

export interface Signature {
  id: string;
  signerId: string;
  signerName: string;
  stage: "DEPUTY" | "FINAL";
  signedAt: string;
  documentHashes: string[];
  round?: number;
  onBehalfOf?: string;
}

export interface TaskTimelineEvent {
  id: string;
  actorName: string;
  action: string;
  occurredAt: string;
  fromStatus?: TaskStatus;
  toStatus?: TaskStatus;
  reason?: string;
}

export interface TaskComment {
  id: string;
  authorName: string;
  text: string;
  createdAt: string;
}

export interface TaskDelay {
  stage: "ACCEPTANCE" | "EXECUTION" | "REVIEW" | "DEPUTY" | "FINAL";
  responsibleId: string;
  responsibleName: string;
  minutes: number;
}

export interface TaskCriterion {
  position: number;
  text: string;
  evidence: "ANY" | "PHOTO" | "DOCUMENT";
  min_files: number;
}

export type SubmissionStatus =
  | "QUEUED"
  | "PROCESSING"
  | "MANUAL_REVIEW"
  | "APPROVED"
  | "REJECTED"
  | "CANCELLED";

/** The API shape is used as is: it is only displayed. */
export interface Submission {
  id: string;
  number: number;
  text: string;
  status: SubmissionStatus;
  reason: string;
  submitted_by_name: string;
  channel: string;
  created_at: string;
  decided_at: string | null;
  documents: string[];
  decisions: {
    id: string;
    source: "AI" | "HUMAN" | "SYSTEM";
    decision: "APPROVED" | "REJECTED" | "MANUAL_REVIEW";
    reviewer_name: string;
    comment: string;
    created_at: string;
  }[];
  analysis: SubmissionAnalysis | null;
  waiting_note: string;
}

export interface SubmissionAnalysis {
  provider: string;
  model: string;
  decision: "APPROVED" | "REJECTED" | "MANUAL_REVIEW";
  confidence: number | null;
  summary: string;
  reason?: string;
  criteria: { number: number; text: string; status: "met" | "not_met" | "unclear"; explanation: string }[];
  files: {
    document: string;
    name: string;
    description: string;
    relevance: "relevant" | "irrelevant" | "unclear";
    unit_name?: string;
    document_date?: string;
    issues: string[];
    flags: { code: string; text: string; other_task?: string; other_number?: string }[];
    metadata: { taken_at?: string; location?: string; device?: string };
  }[];
}

export interface Task {
  id: string;
  number: string;
  title: string;
  description: string;
  creatorId: string;
  executorId: string;
  executorName?: string;
  directionId: string;
  mahallaId?: string;
  mahallaName?: string;
  organizationId?: string;
  organizationName?: string;
  batchId?: string;
  reviewMode: ReviewMode;
  isConfidential: boolean;
  requiresProtocol: boolean;
  targetQty: string | null;
  unit: string;
  criteria: TaskCriterion[];
  submissions: Submission[];

  status: TaskStatus;
  requirement: DocumentRequirement;
  groupId?: string;
  approvalRound?: number;
  reportText?: string;

  createdAt: string;
  dueAt: string;
  originalDueAt: string;
  stageDueAt: string;
  completedAt?: string;

  isMayorTask: boolean;
  isExtended: boolean;
  hasDocumentProblem: boolean;

  documents: TaskDocument[];
  signatures: Signature[];
  timeline: TaskTimelineEvent[];
  comments: TaskComment[];
  delays: TaskDelay[];

  returnReason?: string;
  cancellationReason?: string;
  actUrl?: string;
}


