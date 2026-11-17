/**
 * Cross-tab *notification*, not authentication. Contains no credentials,
 * session IDs, or account identifiers. The receiver always asks Django.
 */
export const CBR_AUTH_CHANNEL = "cbr-auth-state-v1";
export const CBR_AUTH_STORAGE_KEY = "cbr.auth.event.v1";

export interface AuthStateEvent {
  type: "auth-changed";
  id: string;
}

export function isAuthStateEvent(value: unknown): value is AuthStateEvent {
  if (typeof value !== "object" || value === null) return false;
  const obj = value as Record<string, unknown>;
  return obj.type === "auth-changed" && typeof obj.id === "string" && obj.id.length > 0;
}

/** Call only after a login, registration, or logout has completed successfully. */
export function announceAuthenticationChanged(): void {
  const event: AuthStateEvent = {
    type: "auth-changed",
    id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
  };

  // BroadcastChannel is supported in modern Chrome/Edge/Firefox.
  try {
    const channel = new BroadcastChannel(CBR_AUTH_CHANNEL);
    channel.postMessage(event);
    channel.close();
  } catch {
    // Browsers without BroadcastChannel use the storage event below.
  }

  try {
    localStorage.setItem(CBR_AUTH_STORAGE_KEY, JSON.stringify(event));
  } catch {
    // Private browsing may restrict localStorage; focus fallback still runs.
  }
}
