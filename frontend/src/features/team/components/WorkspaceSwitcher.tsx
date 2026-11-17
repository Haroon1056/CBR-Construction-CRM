import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Building2, ChevronDown } from "lucide-react";
import { getApiError } from "../../../lib/api";
import { getActiveWorkspace, setActiveWorkspace } from "../workspaceClient";
import { listWorkspaces } from "../teamApi";

/** Header selector appears only when a user has 2+ active memberships. */
export default function WorkspaceSwitcher({ currentId }: { currentId?: string }) {
  const queryClient = useQueryClient();
  const { data: workspaces } = useQuery({
    queryKey: ["team", "workspaces"],
    queryFn: listWorkspaces,
    retry: false,
  });
  const [changing, setChanging] = useState(false);
  const [error, setError] = useState("");

  if (!workspaces || workspaces.length < 2) return null;

  async function changeCompany(nextId: string) {
    if (nextId === currentId) return;
    const oldId = getActiveWorkspace();
    setChanging(true);
    setError("");
    setActiveWorkspace(nextId);
    try {
      // Refresh server-validated session and every company-scoped query.
      await queryClient.invalidateQueries();
    } catch (err) {
      setActiveWorkspace(oldId);
      setError(getApiError(err));
      await queryClient.invalidateQueries();
    } finally {
      setChanging(false);
    }
  }

  return (
    <div className="relative flex min-w-0 items-center gap-2">
      <Building2 size={17} className="hidden shrink-0 text-[#093a8d] lg:block" aria-hidden="true" />
      <select
        aria-label="Select active company workspace"
        value={currentId ?? ""}
        disabled={changing}
        onChange={(e) => void changeCompany(e.target.value)}
        className="max-w-[190px] appearance-none truncate rounded-lg border border-slate-200 bg-white py-2 pl-2 pr-7 text-xs font-semibold text-[#101e35] focus:border-[#093a8d] focus:outline-none disabled:opacity-60"
      >
        {workspaces.map((org) => <option value={org.id} key={org.id}>{org.name}</option>)}
      </select>
      <ChevronDown size={13} className="pointer-events-none absolute right-2 text-slate-500" />
      {error && <span role="alert" className="absolute left-0 top-full z-30 mt-1 w-72 rounded-lg border border-red-200 bg-red-50 p-2 text-xs text-red-700">{error}</span>}
    </div>
  );
}
