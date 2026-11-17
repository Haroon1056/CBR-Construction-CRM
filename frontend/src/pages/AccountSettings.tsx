import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import axios from "axios";
import {
  Building2,
  CheckCircle2,
  Clock3,
  Globe2,
  LoaderCircle,
  LockKeyhole,
  Mail,
  MapPin,
  Save,
  ShieldCheck,
  UserRound,
} from "lucide-react";

import { api, getApiError } from "../lib/api";
import ProfilePhotoEditor from "../features/accounts/components/ProfilePhotoEditor";
import ChangePasswordPanel from "../features/accounts/components/ChangePasswordPanel";
import OtherSessionsPanel from "../features/accounts/components/OtherSessionsPanel";

type Profile = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  phone: string;
  google_connected: boolean;
  avatar_url?: string | null;
};

type ProfileForm = Pick<
  Profile,
  "first_name" | "last_name" | "phone"
>;

type CompanyForm = {
  name: string;
  business_email: string;
  phone: string;
  website: string;
  street_address: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  timezone: string;
};

type Company = CompanyForm & { id: string };

type CompanyResponse = {
  company: Company;
  can_edit: boolean;
};

const fieldClass =
  "block h-[46px] w-full rounded-xl border border-[#dce4ed] " +
  "bg-white px-3.5 text-sm text-[#101e35] outline-none " +
  "transition-colors placeholder:text-slate-400 " +
  "focus:border-[#093a8d] focus:ring-[3px] " +
  "focus:ring-blue-100 disabled:cursor-not-allowed " +
  "disabled:bg-[#f5f7fa] disabled:text-slate-500";

function Field({
  id,
  label,
  value,
  onChange,
  type = "text",
  placeholder = "",
  required = false,
  disabled = false,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: string;
  placeholder?: string;
  required?: boolean;
  disabled?: boolean;
}) {
  return (
    <div className="min-w-0 space-y-2">
      <label
        htmlFor={id}
        className="block text-[13px] font-semibold text-[#30445d]"
      >
        {label}
        {required && <span className="ml-1 text-[#c8101e]">*</span>}
      </label>

      <input
        id={id}
        name={id}
        type={type}
        className={fieldClass}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        required={required}
        disabled={disabled}
      />
    </div>
  );
}

function SectionHeading({
  icon: Icon,
  title,
  description,
  color = "blue",
}: {
  icon: typeof UserRound;
  title: string;
  description: string;
  color?: "blue" | "orange";
}) {
  return (
    <div className="flex flex-wrap items-center gap-4 border-b border-[#e9eef4] px-6 py-5 sm:px-8">
      <div
        className={`flex h-12 w-12 shrink-0 items-center justify-center rounded-xl ${
          color === "orange"
            ? "bg-red-50 text-[#c8101e]"
            : "bg-blue-50 text-[#093a8d]"
        }`}
      >
        <Icon size={22} strokeWidth={2} />
      </div>

      <div className="min-w-0 flex-1">
        <h2 className="text-[17px] font-bold tracking-tight text-[#101e35]">
          {title}
        </h2>
        <p className="mt-1 text-[13px] leading-5 text-slate-500">
          {description}
        </p>
      </div>
    </div>
  );
}

function readableError(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const fields = error.response?.data?.errors;

    if (fields && typeof fields === "object") {
      const messages = Object.values(
        fields as Record<string, unknown>
      ).flatMap((value) =>
        Array.isArray(value) ? value.map(String) : [String(value)]
      );

      if (messages.length) return messages.join(" ");
    }
  }

  return getApiError(error);
}

