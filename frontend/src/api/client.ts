const API_BASE = import.meta.env.VITE_API_URL || "/api/v1";

export function getAuthToken(): string | null {
  return localStorage.getItem("khata_token");
}

export function getActiveBusinessId(): string | null {
  return localStorage.getItem("khata_business_id");
}

export function setAuthSession(token: string, businessId: string) {
  localStorage.setItem("khata_token", token);
  localStorage.setItem("khata_business_id", businessId);
}

export function clearAuthSession() {
  localStorage.removeItem("khata_token");
  localStorage.removeItem("khata_business_id");
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAuthToken();
  const businessId = getActiveBusinessId();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (businessId) headers["X-Business-Id"] = businessId;

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function downloadFile(path: string, filename: string): Promise<void> {
  const token = getAuthToken();
  const businessId = getActiveBusinessId();
  const headers: Record<string, string> = {};
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (businessId) headers["X-Business-Id"] = businessId;

  const res = await fetch(`${API_BASE}${path}`, { headers });
  if (!res.ok) throw new Error("Export failed");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
