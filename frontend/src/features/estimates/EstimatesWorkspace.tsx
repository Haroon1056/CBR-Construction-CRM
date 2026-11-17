
import { useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Plus,
  FileDown,
  CheckCircle2,
  Search,
  Trash2,
  FileText,
  Receipt,
  Clock3,
  XCircle,
  Pencil,
  FileSignature,
  Activity,
} from "lucide-react";
import { useNavigate } from "react-router-dom";
import { getApiError } from "../../lib/api";

import {
  estimateOptions,
  estimatesList,
  estimateDetail,
  estimateSave,
  estimateStatus,
  estimatePdf,
  estimateDelete,
  type Estimate,
  type EstimateDraft,
  type EstimateItem,
  type ListResponse,
} from "./estimatesApi";

import EstimatePropertyPhoto from "./EstimatePropertyPhoto";
import "./estimates.css";

type Props = {
  organizationId: string;
  role?: string;
};

const statuses = ["draft", "sent", "approved", "declined"];

const blankItem = (): EstimateItem => ({
  category: "materials",
  description: "",
  brand: "",
  unit: "each",
  quantity: "1",
  unit_price: "0",
  sort_order: 0,
});

const money = (value: unknown): string => {
  const amount = Number(value ?? 0);

  if (!Number.isFinite(amount)) {
    return "$0.00";
  }

  const formatted = Math.abs(amount).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  return amount < 0 ? `-$${formatted}` : `$${formatted}`;
};

const labelDate = (date: string) =>
  date
    ? new Date(`${date}T12:00:00`).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : "—";

const shortNumber = (id: string) =>
  `EST-${id.slice(0, 6).toUpperCase()}`;

const initial = (
  today: string,
  expiry: string
): EstimateDraft => ({
  customer: "",
  property: "",
  inspection: null,
  assigned_to: null,
  title: "Roofing Estimate",
  status: "draft",
  estimate_date: today,
  expiry_date: expiry,
  roof_area_sqft: null,
  roof_pitch: "",
  roof_facets: null,
  ridge_length_ft: null,
  eave_length_ft: null,
  labor_cost: "0",
  equipment_cost: "0",
  permit_fees: "0",
  subcontractor_cost: "0",
  discount_percent: "0",
  tax_percent: "0",
  project_summary: "",
  payment_terms:
    "50% deposit before work; remaining balance on completion.",
  notes: "",
  items: [blankItem()],
});

function newDraft(): EstimateDraft {
  const today = new Date();
  const expiry = new Date(today);

  expiry.setDate(expiry.getDate() + 30);

  return initial(
    today.toISOString().slice(0, 10),
    expiry.toISOString().slice(0, 10)
  );
}