export default function AccountSettings() {
  const queryClient = useQueryClient();

  const [profileDraft, setProfileDraft] =
    useState<ProfileForm | null>(null);

  const [companyDraft, setCompanyDraft] =
    useState<CompanyForm | null>(null);

  const [savingProfile, setSavingProfile] = useState(false);
  const [savingCompany, setSavingCompany] = useState(false);

  const [profileMessage, setProfileMessage] = useState("");
  const [companyMessage, setCompanyMessage] = useState("");

  const [profileError, setProfileError] = useState("");
  const [companyError, setCompanyError] = useState("");

  const profileQuery = useQuery({
    queryKey: ["settings", "profile"],
    queryFn: async () => {
      const response = await api.get<{ profile: Profile }>(
        "/auth/profile/"
      );
      return response.data.profile;
    },
  });

  const companyQuery = useQuery({
    queryKey: ["settings", "company"],
    queryFn: async () => {
      const response = await api.get<CompanyResponse>(
        "/auth/company/"
      );
      return response.data;
    },
  });

  const profileForm: ProfileForm = profileDraft ?? {
    first_name: profileQuery.data?.first_name ?? "",
    last_name: profileQuery.data?.last_name ?? "",
    phone: profileQuery.data?.phone ?? "",
  };

  const savedCompany = companyQuery.data?.company;

  const companyForm: CompanyForm = companyDraft ?? {
    name: savedCompany?.name ?? "",
    business_email: savedCompany?.business_email ?? "",
    phone: savedCompany?.phone ?? "",
    website: savedCompany?.website ?? "",
    street_address: savedCompany?.street_address ?? "",
    city: savedCompany?.city ?? "",
    state: savedCompany?.state ?? "",
    postal_code: savedCompany?.postal_code ?? "",
    country: savedCompany?.country ?? "",
    timezone: savedCompany?.timezone ?? "UTC",
  };

  function changeProfile(
    key: keyof ProfileForm,
    value: string
  ) {
    setProfileMessage("");
    setProfileError("");

    setProfileDraft((current) => ({
      ...(current ?? profileForm),
      [key]: value,
    }));
  }

  function changeCompany(
    key: keyof CompanyForm,
    value: string
  ) {
    setCompanyMessage("");
    setCompanyError("");

    setCompanyDraft((current) => ({
      ...(current ?? companyForm),
      [key]: value,
    }));
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setSavingProfile(true);
    setProfileError("");
    setProfileMessage("");

    try {
      const response = await api.patch<{
        profile: Profile;
        detail: string;
      }>("/auth/profile/", profileForm);

      queryClient.setQueryData(
        ["settings", "profile"],
        response.data.profile
      );

      setProfileDraft(null);

      await queryClient.invalidateQueries({
        queryKey: ["auth", "me"],
      });

      setProfileMessage(response.data.detail);
    } catch (error) {
      setProfileError(readableError(error));
    } finally {
      setSavingProfile(false);
    }
  }

  async function saveCompany(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!companyQuery.data?.can_edit) return;

    setSavingCompany(true);
    setCompanyError("");
    setCompanyMessage("");

    try {
      const response = await api.patch<{
        company: Company;
        detail: string;
      }>("/auth/company/", companyForm);

      queryClient.setQueryData(
        ["settings", "company"],
        {
          company: response.data.company,
          can_edit: true,
        }
      );

      setCompanyDraft(null);

      await queryClient.invalidateQueries({
        queryKey: ["auth", "me"],
      });

      setCompanyMessage(response.data.detail);
    } catch (error) {
      setCompanyError(readableError(error));
    } finally {
      setSavingCompany(false);
    }
  }

  if (profileQuery.isPending || companyQuery.isPending) {
    return (
      <div className="flex min-h-80 items-center justify-center gap-3 rounded-2xl border border-slate-200 bg-white text-sm text-slate-500">
        <LoaderCircle className="animate-spin text-blue-600" size={21} />
        Loading account settings...
      </div>
    );
  }

  if (
    profileQuery.isError ||
    companyQuery.isError ||
    !profileQuery.data ||
    !companyQuery.data
  ) {
    return (
      <div className="rounded-2xl border border-red-200 bg-white p-8">
        <h2 className="font-semibold text-red-700">
          Unable to load account settings
        </h2>
        <p className="mt-2 text-sm text-slate-500">
          Please check the Django server and try again.
        </p>
        <button
          type="button"
          onClick={() => {
            void profileQuery.refetch();
            void companyQuery.refetch();
          }}
          className="mt-5 rounded-xl bg-[#093a8d] px-5 py-2.5 text-sm font-semibold text-white"
        >
          Try Again
        </button>
      </div>
    );
  }

  const canEditCompany = companyQuery.data.can_edit;
  const profile = profileQuery.data;

  const displayName =
    `${profile.first_name} ${profile.last_name}`.trim() ||
    profile.email;

  return (
    <div className="mx-auto w-full max-w-[1250px] space-y-7 pb-8">
      {/* Page title */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="mb-2 text-xs font-semibold tracking-wide text-slate-500">
            CBR Construction / Account
          </div>

          <h1 className="text-[28px] font-extrabold tracking-tight text-[#101e35] sm:text-[32px]">
            Account Settings
          </h1>

          <p className="mt-2 text-[14px] leading-6 text-slate-500">
            Manage your personal information and company details.
          </p>
        </div>

        <div className="inline-flex items-center gap-2 rounded-full border border-[#dce8f4] bg-white px-4 py-2 text-xs font-semibold text-[#093a8d]">
          <ShieldCheck size={16} />
          Secure Account
        </div>
      </div>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_280px]">
        <div className="min-w-0 space-y-6">
          <ProfilePhotoEditor avatarUrl={profile.avatar_url} displayName={displayName} />
          {/* Personal profile */}
          <form
            onSubmit={(event) => void saveProfile(event)}
            className="overflow-hidden rounded-[18px] border border-[#e2e8f0] bg-white shadow-[0_4px_24px_rgba(15,39,67,0.035)]"
          >
            <SectionHeading
              icon={UserRound}
              title="Personal Information"
              description="Update the information associated with your login account."
            />

            <div className="grid grid-cols-1 gap-x-6 gap-y-5 p-6 sm:grid-cols-2 sm:p-8">
              <Field
                id="first_name"
                label="First Name"
                value={profileForm.first_name}
                onChange={(value) => changeProfile("first_name", value)}
                required
              />

              <Field
                id="last_name"
                label="Last Name"
                value={profileForm.last_name}
                onChange={(value) => changeProfile("last_name", value)}
                required
              />

              <Field
                id="profile_phone"
                label="Phone Number"
                type="tel"
                placeholder="+1 555 123 4567"
                value={profileForm.phone}
                onChange={(value) => changeProfile("phone", value)}
              />

              <Field
                id="profile_email"
                label="Email Address"
                type="email"
                value={profile.email}
                onChange={() => {}}
                disabled
              />

              <div className="flex items-start gap-2 rounded-xl border border-[#e4ebf4] bg-[#f7f9fc] px-4 py-3 text-xs leading-5 text-slate-500 sm:col-span-2">
                <LockKeyhole
                  size={16}
                  className="mt-0.5 shrink-0 text-slate-400"
                />
                Your login email is protected. Email changes will require
                verification in the account security module.
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4 border-t border-[#e9eef4] bg-[#fbfcfe] px-6 py-4 sm:px-8">
              <div aria-live="polite" className="min-w-0 text-sm">
                {profileError && (
                  <p role="alert" className="text-red-600">
                    {profileError}
                  </p>
                )}

                {profileMessage && (
                  <p className="flex items-center gap-2 font-medium text-green-700">
                    <CheckCircle2 size={16} />
                    {profileMessage}
                  </p>
                )}

                {!profileError && !profileMessage && (
                  <span className="text-xs text-slate-400">
                    Changes are saved securely to your account.
                  </span>
                )}
              </div>

              <button
                type="submit"
                disabled={savingProfile}
                className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-[#093a8d] px-5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#062b69] disabled:opacity-60"
              >
                {savingProfile ? (
                  <LoaderCircle size={17} className="animate-spin" />
                ) : (
                  <Save size={17} />
                )}
                {savingProfile ? "Saving..." : "Save Changes"}
              </button>
            </div>
          </form>

          {/* Company profile */}
          <form
            onSubmit={(event) => void saveCompany(event)}
            className="overflow-hidden rounded-[18px] border border-[#e2e8f0] bg-white shadow-[0_4px_24px_rgba(15,39,67,0.035)]"
          >
            <SectionHeading
              icon={Building2}
              title="Company Information"
              description="Business contact information, location, and operating timezone."
              color="orange"
            />

            <fieldset disabled={!canEditCompany}>
              <div className="space-y-7 p-6 sm:p-8">
                <div className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <Field
                      id="company_name"
                      label="Company Name"
                      value={companyForm.name}
                      onChange={(value) => changeCompany("name", value)}
                      required
                    />
                  </div>

                  <Field
                    id="business_email"
                    label="Business Email"
                    type="email"
                    placeholder="info@yourcompany.com"
                    value={companyForm.business_email}
                    onChange={(value) =>
                      changeCompany("business_email", value)
                    }
                  />

                  <Field
                    id="business_phone"
                    label="Business Phone"
                    type="tel"
                    placeholder="+1 555 000 0000"
                    value={companyForm.phone}
                    onChange={(value) => changeCompany("phone", value)}
                  />

                  <div className="sm:col-span-2">
                    <Field
                      id="company_website"
                      label="Company Website"
                      type="url"
                      placeholder="https://yourcompany.com"
                      value={companyForm.website}
                      onChange={(value) => changeCompany("website", value)}
                    />
                  </div>
                </div>

                <div className="border-t border-[#eef1f6] pt-6">
                  <div className="mb-5 flex items-center gap-2">
                    <MapPin size={17} className="text-[#093a8d]" />
                    <h3 className="text-sm font-bold text-[#101e35]">
                      Business Address
                    </h3>
                  </div>

                  <div className="grid grid-cols-1 gap-x-6 gap-y-5 sm:grid-cols-2">
                    <div className="sm:col-span-2">
                      <Field
                        id="street_address"
                        label="Street Address"
                        placeholder="Street address"
                        value={companyForm.street_address}
                        onChange={(value) =>
                          changeCompany("street_address", value)
                        }
                      />
                    </div>

                    <Field
                      id="city"
                      label="City"
                      value={companyForm.city}
                      onChange={(value) => changeCompany("city", value)}
                    />

                    <Field
                      id="state"
                      label="State / Province"
                      value={companyForm.state}
                      onChange={(value) => changeCompany("state", value)}
                    />

                    <Field
                      id="postal_code"
                      label="Postal / ZIP Code"
                      value={companyForm.postal_code}
                      onChange={(value) =>
                        changeCompany("postal_code", value)
                      }
                    />

                    <Field
                      id="country"
                      label="Country"
                      value={companyForm.country}
                      onChange={(value) => changeCompany("country", value)}
                    />
                  </div>
                </div>

                <div className="border-t border-[#eef1f6] pt-6">
                  <div className="mb-4 flex items-center gap-2">
                    <Clock3 size={17} className="text-[#093a8d]" />
                    <h3 className="text-sm font-bold text-[#101e35]">
                      Regional Preferences
                    </h3>
                  </div>

                  <label
                    htmlFor="company_timezone"
                    className="mb-2 block text-[13px] font-semibold text-[#30445d]"
                  >
                    Company Timezone
                  </label>

                  <select
                    id="company_timezone"
                    className={fieldClass}
                    value={companyForm.timezone}
                    onChange={(event) =>
                      changeCompany("timezone", event.target.value)
                    }
                  >
                    <option value="UTC">UTC</option>
                    <option value="America/New_York">US Eastern</option>
                    <option value="America/Chicago">US Central</option>
                    <option value="America/Denver">US Mountain</option>
                    <option value="America/Los_Angeles">US Pacific</option>
                    <option value="America/Phoenix">Arizona</option>
                    <option value="Europe/London">United Kingdom</option>
                    <option value="Australia/Adelaide">Adelaide</option>
                    <option value="Australia/Sydney">Sydney</option>
                    <option value="Asia/Karachi">Pakistan</option>
                  </select>

                  <p className="mt-2 text-xs leading-5 text-slate-400">
                    Used for scheduling, appointments, and business reporting.
                  </p>
                </div>
              </div>
            </fieldset>

            <div className="flex flex-wrap items-center justify-between gap-4 border-t border-[#e9eef4] bg-[#fbfcfe] px-6 py-4 sm:px-8">
              <div aria-live="polite" className="text-sm">
                {companyError && (
                  <p role="alert" className="text-red-600">
                    {companyError}
                  </p>
                )}

                {companyMessage && (
                  <p className="flex items-center gap-2 font-medium text-green-700">
                    <CheckCircle2 size={16} />
                    {companyMessage}
                  </p>
                )}

                {!canEditCompany && (
                  <p className="text-xs text-slate-500">
                    Only company owners and administrators can edit these details.
                  </p>
                )}
              </div>

              {canEditCompany && (
                <button
                  type="submit"
                  disabled={savingCompany}
                  className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-[#c8101e] px-5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#a70e18] disabled:opacity-60"
                >
                  {savingCompany ? (
                    <LoaderCircle size={17} className="animate-spin" />
                  ) : (
                    <Save size={17} />
                  )}
                  {savingCompany ? "Saving..." : "Save Company"}
                </button>
              )}
            </div>
          </form>
          <ChangePasswordPanel />
          <OtherSessionsPanel />
        </div>

        {/* Right account summary */}
        <aside className="space-y-5 xl:sticky xl:top-24">
          <div className="overflow-hidden rounded-[18px] border border-[#e2e8f0] bg-white shadow-sm">
            <div className="h-20 bg-gradient-to-r from-[#101e35] to-[#1c517e]" />

            <div className="-mt-9 px-6 pb-6">
              <div className="flex h-[70px] w-[70px] items-center justify-center overflow-hidden rounded-2xl border-4 border-white bg-[#eaf1fa] text-[#607690] shadow-sm">
                {profile.avatar_url ? (
                  <img src={profile.avatar_url} alt="Your profile" className="h-full w-full object-cover" />
                ) : (
                  <UserRound size={30} aria-label="No profile photo uploaded" />
                )}
              </div>

              <h3 className="mt-4 break-words text-lg font-bold text-[#101e35]">
                {displayName}
              </h3>

              <p className="mt-1 break-all text-xs text-slate-500">
                {profile.email}
              </p>

              <div className="mt-5 border-t border-slate-100 pt-4">
                <p className="text-xs font-medium text-slate-400">
                  Your Company
                </p>

                <p className="mt-1 break-words text-sm font-semibold text-[#101e35]">
                  {companyQuery.data.company.name}
                </p>
              </div>
            </div>
          </div>

          <div className="rounded-[18px] border border-[#e2e8f0] bg-white p-6 shadow-sm">
            <h3 className="mb-5 text-[15px] font-bold text-[#101e35]">
              Account Status
            </h3>

            <div className="space-y-4">
              <div className="flex items-center justify-between gap-3">
                <span className="flex items-center gap-2 text-xs text-slate-500">
                  <ShieldCheck size={16} />
                  Account
                </span>
                <span className="text-xs font-semibold text-green-700">
                  Active
                </span>
              </div>

              <div className="flex items-center justify-between gap-3">
                <span className="flex items-center gap-2 text-xs text-slate-500">
                  <Globe2 size={16} />
                  Google Sign-In
                </span>
                <span className="text-xs font-semibold text-[#101e35]">
                  {profile.google_connected
                    ? "Connected"
                    : "Not connected"}
                </span>
              </div>

              <div className="flex items-center justify-between gap-3">
                <span className="flex items-center gap-2 text-xs text-slate-500">
                  <Building2 size={16} />
                  Company Access
                </span>
                <span className="text-xs font-semibold text-[#101e35]">
                  {canEditCompany ? "Can Edit" : "View Only"}
                </span>
              </div>
            </div>
          </div>

          <div className="rounded-[18px] border border-[#dce8f5] bg-[#f0f6fd] p-5">
            <div className="mb-3 flex items-center gap-2 text-[#093a8d]">
              <Mail size={18} />
              <span className="text-sm font-bold">Account Security</span>
            </div>

            <p className="text-xs leading-6 text-[#526c88]">
              Email verification, password recovery, and additional
              security controls are being added in the upcoming
              account-security milestones.
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
