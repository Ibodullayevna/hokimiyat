import { REVIEW_STATUSES, type Task, type TaskDelay } from "../../shared/types/domain";
import { directions } from "../../shared/api/reference";
import { executors } from "./task.constants";

export function getCurrentDelay(task: Task): TaskDelay | null {
  if (["COMPLETED", "CANCELLED"].includes(task.status)) {
    return null;
  }

  const lateMinutes = Math.floor(
    (Date.now() - Date.parse(task.stageDueAt)) / 60000,
  );

  if (lateMinutes <= 0) return null;

  const direction = directions.find(
    (item) => item.id === task.directionId,
  );

  const executor = executors.find(
    (item) => item.id === task.executorId,
  );

  if (task.status === "DEPUTY_REVIEW") {
    return {
      stage: "DEPUTY",
      responsibleId: direction?.deputyId ?? "",
      responsibleName: `${direction?.name ?? "Yo'nalish"} rahbari`,
      minutes: lateMinutes,
    };
  }

  if (task.status === "FINAL_REVIEW") {
    return {
      stage: "FINAL",
      responsibleId: "",
      responsibleName: "Yakuniy imzochi",
      minutes: lateMinutes,
    };
  }

  if (REVIEW_STATUSES.includes(task.status)) {
    return {
      stage: "REVIEW",
      responsibleId: "",
      responsibleName: "Tekshiruvchi",
      minutes: lateMinutes,
    };
  }

  return {
    stage: task.status === "NEW" ? "ACCEPTANCE" : "EXECUTION",
    responsibleId: task.executorId,
    responsibleName: executor?.name ?? "Ijrochi",
    minutes: lateMinutes,
  };
}
