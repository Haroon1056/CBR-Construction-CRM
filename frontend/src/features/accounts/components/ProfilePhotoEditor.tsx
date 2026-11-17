import { useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Camera, LoaderCircle, Trash2, UserRound } from "lucide-react";
import { api, getApiError } from "../../../lib/api";

type Props = { avatarUrl?: string | null; displayName: string };

export default function ProfilePhotoEditor({ avatarUrl, displayName }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  async function refresh() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["auth", "me"] }),
      queryClient.invalidateQueries({ queryKey: ["settings", "profile"] }),
    ]);
  }

  async function upload(file?: File) {
    if (!file) return;
    setError("");
    setMessage("");
    if (file.size > 2 * 1024 * 1024) {
      setError("Choose an image smaller than 2 MB.");
      return;
    }
    setBusy(true);
    try {
      const body = new FormData();
      body.append("avatar", file);
      // A form request must not use the API client's JSON Content-Type header.
      await api.get("/auth/csrf/");
      await api.post("/auth/avatar/", body, {
        headers: { "Content-Type": undefined },
      });
      await refresh();
      setMessage("Profile photo saved.");
    } catch (e) {
      setError(getApiError(e));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  async function remove() {
    setBusy(true); setError(""); setMessage("");
    try {
      await api.get("/auth/csrf/");
      await api.delete("/auth/avatar/");
      await refresh();
      setMessage("Profile photo removed.");
    } catch (e) {
      setError(getApiError(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="flex flex-wrap items-center gap-5 rounded-[18px] border border-[#e2e8f0] bg-white p-5 shadow-sm sm:p-6">
      <div className="flex h-[74px] w-[74px] items-center justify-center overflow-hidden rounded-full border-4 border-[#edf3fb] bg-[#e7f0fb] text-slate-500">
        {avatarUrl ? <img className="h-full w-full object-cover" src={avatarUrl} alt={`${displayName}'s profile photo`}/> : <UserRound size={31} aria-label="No photo uploaded" />}
      </div>
      <div className="min-w-0 flex-1">
        <h2 className="text-[16px] font-bold text-[#102743]">Profile Photograph</h2>
        <p className="mt-1 text-[12px] text-slate-500">Shown in your CRM header and account profile. JPEG, PNG or WebP, max 2 MB.</p>
        {error && <p className="mt-1 text-xs text-red-600" role="alert">{error}</p>}
        {message && <p className="mt-1 text-xs text-green-700" role="status">{message}</p>}
      </div>
      <input ref={input} className="sr-only" id="cbr-profile-photo-input" type="file" accept="image/jpeg,image/png,image/webp"
        onChange={e=>void upload(e.target.files?.[0])}/>
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={busy} onClick={()=>input.current?.click()}
          className="inline-flex h-10 items-center gap-2 rounded-lg bg-[#176bc1] px-4 text-xs font-bold text-white disabled:opacity-50">
          {busy ? <LoaderCircle className="animate-spin" size={16}/> : <Camera size={16}/>} Upload Photo
        </button>
        {avatarUrl && <button type="button" disabled={busy} onClick={()=>void remove()}
          className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-600 disabled:opacity-50"><Trash2 size={15}/>Remove</button>}
      </div>
    </section>
  );
}
