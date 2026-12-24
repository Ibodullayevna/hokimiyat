import type { Role } from "../constants/permissions";

export type TaskStatus =
  | "NEW"
  | "IN_PROGRESS"
  | "DEPUTY_REVIEW"
  | "FINAL_REVIEW"
  | "COMPLETED"
  | "RETURNED"
  | "CANCELLED";

export const TASK_STATUS_LABELS: Record<TaskStatus, string> = {
  NEW: "Yangi",
  IN_PROGRESS: "Ijroda",
  DEPUTY_REVIEW: "Zam imzosida",
  FINAL_REVIEW: "Yakuniy imzoda",
  COMPLETED: "Bajarildi",
  RETURNED: "Qaytarildi",
  CANCELLED: "Bekor qilindi",
};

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
  stage: "ACCEPTANCE" | "EXECUTION" | "DEPUTY" | "FINAL";
  responsibleId: string;
  responsibleName: string;
  minutes: number;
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


