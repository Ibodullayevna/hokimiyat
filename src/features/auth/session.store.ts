import { create } from "zustand";
import { ROLES, type Role } from "../../shared/constants/permissions";
import type { User } from "../../shared/types/domain";
import { demoUsers } from "../../mocks/data";

export const demoEnabled =
  import.meta.env.DEV ||
  import.meta.env.VITE_DEMO_MODE === "true";

const storageKey = "hokimlik-demo-role";

function restoreDemoUser(): User | null {
  if (!demoEnabled) return null;

  try {
    const role = sessionStorage.getItem(storageKey) as Role | null;

    if (role && Object.values(ROLES).includes(role)) {
      return demoUsers[role];
    }
  } catch {
    return null;
  }

  return null;
}

function rememberRole(role: Role) {
  try {
    sessionStorage.setItem(storageKey, role);
  } catch {
    // Storage mavjud bo'lmasa ham demo ishlaydi.
  }
}

interface SessionState {
  user: User | null;
  signInDemo: (role: Role) => void;
  switchRole: (role: Role) => void;
  signOut: () => void;
}

export const useSessionStore = create<SessionState>((set) => ({
  user: restoreDemoUser(),

  signInDemo: (role) => {
    if (!demoEnabled) return;
    rememberRole(role);
    set({ user: demoUsers[role] });
  },

  switchRole: (role) => {
    if (!demoEnabled) return;
    rememberRole(role);
    set({ user: demoUsers[role] });
  },

  signOut: () => {
    try {
      sessionStorage.removeItem(storageKey);
    } catch {
      // Storage mavjud bo'lmasligi mumkin.
    }

    set({ user: null });
  },
}));
