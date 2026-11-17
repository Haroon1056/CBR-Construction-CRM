import CustomersWorkspace from "./features/customers/CustomersWorkspace"; // module4a
import SalesPipelineWorkspace from "./features/pipeline/SalesPipelineWorkspace";

import { useState, type FormEvent } from "react";
import { Link, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { GoogleLogin } from "@react-oauth/google";
import AccountSettings from "./pages/AccountSettings";
import "./styles/crm-shell.css";
import "./styles/cbr-brand-theme.css";
import "./styles/cbr-auth-layout.css";
import CrmSidebar from "./components/CrmSidebar";
import CrmHeader from "./components/CrmHeader";
import FoundationDashboard from "./features/foundation/FoundationDashboard";
import VerifyEmailPage from "./features/accounts/pages/VerifyEmailPage";
import EmailVerificationNotice from "./features/accounts/components/EmailVerificationNotice";
import ForgotPasswordPage from "./features/accounts/pages/ForgotPasswordPage";
import ResetPasswordPage from "./features/accounts/pages/ResetPasswordPage";
import "./features/team/workspaceClient";
import { setActiveWorkspace } from "./features/team/workspaceClient";
import TeamManagementPage from "./features/team/pages/TeamManagementPage";
import AcceptInvitationPage, {
  PENDING_INVITE_KEY,
} from "./features/team/pages/AcceptInvitationPage";
import AuthTabSync from "./features/accounts/components/AuthTabSync";
import { announceAuthenticationChanged } from "./features/accounts/authTabEvents";
import SecurityActivityPage from "./features/security/pages/SecurityActivityPage";

import LeadsWorkspace from "./features/leads/LeadsWorkspace";
import PropertiesWorkspace from "./features/properties/PropertiesWorkspace";
import InspectionsWorkspace from "./features/inspections/InspectionsWorkspace";
import EstimatesWorkspace from "./features/estimates/EstimatesWorkspace";
import ContractsWorkspace from "./features/contracts/ContractsWorkspace";
import ContractSignPage from "./features/contracts/ContractSignPage";
import ProjectsWorkspace from './features/projects/ProjectsWorkspace';
import CrewsWorkspace from './features/crews/CrewsWorkspace';
import MaterialsWorkspace from "./features/materials/MaterialsWorkspace";
import BillingWorkspace from "./features/billing/BillingWorkspace";
import AnalyticsWorkspace from "./features/analytics/AnalyticsWorkspace";

import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  LockKeyhole,
  ShieldCheck,
  Users,
} from "lucide-react";

import {
  getApiError,
  getCurrentUser,
  loginAccount,
  loginWithGoogle,
  logoutAccount,
  registerAccount,
  type RegisterData,
  type SessionData,
  linkGoogleAccount,
} from "./lib/api";
import AppointmentsWorkspace from "./features/appointments/AppointmentsWorkspace";

const googleEnabled = Boolean(import.meta.env.VITE_GOOGLE_CLIENT_ID);

function Brand({ light = false }: { light?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <img src="/brand/cbr-logo-transparent.png" alt="CBR Construction logo" className="h-12 w-16 object-contain" />
      <div>
        <div className={`text-xl font-extrabold tracking-tight ${light ? "text-white" : "text-[#101e35]"}`}>
          CBR Construction
        </div>
        <div className={`text-[10px] font-bold tracking-[0.19em] ${light ? "text-blue-200" : "text-slate-500"}`}>
          BUSINESS MANAGEMENT CRM
        </div>
      </div>
    </div>
  );
}

function FormField({
  label,
  value,
  onChange,
  type = "text",
  placeholder,
  autoComplete,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder: string;
  autoComplete?: string;
}) {
  return (
    <label className="block">
      <span className="mb-2 block text-sm font-semibold text-[#253955]">{label}</span>
      <input
        className="auth-field"
        type={type}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        autoComplete={autoComplete}
        required
      />
    </label>
  );
}

