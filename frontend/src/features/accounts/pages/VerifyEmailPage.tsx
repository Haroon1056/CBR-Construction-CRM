
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  BadgeCheck,
  CircleAlert,
  LoaderCircle,
} from "lucide-react";

import { api, getApiError } from "../../../lib/api";

type VerificationResult = {
  status: "success" | "error";
  message: string;
};

export default function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";

  const started = useRef(false);
  const queryClient = useQueryClient();

  const [result, setResult] =
    useState<VerificationResult | null>(null);

  // Derive the display state without calling
  // setState synchronously inside useEffect.
  const status = !token
    ? "error"
    : result?.status ?? "working";

  const message = !token
    ? "This verification link is missing its token."
    : result?.message ??
      "Checking your verification link...";

  useEffect(() => {
    if (!token || started.current) return;

    started.current = true;

    async function verifyEmail() {
      try {
        await api.get("/auth/csrf/");

        await api.post("/auth/email/verify/", {
          token,
        });

        await queryClient.invalidateQueries({
          queryKey: ["auth", "me"],
        });

        setResult({
          status: "success",
          message:
            "Your email address has been verified successfully.",
        });
      } catch (error) {
        setResult({
          status: "error",
          message: getApiError(error),
        });
      } finally {
        // Remove the token from browser history.
        window.history.replaceState(
          null,
          "",
          "/verify-email"
        );
      }
    }

    void verifyEmail();
  }, [token, queryClient]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-[#f3f6fa] px-4 py-8">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-xl shadow-slate-900/5">
        <img
          src="/brand/cbr-logo-transparent.png"
          alt="CBR Construction & Restoration"
          className="mx-auto mb-5 h-20 w-36 object-contain"
        />

        <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-50 text-[#093a8d]">
          {status === "working" && (
            <LoaderCircle
              size={29}
              className="animate-spin"
            />
          )}

          {status === "success" && (
            <BadgeCheck
              size={29}
              className="text-green-600"
            />
          )}

          {status === "error" && (
            <CircleAlert
              size={29}
              className="text-[#c80e1b]"
            />
          )}
        </div>

        <h1 className="text-2xl font-bold text-slate-900">
          Email Verification
        </h1>

        <p
          aria-live="polite"
          className="mt-3 text-sm leading-6 text-slate-600"
        >
          {message}
        </p>

        {status !== "working" && (
          <Link
            to={
              status === "success"
                ? "/app/settings"
                : "/"
            }
            className="mt-6 inline-flex min-h-11 items-center justify-center rounded-xl bg-[#c80e1b] px-6 text-sm font-semibold text-white hover:bg-[#aa101b]"
          >
            {status === "success"
              ? "Go to Account Settings"
              : "Sign in to request a new link"}
          </Link>
        )}
      </section>
    </main>
  );
}
