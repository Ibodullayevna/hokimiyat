/**
 * Backend (snake_case, Django REST) → frontend domain (camelCase) mapping.
 * Keeping the domain types unchanged lets the pages work exactly as before.
 */
import type { Role } from "../constants/permissions";
import type {
  DocumentRequirement,
  ReviewMode,
  Signature,
  Submission,
  Task,
  TaskComment,
  TaskCriterion,
  TaskDelay,
  TaskDocument,
  TaskStatus,
  TaskTimelineEvent,
  User,
} from "../types/domain";

type Nullable<T> = T | null | undefined;

const opt = <T>(value: Nullable<T>): T | undefined =>
  value === null || value === undefined || value === "" ? undefined : value;

export interface ApiUser {
  id: string;
  username: string;
  full_name: string;
  role: Role;
  role_name: string;
  extra_permissions: string[];
  denied_permissions: string[];
  can_execute: boolean;
  position: string;
  direction: string | null;
  direction_name?: string | null;
  mahalla: string | null;
  mahalla_name?: string | null;
  organization: string | null;
  organization_name?: string | null;
  telegram_id: string | null;
  phone: string;
  active: boolean;
  blocked: boolean;
  permissions?: string[];
}

export function mapUser(user: ApiUser): User {
  return {
    id: user.id,
    fullName: user.full_name,
    role: user.role,
    roleName: user.role_name,
    permissions: user.permissions ?? [],
    position: user.position,
    directionId: opt(user.direction),
    mahallaId: opt(user.mahalla),
    organizationId: opt(user.organization),
    telegramId: opt(user.telegram_id),
    phone: opt(user.phone),
    active: user.active,
  };
}

export interface ApiDocument {
  id: string;
  name: string;
  mime_type: string;
  size: number;
  version: number;
  uploaded_by: string | null;
  uploaded_by_name: string;
  uploaded_at: string;
  channel: TaskDocument["channel"];
  checksum: string;
  scan_status: TaskDocument["scanStatus"];
  live_photo: boolean;
  captured_at: string | null;
  capture_location: string;
  url: string | null;
  original_url: string | null;
  viewed_by: string[];
}

export function mapDocument(document: ApiDocument): TaskDocument {
  return {
    id: document.id,
    name: document.name,
    mimeType: document.mime_type,
    size: document.size,
    version: document.version,
    uploadedBy: document.uploaded_by_name,
    uploadedAt: document.uploaded_at,
    channel: document.channel,
    checksum: document.checksum,
    scanStatus: document.scan_status,
    url: opt(document.url),
    originalUrl: opt(document.original_url),
    viewedBy: document.viewed_by,
    livePhoto: document.live_photo,
    capturedAt: opt(document.captured_at),
    captureLocation: opt(document.capture_location),
  };
}

export interface ApiSignature {
  id: string;
  signer: string;
  signer_name: string;
  on_behalf_of: string | null;
  on_behalf_of_name: string | null;
  stage: Signature["stage"];
  round: number;
  document_hashes: string[];
  signed_at: string;
}

export interface ApiTimelineEvent {
  id: string;
  actor_name: string;
  action: string;
  from_status: string;
  to_status: string;
  reason: string;
  occurred_at: string;
}

export interface ApiComment {
  id: string;
  author_name: string;
  text: string;
  created_at: string;
}

export interface ApiDelay {
  stage: TaskDelay["stage"];
  responsible: string | null;
  responsible_name: string;
  minutes: number;
}

