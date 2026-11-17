import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronDown, LogOut, Settings2, UserRound } from "lucide-react";
import WorkspaceSwitcher from "../features/team/components/WorkspaceSwitcher";
import CrmGlobalSearch from "./CrmGlobalSearch";

export default function CrmHeader({ name, role, avatarUrl, workspaceId, search, onSearch, onLogout, signingOut }: {
  name: string;
  role: string;
  avatarUrl?: string | null;
  workspaceId?: string;
  search: string;
  onSearch: (value: string) => void;
  onLogout: () => void;
  signingOut: boolean;
}) {
  const [open, setOpen] = useState(false);
  return <header className="cbr-header">
    <span className="cbr-header-context">CBR <span>/</span> Workspace</span>
    <div className="cbr-header-right">
      <WorkspaceSwitcher currentId={workspaceId} />
      <CrmGlobalSearch workspaceId={workspaceId} search={search} onSearch={onSearch} />
      {/* <button className="cbr-notification-disabled" type="button" disabled aria-label="Notifications coming soon" title="Notifications coming soon"><Bell size={20}/></button> */}
      <div className="cbr-account-area">
        <button className="cbr-account-trigger" type="button" onClick={()=>setOpen(v=>!v)}
          aria-haspopup="menu" aria-expanded={open}>
          <span className="cbr-avatar">
            {avatarUrl ? <img src={avatarUrl} alt="Your profile" /> : <UserRound size={20} aria-label="No profile photo" />}
          </span>
          <span className="cbr-account-meta"><strong>{name}</strong><small>{role.replaceAll("_"," ")}</small></span>
          <ChevronDown size={16} className={open ? "cbr-chevron-open" : ""}/>
        </button>
        {open && <>
          <button type="button" className="cbr-account-clickaway" aria-label="Close account menu" onClick={()=>setOpen(false)}/>
          <div className="cbr-account-dropdown" role="menu">
            <Link role="menuitem" to="/app/account" onClick={()=>setOpen(false)}><UserRound size={16}/> Account Overview</Link>
            <Link role="menuitem" to="/app/settings" onClick={()=>setOpen(false)}><Settings2 size={16}/> Profile &amp; photo</Link>
            <div className="cbr-account-divider"/>
            <button type="button" role="menuitem" disabled={signingOut} onClick={()=>{setOpen(false);onLogout();}}>
              <LogOut size={16}/>{signingOut ? "Signing out..." : "Sign out"}
            </button>
          </div>
        </>}
      </div>
    </div>
  </header>;
}
