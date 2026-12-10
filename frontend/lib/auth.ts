export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export type AuthUser = {
  id: number;
  name: string;
  email: string;
};

const TOKEN_KEY = "nexora_access_token";
const USER_KEY = "nexora_user";

// =====================================
// TOKEN MANAGEMENT
// =====================================

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

// =====================================
// SAVE AUTHENTICATION
// =====================================

export function saveAuth(data: any): void {
  const token = data?.access_token || data?.token;

  if (!token) {
    throw new Error("Authentication token not found.");
  }

  localStorage.setItem(TOKEN_KEY, token);

  const user = data?.user || data;

  if (user?.email) {
    const savedUser: AuthUser = {
      id: user.id || user.user_id || 0,
      name: user.name || "",
      email: user.email,
    };

    localStorage.setItem(USER_KEY, JSON.stringify(savedUser));
  }
}

// =====================================
// GET SAVED USER
// =====================================

export function getSavedUser(): AuthUser | null {
  if (typeof window === "undefined") return null;

  try {
    const user = localStorage.getItem(USER_KEY);
    return user ? JSON.parse(user) : null;
  } catch {
    return null;
  }
}

// =====================================
// CLEAR AUTHENTICATION
// =====================================

export function clearAuth(): void {
  if (typeof window === "undefined") return;

  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

// =====================================
// LOGIN / SIGNUP / GOOGLE LOGIN
// =====================================

export async function authRequest(
  path: "/auth/login" | "/auth/signup" | "/auth/google",
  body: Record<string, unknown>
) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.detail || "Authentication failed.");
  }

  saveAuth(data);

  return data;
}

// =====================================
// GOOGLE LOGIN
// =====================================

export async function googleLogin(credential: string) {
  if (!credential) {
    throw new Error("Google credential is missing.");
  }

  return authRequest("/auth/google", {
    credential,
  });
}

// =====================================
// GET CURRENT USER
// =====================================

export async function getCurrentUser(): Promise<AuthUser> {
  const token = getAccessToken();

  if (!token) {
    throw new Error("Please log in.");
  }

  const response = await fetch(`${API_BASE}/auth/me`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    clearAuth();
    throw new Error(data.detail || "Session expired.");
  }

  const user = data.user || data;

  const currentUser: AuthUser = {
    id: user.id || user.user_id || 0,
    name: user.name || "",
    email: user.email || "",
  };

  localStorage.setItem(USER_KEY, JSON.stringify(currentUser));

  return currentUser;
}

// =====================================
// AUTHENTICATED API FETCH
// =====================================

export async function apiFetch(
  input: RequestInfo | URL,
  init: RequestInit = {}
): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = getAccessToken();

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  if (
    init.body &&
    !(init.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  return fetch(input, {
    ...init,
    headers,
  });
}