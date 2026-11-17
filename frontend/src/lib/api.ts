
import axios from "axios";

export interface SessionData {
  user: {
    id: string;
    email: string;
    first_name: string;
    last_name: string;
    is_staff: boolean;
    google_connected: boolean;
    avatar_url?: string | null;
    email_verified: boolean;
  };
  organization: {
    id: string;
    name: string;
    role: string;
  } | null;
}

export interface RegisterData {
  first_name: string;
  last_name: string;
  company_name: string;
  email: string;
  password: string;
  confirm_password: string;
}

export const api = axios.create({
  baseURL: "/api",
  withCredentials: true,
  withXSRFToken: true,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
  headers: {
    "Content-Type": "application/json",
  },
});

async function prepareCsrf() {
  await api.get("/auth/csrf/");
}

export async function registerAccount(data: RegisterData) {
  await prepareCsrf();
  const response = await api.post<SessionData>(
    "/auth/register/",
    data,
  );
  return response.data;
}

export async function loginAccount(email: string, password: string) {
  await prepareCsrf();
  const response = await api.post<SessionData>(
    "/auth/login/",
    { email, password },
  );
  return response.data;
}

export async function loginWithGoogle(credential: string) {
  await prepareCsrf();
  const response = await api.post<SessionData>(
    "/auth/google/",
    { credential },
  );
  return response.data;
}

export async function getCurrentUser() {
  const response = await api.get<SessionData>("/auth/me/");
  return response.data;
}

export async function logoutAccount() {
  await prepareCsrf();
  await api.post("/auth/logout/", {});
}


export function getApiError(error: unknown): string {
  function extractMessages(
    value: unknown,
    field = "",
    depth = 0
  ): string[] {
    if (depth > 5 || value == null) {
      return [];
    }

    if (typeof value === "string") {
      const message = value.trim();

      if (!message) return [];

      return [field ? `${field}: ${message}` : message];
    }

    if (Array.isArray(value)) {
      return value.flatMap((item) =>
        extractMessages(item, field, depth + 1)
      );
    }

    if (typeof value === "object") {
      return Object.entries(
        value as Record<string, unknown>
      ).flatMap(([key, item]) => {
        const normalizedKey = key
          .replaceAll("_", " ")
          .replace(/\b\w/g, (character) =>
            character.toUpperCase()
          );

        // These are general DRF error fields.
        // Display their messages without a field prefix.
        const generalFields = [
          "detail",
          "non_field_errors",
          "message",
          "error",
        ];

        const nextField = generalFields.includes(key)
          ? field
          : field
            ? `${field} → ${normalizedKey}`
            : normalizedKey;

        return extractMessages(
          item,
          nextField,
          depth + 1
        );
      });
    }

    return [];
  }

  if (axios.isAxiosError(error)) {
    if (!error.response) {
      return "Cannot connect to the server. Check that Django is running.";
    }

    const { status, data } = error.response;

    // Preserve informative messages returned by Django.
    if (status === 401) {
      return "Your session has expired. Please sign in again.";
    }

    const messages = extractMessages(data);

    if (messages.length > 0) {
      return [...new Set(messages)].slice(0, 5).join("\n");
    }

    if (status === 403) {
      return "You do not have permission to perform this action.";
    }

    if (status === 404) {
      return "The requested record was not found or is not accessible.";
    }

    if (status === 409) {
      return "This action conflicts with an existing record.";
    }

    if (status === 400) {
      return "Please check the submitted information and try again.";
    }

    if (status >= 500) {
      return "The server encountered an error. Please try again.";
    }

    return `Request failed (HTTP ${status}).`;
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return "Something went wrong. Please try again.";
}



export async function linkGoogleAccount(
  credential: string,
  password: string,
): Promise<SessionData> {
  await prepareCsrf();

  const response = await api.post<SessionData>(
    "/auth/google/link/",
    {
      credential,
      password,
    },
  );

  return response.data;
}
