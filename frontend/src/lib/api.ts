export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

export async function api<T>(path: string, token?: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
    signal: init.signal ?? AbortSignal.timeout(15000),
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    const message = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((item) => item.msg).join("; ") : `Request failed (${response.status})`;
    throw new ApiError(message, response.status);
  }
  return body as T;
}

export type User = { user_id: string; email: string; name: string; role?: { name: string } };
export type Project = { project_id: string; name: string; description?: string; source_type?: string; created_at?: string };
export type Package = { id: number; name: string; version?: string; ecosystem?: string };
export type GraphNodeData = { id: string; type?: string; label: string; version: string; ecosystem: string; dependency_type: string; depth: number };
export type GraphEdgeData = { id: string; source: string; target: string; dependency_type?: string };
export type Graph = { project_id: string; nodes: GraphNodeData[]; edges: GraphEdgeData[] };
