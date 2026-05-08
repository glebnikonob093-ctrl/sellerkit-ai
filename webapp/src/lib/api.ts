import { getInitData } from "./tg";

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";
// Если переменная не задана — обращаемся к той же origin, на которой раздаётся UI.
const BASE = RAW_BASE.replace(/\/$/, "");

function url(path: string): string {
  if (path.startsWith("http")) return path;
  if (BASE) return `${BASE}${path}`;
  return path;
}

function authHeaders(): Record<string, string> {
  const initData = getInitData();
  return initData ? { "X-Init-Data": initData } : {};
}

export type ApiError = {
  status: number;
  message: string;
};

async function jsonOrThrow<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = await resp.json();
      if (body && typeof body === "object" && "detail" in body) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore
    }
    const err: ApiError = { status: resp.status, message: detail };
    throw err;
  }
  return (await resp.json()) as T;
}

function get<T>(path: string): Promise<T> {
  return fetch(url(path), { headers: authHeaders() }).then((r) => jsonOrThrow<T>(r));
}

function postJson<T>(path: string, payload: unknown): Promise<T> {
  return fetch(url(path), {
    method: "POST",
    headers: { ...authHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((r) => jsonOrThrow<T>(r));
}

function postForm<T>(path: string, form: FormData): Promise<T> {
  return fetch(url(path), {
    method: "POST",
    headers: authHeaders(),
    body: form,
  }).then((r) => jsonOrThrow<T>(r));
}

export interface PriceItem {
  key: string;
  module: string;
  action: string;
  title: string;
  stars_cost: number;
  description: string;
}

export interface CatalogResponse {
  prices: PriceItem[];
  subscriptions: Record<
    string,
    { title: string; stars_cost: number; monthly_stars_grant: number; perks: string[] }
  >;
  studio_presets: { key: string; title: string }[];
  infographic_templates: { key: string; title: string; description: string }[];
  marketplaces: string[];
}

export interface MeResponse {
  tg_user_id: number;
  username: string | null;
  subscription_tier: string;
  stars_balance: number;
  daily_used: Record<string, number>;
  daily_limits: Record<string, number>;
}

export interface OperationOutput {
  asset_url?: string;
  text?: string;
  title?: string;
  description?: string;
  keywords?: string[];
  characteristics?: Record<string, string>;
  video_url?: string | null;
  image_url?: string | null;
  cards?: unknown[];
  summary?: string | null;
  provider?: string;
  note?: string;
}

export interface OperationListItem {
  id: number;
  module: string;
  action: string;
  status: string;
  paid_with: string;
  stars_cost: number;
  created_at: string;
  finished_at: string | null;
  output: OperationOutput | null;
}

export interface ProcessResponse {
  operation_id: number;
  paid_with: "free" | "stars";
  stars_cost: number;
  result: OperationOutput;
}

export const api = {
  catalog: (): Promise<CatalogResponse> => get<CatalogResponse>("/api/catalog"),
  me: (): Promise<MeResponse> => get<MeResponse>("/api/me"),
  operations: (): Promise<OperationListItem[]> =>
    get<OperationListItem[]>("/api/me/operations"),
  photo: (action: string, form: FormData): Promise<ProcessResponse> =>
    postForm<ProcessResponse>(`/api/photo/${action}`, form),
  copywriter: (payload: Record<string, unknown>): Promise<ProcessResponse> =>
    postJson<ProcessResponse>("/api/copywriter/run", payload),
  infographic: (form: FormData): Promise<ProcessResponse> =>
    postForm<ProcessResponse>("/api/infographic/slide", form),
  video: (form: FormData): Promise<ProcessResponse> =>
    postForm<ProcessResponse>("/api/video/story", form),
  tryon: (form: FormData): Promise<ProcessResponse> =>
    postForm<ProcessResponse>("/api/tryon/run", form),
  competitors: (payload: { urls: string[]; summarise: boolean }): Promise<ProcessResponse> =>
    postJson<ProcessResponse>("/api/competitors/snapshot", payload),
};

export function resolveAssetUrl(assetUrl: string | undefined): string | undefined {
  if (!assetUrl) return undefined;
  if (assetUrl.startsWith("http")) return assetUrl;
  if (BASE) return `${BASE}${assetUrl}`;
  return assetUrl;
}
