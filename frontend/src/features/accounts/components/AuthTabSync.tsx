import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import type { SessionData } from "../../../lib/api";
import { setActiveWorkspace } from "../../team/workspaceClient";
import {
  CBR_AUTH_CHANNEL,
  CBR_AUTH_STORAGE_KEY,
  isAuthStateEvent,
} from "../authTabEvents";

/**
 * Reconcile shared-cookie authentication across tabs.
 *
 * Important:
 * - Django is authoritative; a broadcast event is never proof of login.
 * - Only one reconciliation request can run at once in this tab.
 * - Focus + visibility changes are coalesced to avoid request bursts.
 * - The same user's tab-local workspace selection is never overwritten.
 * - Offline/server errors never imply logout. Only HTTP 401 does.
 */
export default function AuthTabSync() {
  const queryClient = useQueryClient();

  useEffect(() => {
    let disposed = false;
    let channel: BroadcastChannel | null = null;
    let lastMessageId = "";
    let lastFocusCheck = 0;
    let inFlight: Promise<void> | null = null;
    let followUpRequested = false;

    async function checkSession(): Promise<void> {
      try {
        // Bypass the active-company Axios interceptor. The user's currently
        // selected company must not interfere with authentication checks.
        const response = await fetch("/api/auth/me/", {
          method: "GET",
          credentials: "same-origin",
          cache: "no-store",
          headers: { Accept: "application/json" },
        });
        if (disposed) return;

        if (response.status === 401) {
          await queryClient.cancelQueries();
          if (disposed) return;
          queryClient.clear();
          setActiveWorkspace(null);
          if (window.location.pathname.startsWith("/app")) {
            window.location.replace("/");
          }
          return;
        }

        // Do not mistake a network failure, 429, 500, or any other transient
        // response for logout.
        if (!response.ok) return;

        const serverSession = (await response.json()) as SessionData;
        if (disposed || !serverSession.user?.id) return;

        const cached = queryClient.getQueryData<SessionData>(["auth", "me"]);
        if (!cached || cached.user.id !== serverSession.user.id) {
          // Another tab signed in as a different person. Never retain
          // user-scoped caches or a previously selected company.
          await queryClient.cancelQueries();
          if (disposed) return;
          setActiveWorkspace(null);
          queryClient.clear();
          queryClient.setQueryData(["auth", "me"], serverSession);
          if (cached && window.location.pathname.startsWith("/app")) {
            window.location.replace("/app");
          }
          return;
        }

        // Identity is unchanged. Update user metadata only when necessary.
        // Do NOT invalidate the same query here: doing so creates a second
        // /auth/me request for every focus/visibility reconciliation.
        // Keep this tab's selected organization instead of replacing it with
        // the server's default organization.
        if (JSON.stringify(cached.user) !== JSON.stringify(serverSession.user)) {
          queryClient.setQueryData<SessionData>(["auth", "me"], (current) => {
            if (!current || current.user.id !== serverSession.user.id) return current;
            return { ...current, user: serverSession.user };
          });
        }
      } catch {
        // Browser offline: do not sign anyone out based on a fetch failure.
      }
    }

    function reconcile(forced: boolean): void {
      if (disposed) return;
      const now = Date.now();
      if (!forced) {
        // Browsers commonly fire both focus and visibilitychange together.
        if (now - lastFocusCheck < 5_000) return;
        lastFocusCheck = now;
      }

      if (inFlight) {
        // Auth changes must be checked again if they arrived while an older
        // request was still in progress. Ordinary focus events needn't queue.
        if (forced) followUpRequested = true;
        return;
      }

      inFlight = checkSession().finally(() => {
        inFlight = null;
        if (!disposed && followUpRequested) {
          followUpRequested = false;
          reconcile(true);
        }
      });
    }

    function handleNotification(raw: unknown): void {
      if (!isAuthStateEvent(raw) || raw.id === lastMessageId) return;
      lastMessageId = raw.id;
      reconcile(true);
    }

    function onStorage(event: StorageEvent): void {
      if (event.key !== CBR_AUTH_STORAGE_KEY || !event.newValue) return;
      try {
        handleNotification(JSON.parse(event.newValue) as unknown);
      } catch {
        // Ignore malformed, unauthenticated cross-tab notifications.
      }
    }

    function onFocus(): void {
      reconcile(false);
    }

    function onVisibility(): void {
      if (document.visibilityState === "visible") reconcile(false);
    }

    try {
      channel = new BroadcastChannel(CBR_AUTH_CHANNEL);
      channel.onmessage = (event: MessageEvent<unknown>) => {
        handleNotification(event.data);
      };
    } catch {
      // Storage and focus fallbacks still work without BroadcastChannel.
    }

    window.addEventListener("storage", onStorage);
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      disposed = true;
      channel?.close();
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [queryClient]);

  return null;
}
