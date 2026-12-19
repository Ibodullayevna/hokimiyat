import { Check, Clock3, X } from "lucide-react";

export interface WorkflowStep {
  label: string;
  description?: string;
  status: "completed" | "current" | "pending" | "rejected";
}

interface WorkflowProgressProps {
  steps: WorkflowStep[];
}

export function WorkflowProgress({ steps }: WorkflowProgressProps) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:gap-0">
      {steps.map((step, index) => {
        const completed = step.status === "completed";
        const current = step.status === "current";
        const rejected = step.status === "rejected";

        return (
          <div
            key={step.label}
            className="relative flex min-w-0 flex-1 items-start gap-3 sm:flex-col sm:items-center sm:text-center"
          >
            {index < steps.length - 1 && (
              <div
                className={`absolute left-1/2 top-[17px] hidden h-[2px] w-full sm:block ${
                  completed ? "bg-[#9bc9b1]" : "bg-[#e0e6e0]"
                }`}
              />
            )}

            <div
              className={`relative z-10 flex size-9 shrink-0 items-center justify-center rounded-full border-2 ${
                completed
                  ? "border-[#c5e1d0] bg-[#e0f0e6] text-[#28734f]"
                  : current
                    ? "border-[#dfc58e] bg-[#f8eedb] text-[#946d2c]"
                    : rejected
                      ? "border-[#e8c3c1] bg-[#f9e7e6] text-destructive"
                      : "border-[#dfe5df] bg-[#f1f4ef] text-[#94a39b]"
              }`}
            >
              {completed ? (
                <Check size={17} strokeWidth={2.2} />
              ) : rejected ? (
                <X size={17} />
              ) : (
                <Clock3 size={16} />
              )}
            </div>

            <div>
              <p className="text-xs font-semibold">{step.label}</p>

              {step.description && (
                <p className="mt-1 text-xs text-muted-foreground">
                  {step.description}
                </p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