function AuthPage({ mode }: { mode: "login" | "register" }) {
  const isRegister = mode === "register";
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function completeLogin(session: SessionData) {
    setActiveWorkspace(null); // Old browser-tab workspace must not leak to the new session.
    queryClient.clear();
    queryClient.setQueryData(["auth", "me"], session);
    announceAuthenticationChanged();
    let pendingToken = "";
    try { pendingToken = sessionStorage.getItem(PENDING_INVITE_KEY) ?? ""; } catch { /* unavailable */ }
    if (pendingToken) {
      navigate(`/accept-invite?token=${encodeURIComponent(pendingToken)}`, { replace: true });
    } else {
      navigate("/app", { replace: true });
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);

    try {
      if (isRegister) {
        if (password !== confirmPassword) {
          throw new Error("Passwords do not match.");
        }

        const payload: RegisterData = {
          first_name: firstName,
          last_name: lastName,
          company_name: companyName,
          email,
          password,
          confirm_password: confirmPassword,
        };

        completeLogin(await registerAccount(payload));
      } else {
        completeLogin(await loginAccount(email, password));
      }
    } catch (err) {
      setError(err instanceof Error && !("isAxiosError" in err)
        ? err.message
        : getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  async function handleGoogle(credential?: string) {
    if (!credential) {
      setError("Google did not return a valid credential.");
      return;
    }

    setError("");
    setBusy(true);

    try {
      const session = await loginWithGoogle(credential);
      completeLogin(session);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="cbr-auth-page">
      <div className="cbr-auth-frame">
        <section className="auth-background cbr-auth-hero relative hidden flex-col justify-between overflow-hidden text-white lg:flex">
          <div className="relative z-10">
            <Brand light />
          </div>

          <div className="pointer-events-none absolute inset-x-0 bottom-20 opacity-20">
            <svg viewBox="0 0 650 350" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M-30 235L182 75L395 235" stroke="white" strokeWidth="7" strokeLinejoin="round"/>
              <path d="M242 255L425 115L650 275" stroke="white" strokeWidth="7" strokeLinejoin="round"/>
              <path d="M80 180V345H314V177" stroke="white" strokeWidth="5"/>
              <path d="M334 203V348H567V212" stroke="white" strokeWidth="5"/>
              <path d="M140 248H210V345H140V248Z" stroke="white" strokeWidth="5"/>
              <path d="M383 260H464V316H383V260Z" stroke="white" strokeWidth="5"/>
              <path d="M275 85V24H322V124" stroke="white" strokeWidth="6"/>
            </svg>
          </div>

          <div className="relative z-10 max-w-[450px]">
            <span className="inline-flex rounded-full border border-white/20 bg-white/10 px-4 py-2 text-xs font-semibold tracking-wide text-blue-100">
              ALL-IN-ONE CONSTRUCTION CRM
            </span>

            <h1 className="mt-7 text-4xl font-bold leading-[1.18] tracking-tight xl:text-[49px]">
              Manage your
              <br />
              construction business
              <br />
              <span className="text-[#fb626b]">in one place.</span>
            </h1>

            <p className="mt-5 max-w-sm text-[15px] leading-7 text-[#c1d2e6]">
              Simplify daily operations, organize your team, and keep every project moving forward.
            </p>

            <div className="mt-8 grid gap-4">
              {[
                "Manage customers and business opportunities",
                "Keep projects, teams and schedules organized",
                "Track important business operations in one system",
              ].map((item) => (
                <div key={item} className="flex items-center gap-3 text-sm text-white/90">
                  <CheckCircle2 size={19} className="shrink-0 text-[#fb626b]" />
                  <span>{item}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="relative z-10 text-xs text-blue-200">
            © 2026 CBR Construction. All rights reserved.
          </div>
        </section>

        <section className="cbr-auth-content">
          <div className="cbr-auth-form-inner w-full max-w-[440px]">
            <div className="mb-10 lg:hidden">
              <Brand />
            </div>

            <div className="mb-8">
              <div className="mb-3 inline-flex rounded-lg bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-700">
                {isRegister ? "CREATE YOUR WORKSPACE" : "WELCOME BACK"}
              </div>

              <h2 className="text-3xl font-extrabold tracking-tight text-[#101e35]">
                {isRegister ? "Create your account" : "Welcome Back"}
              </h2>

              <p className="mt-2 text-sm leading-6 text-slate-500">
                {isRegister
                  ? "Set up your company workspace and get started."
                  : "Sign in to your CBR Construction account."}
              </p>
            </div>

            {error && (
              <div role="alert" className="mb-5 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </div>
            )}

            <form className="space-y-4" onSubmit={handleSubmit}>
              {isRegister && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <FormField
                      label="First name"
                      placeholder="John"
                      value={firstName}
                      onChange={setFirstName}
                      autoComplete="given-name"
                    />
                    <FormField
                      label="Last name"
                      placeholder="Smith"
                      value={lastName}
                      onChange={setLastName}
                      autoComplete="family-name"
                    />
                  </div>

                  <FormField
                    label="Company name"
                    placeholder="Your construction company"
                    value={companyName}
                    onChange={setCompanyName}
                    autoComplete="organization"
                  />
                </>
              )}

              <FormField
                label="Email address"
                type="email"
                placeholder="name@company.com"
                value={email}
                onChange={setEmail}
                autoComplete="email"
              />

              <div>
                <label className="mb-2 block text-sm font-semibold text-[#253955]" htmlFor="password">
                  Password
                </label>

                <div className="relative">
                  <input
                    id="password"
                    className="auth-field pr-12"
                    type={showPassword ? "text" : "password"}
                    placeholder="Enter your password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    autoComplete={isRegister ? "new-password" : "current-password"}
                    minLength={isRegister ? 10 : undefined}
                    required
                  />

                  <button
                    type="button"
                    className="absolute right-3 top-3 text-slate-400 hover:text-[#101e35]"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    onClick={() => setShowPassword((value) => !value)}
                  >
                    {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
                  </button>
                </div>
              </div>

              {isRegister && (
                <FormField
                  label="Confirm password"
                  type="password"
                  placeholder="Confirm your password"
                  value={confirmPassword}
                  onChange={setConfirmPassword}
                  autoComplete="new-password"
                />
              )}

              {!isRegister && (
                <p className="text-right text-xs text-slate-500">
                  <Link to="/forgot-password" className="font-semibold text-[#093a8d] hover:underline">
                    Forgot your password?
                  </Link>
                </p>
              )}

              <button
                type="submit"
                disabled={busy}
                className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#c8101e] font-semibold text-white transition hover:bg-[#a70e18] disabled:opacity-60"
              >
                {busy ? "Please wait..." : isRegister ? "Create Account" : "Sign In"}
                {!busy && <ArrowRight size={18} />}
              </button>
            </form>

            <div className="my-6 flex items-center gap-4">
              <div className="h-px flex-1 bg-slate-200" />
              <span className="text-xs font-medium text-slate-400">OR CONTINUE WITH</span>
              <div className="h-px flex-1 bg-slate-200" />
            </div>

            <div className="flex min-h-11 justify-center">
              {googleEnabled ? (
                <GoogleLogin
                  onSuccess={(response) => void handleGoogle(response.credential)}
                  onError={() => setError("Google sign-in failed. Please try again.")}
                  theme="outline"
                  shape="rectangular"
                  size="large"
                  width="320"
                  text={isRegister ? "signup_with" : "signin_with"}
                />
              ) : (
                <div className="rounded-lg border border-slate-200 px-4 py-3 text-center text-xs text-slate-500">
                  Google Sign-In will be available after OAuth configuration.
                </div>
              )}
            </div>

            <p className="mt-7 text-center text-sm text-slate-500">
              {isRegister ? "Already have an account?" : "New to CBR Construction?"}{" "}
              <Link
                className="font-bold text-[#093a8d] hover:underline"
                to={isRegister ? "/" : "/register"}
              >
                {isRegister ? "Sign In" : "Create Account"}
              </Link>
            </p>

            <div className="mt-8 flex items-center justify-center gap-2 border-t border-slate-100 pt-5 text-xs text-slate-400">
              <LockKeyhole size={14} />
              Secure account access
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}

function ProtectedWorkspace({
  view = "dashboard",
}: {
  view?: "dashboard" | "leads" | "overview" | "settings" | "team" | "security" | "pipeline" | "customers" | "properties" | "appointments" | "inspections" | "estimates" | "contracts" | "projects" | "crews" | "materials" | "billing" | "analytics";
}) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const [searchTerm, setSearchTerm] = useState("");

  const [googlePassword, setGooglePassword] = useState("");
  const [linkingGoogle, setLinkingGoogle] = useState(false);
  const [googleLinkError, setGoogleLinkError] = useState("");
  const [googleLinkSuccess, setGoogleLinkSuccess] = useState("");

  const { data, isPending, isError } = useQuery({
    queryKey: ["auth", "me"],
    queryFn: getCurrentUser,
    retry: false,
  });

  async function handleLogout() {
    setSigningOut(true);
    setLogoutError("");

    try {
      await logoutAccount();
      setActiveWorkspace(null);
      queryClient.clear();
      announceAuthenticationChanged();
      navigate("/", { replace: true });
    } catch (error) {
      setLogoutError(getApiError(error));
    } finally {
      setSigningOut(false);
    }
  }

  
  async function handleConnectGoogle(credential?: string) {
    if (!credential) {
      setGoogleLinkError("Google did not return a credential.");
      return;
    }

    if (!googlePassword) {
      setGoogleLinkError(
        "Enter your current account password first.",
      );
      return;
    }

    setLinkingGoogle(true);
    setGoogleLinkError("");
    setGoogleLinkSuccess("");

    try {
      const session = await linkGoogleAccount(
        credential,
        googlePassword,
      );

      queryClient.setQueryData(["auth", "me"], session);
      setGooglePassword("");
      setGoogleLinkSuccess(
        "Your Google account is now connected successfully.",
      );
    } catch (error) {
      setGoogleLinkError(getApiError(error));
    } finally {
      setLinkingGoogle(false);
    }
  }


  if (isPending) {
    return <div className="p-10 text-slate-600">Loading your account...</div>;
  }

  if (isError || !data) {
    return <Navigate to="/" replace />;
  }

  const fullName = `${data.user.first_name} ${data.user.last_name}`.trim();

  return (
    <div className="cbr-app-shell">
      <CrmSidebar active={view} companyName={data.organization?.name ?? "Company workspace"} />
      <div className="cbr-app-frame">
        <CrmHeader
          name={fullName || data.user.email}
          role={data.organization?.role ?? "Administrator"}
          avatarUrl={data.user.avatar_url}
          search={searchTerm}
          onSearch={setSearchTerm}
          onLogout={() => void handleLogout()}
          signingOut={signingOut}
          workspaceId={data.organization?.id}
        />
        {logoutError && (
          <p className="mx-5 mt-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700" role="alert">{logoutError}</p>
        )}
        <main className={`cbr-workspace-main ${view === "dashboard" ? "cbr-workspace-main--dashboard" : ""}`}>
          {view === "security" ? (
            <SecurityActivityPage
              organizationId={data.organization?.id}
              organizationName={data.organization?.name}
              role={data.organization?.role}
            />
          ) : view === "team" ? (
            <TeamManagementPage
              organizationId={data.organization?.id}
              organizationName={data.organization?.name}
              role={data.organization?.role}
            />
          ) : view === "customers" ? (
            data.organization?.id ? (
              <CustomersWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">Please select an active company workspace.</div>
            )
          ) : view === "pipeline" ? (
            data.organization?.id ? (
              <SalesPipelineWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">Please select an active company workspace.</div>
            )
          ) : view === "properties" ? (
            data.organization?.id ? (
              <PropertiesWorkspace
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select an active company workspace.
              </div>
            )
          ) : view === "appointments" ? (
            data.organization?.id ? (
              <AppointmentsWorkspace
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select an active company workspace.
              </div>
            )
          ) : view === "inspections" ? (
            data.organization?.id ? (
              <InspectionsWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
              />
            ) : (
              <div role="alert">
                Please select an active company workspace.
              </div>
            )
          ) : view === "estimates" ? (
            data.organization?.id ? (
              <EstimatesWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select an active company workspace.
              </div>
            )
          ) : view === "contracts" ? (
            data.organization?.id ? (
              <ContractsWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select an active company workspace.
              </div>
            )
          ) : view === 'projects' ? (
            data.organization?.id ? (
              <ProjectsWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">Please select an active company workspace.</div>
            )
          ) : view === "crews" ? (
            data.organization?.id ? (
              <CrewsWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select a company workspace.
              </div>
            )
          ) : view === "materials" ? (
            data.organization?.id ? (
              <MaterialsWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select a company workspace.
              </div>
            )
          ) : view === "billing" ? (
            data.organization?.id ? (
              <BillingWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select a company workspace.
              </div>
            )
          ) : view === "analytics" ? (
            data.organization?.id ? (
              <AnalyticsWorkspace
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select a company workspace.
              </div>
            )
          ) : view === "leads" ? (
            data.organization?.id ? (
              <LeadsWorkspace
                key={data.organization.id}
                organizationId={data.organization.id}
                role={data.organization.role}
              />
            ) : (
              <div role="alert">
                Please select an active company workspace.
              </div>
            )
          ) : view === "dashboard" ? (
            <FoundationDashboard
              firstName={data.user.first_name}
              companyName={data.organization?.name ?? "Your Company"}
              organizationId={data.organization?.id}
            />
          ) : view === "settings" ? (
            <>
              <EmailVerificationNotice />
              <AccountSettings />
            </>
          ) : (
            <>
          <div>
            <h2 className="text-3xl font-bold text-[#101e35]">
              Welcome, {fullName || data.user.email}
            </h2>
            <p className="mt-2 text-slate-500">
              Your account is connected to the CBR Construction backend.
            </p>
          </div>


          <div className="grid gap-5 md:grid-cols-3">
            {[
              { icon: ShieldCheck, title: "Session", value: "Authenticated", description: "Django session verified" },
              { icon: Building2, title: "Organization", value: data.organization?.name ?? "Not assigned", description: "Linked company record" },
              { icon: Users, title: "Your Role", value: data.organization?.role ?? "System administrator", description: "Organization membership" },
            ].map((card) => {
              const Icon = card.icon;

              return (
                <div key={card.title} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                  <div className="mb-5 inline-flex rounded-xl bg-blue-50 p-3 text-blue-600">
                    <Icon size={23} />
                  </div>

                  <p className="text-sm text-slate-500">{card.title}</p>
                  <p className="mt-2 break-words text-lg font-bold text-[#101e35]">{card.value}</p>
                  <p className="mt-2 text-xs text-slate-400">{card.description}</p>
                </div>
              );
            })}
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h3 className="text-xl font-bold">Account Details</h3>

            <div className="mt-5 grid gap-5 text-sm md:grid-cols-2">
              <div>
                <p className="text-slate-500">Full name</p>
                <p className="mt-1 font-semibold">{fullName || "Not provided"}</p>
              </div>
              <div>
                <p className="text-slate-500">Email address</p>
                <p className="mt-1 font-semibold">{data.user.email}</p>
              </div>
              <div>
                <p className="text-slate-500">Company</p>
                <p className="mt-1 font-semibold">{data.organization?.name ?? "Not assigned"}</p>
              </div>
              <div>
                <p className="text-slate-500">Role</p>
                <p className="mt-1 font-semibold capitalize">
                  {data.organization?.role.replaceAll("_", " ") ?? "System Administrator"}
                </p>
              </div>
            </div>
          </section>
          
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="mb-5 flex items-center justify-between gap-3">
              <div>
                <h3 className="text-xl font-bold text-[#101e35]">
                  Connected Accounts
                </h3>
                <p className="mt-1 text-sm text-slate-500">
                  Manage how you sign in to CBR Construction.
                </p>
              </div>

              <ShieldCheck size={26} className="text-blue-600" />
            </div>

            <div className="rounded-xl border border-slate-200 p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-semibold text-[#101e35]">
                    Google Account
                  </p>
                  <p className="text-sm text-slate-500">
                    Sign in securely using your Google identity.
                  </p>
                </div>

                <span
                  className={
                    data.user.google_connected
                      ? "rounded-full bg-green-50 px-3 py-1 text-xs font-semibold text-green-700"
                      : "rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700"
                  }
                >
                  {data.user.google_connected ? "Connected" : "Not Connected"}
                </span>
              </div>

              {googleLinkError && (
                <p role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">
                  {googleLinkError}
                </p>
              )}

              {googleLinkSuccess && (
                <p role="status" className="mb-4 rounded-lg bg-green-50 p-3 text-sm text-green-700">
                  {googleLinkSuccess}
                </p>
              )}

              {data.user.google_connected ? (
                <div className="flex items-center gap-2 text-sm text-green-700">
                  <CheckCircle2 size={18} />
                  You can now sign in using Google or your password.
                </div>
              ) : (
                <div className="space-y-4">
                  <div>
                    <label
                      htmlFor="google-link-password"
                      className="mb-2 block text-sm font-medium text-slate-700"
                    >
                      Confirm your account password
                    </label>

                    <input
                      id="google-link-password"
                      type="password"
                      autoComplete="current-password"
                      value={googlePassword}
                      onChange={(event) =>
                        setGooglePassword(event.target.value)
                      }
                      placeholder="Enter your existing password"
                      className="auth-field max-w-md"
                    />
                  </div>

                  {linkingGoogle && (
                    <p className="text-sm text-blue-600">
                      Connecting your Google account...
                    </p>
                  )}

                  {googleEnabled ? (
                    googlePassword ? (
                      <GoogleLogin
                        onSuccess={(response) =>
                          void handleConnectGoogle(response.credential)
                        }
                        onError={() =>
                          setGoogleLinkError("Google verification failed.")
                        }
                        theme="outline"
                        size="large"
                        shape="rectangular"
                      />
                    ) : (
                      <p className="text-sm text-slate-500">
                        Enter your password to enable Google connection.
                      </p>
                    )
                  ) : (
                    <p className="text-sm text-amber-700">
                      Configure the Google OAuth Client ID first.
                    </p>
                  )}
                </div>
              )}
            </div>
          </section>
          </>
          )}
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <>
    <AuthTabSync />
    <Routes>
      <Route path="/" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />
      <Route
        path="/app"
        element={<ProtectedWorkspace view="dashboard" />}
      />

      <Route
        path="/app/account"
        element={<ProtectedWorkspace view="overview" />}
      />

      <Route
        path="/app/settings"
        element={<ProtectedWorkspace view="settings" />}
      />

      <Route path="/accept-invite" element={<AcceptInvitationPage />} />
      <Route path="/app/team" element={<ProtectedWorkspace view="team" />} />
      <Route path="/app/security" element={<ProtectedWorkspace view="security" />} />
      <Route
        path="/app/leads"
        element={<ProtectedWorkspace view="leads" />}
      />
    
      <Route path="/app/pipeline" element={<ProtectedWorkspace view="pipeline" />} />
      <Route path="/app/customers" element={<ProtectedWorkspace view="customers" />} />
      <Route path="/app/properties" element={<ProtectedWorkspace view="properties" />} />
      <Route path="/app/appointments" element={<ProtectedWorkspace view="appointments" />} />
      <Route path="/app/inspections" element={<ProtectedWorkspace view="inspections" />} />
      <Route path="/app/estimates" element={<ProtectedWorkspace view="estimates" />} />
      <Route path="/app/contracts" element={<ProtectedWorkspace view="contracts" />} />
      <Route path="/contract-sign/:token" element={<ContractSignPage />} />
      <Route path="/app/projects" element={<ProtectedWorkspace view="projects" />} />
      <Route path="/app/crews" element={<ProtectedWorkspace view="crews" />} />
      <Route path="/app/materials" element={<ProtectedWorkspace view="materials" />} />
      <Route path="/app/billing" element={<ProtectedWorkspace view="billing" />} />
      <Route path="/app/analytics" element={<ProtectedWorkspace view="analytics" />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </>
  );
}