export default function EstimatesWorkspace({
  organizationId,
  role,
}: Props) {
  const qc = useQueryClient();
  const navigate = useNavigate();

  const [view, setView] = useState<
    "list" | "edit" | "report"
  >("list");

  const [id, setId] = useState<string | null>(null);
  const [draft, setDraft] = useState<EstimateDraft>(newDraft);

  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [selectedEstimateId, setSelectedEstimateId] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const canWrite = [
    "owner",
    "admin",
    "sales_manager",
    "sales_rep",
    "project_manager",
  ].includes(role || "");

  const isManager = [
    "owner",
    "admin",
    "sales_manager",
  ].includes(role || "");

  const list = useQuery({
    queryKey: [
      "estimates",
      organizationId,
      page,
      search,
      status,
    ],
    queryFn: () =>
      estimatesList(organizationId, page, search, status),
    enabled: view === "list",
  });

  const options = useQuery({
    queryKey: ["estimates-options", organizationId],
    queryFn: () => estimateOptions(organizationId),
  });

  const detail = useQuery({
    queryKey: ["estimates-detail", organizationId, id],
    queryFn: () => estimateDetail(organizationId, id!),
    enabled: view === "report" && Boolean(id),
    staleTime: 30_000,
  });

  const selected = detail.data;

  const set = <K extends keyof EstimateDraft>(
    key: K,
    value: EstimateDraft[K]
  ) => {
    setDraft((previous) => ({
      ...previous,
      [key]: value,
    }));
  };

  function openEditor(record?: Estimate) {
    setError("");
    setId(record?.id || null);

    if (record) {
      setDraft({
        customer: record.customer,
        property: record.property,
        inspection: record.inspection,
        assigned_to: record.assigned_to,
        title: record.title,
        status: record.status,
        estimate_date: record.estimate_date,
        expiry_date: record.expiry_date,
        roof_area_sqft: record.roof_area_sqft,
        roof_pitch: record.roof_pitch,
        roof_facets: record.roof_facets,
        ridge_length_ft: record.ridge_length_ft,
        eave_length_ft: record.eave_length_ft,
        labor_cost: record.labor_cost,
        equipment_cost: record.equipment_cost,
        permit_fees: record.permit_fees,
        subcontractor_cost: record.subcontractor_cost,
        discount_percent: record.discount_percent,
        tax_percent: record.tax_percent,
        project_summary: record.project_summary,
        payment_terms: record.payment_terms,
        notes: record.notes,
        items: record.items?.length
          ? record.items
          : [blankItem()],
      });
    } else {
      const fresh = newDraft();

      setDraft(
        initial(
          options.data?.today || fresh.estimate_date,
          options.data?.default_expiry || fresh.expiry_date
        )
      );
    }

    setView("edit");
  }

  function openProposal(estimateId: string) {
    setError("");
    setId(estimateId);
    setView("report");
  }

  function updateItem(
    index: number,
    key: keyof EstimateItem,
    value: string
  ) {
    setDraft((previous) => ({
      ...previous,
      items: previous.items.map((item, position) =>
        position === index
          ? { ...item, [key]: value }
          : item
      ),
    }));
  }

  const calc = useMemo(() => {
    const materials = draft.items.reduce(
      (sum, item) =>
        sum +
        Number(item.quantity || 0) *
          Number(item.unit_price || 0),
      0
    );

    const subtotal =
      materials +
      Number(draft.labor_cost || 0) +
      Number(draft.equipment_cost || 0) +
      Number(draft.permit_fees || 0) +
      Number(draft.subcontractor_cost || 0);

    const discount = Math.round(
      (
        (subtotal *
          Number(draft.discount_percent || 0)) /
          100 +
        Number.EPSILON
      ) * 100
    ) / 100;

    const tax = Math.round(
      (
        ((subtotal - discount) *
          Number(draft.tax_percent || 0)) /
          100 +
        Number.EPSILON
      ) * 100
    ) / 100;

    return {
      materials,
      subtotal,
      discount,
      tax,
      total: subtotal - discount + tax,
    };
  }, [draft]);

  async function save() {
    if (busy) return;

    setBusy(true);
    setError("");

    try {
      const payload = {
        ...draft,
        items: draft.items.map(
          (
            {
              category,
              description,
              brand,
              unit,
              quantity,
              unit_price,
            },
            index
          ) => ({
            category,
            description,
            brand,
            unit,
            quantity,
            unit_price,
            sort_order: index,
          })
        ),
      };

      const result = await estimateSave(
        organizationId,
        payload,
        id || undefined
      );

      setId(result.id);

      await qc.invalidateQueries({
        queryKey: ["estimates", organizationId],
      });

      await qc.invalidateQueries({
        queryKey: [
          "estimates-detail",
          organizationId,
          result.id,
        ],
      });

      setView("report");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  async function transition(next: string) {
    if (!id || busy) return;

    setBusy(true);
    setError("");

    try {
      await estimateStatus(organizationId, id, next);

      await qc.invalidateQueries({
        queryKey: ["estimates", organizationId],
      });

      await qc.invalidateQueries({
        queryKey: [
          "estimates-detail",
          organizationId,
          id,
        ],
      });
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  
  async function deleteSummaryEstimate() {
    if (!firstEstimate || !canDeleteSummary || busy) {
      return;
    }

    const target = firstEstimate;
    const estimateNumber = shortNumber(target.id);

    const confirmed = window.confirm(
      `Permanently delete ${estimateNumber} for ` +
      `${target.customer_name}?\n\n` +
      "Its line items and activity history will also " +
      "be removed. This action cannot be undone."
    );

    if (!confirmed) return;

    setBusy(true);
    setError("");

    const listKey = [
      "estimates",
      organizationId,
      page,
      search,
      status,
    ] as const;

    const detailKey = [
      "estimates-detail",
      organizationId,
      target.id,
    ] as const;

    try {
      await estimateDelete(organizationId, target.id);

      // Stop any outstanding request for the deleted record.
      await qc.cancelQueries({
        queryKey: detailKey,
      });

      // Remove the deleted record from the current list cache
      // immediately, before the next render selects a summary.
      qc.setQueryData<ListResponse>(
        listKey,
        (current) => {
          if (!current) return current;

          const exists = current.results.some(
            (row) => row.id === target.id
          );

          if (!exists) return current;

          return {
            ...current,
            results: current.results.filter(
              (row) => row.id !== target.id
            ),
            count: Math.max(0, current.count - 1),
          };
        }
      );

      // Clear the deleted record from local selection.
      setSelectedEstimateId(null);

      if (id === target.id) {
        setId(null);
      }

      qc.removeQueries({
        queryKey: detailKey,
      });

      // Refresh the true totals, counts and list from Django.
      if (page !== 1) {
        setPage(1);
      }

      await qc.invalidateQueries({
        queryKey: ["estimates", organizationId],
      });
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }


  const field = (
    label: string,
    key: keyof EstimateDraft,
    type = "text"
  ) => (
    <label>
      {label}
      <input
        type={type}
        value={String(draft[key] ?? "")}
        onChange={(event) =>
          set(
            key,
            (
              type === "number"
                ? event.target.value === ""
                  ? null
                  : Number(event.target.value)
                : event.target.value
            ) as never
          )
        }
      />
    </label>
  );

  const firstEstimate =
    list.data?.results.find(
      (estimate) => estimate.id === selectedEstimateId
    ) ??
    list.data?.results?.[0];

  
    const summaryDetail = useQuery({
    queryKey: [
        "estimates-detail",
        organizationId,
        firstEstimate?.id,
    ],
    queryFn: () =>
        estimateDetail(organizationId, firstEstimate!.id),
    enabled: view === "list" && Boolean(firstEstimate?.id),
    staleTime: 30_000,
    });

    const summaryRecord = summaryDetail.data;
    const canEditSummary =
    canWrite &&
    Boolean(firstEstimate) &&
    !["approved", "declined"].includes(
        firstEstimate?.status ?? ""
    );

    const canDeleteSummary =
    canWrite &&
    Boolean(firstEstimate) &&
    ["draft", "declined"].includes(
        firstEstimate?.status ?? ""
    );

    const canConvertSummary =
    firstEstimate?.status === "approved";


  return (
    <section className="m8-page">
      {view === "list" ? (
        <>
          <header className="m8-header">
            <div>
              <h1>Estimates</h1>
              <p>
                Create, manage and track roofing estimates
                and quotes.
              </p>
            </div>

            {canWrite && (
              <button
                type="button"
                className="m8-primary"
                onClick={() => openEditor()}
              >
                <Plus size={15} />
                New Estimate
              </button>
            )}
          </header>

          <div className="m8-listlayout">
            <div className="m8-listmain">
              <div className="m8-stats">
                {[
                  {
                    name: "Total Estimates",
                    count: list.data?.stats.total,
                    Icon: FileText,
                  },
                  {
                    name: "Sent",
                    count: list.data?.stats.sent,
                    Icon: CheckCircle2,
                  },
                  {
                    name: "Draft",
                    count: list.data?.stats.draft,
                    Icon: Clock3,
                  },
                  {
                    name: "Approved",
                    count: list.data?.stats.approved,
                    Icon: Receipt,
                  },
                  {
                    name: "Declined",
                    count: list.data?.stats.declined,
                    Icon: XCircle,
                  },
                  {
                    name: "Total Value",
                    count: money(
                      list.data?.stats.total_value
                    ),
                    Icon: ClipboardList,
                  },
                ].map((item) => (
                  <div
                    className="m8-stat"
                    key={item.name}
                  >
                    <item.Icon size={20} />

                    <span>
                      {item.name}
                      <strong>
                        {item.count ?? "—"}
                      </strong>
                    </span>
                  </div>
                ))}
              </div>

              <div className="m8-toolbar">
                <label className="m8-search">
                  <Search size={15} />

                  <input
                    placeholder="Search customer, property, estimate..."
                    value={search}
                    onChange={(event) => {
                      setSearch(event.target.value);
                      setPage(1);
                    }}
                  />
                </label>

                <select
                  value={status}
                  onChange={(event) => {
                    setStatus(event.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">
                    All statuses
                  </option>

                  {statuses.map((value) => (
                    <option
                      value={value}
                      key={value}
                    >
                      {value}
                    </option>
                  ))}
                </select>
              </div>

              <div className="m8-table">
                <table>
                  <thead>
                    <tr>
                      <th>Estimate #</th>
                      <th>Customer</th>
                      <th>Property</th>
                      <th>Estimate Date</th>
                      <th>Valid Until</th>
                      <th>Value</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {list.data?.results.map(
                      (estimate) => (
                        <tr
                          key={estimate.id}
                          className={
                            firstEstimate?.id === estimate.id
                              ? "m8-selected-estimate-row"
                              : ""
                          }
                        >
                          <td>
                            <button
                              type="button"
                              className="m8-textlink"
                              onClick={() =>
                                openProposal(estimate.id)
                              }
                            >
                              {shortNumber(estimate.id)}
                            </button>
                          </td>

                          
                          <td>
                            <button
                              type="button"
                              className="m8-customer-select"
                              aria-label={`Select estimate for ${estimate.customer_name}`}
                              aria-pressed={firstEstimate?.id === estimate.id}
                              onClick={() => {
                                setSelectedEstimateId(estimate.id);
                                setError("");
                              }}
                            >
                              {estimate.customer_name}
                            </button>
                          </td>


                          <td>
                            <div className="m8-property-cell">
                              <EstimatePropertyPhoto
                                organizationId={organizationId}
                                customerId={estimate.customer}
                                propertyId={estimate.property}
                              />

                              <span>
                                {estimate.property_address}
                              </span>
                            </div>
                          </td>

                          <td>
                            {labelDate(
                              estimate.estimate_date
                            )}
                          </td>

                          <td>
                            {labelDate(
                              estimate.expiry_date
                            )}
                          </td>

                          <td>
                            <strong>
                              {money(estimate.total)}
                            </strong>
                          </td>

                          <td>
                            <span
                              className={`m8-badge ${estimate.status}`}
                            >
                              {estimate.status}
                            </span>
                          </td>

                          <td>
                            <button
                              type="button"
                              onClick={() =>
                                openProposal(estimate.id)
                              }
                            >
                              View Proposal
                            </button>
                          </td>
                        </tr>
                      )
                    )}

                    {!list.isPending &&
                      list.data?.results.length === 0 && (
                        <tr>
                          <td colSpan={8}>
                            No estimates found.
                          </td>
                        </tr>
                      )}
                  </tbody>
                </table>
              </div>

              <div className="m8-pages">
                <span>
                  {list.data?.count || 0} estimates ·
                  Page {page}
                </span>

                <button
                  type="button"
                  disabled={page === 1}
                  onClick={() =>
                    setPage((current) => current - 1)
                  }
                >
                  <ChevronLeft size={15} />
                </button>

                <button
                  type="button"
                  disabled={
                    page * 20 >=
                    (list.data?.count || 0)
                  }
                  onClick={() =>
                    setPage((current) => current + 1)
                  }
                >
                  <ChevronRight size={15} />
                </button>
              </div>
            </div>

            
            <aside className="m8-directory-sidebar">
            {/* ESTIMATE SUMMARY */}
            <section className="m8-side-card">
                <h3>Estimate Summary</h3>

                {firstEstimate ? (
                <>
                    <div className="m8-summary-property">
                    <EstimatePropertyPhoto
                        organizationId={organizationId}
                        customerId={firstEstimate.customer}
                        propertyId={firstEstimate.property}
                    />

                    <div className="m8-summary-details">
                        <strong>
                        {firstEstimate.customer_name}
                        </strong>

                        <p>{firstEstimate.property_address}</p>

                        <span
                        className={`m8-badge ${firstEstimate.status}`}
                        >
                        {firstEstimate.status}
                        </span>
                    </div>
                    </div>

                    <div className="m8-side-info">
                    <div>
                        <span>Estimate Number</span>
                        <strong>
                        {shortNumber(firstEstimate.id)}
                        </strong>
                    </div>

                    <div>
                        <span>Estimate Date</span>
                        <strong>
                        {labelDate(firstEstimate.estimate_date)}
                        </strong>
                    </div>

                    <div>
                        <span>Expiry Date</span>
                        <strong>
                        {labelDate(firstEstimate.expiry_date)}
                        </strong>
                    </div>

                    <div>
                        <span>Total Value</span>
                        <strong>{money(firstEstimate.total)}</strong>
                    </div>
                    </div>

                    <button
                    type="button"
                    className="m8-primary m8-side-mainbutton"
                    onClick={() => openProposal(firstEstimate.id)}
                    >
                    View Estimate
                    </button>
                </>
                ) : (
                <p className="m8-side-empty">
                    No estimates found.
                </p>
                )}
            </section>

            {/* QUICK ACTIONS */}
            <section className="m8-side-card">
                <h3>Quick Actions</h3>

                <div className="m8-quick-actions">
                <button
                    type="button"
                    disabled={!canEditSummary || busy}
                    onClick={() => {
                    if (!firstEstimate) return;

                    if (
                        summaryRecord &&
                        summaryRecord.id === firstEstimate.id
                    ) {
                        openEditor(summaryRecord);
                    } else {
                        setError(
                        "Estimate details are still loading. " +
                        "Please try again."
                        );
                    }
                    }}
                >
                    <Pencil size={15} />
                    Edit Estimate
                </button>

                
                <button
                  type="button"
                  disabled={
                    !canConvertSummary ||
                    busy
                  }
                  title={
                    canConvertSummary
                      ? "Create a contract from this approved estimate"
                      : "Only approved estimates can be converted to contracts"
                  }
                  onClick={() => {
                    if (!firstEstimate || firstEstimate.status !== "approved") {
                      return;
                    }

                    navigate(
                      `/app/contracts?estimate=${encodeURIComponent(firstEstimate.id)}`
                    );
                  }}
                >
                  <FileSignature size={15} />
                  Convert to Contract
                </button>


                <button
                    type="button"
                    className="m8-quick-delete"
                    disabled={!canDeleteSummary || busy}
                    onClick={() => void deleteSummaryEstimate()}
                >
                    <Trash2 size={15} />
                    Delete Estimate
                </button>
                </div>

                {firstEstimate?.status === "approved" && (
                <p className="m8-quick-note">
                    Approved estimates are locked against editing
                    and deletion. Contract conversion will become
                    available when Module 9 is connected.
                </p>
                )}

                {firstEstimate?.status === "sent" && (
                <p className="m8-quick-note">
                    Reopen this estimate as Draft from its Proposal
                    page before editing or deleting.
                </p>
                )}

                {firstEstimate?.status === "declined" && (
                <p className="m8-quick-note">
                    Declined estimates are read-only but may be
                    permanently deleted.
                </p>
                )}
            </section>

            {/* RECENT ACTIVITY */}
            <section className="m8-side-card">
                <div className="m8-side-heading">
                <h3>
                    <Activity size={15} />
                    Recent Activity
                </h3>
                </div>

                {summaryDetail.isPending && firstEstimate ? (
                <p className="m8-side-empty">
                    Loading activity...
                </p>
                ) : summaryDetail.isError ? (
                <p className="m8-side-empty">
                    Unable to load activity.
                </p>
                ) : summaryRecord?.history?.length ? (
                <div className="m8-activity-timeline">
                    {summaryRecord.history.slice(0, 6).map(
                    (event, index) => {
                        const label = event.action
                        .replace(/^status_/, "")
                        .replace(/_/g, " ");

                        const isCreated =
                        event.action === "created";

                        const isApproved =
                        event.action === "status_approved";

                        const isDeclined =
                        event.action === "status_declined";

                        return (
                        <div
                            className="m8-activity-row"
                            key={`${event.at}-${index}`}
                        >
                            <span
                            className={[
                                "m8-activity-marker",
                                isApproved
                                ? "approved"
                                : isDeclined
                                    ? "declined"
                                    : isCreated
                                    ? "created"
                                    : "updated",
                            ].join(" ")}
                            />

                            <div>
                            <strong>
                                Estimate{" "}
                                {label === "sent"
                                ? "marked as sent"
                                : label === "approved"
                                    ? "approved"
                                    : label === "declined"
                                    ? "declined"
                                    : label === "draft"
                                        ? "reopened as draft"
                                        : label}
                            </strong>

                            <small>
                                {new Date(
                                event.at
                                ).toLocaleString()}
                            </small>
                            </div>
                        </div>
                        );
                    }
                    )}
                </div>
                ) : (
                <p className="m8-side-empty">
                    No activity recorded for this estimate.
                </p>
                )}

                {firstEstimate && (
                <p className="m8-activity-scope">
                    Activity for{" "}
                    {shortNumber(firstEstimate.id)}
                </p>
                )}
            </section>
            </aside>

          </div>

          {list.isError && (
            <p role="alert" className="m8-error">
              {getApiError(list.error)}
            </p>
          )}
        </>
      ) : view === "edit" ? (
        <>
          <header className="m8-header">
            <div>
              <button
                type="button"
                className="m8-back"
                onClick={() => setView("list")}
              >
                <ArrowLeft size={14} />
                Estimates
              </button>

              <h1>
                {id
                  ? "Edit Roofing Estimate"
                  : "Create Roofing Estimate"}
              </h1>

              <p>
                Build a professional estimate using
                measurements, materials and labor costs.
              </p>
            </div>

            <div className="m8-actions">
              <button
                type="button"
                disabled={busy}
                onClick={() => void save()}
              >
                Save Draft / Changes
              </button>

              {id && (
                <button
                  type="button"
                  onClick={() => setView("report")}
                >
                  Preview Estimate
                </button>
              )}
            </div>
          </header>

          <nav
            className="m8-stepbar"
            aria-label="Estimate steps"
          >
            {[
              "Customer & Property",
              "Measurements",
              "Materials & Labor",
              "Pricing & Details",
              "Review & PDF",
            ].map((label, index) => (
              <div
                className="m8-step"
                key={label}
              >
                <b>{index + 1}</b>
                <span>{label}</span>
              </div>
            ))}
          </nav>

          {error && (
            <p role="alert" className="m8-error">
              {error}
            </p>
          )}

          <div className="m8-formlayout">
            <div className="m8-mainform">
              <section className="m8-card">
                <h3>
                  <em>1</em>
                  Customer & Property
                </h3>

                <div className="m8-fields">
                  <label>
                    Customer
                    <select
                      value={draft.customer}
                      onChange={(event) =>
                        setDraft((previous) => ({
                          ...previous,
                          customer: event.target.value,
                          property: "",
                          inspection: null,
                        }))
                      }
                    >
                      <option value="">
                        Select customer
                      </option>

                      {options.data?.customers.map(
                        (customer) => (
                          <option
                            key={customer.id}
                            value={customer.id}
                          >
                            {customer.name}
                          </option>
                        )
                      )}
                    </select>
                  </label>

                  <label>
                    Property
                    <select
                      value={draft.property}
                      onChange={(event) =>
                        setDraft((previous) => ({
                          ...previous,
                          property: event.target.value,
                          inspection: null,
                        }))
                      }
                    >
                      <option value="">
                        Select property
                      </option>

                      {options.data?.properties
                        .filter(
                          (property) =>
                            property.customer_id ===
                            draft.customer
                        )
                        .map((property) => (
                          <option
                            key={property.id}
                            value={property.id}
                          >
                            {property.street},{" "}
                            {property.city}
                          </option>
                        ))}
                    </select>
                  </label>
                </div>

                {field("Estimate Title", "title")}

                <div className="m8-photo-estimate-section">
                  <div className="m8-photo-estimate-head">
                    <strong>
                      Property Photograph
                    </strong>
                    <span>
                      Upload a cover photo for the selected
                      property
                    </span>
                  </div>

                  <EstimatePropertyPhoto
                    mode="manage"
                    organizationId={organizationId}
                    customerId={draft.customer}
                    propertyId={draft.property}
                  />
                </div>
              </section>

              <section className="m8-card">
                <h3>
                  <em>2</em>
                  Roof Measurements
                </h3>

                <label>
                  Import from Completed Inspection

                  <select
                    value={draft.inspection || ""}
                    onChange={(event) => {
                      const inspection =
                        options.data?.inspections.find(
                          (item) =>
                            item.id === event.target.value
                        );

                      setDraft((previous) => ({
                        ...previous,
                        inspection: inspection?.id || null,
                        roof_area_sqft:
                          inspection?.roof_area_sqft ??
                          previous.roof_area_sqft,
                        roof_pitch:
                          inspection?.roof_pitch ??
                          previous.roof_pitch,
                        roof_facets:
                          inspection?.roof_facets ??
                          previous.roof_facets,
                        ridge_length_ft:
                          inspection?.ridge_length_ft ??
                          previous.ridge_length_ft,
                        eave_length_ft:
                          inspection?.eave_length_ft ??
                          previous.eave_length_ft,
                      }));
                    }}
                  >
                    <option value="">
                      Manual entry / No inspection
                    </option>

                    {options.data?.inspections
                      .filter(
                        (inspection) =>
                          inspection.customer_id ===
                            draft.customer &&
                          inspection.property_id ===
                            draft.property
                      )
                      .map((inspection) => (
                        <option
                          key={inspection.id}
                          value={inspection.id}
                        >
                          INS-
                          {inspection.id
                            .slice(0, 6)
                            .toUpperCase()}
                        </option>
                      ))}
                  </select>
                </label>

                <div className="m8-fields">
                  {field(
                    "Roof Area (sq ft)",
                    "roof_area_sqft",
                    "number"
                  )}

                  {field("Roof Pitch", "roof_pitch")}

                  {field(
                    "Roof Facets",
                    "roof_facets",
                    "number"
                  )}

                  {field(
                    "Ridge Length (ft)",
                    "ridge_length_ft",
                    "number"
                  )}

                  {field(
                    "Eave Length (ft)",
                    "eave_length_ft",
                    "number"
                  )}
                </div>
              </section>

              <section className="m8-card">
                <h3>
                  <em>3</em>
                  Materials & Labor
                </h3>

                <div className="m8-itemhead">
                  Line items are priced by quantity ×
                  unit price.
                </div>

                <div className="m8-items">
                  {draft.items.map((item, index) => (
                    <div
                      className="m8-item"
                      key={index}
                    >
                      <label>
                        Description
                        <input
                          value={item.description}
                          onChange={(event) =>
                            updateItem(
                              index,
                              "description",
                              event.target.value
                            )
                          }
                        />
                      </label>

                      <label>
                        Category
                        <select
                          value={item.category}
                          onChange={(event) =>
                            updateItem(
                              index,
                              "category",
                              event.target.value
                            )
                          }
                        >
                          {[
                            "materials",
                            "underlayment",
                            "flashing",
                            "ventilation",
                            "gutters",
                            "labor",
                            "other",
                          ].map((category) => (
                            <option key={category}>
                              {category}
                            </option>
                          ))}
                        </select>
                      </label>

                      <label>
                        Brand
                        <input
                          value={item.brand}
                          onChange={(event) =>
                            updateItem(
                              index,
                              "brand",
                              event.target.value
                            )
                          }
                        />
                      </label>

                      <label>
                        Unit
                        <select
                          value={item.unit}
                          onChange={(event) =>
                            updateItem(
                              index,
                              "unit",
                              event.target.value
                            )
                          }
                        >
                          {[
                            "each",
                            "sq ft",
                            "ft",
                            "bundle",
                            "square",
                            "hour",
                            "job",
                          ].map((unit) => (
                            <option key={unit}>
                              {unit}
                            </option>
                          ))}
                        </select>
                      </label>

                      <label>
                        Qty
                        <input
                          type="number"
                          min="0.01"
                          step="0.01"
                          value={item.quantity}
                          onChange={(event) =>
                            updateItem(
                              index,
                              "quantity",
                              event.target.value
                            )
                          }
                        />
                      </label>

                      <label>
                        Price ($)
                        <input
                          type="number"
                          min="0"
                          step="0.01"
                          value={item.unit_price}
                          onChange={(event) =>
                            updateItem(
                              index,
                              "unit_price",
                              event.target.value
                            )
                          }
                        />
                      </label>

                      <strong className="m8-line-total">
                        {money(
                          Number(item.quantity) *
                            Number(item.unit_price)
                        )}
                      </strong>

                      <button
                        type="button"
                        title="Remove item"
                        disabled={
                          draft.items.length === 1
                        }
                        onClick={() =>
                          set(
                            "items",
                            draft.items.filter(
                              (_, position) =>
                                index !== position
                            )
                          )
                        }
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  ))}
                </div>

                <button
                  type="button"
                  onClick={() =>
                    set("items", [
                      ...draft.items,
                      {
                        ...blankItem(),
                        sort_order:
                          draft.items.length,
                      },
                    ])
                  }
                >
                  <Plus size={14} />
                  Add Material / Service
                </button>
              </section>
            </div>

            <aside className="m8-editaside">
              <section className="m8-card">
                <h3>
                  <em>4</em>
                  Pricing & Details
                </h3>

                {field(
                  "Labor Total ($)",
                  "labor_cost",
                  "number"
                )}

                {field(
                  "Equipment / Disposal ($)",
                  "equipment_cost",
                  "number"
                )}

                {field(
                  "Permit Fees ($)",
                  "permit_fees",
                  "number"
                )}

                {field(
                  "Subcontractor ($)",
                  "subcontractor_cost",
                  "number"
                )}

                {field(
                  "Discount (%)",
                  "discount_percent",
                  "number"
                )}

                {field(
                  "Tax Rate (%)",
                  "tax_percent",
                  "number"
                )}
              </section>

              <section className="m8-card">
                <h3>
                  <em>5</em>
                  Estimate Summary
                </h3>

                {[
                  ["Materials", calc.materials],
                  ["Subtotal", calc.subtotal],
                  ["Discount", -calc.discount],
                  ["Tax", calc.tax],
                ].map(([label, value]) => (
                  <div
                    className="m8-sumrow"
                    key={String(label)}
                  >
                    <span>{label}</span>
                    <b>{money(value)}</b>
                  </div>
                ))}

                <div className="m8-total">
                  Estimated Total
                  <strong>
                    {money(calc.total)}
                  </strong>
                </div>

                <small>
                  Final totals are recalculated by Django
                  on save.
                </small>
              </section>

              <section className="m8-card">
                <h3>Estimate Details</h3>

                <div className="m8-fields">
                  {field(
                    "Estimate Date",
                    "estimate_date",
                    "date"
                  )}

                  {field(
                    "Valid Until",
                    "expiry_date",
                    "date"
                  )}
                </div>

                <label>
                  Sales Representative
                  <select
                    value={draft.assigned_to || ""}
                    onChange={(event) =>
                      set(
                        "assigned_to",
                        event.target.value || null
                      )
                    }
                  >
                    <option value="">
                      Unassigned
                    </option>

                    {options.data?.members.map(
                      (member) => (
                        <option
                          key={member.id}
                          value={member.id}
                        >
                          {member.name}
                        </option>
                      )
                    )}
                  </select>
                </label>

                <label>
                  Project Summary
                  <textarea
                    value={draft.project_summary}
                    rows={3}
                    onChange={(event) =>
                      set(
                        "project_summary",
                        event.target.value
                      )
                    }
                  />
                </label>

                <label>
                  Payment Terms
                  <textarea
                    value={draft.payment_terms}
                    rows={3}
                    onChange={(event) =>
                      set(
                        "payment_terms",
                        event.target.value
                      )
                    }
                  />
                </label>

                <label>
                  Notes
                  <textarea
                    value={draft.notes}
                    rows={3}
                    onChange={(event) =>
                      set(
                        "notes",
                        event.target.value
                      )
                    }
                  />
                </label>

                <button
                  type="button"
                  className="m8-primary m8-widebutton"
                  disabled={busy}
                  onClick={() => void save()}
                >
                  {busy
                    ? "Saving..."
                    : "Save Estimate"}
                </button>
              </section>
            </aside>
          </div>
        </>
      ) : (
        <>
          <header className="m8-header">
            <div>
              <button
                type="button"
                className="m8-back"
                onClick={() => setView("list")}
              >
                <ArrowLeft size={14} />
                Back to Estimates
              </button>

              <h1>Estimate Proposal</h1>
              <p>
                Professional roofing estimate and customer
                proposal.
              </p>
            </div>

            <div className="m8-actions">
              <button
                type="button"
                disabled={!selected || !canWrite}
                onClick={() =>
                  selected && openEditor(selected)
                }
              >
                Edit Estimate
              </button>

              <button
                type="button"
                disabled={!id}
                onClick={() =>
                  id &&
                  void estimatePdf(
                    organizationId,
                    id
                  )
                }
              >
                <FileDown size={14} />
                Download A4 PDF
              </button>
            </div>
          </header>

          {error && (
            <p
              className="m8-error"
              role="alert"
            >
              {error}
            </p>
          )}

          {detail.isError && (
            <p className="m8-error">
              {getApiError(detail.error)}
            </p>
          )}

          {selected && (
            <div className="m8-proposallayout">
              <article className="m8-proposal">
                <div className="m8-proposalhead">
                  <img
                    src="/brand/cbr-logo.png"
                    alt="CBR Construction & Restoration"
                  />

                  <div>
                    <h2>ROOFING ESTIMATE</h2>
                    <strong>
                      {shortNumber(selected.id)}
                    </strong>

                    <p>
                      {labelDate(
                        selected.estimate_date
                      )}{" "}
                      · Valid until{" "}
                      {labelDate(
                        selected.expiry_date
                      )}
                    </p>
                  </div>
                </div>

                <div className="m8-proposaltop">
                  <section>
                    <h3>
                      Customer Information
                    </h3>

                    <strong>
                      {selected.customer_name}
                    </strong>
                  </section>

                  <section>
                    <h3>
                      Property Information
                    </h3>

                    <div className="m8-property-cell">
                      <EstimatePropertyPhoto
                        organizationId={organizationId}
                        customerId={selected.customer}
                        propertyId={selected.property}
                      />

                      <strong>
                        {selected.property_address}
                      </strong>
                    </div>
                  </section>
                </div>

                <section>
                  <h3>Project Summary</h3>

                  <p>
                    {selected.project_summary ||
                      "Roofing services and materials as itemized below."}
                  </p>

                  {selected.inspection_label && (
                    <p>
                      Related inspection:{" "}
                      {selected.inspection_label}
                    </p>
                  )}
                </section>

                <section>
                  <h3>
                    Detailed Cost Breakdown
                  </h3>

                  <div className="m8-table">
                    <table>
                      <thead>
                        <tr>
                          <th>#</th>
                          <th>Description</th>
                          <th>Category</th>
                          <th>Qty</th>
                          <th>Unit</th>
                          <th>Unit Price</th>
                          <th>Total</th>
                        </tr>
                      </thead>

                      <tbody>
                        {selected.items.map(
                          (item, index) => (
                            <tr
                              key={
                                item.id || index
                              }
                            >
                              <td>
                                {index + 1}
                              </td>

                              <td>
                                {item.description}
                              </td>

                              <td>
                                {item.category}
                              </td>

                              <td>
                                {item.quantity}
                              </td>

                              <td>
                                {item.unit}
                              </td>

                              <td>
                                {money(
                                  item.unit_price
                                )}
                              </td>

                              <td>
                                {money(
                                  item.line_total
                                )}
                              </td>
                            </tr>
                          )
                        )}
                      </tbody>
                    </table>
                  </div>
                </section>

                <div className="m8-proposalbottom">
                  <section>
                    <h3>Payment Terms</h3>

                    <p>
                      {selected.payment_terms ||
                        "Not specified."}
                    </p>

                    <h3>Customer Notes</h3>

                    <p>
                      {selected.notes || "—"}
                    </p>
                  </section>

                  <section className="m8-totals">
                    {[
                      [
                        "Materials",
                        selected.material_total,
                      ],
                      [
                        "Labor",
                        selected.labor_cost,
                      ],
                      [
                        "Equipment",
                        selected.equipment_cost,
                      ],
                      [
                        "Permits",
                        selected.permit_fees,
                      ],
                      [
                        "Subcontractor",
                        selected.subcontractor_cost,
                      ],
                      [
                        "Subtotal",
                        selected.subtotal,
                      ],
                      [
                        "Discount",
                        -Number(
                          selected.discount_amount
                        ),
                      ],
                      [
                        "Tax",
                        selected.tax_amount,
                      ],
                    ].map(([label, value]) => (
                      <div
                        className="m8-sumrow"
                        key={String(label)}
                      >
                        <span>{label}</span>

                        <strong>
                          {money(value)}
                        </strong>
                      </div>
                    ))}

                    <div className="m8-total">
                      ESTIMATED TOTAL

                      <strong>
                        {money(selected.total)}
                      </strong>
                    </div>
                  </section>
                </div>
              </article>

              <aside className="m8-aside">
                <h3>Proposal Actions</h3>

                <button
                  type="button"
                  className="m8-primary"
                  onClick={() =>
                    void estimatePdf(
                      organizationId,
                      selected.id
                    )
                  }
                >
                  <FileDown size={14} />
                  Download PDF
                </button>

                {canWrite &&
                  selected.status === "draft" && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void transition("sent")
                      }
                    >
                      Mark as Sent (manual)
                    </button>
                  )}

                {isManager &&
                  selected.status === "sent" && (
                    <>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          void transition(
                            "approved"
                          )
                        }
                      >
                        Record Approved
                      </button>

                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          void transition(
                            "declined"
                          )
                        }
                      >
                        Record Declined
                      </button>
                    </>
                  )}

                {canWrite &&
                  selected.status === "sent" && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() =>
                        void transition("draft")
                      }
                    >
                      Reopen Draft
                    </button>
                  )}

                <small>
                  Marking as Sent only updates status.
                  It does not email the customer.
                </small>

                <h3>Estimate Details</h3>

                <p>
                  Customer:{" "}
                  {selected.customer_name}
                </p>

                <p>
                  Status:{" "}
                  <span
                    className={`m8-badge ${selected.status}`}
                  >
                    {selected.status}
                  </span>
                </p>

                <p>
                  Valid Until:{" "}
                  {labelDate(selected.expiry_date)}
                </p>

                <p>
                  Total:{" "}
                  <strong>
                    {money(selected.total)}
                  </strong>
                </p>

                <h3>Recent Activity</h3>

                {selected.history?.map(
                  (event, index) => (
                    <p key={index}>
                      {event.action} ·{" "}
                      {new Date(
                        event.at
                      ).toLocaleString()}
                    </p>
                  )
                )}
              </aside>
            </div>
          )}
        </>
      )}
    </section>
  );
}
