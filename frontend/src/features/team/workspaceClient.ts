/** Company selection is only a client preference, NOT an authorization token.
 * Django must verify the user's active Membership on every scoped request.
 */
import { api } from "../../lib/api";

const STORAGE_KEY = "cbr.active.organization.id";

export function getActiveWorkspace(): string | null {
  try {
    return sessionStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setActiveWorkspace(id: string | null): void {
  try {
    if (id) sessionStorage.setItem(STORAGE_KEY, id);
    else sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Storage can be unavailable in private browsing; Django remains authoritative.
  }
}

// Import this module once in App.tsx before any auth query is started.
api.interceptors.request.use((config) => {
  const id = getActiveWorkspace();
  if (id) config.headers.set("X-Organization-ID", id);
  return config;
});
