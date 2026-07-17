// Typed API client. All requests go to the same origin (/api/v1) — nginx (or
// the Vite dev proxy) forwards them to the FastAPI container, so no CORS.

const BASE = "/api/v1";
const TOKEN_KEY = "cybersentinel.token";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface Organization {
  id: string;
  name: string;
  role: string;
  created_at: string;
}

export interface Project {
  id: string;
  organization_id: string;
  name: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface Member {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  joined_at: string;
}

interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

/** RFC 9457 problem+json body returned by the API on every error. */
interface Problem {
  title?: string;
  detail?: string;
  status?: number;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token === null) {
    localStorage.removeItem(TOKEN_KEY);
  } else {
    localStorage.setItem(TOKEN_KEY, token);
  }
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const response = await fetch(`${BASE}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (response.status === 204) return undefined as T;

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const problem = (await response.json()) as Problem;
      message = problem.detail ?? problem.title ?? message;
    } catch {
      // keep the generic message
    }
    throw new ApiError(response.status, message);
  }
  return (await response.json()) as T;
}

export const api = {
  register: (email: string, password: string, fullName: string) =>
    request<User>("POST", "/auth/register", {
      email,
      password,
      full_name: fullName,
    }),

  login: (email: string, password: string) =>
    request<TokenResponse>("POST", "/auth/login", { email, password }),

  me: () => request<User>("GET", "/auth/me"),

  listOrganizations: () => request<Organization[]>("GET", "/organizations"),

  createOrganization: (name: string) =>
    request<Organization>("POST", "/organizations", { name }),

  getOrganization: (orgId: string) =>
    request<Organization>("GET", `/organizations/${orgId}`),

  listMembers: (orgId: string) =>
    request<Member[]>("GET", `/organizations/${orgId}/members`),

  addMember: (orgId: string, email: string, role: string) =>
    request<Member>("POST", `/organizations/${orgId}/members`, { email, role }),

  removeMember: (orgId: string, userId: string) =>
    request<void>("DELETE", `/organizations/${orgId}/members/${userId}`),

  listProjects: (orgId: string) =>
    request<Project[]>("GET", `/organizations/${orgId}/projects`),

  createProject: (orgId: string, name: string, description: string) =>
    request<Project>("POST", `/organizations/${orgId}/projects`, {
      name,
      description,
    }),

  updateProject: (
    orgId: string,
    projectId: string,
    changes: { name?: string; description?: string },
  ) =>
    request<Project>(
      "PATCH",
      `/organizations/${orgId}/projects/${projectId}`,
      changes,
    ),

  deleteProject: (orgId: string, projectId: string) =>
    request<void>("DELETE", `/organizations/${orgId}/projects/${projectId}`),
};
