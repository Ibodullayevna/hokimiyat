/**
 * Reference data (directions, mahallas, groups, executors) loaded from the API.
 *
 * Many components import these lists directly, so they are kept as stable
 * arrays that are filled in place once the user has logged in (the app shell
 * renders only after `loadReference` has finished).
 */
import type { Direction } from "../types/domain";
import { fetchAll } from "./client";
import type { ApiUser } from "./mappers";

export interface ReferenceMahalla {
  id: string;
  name: string;
}

export interface ReferenceGroup {
  id: string;
  name: string;
  directionId: string;
}

export interface ReferenceExecutor {
  id: string;
  name: string;
  directionId: string;
  mahallaId: string;
}

export const directions: Direction[] = [];
export const mahallas: ReferenceMahalla[] = [];
export const groups: ReferenceGroup[] = [];
export const executors: ReferenceExecutor[] = [];

function replace<T>(target: T[], items: T[]) {
  target.splice(0, target.length, ...items);
}

interface ApiDirection {
  id: string;
  name: string;
  deputy: string | null;
}

interface ApiMahalla {
  id: string;
  name: string;
}

interface ApiGroup {
  id: string;
  name: string;
  direction: string | null;
}

export async function loadReference(canListUsers: boolean) {
  const [directionRows, mahallaRows, groupRows, executorRows] = await Promise.all([
    fetchAll<ApiDirection>("/directions/"),
    fetchAll<ApiMahalla>("/mahallas/"),
    fetchAll<ApiGroup>("/groups/"),
    canListUsers
      ? fetchAll<ApiUser>("/users/", { can_execute: true, is_active: true })
      : Promise.resolve([]),
  ]);

  replace(
    directions,
    directionRows.map((item) => ({ id: item.id, name: item.name, deputyId: item.deputy ?? "" })),
  );
  replace(
    mahallas,
    mahallaRows.map((item) => ({ id: item.id, name: item.name })),
  );
  replace(
    groups,
    groupRows.map((item) => ({ id: item.id, name: item.name, directionId: item.direction ?? "" })),
  );
  replace(
    executors,
    executorRows.map((item) => ({
      id: item.id,
      name: item.full_name,
      directionId: item.direction ?? "",
      mahallaId: item.mahalla ?? "",
    })),
  );
}

/** Make sure every executor that appears on a visible task can be named. */
export function rememberExecutors(
  items: { executorId: string; executorName?: string; directionId: string; mahallaId?: string }[],
) {
  for (const item of items) {
    if (!item.executorName || executors.some((executor) => executor.id === item.executorId)) continue;
    executors.push({
      id: item.executorId,
      name: item.executorName,
      directionId: item.directionId,
      mahallaId: item.mahallaId ?? "",
    });
  }
}

export function clearReference() {
  for (const list of [directions, mahallas, groups, executors] as unknown[][]) list.length = 0;
}
