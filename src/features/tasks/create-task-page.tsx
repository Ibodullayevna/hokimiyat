import { useNavigate } from "react-router-dom";
import { TasksPage } from "./tasks-page";
import { CreateTaskDialog } from "./create-task-dialog";

export function CreateTaskPage() {
  const navigate = useNavigate();

  return (
    <>
      <TasksPage />

      <CreateTaskDialog
        onClose={() => navigate("/tasks", { replace: true })}
        onCreated={(taskId) =>
          navigate(`/tasks/${taskId}`, { replace: true })
        }
      />
    </>
  );
}
