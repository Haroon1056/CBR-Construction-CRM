import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { LockKeyhole, ShieldCheck, Users, ClipboardCheck } from "lucide-react";

/**
 * Visual-only replacement for the existing PasswordPageLayout.
 * The ForgotPasswordPage and ResetPasswordPage components keep their exact
 * form state, API calls, password rules, token handling, and success messages.
 */
export default function PasswordPageLayout({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <main className="cbr-auth-page">
      <div className="cbr-auth-frame">
        <section className="auth-background cbr-auth-recovery-hero" aria-label="CBR Construction branding">
          <div className="relative z-10">
            <Link to="/" aria-label="Return to CBR Construction login" className="inline-flex">
              <img
                src="/brand/cbr-logo-transparent.png"
                alt="CBR Construction & Restoration"
                className="h-20 w-40 object-contain"
              />
            </Link>
          </div>
          <div className="relative z-10 max-w-[440px]">
            <span className="inline-flex rounded-full border border-white/20 bg-white/10 px-4 py-2 text-xs font-semibold text-blue-100">
              SECURE ACCOUNT ACCESS
            </span>
            <h1 className="mt-7 text-[48px] font-extrabold leading-tight tracking-tight">
              Your business.
              <br />Your team.
              <br /><span className="text-[#ff5262]">Protected.</span>
            </h1>
            <p className="mt-5 max-w-sm text-sm leading-7 text-white/90">
              Keep your construction projects and company information secure with CBR Construction CRM.
            </p>
            <div className="mt-8 grid gap-4">
              <div className="flex items-center gap-3 text-sm text-white/95">
                <ShieldCheck size={20} className="text-[#ff6672]" />
                Secure account recovery
              </div>
              <div className="flex items-center gap-3 text-sm text-white/95">
                <Users size={20} className="text-[#ff6672]" />
                Protected company workspaces
              </div>
              <div className="flex items-center gap-3 text-sm text-white/95">
                <ClipboardCheck size={20} className="text-[#ff6672]" />
                Built for your construction team
              </div>
            </div>
          </div>
          <div className="relative z-10 text-xs text-blue-100">
            © 2026 CBR Construction & Restoration CRM
          </div>
        </section>

        <section className="cbr-auth-content" aria-label="Account recovery">
          <div className="cbr-auth-form-inner w-full max-w-[465px]">
            <Link to="/" className="mb-7 block lg:hidden" aria-label="CBR Construction sign in">
              <img src="/brand/cbr-logo-transparent.png" alt="CBR Construction" className="h-20 w-40 object-contain" />
            </Link>
            <span className="mb-4 inline-flex items-center gap-2 rounded-lg bg-blue-50 px-3 py-2 text-xs font-semibold text-[#093a8d]">
              <LockKeyhole size={15} /> ACCOUNT SECURITY
            </span>
            <h2 className="text-[32px] font-extrabold tracking-tight text-[#0b1d3c]">{title}</h2>
            <p className="mt-3 text-sm leading-6 text-slate-500">{description}</p>
            <div className="mt-7">{children}</div>
            <p className="mt-8 border-t border-slate-100 pt-5 text-center text-sm text-slate-500">
              Remember your password?{" "}
              <Link to="/" className="font-semibold text-[#093a8d] hover:underline">Sign in</Link>
            </p>
          </div>
        </section>
      </div>
    </main>
  );
}
