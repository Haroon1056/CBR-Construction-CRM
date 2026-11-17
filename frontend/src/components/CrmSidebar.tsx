import { useState } from "react";
import { Link } from "react-router-dom";
import {
  BarChart3, CalendarDays, ChartNoAxesCombined, ClipboardCheck,
  FileText, FolderKanban, HardHat, Headphones, House, LayoutDashboard,
  Menu, Package, Settings2, ShieldCheck, ShieldAlert, UsersRound, Wallet, X,
} from "lucide-react";

type View = "dashboard" | "leads" | "overview" | "settings" | "team" | "security" | "pipeline" | "customers" | "properties" | "appointments" | "inspections" | "estimates" | "contracts" | "projects" | "crews" | "materials" | "billing" | "analytics";

const futureModules = [
  // { label: "Leads", icon: UsersRound },
  { label: "Customers", icon: UsersRound },
  { label: "Properties", icon: House },
  { label: "Sales Pipeline", icon: ChartNoAxesCombined },
  { label: "Appointments", icon: CalendarDays },
  { label: "Inspections", icon: ClipboardCheck },
  { label: "Estimates", icon: FileText },
  { label: "Contracts", icon: FileText },
  { label: "Projects", icon: FolderKanban },
  { label: "Crew Management", icon: HardHat },
  { label: "Materials & Orders", icon: Package },
  { label: "Invoices & Payments", icon: Wallet },
  { label: "Reports & Analytics", icon: BarChart3 },
  // { label: "Communication", icon: Bell },
  // { label: "Automations", icon: Workflow },
];

