/**
 * Compact, live six-tile Dashboard Pipeline summary (Module 3B finishing patch).
 * Data is read from the same tenant-scoped Pipeline board summary as the Kanban.
 * The server computes the stage totals from ALL visible leads, not its 500-card cap.
 * We intentionally show six stages in the existing Dashboard layout; both
 * inspection statuses are combined and the full Kanban still has eight stages.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  boardKey,
  getPipelineBoard,
  type PipelineSummary,
  type Stage,
} from "../../pipeline/pipelineApi";
import "../dashboard-pipeline-live.css";

type StageMetrics = { count: number; valued: number; cents: number };
type StageTile = { label: string; keys: readonly Stage[] };

const tiles: readonly StageTile[] = [
  { label: "New Lead", keys: ["new"] },
  { label: "Contacted", keys: ["contacted"] },
  { label: "Inspection", keys: ["inspection_scheduled", "inspection_completed"] },
  { label: "Estimate Sent", keys: ["estimate_sent"] },
  { label: "Negotiation", keys: ["negotiation"] },
  { label: "Won", keys: ["won"] },
];

function cents(value: string): number {
  // Backend provides exact decimal money strings; never parse display labels.
  if (!/^-?\d+(?:\.\d{1,2})?$/.test(value)) return 0;
  const [whole, fraction = ""] = value.split(".");
  return Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
}
function money(centsValue: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency", currency: "USD", minimumFractionDigits: 0,
    maximumFractionDigits: centsValue % 100 === 0 ? 0 : 2,
  }).format(centsValue / 100);
}
function aggregate(summary: PipelineSummary, keys: readonly Stage[]): StageMetrics {
  return keys.reduce<StageMetrics>((result, key) => {
    const entry = summary.stages[key];
    return {
      count: result.count + (entry?.count ?? 0),
      valued: result.valued + (entry?.valued ?? 0),
      cents: result.cents + cents(entry?.amount ?? "0.00"),
    };
  }, { count: 0, valued: 0, cents: 0 });
}

function Message({ text }: { text: string }) {
  return <div className="cbr-pipeline-live-message" role="status">{text}</div>;
}

export default function DashboardPipelineMini({ organizationId }: { organizationId?: string }) {
  const query = useQuery({
    queryKey: boardKey(organizationId ?? "", "", ""),
    queryFn: () => getPipelineBoard(organizationId!, "", ""),
    enabled: Boolean(organizationId),
    staleTime: 20_000,
    refetchOnMount: "always",
    refetchOnWindowFocus: false,
    retry: false,
  });
  if (!organizationId) return <Message text="Select a company to view its pipeline." />;
  if (query.isPending) return <Message text="Loading pipeline stages…" />;
  if (query.isError || !query.data?.summary) return <Message text="Pipeline summary unavailable." />;

  const s = query.data.summary;
  return <div className="cbr-pipeline-preview cbr-pipeline-live" aria-label="Live sales pipeline overview">
    {tiles.map((tile, i) => {
      const value = aggregate(s, tile.keys);
      return <div className={`cbr-pipeline-stage stage-${i} cbr-pipeline-live-stage`} key={tile.label}>
        <div className="cbr-pipeline-stage-head">
          <span title={tile.label}>{tile.label}</span><strong>{value.count}</strong>
        </div>
        <div className="cbr-pipeline-live-body" title={value.count === 0 ? "No leads in this stage" : `${value.valued} of ${value.count} have an estimated value`}>
          {value.count === 0
            ? <small>Empty</small>
            : <><strong>{value.valued ? money(value.cents) : "No estimates"}</strong>
                <small>{value.valued}/{value.count} valued</small></>}
        </div>
      </div>;
    })}
    <div className="cbr-pipeline-live-footer">
      <span title="Sum of entered estimates for open stages, excluding Won and Lost">
        Open estimates: <strong>{money(cents(s.open_value))}</strong>
      </span>
      <span>Lost: {s.lost_count}</span>
      <Link to="/app/pipeline">Full Pipeline →</Link>
    </div>
  </div>;
}