export interface ApiTask {
  id: string;
  number: string;
  title: string;
  description: string;
  status: TaskStatus;
  requirement: DocumentRequirement;
  creator: string;
  creator_name: string;
  executor: string;
  executor_name: string;
  direction: string;
  direction_name: string;
  mahalla: string | null;
  mahalla_name: string | null;
  group: string | null;
  group_name: string | null;
  approval_round: number;
  report_text: string;
  created_at: string;
  due_at: string;
  original_due_at: string;
  stage_due_at: string;
  completed_at: string | null;
  is_mayor_task: boolean;
  is_extended: boolean;
  has_document_problem: boolean;
  is_overdue: boolean;
  organization: string | null;
  organization_name: string | null;
  batch: string | null;
  review_mode: ReviewMode;
  is_confidential: boolean;
  requires_protocol: boolean;
  target_qty: string | null;
  unit: string;
  progress_percent: number;
  criteria?: TaskCriterion[];
  submissions?: Submission[];
  return_reason: string;
  cancellation_reason: string;
  documents: ApiDocument[];
  signatures: ApiSignature[];
  timeline: ApiTimelineEvent[];
  comments: ApiComment[];
  delays: ApiDelay[];
}

export function mapTask(task: ApiTask): Task {
  return {
    id: task.id,
    number: task.number,
    title: task.title,
    description: task.description,
    creatorId: task.creator,
    executorId: task.executor,
    executorName: task.executor_name,
    directionId: task.direction,
    mahallaId: opt(task.mahalla),
    mahallaName: opt(task.mahalla_name),
    organizationId: opt(task.organization),
    organizationName: opt(task.organization_name),
    batchId: opt(task.batch),
    reviewMode: task.review_mode,
    isConfidential: task.is_confidential,
    requiresProtocol: task.requires_protocol,
    targetQty: task.target_qty,
    unit: task.unit,
    criteria: task.criteria ?? [],
    submissions: task.submissions ?? [],
    groupId: opt(task.group),
    status: task.status,
    requirement: task.requirement,
    approvalRound: task.approval_round,
    reportText: opt(task.report_text),
    createdAt: task.created_at,
    dueAt: task.due_at,
    originalDueAt: task.original_due_at,
    stageDueAt: task.stage_due_at,
    completedAt: opt(task.completed_at),
    isMayorTask: task.is_mayor_task,
    isExtended: task.is_extended,
    hasDocumentProblem: task.has_document_problem,
    documents: (task.documents ?? []).map(mapDocument),
    signatures: (task.signatures ?? []).map(
      (signature): Signature => ({
        id: signature.id,
        signerId: signature.signer,
        signerName: signature.signer_name,
        stage: signature.stage,
        signedAt: signature.signed_at,
        documentHashes: signature.document_hashes,
        round: signature.round,
        onBehalfOf: opt(signature.on_behalf_of_name),
      }),
    ),
    timeline: (task.timeline ?? []).map(
      (event): TaskTimelineEvent => ({
        id: event.id,
        actorName: event.actor_name,
        action: event.action,
        occurredAt: event.occurred_at,
        fromStatus: opt(event.from_status) as TaskStatus | undefined,
        toStatus: opt(event.to_status) as TaskStatus | undefined,
        reason: opt(event.reason),
      }),
    ),
    comments: (task.comments ?? []).map(
      (comment): TaskComment => ({
        id: comment.id,
        authorName: comment.author_name,
        text: comment.text,
        createdAt: comment.created_at,
      }),
    ),
    delays: (task.delays ?? []).map(
      (delay): TaskDelay => ({
        stage: delay.stage,
        responsibleId: delay.responsible ?? "",
        responsibleName: delay.responsible_name,
        minutes: delay.minutes,
      }),
    ),
    returnReason: opt(task.return_reason),
    cancellationReason: opt(task.cancellation_reason),
  };
}

/** "2026-01-31" (Tashkent day) → ISO datetime at the start/end of that day. */
export function dayToIso(day: string, endOfDay = false) {
  return new Date(`${day}T${endOfDay ? "23:59:59" : "00:00:00"}+05:00`).toISOString();
}

/** ISO datetime → "YYYY-MM-DD" in Tashkent. */
export function isoToDay(value: string) {
  return new Date(Date.parse(value) + 5 * 3600000).toISOString().slice(0, 10);
}