function Navigation({ active, companyName, close }: {
  active: View;
  companyName: string;
  close?: () => void;
}) {
  return <>
    <Link className="cbr-brand" to="/app" onClick={close} aria-label="CBR Construction dashboard">
      <img className="cbr-brand-roof" src="/brand/cbr-roofmark-light.png" alt="" />
      <strong>CBR <span>CONSTRUCTION</span></strong>
      <small>&amp; RESTORATION CRM</small>
    </Link>

    <nav className="cbr-nav-scroll" aria-label="CRM business navigation">
      <Link to="/app" className={`cbr-nav-link ${active === "dashboard" ? "active" : ""}`}
        aria-current={active === "dashboard" ? "page" : undefined} onClick={close}>
        <LayoutDashboard size={18} /><span>Dashboard</span>
      </Link>
      <Link to="/app/leads" className={`cbr-nav-link ${active === "leads" ? "active" : ""}`}
        aria-current={active === "leads" ? "page" : undefined} onClick={close}>
        <UsersRound size={18} /><span>Leads</span>
      </Link>
      {futureModules.map(({label,icon: Icon}) => label === "Customers" ? (
        <Link key={label} to="/app/customers" className={`cbr-nav-link ${active === "customers" ? "active" : ""}`} aria-current={active === "customers" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Sales Pipeline" ? (
        <Link key={label} to="/app/pipeline" className={`cbr-nav-link ${active === "pipeline" ? "active" : ""}`} aria-current={active === "pipeline" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Properties" ? (
        <Link key={label} to="/app/properties" className={`cbr-nav-link ${active === "properties" ? "active" : ""}`} aria-current={active === "properties" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Appointments" ? (
        <Link key={label} to="/app/appointments" className={`cbr-nav-link ${active === "appointments" ? "active" : ""}`} aria-current={active === "appointments" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Inspections" ? (
        <Link key={label} to="/app/inspections" className={`cbr-nav-link ${active === "inspections" ? "active" : ""}`} aria-current={active === "inspections" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>

      ) : label === "Estimates" ? (
        <Link key={label} to="/app/estimates" className={`cbr-nav-link ${active === "estimates" ? "active" : ""}`} aria-current={active === "estimates" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>

      ) : label === "Contracts" ? (
        <Link key={label} to="/app/contracts" className={`cbr-nav-link ${active === "contracts" ? "active" : ""}`} aria-current={active === "contracts" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Projects" ? (
        <Link key={label} to="/app/projects" className={`cbr-nav-link ${active === "projects" ? "active" : ""}`} aria-current={active === "projects" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Crew Management" ? (
        <Link key={label} to="/app/crews" className={`cbr-nav-link ${active === "crews" ? "active" : ""}`} aria-current={active === "crews" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Materials & Orders" ? (
        <Link key={label} to="/app/materials" className={`cbr-nav-link ${active === "materials" ? "active" : ""}`} aria-current={active === "materials" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Invoices & Payments" ? (
        <Link key={label} to="/app/billing" className={`cbr-nav-link ${active === "billing" ? "active" : ""}`} aria-current={active === "billing" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) : label === "Reports & Analytics" ? (
        <Link key={label} to="/app/analytics" className={`cbr-nav-link ${active === "analytics" ? "active" : ""}`} aria-current={active === "analytics" ? "page" : undefined} onClick={close}>
          <Icon size={18}/><span>{label}</span>
        </Link>
      ) :
      





        <div className="cbr-nav-link cbr-nav-unavailable" key={label}
          aria-disabled="true" title={`${label} — available in a future module`}>
          <Icon size={18} /><span>{label}</span>
        </div>
      )}
    </nav>



    <nav className="cbr-nav-fixed" aria-label="Account navigation">
      <Link to="/app/team" className={`cbr-nav-link ${active === "team" ? "active" : ""}`}
        aria-current={active === "team" ? "page" : undefined} onClick={close}>
        <UsersRound size={18} /><span>Team &amp; Invitations</span>
      </Link>
      <Link
        to="/app/security"
        className={`cbr-nav-link ${active === "security" ? "active" : ""}`}
        aria-current={active === "security" ? "page" : undefined}
        onClick={close}
      >
        <ShieldAlert size={18} /><span>Security Activity</span>
      </Link>
      <Link to="/app/account" className={`cbr-nav-link ${active === "overview" ? "active" : ""}`}
        aria-current={active === "overview" ? "page" : undefined} onClick={close}>
        <ShieldCheck size={18} /><span>Account Overview</span>
      </Link>
      <Link to="/app/settings" className={`cbr-nav-link ${active === "settings" ? "active" : ""}`}
        aria-current={active === "settings" ? "page" : undefined} onClick={close}>
        <Settings2 size={18} /><span>Settings</span>
      </Link>
    </nav>
    <div className="cbr-company-footer" title={companyName}>
      <span className="cbr-company-dot" /><span>{companyName}</span>
      <Headphones size={15} aria-hidden="true" />
    </div>
  </>;
}

export default function CrmSidebar({ active, companyName }: { active: View; companyName: string }) {
  const [open, setOpen] = useState(false);
  return <>
    <aside className="cbr-sidebar" aria-label="Desktop sidebar"><Navigation active={active} companyName={companyName}/></aside>
    <div className="cbr-mobile-topbar">
      <button type="button" className="cbr-mobile-menu-button" onClick={()=>setOpen(true)}
        aria-label="Open navigation" aria-expanded={open} aria-controls="cbr-mobile-drawer"><Menu size={22}/></button>
      <img src="/brand/cbr-roofmark-light.png" alt="" /><strong>CBR Construction</strong>
    </div>
    {open && <div className="cbr-mobile-overlay">
      <button className="cbr-drawer-backdrop" type="button" aria-label="Close navigation" onClick={()=>setOpen(false)}/>
      <aside id="cbr-mobile-drawer" className="cbr-sidebar cbr-mobile-drawer" aria-label="Mobile navigation">
        <button type="button" className="cbr-drawer-close" aria-label="Close navigation" onClick={()=>setOpen(false)}><X size={21}/></button>
        <Navigation active={active} companyName={companyName} close={()=>setOpen(false)}/>
      </aside>
    </div>}
  </>;
}
