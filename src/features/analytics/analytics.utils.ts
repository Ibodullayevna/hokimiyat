import { EXECUTION_STATUSES, type Task } from "../../shared/types/domain";
import { getCurrentDelay } from "../tasks/task.metrics";

export function tashkentDate(value: string | number | Date) {
  return new Date(
    new Date(value).getTime() + 5 * 3600000,
  ).toISOString().slice(0, 10);
}

export function currentMonth() {
  return tashkentDate(new Date()).slice(0, 7);
}

export function percentage(value: number, total: number) {
  return total ? Math.round((value / total) * 100) : 0;
}

export function calculateMetrics(tasks: Task[]) {
  const active = tasks.filter(
    (task) => task.status !== "CANCELLED",
  );

  const completed = active.filter(
    (task) => task.status === "COMPLETED",
  );

  const signing = active.filter((task) =>
    ["DEPUTY_REVIEW", "FINAL_REVIEW"].includes(task.status),
  );

  const execution = active.filter((task) =>
    ["NEW", ...EXECUTION_STATUSES].includes(task.status),
  );

  const overdue = active.filter(
    (task) => Boolean(getCurrentDelay(task)),
  );

  const returned = active.filter(
    (task) =>
      task.status === "RETURNED" ||
      task.timeline.some(
        (event) => event.toStatus === "RETURNED",
      ),
  );

  const documentProblems = active.filter(
    (task) => task.hasDocumentProblem,
  );

  const executorDelays = active.flatMap((task) => {
    const previous = task.delays
      .filter((delay) =>
        ["ACCEPTANCE", "EXECUTION"].includes(delay.stage),
      )
      .map((delay) => delay.minutes);

    const current = getCurrentDelay(task);

    if (
      current &&
      current.responsibleId === task.executorId
    ) {
      previous.push(current.minutes);
    }

    return previous;
  });

  const onTime = completed.filter(
    (task) =>
      !task.delays.some(
        (delay) =>
          ["ACCEPTANCE", "EXECUTION"].includes(delay.stage) &&
          delay.minutes > 0,
      ),
  );

  const signingTimes = active.flatMap((task) =>
    task.signatures
      .filter((signature) => signature.stage === "DEPUTY")
      .flatMap((signature) => {
        const submitted = task.timeline
          .filter(
            (event) =>
              event.toStatus === "DEPUTY_REVIEW" &&
              Date.parse(event.occurredAt) <=
                Date.parse(signature.signedAt),
          )
          .sort(
            (a, b) =>
              Date.parse(b.occurredAt) -
              Date.parse(a.occurredAt),
          )[0];

        if (!submitted) return [];

        return [
          (
            Date.parse(signature.signedAt) -
            Date.parse(submitted.occurredAt)
          ) / 3600000,
        ];
      }),
  );

  const avgDelay = executorDelays.length
    ? executorDelays.reduce((sum, value) => sum + value, 0) /
      executorDelays.length / 1440
    : 0;

  const avgSigning = signingTimes.length
    ? signingTimes.reduce((sum, value) => sum + value, 0) /
      signingTimes.length
    : null;

  return {
    total: active.length,
    completed: completed.length,
    execution: execution.length,
    signing: signing.length,
    overdue: overdue.length,
    returned: returned.length,
    documentProblems: documentProblems.length,
    completionRate: percentage(completed.length, active.length),
    onTimeRate: completed.length
      ? percentage(onTime.length, completed.length)
      : null,
    avgDelay: Number(avgDelay.toFixed(1)),
    avgSigning:
      avgSigning === null
        ? null
        : Number(avgSigning.toFixed(1)),
  };
}

export function weeklyMetrics(
  tasks: Task[],
  endDate?: string,
) {
  const end = endDate
    ? Date.parse(`${endDate}T12:00:00+05:00`)
    : Date.now();

  return Array.from({ length: 7 }, (_, index) => {
    const date = tashkentDate(
      end - (6 - index) * 86400000,
    );

    const dayTasks = tasks.filter(
      (task) => task.status !== "CANCELLED",
    );

    return {
      date,
      label: date.slice(5).split("-").reverse().join("."),

      issued: dayTasks.filter(
        (task) => tashkentDate(task.createdAt) === date,
      ).length,

      completed: dayTasks.filter(
        (task) =>
          task.completedAt &&
          task.status === "COMPLETED" &&
          tashkentDate(task.completedAt) === date,
      ).length,

      overdue: dayTasks.filter(
        (task) =>
          tashkentDate(task.stageDueAt) === date &&
          Boolean(getCurrentDelay(task)),
      ).length,
    };
  });
}
