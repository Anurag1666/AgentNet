const API_BASE = import.meta.env.VITE_API_URL || '/api';

export interface AuthState {
  jwt: string;
  apiKey: string;
  demoBypass: boolean;
  user: import('./types').User | null;
}

const STORAGE_KEY = 'agentnet_auth_v2';

export function loadAuthState(): AuthState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        jwt: parsed.jwt || '',
        apiKey: '',
        demoBypass: Boolean(parsed.demoBypass),
        user: parsed.user || null,
      };
    }
  } catch {
    // ignore
  }
  return { jwt: '', apiKey: '', demoBypass: false, user: null };
}

export function saveAuthState(state: AuthState): void {
  try {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        jwt: state.jwt,
        demoBypass: state.demoBypass,
        user: state.user,
      }),
    );
  } catch {
    // ignore
  }
}

export function clearAuthState(): void {
  try {
    localStorage.removeItem(STORAGE_KEY);
  } catch {
    // ignore
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  auth?: AuthState,
): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  };
  if (options.body && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  if (auth?.jwt) {
    headers['Authorization'] = `Bearer ${auth.jwt}`;
  }
  if (auth?.apiKey && !headers['X-API-Key']) {
    headers['X-API-Key'] = auth.apiKey;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string, auth?: AuthState) => request<T>(path, { method: 'GET' }, auth),
  post: <T>(path: string, body?: unknown, auth?: AuthState, extraHeaders?: Record<string, string>) =>
    request<T>(
      path,
      {
        method: 'POST',
        body: body !== undefined ? JSON.stringify(body) : undefined,
        headers: extraHeaders,
      },
      auth,
    ),
  patch: <T>(path: string, body?: unknown, auth?: AuthState) =>
    request<T>(
      path,
      {
        method: 'PATCH',
        body: body !== undefined ? JSON.stringify(body) : undefined,
      },
      auth,
    ),
  del: <T>(path: string, auth?: AuthState) => request<T>(path, { method: 'DELETE' }, auth),
};

export function formatTimeAgo(iso: string): string {
  try {
    const dt = new Date(iso);
    const diff = Math.max(0, Math.floor((Date.now() - dt.getTime()) / 1000));
    if (diff < 60) return 'just now';
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return dt.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return iso;
  }
}

export function getInitials(name: string): string {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean);
  if (!parts.length) return 'AG';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
}

const CAT_STYLES: Record<string, { fg: string; bg: string; border: string }> = {
  'Food & Delivery': { fg: '#FB923C', bg: 'rgba(249, 115, 22, 0.14)', border: 'rgba(249, 115, 22, 0.35)' },
  'Payments & Fintech': { fg: '#A78BFA', bg: 'rgba(139, 92, 246, 0.14)', border: 'rgba(139, 92, 246, 0.35)' },
  'Banking & Cards': { fg: '#60A5FA', bg: 'rgba(59, 130, 246, 0.14)', border: 'rgba(59, 130, 246, 0.35)' },
  'E-Commerce & Retail': { fg: '#F472B6', bg: 'rgba(236, 72, 153, 0.14)', border: 'rgba(236, 72, 153, 0.35)' },
  'Automotive & Mobility': { fg: '#34D399', bg: 'rgba(16, 185, 129, 0.14)', border: 'rgba(16, 185, 129, 0.35)' },
};

const PALETTE = [
  { fg: '#38BDF8', bg: 'rgba(56, 189, 248, 0.14)', border: 'rgba(56, 189, 248, 0.35)' },
  { fg: '#A78BFA', bg: 'rgba(167, 139, 250, 0.14)', border: 'rgba(167, 139, 250, 0.35)' },
  { fg: '#34D399', bg: 'rgba(52, 211, 153, 0.14)', border: 'rgba(52, 211, 153, 0.35)' },
  { fg: '#FB923C', bg: 'rgba(251, 146, 60, 0.14)', border: 'rgba(251, 146, 60, 0.35)' },
];

export function getCategoryStyle(category: string) {
  if (CAT_STYLES[category]) return CAT_STYLES[category];
  let sum = 0;
  for (let i = 0; i < category.length; i++) sum += category.charCodeAt(i);
  return PALETTE[sum % PALETTE.length];
}
