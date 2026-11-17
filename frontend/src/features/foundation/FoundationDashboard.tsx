
import { useState } from "react";
import type { ReactNode } from "react";
import {
  CircleDollarSign,
  FileText,
  FolderKanban,
  Handshake,
  UsersRound,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import DashboardPipelineMini from "../dashboard/components/DashboardPipelineMini";
import DashboardMetricValue from "../dashboard/components/DashboardMetricValue";
import DashboardLeadsWidget from "../dashboard/components/DashboardLeadsWidget";
import DashboardPeriodFilter from "../dashboard/components/DashboardPeriodFilter";
import DashboardWorkspaceAction from "../dashboard/components/DashboardWorkspaceAction";
import DashboardTodaySchedule from "../dashboard/components/DashboardTodaySchedule";
import DashboardReadinessPanel from "../dashboard/components/DashboardReadinessPanel";
import DashboardProjectsWidget from "../dashboard/DashboardProjectsWidget";
import DashboardBillingWidget from "../dashboard/DashboardBillingWidget";

import type { DashboardPeriod } from "../dashboard/dashboardApi";

type ModulePanelProps = {
  title: string;
  moduleName: string;
  children: ReactNode;
  className?: string;
};

function Panel({
  title,
  moduleName,
  children,
  className = "",
}: ModulePanelProps) {
  return (
    <section className={`cbr-preview-panel ${className}`}>
      <div className="cbr-preview-panel-head">
        <h2>{title}</h2>
        <span>{moduleName}</span>
      </div>

      <div className="cbr-placeholder-body">
        {children}
      </div>
    </section>
  );
}

const kpis: {
  label: string;
  icon: LucideIcon;
  tone: string;
  moduleName: string;
}[] = [
  {
    label: "Total Leads",
    icon: UsersRound,
    tone: "blue",
    moduleName: "Module 2",
  },
  {
    label: "Won Deals",
    icon: Handshake,
    tone: "green",
    moduleName: "Module 3",
  },
  {
    label: "Pipeline Value",
    icon: CircleDollarSign,
    tone: "orange",
    moduleName: "Module 3",
  },
  {
    label: "Active Projects",
    icon: FolderKanban,
    tone: "violet",
    moduleName: "Module 10",
  },
  {
    label: "Outstanding Invoices",
    icon: FileText,
    tone: "rose",
    moduleName: "Module 13",
  },
];

export default function FoundationDashboard({
  firstName,
  organizationId,
}: {
  firstName: string;
  companyName: string;
  organizationId?: string;
}) {
  const [period, setPeriod] = useState<DashboardPeriod>("7d");

  return (
    <div className="cbr-dashboard-view">

      {/* DASHBOARD HEADER */}

      <div className="cbr-dashboard-titlebar">
        <div>
          <h1>Dashboard</h1>

          <p>
            Welcome back, {firstName || "there"}!
            Here's what's happening with your
            construction workspace.
          </p>
        </div>

        <div className="cbr-dash-toolbar-actions">
          <DashboardPeriodFilter
            organizationId={organizationId}
            value={period}
            onChange={setPeriod}
          />

          <DashboardWorkspaceAction
            organizationId={organizationId}
            period={period}
          />
        </div>
      </div>

      {/* TOP DASHBOARD STATISTICS */}

      <div className="cbr-dashboard-kpis">
        {kpis.map(
          ({ label, icon: Icon, tone, moduleName }) => (
            <article
              className="cbr-kpi-card"
              key={label}
            >
              <div className={`cbr-kpi-icon ${tone}`}>
                <Icon size={26} />
              </div>

              <div className="cbr-kpi-copy">
                <p title={label}>{label}</p>

                <strong>
                  {label === "Total Leads" ? (
                    <DashboardMetricValue
                      metricKey="total_leads"
                      organizationId={organizationId}
                      period={period}
                    />
                  ) : label === "Won Deals" ? (
                    <DashboardMetricValue
                      metricKey="won_deals"
                      organizationId={organizationId}
                      period={period}
                    />
                  ) : label === "Pipeline Value" ? (
                    <DashboardMetricValue
                      metricKey="pipeline_value"
                      organizationId={organizationId}
                      period={period}
                    />
                  
                  ) : label === "Active Projects" ? (
                    <DashboardProjectsWidget
                      kind="metric"
                      organizationId={organizationId}
                    />
                  ) : label === "Outstanding Invoices" ? (
                    <DashboardBillingWidget
                      organizationId={organizationId}
                    />
                  ) : (
                    <span aria-label="Metric unavailable">—</span>
                  )}

                </strong>

                
                <small>
                  {label === "Active Projects"
                    ? "Projects · Live"
                    : label === "Outstanding Invoices"
                      ? "Billing · Live"
                      : ["Total Leads", "Won Deals", "Pipeline Value"].includes(label)
                        ? `${label === "Total Leads" ? "Leads" : "Pipeline"} · Live`
                        : `${moduleName} · Pending`}
                </small>

              </div>
            </article>
          )
        )}
      </div>

      {/* DASHBOARD ANALYTICS AND TODAY'S SCHEDULE */}

      <div className="cbr-dashboard-middle">

        <Panel
          title="Leads Created"
          moduleName="Leads · Live"
        >
          <DashboardLeadsWidget
            kind="trend"
            organizationId={organizationId}
            period={period}
          />
        </Panel>

        <Panel
          title="Leads by Source"
          moduleName="Leads · Live"
        >
          <DashboardLeadsWidget
            kind="sources"
            organizationId={organizationId}
            period={period}
          />
        </Panel>

        <Panel
          title="Today's Schedule"
          moduleName="Appointments · Live"
        >
          <DashboardTodaySchedule
            organizationId={organizationId}
          />
        </Panel>

      </div>

      {/* RECENT LEADS AND LIVE ACTIVE PROJECTS */}

      <div className="cbr-dashboard-lists">

        <Panel
          title="Recent Leads"
          moduleName="Leads · Live"
        >
          <DashboardLeadsWidget
            kind="recent"
            organizationId={organizationId}
            period={period}
          />
        </Panel>

        <Panel
          title="Active Projects"
          moduleName="Projects · Live"
        >
          <DashboardProjectsWidget
            kind="recent"
            organizationId={organizationId}
          />
        </Panel>

      </div>

      {/* SALES PIPELINE AND WORKSPACE OVERVIEW */}

      <div className="cbr-dashboard-bottom">

        <Panel
          title="Sales Pipeline"
          moduleName="Pipeline · Live"
        >
          <DashboardPipelineMini
            organizationId={organizationId}
          />
        </Panel>

        <Panel
          title="Workspace Overview"
          moduleName="Live"
        >
          <DashboardReadinessPanel
            organizationId={organizationId}
            period={period}
          />
        </Panel>

      </div>
    </div>
  );
}
