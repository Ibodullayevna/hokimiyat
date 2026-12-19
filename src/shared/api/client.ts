import axios, {
  AxiosError,
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from "axios";

/** Base URL of the Django API. In Docker/nginx and in Vite dev it is proxied at /api. */
export const API_URL = (import.meta.env.VITE_API_URL ?? "/api/v1").replace(/\/$/, "");

const ACCESS_KEY = "hokimiyat.access";
const REFRESH_KEY = "hokimiyat.refresh";

function read(key: string) {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

export const tokens = {
  get access() {
    return read(ACCESS_KEY);
  },
  get refresh() {
    return read(REFRESH_KEY);
  },
  set(access: string, refresh?: string) {
    try {
      localStorage.setItem(ACCESS_KEY, access);
      if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
    } catch {
      // Storage disabled: the session lasts until the tab is closed.
    }
  },
  clear() {
    try {
      localStorage.removeItem(ACCESS_KEY);
      localStorage.removeItem(REFRESH_KEY);
    } catch {
      // ignore
    }
  },
};

export const api = axios.create({
  baseURL: API_URL,
  timeout: 120_000,
});

api.interceptors.request.use((config) => {
  const access = tokens.access;
  if (access) config.headers.Authorization = `Bearer ${access}`;
  return config;
});

let refreshing: Promise<string | null> | null = null;
let onSessionExpired: () => void = () => {};

export function setSessionExpiredHandler(handler: () => void) {
  onSessionExpired = handler;
}

async function refreshAccess(): Promise<string | null> {
  const refresh = tokens.refresh;
  if (!refresh) return null;

  try {
    const { data } = await axios.post<{ access: string; refresh?: string }>(
      `${API_URL}/auth/refresh/`,
      { refresh },
    );
    tokens.set(data.access, data.refresh);
    return data.access;
  } catch {
    return null;
  }
}

api.interceptors.response.use(undefined, async (error: AxiosError) => {
  const config = error.config as (InternalAxiosRequestConfig & { _retried?: boolean }) | undefined;
  const isAuthCall = config?.url?.startsWith("/auth/") && !config.url.startsWith("/auth/me");

  if (error.response?.status === 401 && config && !config._retried && !isAuthCall) {
    config._retried = true;
    refreshing ??= refreshAccess().finally(() => {
      refreshing = null;
    });
    const access = await refreshing;

    if (access) {
      config.headers.Authorization = `Bearer ${access}`;
      return api(config);
    }

    tokens.clear();
    onSessionExpired();
  }

  throw toApiError(error);
});

export class ApiError extends Error {
  status?: number;
  code?: string;
  fields?: Record<string, string[]>;

  constructor(message: string, status?: number, code?: string, fields?: Record<string, string[]>) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

function firstMessage(value: unknown): string | undefined {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return firstMessage(value[0]);
  if (value && typeof value === "object") {
    for (const item of Object.values(value)) {
      const message = firstMessage(item);
      if (message) return message;
    }
  }
  return undefined;
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;

  if (axios.isAxiosError(error)) {
    if (!error.response) {
      return new ApiError("Server bilan aloqa yo'q. Internetni tekshirib, qayta urinib ko'ring.");
    }

    const { status, data } = error.response;
    const body = (data ?? {}) as Record<string, unknown>;
    const message =
      (typeof body.detail === "string" && body.detail) ||
      firstMessage(body) ||
      (status === 403
        ? "Ushbu amal uchun ruxsat mavjud emas."
        : status === 404
          ? "Ma'lumot topilmadi."
          : "Server xatoligi. Birozdan keyin qayta urinib ko'ring.");

    return new ApiError(
      message,
      status,
      typeof body.code === "string" ? body.code : undefined,
      typeof body.detail === "string" ? undefined : (body as Record<string, string[]>),
    );
  }

  return new ApiError(error instanceof Error ? error.message : "Noma'lum xatolik.");
}

interface Page<T> {
  count: number;
  next: string | null;
  results: T[];
}

/** Fetch every page of a paginated list endpoint. */
export async function fetchAll<T>(
  url: string,
  params: Record<string, unknown> = {},
  config: AxiosRequestConfig = {},
): Promise<T[]> {
  const items: T[] = [];

  for (let page = 1; page < 500; page++) {
    const { data } = await api.get<Page<T>>(url, {
      ...config,
      params: { ...params, page, page_size: 200 },
    });
    items.push(...data.results);
    if (!data.next) break;
  }

  return items;
}
