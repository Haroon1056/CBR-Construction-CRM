
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { ArrowRight, FolderKanban } from "lucide-react";
import { listProjects, type Project } from "../projects/projectsApi";
import "./dashboard-projects-live.css";

type Props = {
  organizationId?: string;
  kind: "metric" | "recent";
};

const ACTIVE_STATUSES = new Set([
  "scheduled",
  "in_progress",
  "on_hold",
]);

const money = (value: string) =>
  Number(value || 0).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  });

const pretty = (value: string) =>
  value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());

export default function DashboardProjectsWidget({
  organizationId,
  kind,
}: Props) {
  const navigate = useNavigate();

  const query = useQuery({
    queryKey: ["dashboard-projects-live", organizationId],
    queryFn: () => listProjects(organizationId!, 1, "", ""),
    enabled: Boolean(organizationId),
    staleTime: 15_000,
    refetchOnMount: "always",
    refetchOnWindowFocus: true,
    retry: 1,
  });

  if (!organizationId) {
    return kind === "metric" ? (
      <span>—</span>
    ) : (
      <div className="cbr-projects-dash-empty">
        Select a company workspace to view projects.
      </div>
    );
  }

  if (kind === "metric") {
    if (query.isPending) {
      return <span aria-label="Loading active projects">…</span>;
    }

    if (query.isError || !query.data) {
      return <span title="Unable to load projects">—</span>;
    }

    const stats = query.data.stats;

    return (
      <span>
        {stats.scheduled + stats.in_progress + stats.on_hold}
      </span>
    );
  }

  if (query.isPending) {
    return (
      <div className="cbr-projects-dash-empty">
        Loading active projects…
      </div>
    );
  }

  if (query.isError || !query.data) {
    return (
      <div className="cbr-projects-dash-empty" role="alert">
        Projects are temporarily unavailable.
        <button
          type="button"
          onClick={() => void query.refetch()}
        >
          Retry
        </button>
      </div>
    );
  }

  const active: Project[] = query.data.results.filter(
    (project) => ACTIVE_STATUSES.has(project.status)
  );

  const openProject = (id: string) => {
    navigate(`/app/projects?project=${encodeURIComponent(id)}`);
  };

  const stats = query.data.stats;
  const activeCount =
    stats.scheduled + stats.in_progress + stats.on_hold;

  return (
    <div className="cbr-projects-dash">
      {active.length ? (
        <div
          className="cbr-projects-dash-list"
          role="list"
          aria-label="Active roofing projects"
        >
          {active.slice(0, 4).map((project) => (
            <button
              className="cbr-projects-dash-item"
              type="button"
              role="listitem"
              key={project.id}
              onClick={() => openProject(project.id)}
              title={`Open ${project.number} — ${project.title}`}
            >
              <span className="cbr-projects-dash-identity">
                <strong>{project.number}</strong>
                <small title={project.title}>
                  {project.title}
                </small>
              </span>

              <span
                className="cbr-projects-dash-address"
                title={project.property_address}
              >
                {project.property_address}
              </span>

              <span className="cbr-projects-dash-stage">
                {pretty(project.status)}
              </span>

              <span className="cbr-projects-dash-progress">
                <span className="cbr-projects-dash-bar">
                  <span
                    style={{
                      width: `${Math.max(
                        0,
                        Math.min(100, project.progress)
                      )}%`,
                    }}
                  />
                </span>
                <small>{project.progress}%</small>
              </span>
            </button>
          ))}
        </div>
      ) : (
        <div className="cbr-projects-dash-empty">
          <FolderKanban size={22} />
          No active roofing projects yet.
        </div>
      )}

      <div className="cbr-projects-dash-footer">
        <span>
          {activeCount} active · {money(stats.total_value)} total
          project value
        </span>

        <button
          type="button"
          onClick={() => navigate("/app/projects")}
        >
          All projects <ArrowRight size={13} />
        </button>
      </div>
    </div>
  );
}
