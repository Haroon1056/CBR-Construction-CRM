
import {
  useMemo,
  useState,
  type FormEvent,
  type ComponentType,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock3,
  CheckCircle2,
  Plus,
  Search,
  RefreshCw,
  X,
  Users,
  CalendarCheck,
  AlertCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  appointmentOptions,
  appointmentSummary,
  listAppointments,
  saveAppointment,
  changeAppointmentStatus,
  type Appointment,
  type AppointmentDraft,
} from "./appointmentsApi";
import { getApiError } from "../../lib/api";
import HourlyCalendar from "./HourlyCalendar";
import "./appointments.css";

const types = [
  ["roof_inspection", "Roof Inspection"],
  ["estimate_meeting", "Estimate Meeting"],
  ["client_meeting", "Client Meeting"],
  ["installation", "Installation"],
  ["follow_up", "Follow Up"],
  ["other", "Other"],
];

const TYPE_COLORS: Record<string, string> = {
  roof_inspection: "blue",
  estimate_meeting: "orange",
  client_meeting: "purple",
  installation: "green",
  follow_up: "violet",
  other: "gray",
};

const pad = (x: number) => String(x).padStart(2, "0");

const dateValue = (d: Date) =>
  `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

const localInput = (d: Date) =>
  `${dateValue(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`;

function startOfWeek(d: Date) {
  const x = new Date(d);
  x.setHours(0, 0, 0, 0);
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
  return x;
}

function addDays(d: Date, n: number) {
  const x = new Date(d);
  x.setDate(x.getDate() + n);
  return x;
}

function newDraft(day: Date): AppointmentDraft {
  const start = new Date(day);
  start.setHours(9, 0, 0, 0);

  return {
    kind: "roof_inspection",
    title: "",
    starts_at: localInput(start),
    ends_at: localInput(new Date(start.getTime() + 3600000)),
    timezone:
      Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
    customer_id: null,
    lead_id: null,
    property_id: null,
    assignee_ids: [],
    notes: "",
    tags: [],
    location_note: "",
  };
}

function dateFormat(
  value: string,
  options: Intl.DateTimeFormatOptions
) {
  return new Date(value).toLocaleString(undefined, options);
}

function timeLabel(value: string) {
  return dateFormat(value, {
    hour: "numeric",
    minute: "2-digit",
  });
}

function longDay(date: Date) {
  return date.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function calendarRange(day: Date, mode: string) {
  const from =
    mode === "month"
      ? new Date(day.getFullYear(), day.getMonth(), 1)
      : mode === "day"
        ? new Date(day)
        : startOfWeek(day);

  from.setHours(0, 0, 0, 0);

  const to =
    mode === "month"
      ? new Date(day.getFullYear(), day.getMonth() + 1, 1)
      : addDays(
          from,
          mode === "day"
            ? 1
            : mode === "agenda"
              ? 28
              : 7
        );

  return {
    from: from.toISOString(),
    to: to.toISOString(),
  };
}

function appType(kind: string) {
  return (
    types.find((item) => item[0] === kind)?.[1] ||
    "Appointment"
  );
}

type CalendarMode = "day" | "week" | "month" | "agenda";

type Props = {
  organizationId: string;
  role?: string;
};

export default function AppointmentsWorkspace({
  organizationId,
  role,
}: Props) {
  const qc = useQueryClient();

  const [day, setDay] = useState(new Date());
  const [mode, setMode] = useState<CalendarMode>("week");
  const [kind, setKind] = useState("");
  const [search, setSearch] = useState("");
  const [chosen, setChosen] = useState<Appointment | null>(null);
  const [form, setForm] = useState<AppointmentDraft | null>(null);
  const [editing, setEditing] = useState<string | undefined>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const canWrite = [
    "owner",
    "admin",
    "sales_manager",
    "project_manager",
  ].includes(role || "");

  const range = calendarRange(day, mode);

  const appointments = useQuery({
    queryKey: [
      "appointments",
      organizationId,
      range.from,
      range.to,
    ],
    queryFn: () =>
      listAppointments(
        organizationId,
        range.from,
        range.to
      ),
    staleTime: 15000,
  });

  const summary = useQuery({
    queryKey: ["appointments", "summary", organizationId],
    queryFn: () => appointmentSummary(organizationId),
  });

  const statCards: {
    label: string;
    value: number | undefined;
    Icon: ComponentType<{ size?: number }>;
  }[] = [
    {
      label: "Today",
      value: summary.data?.today,
      Icon: CalendarDays,
    },
    {
      label: "Completed",
      value: summary.data?.completed,
      Icon: CheckCircle2,
    },
    {
      label: "Upcoming",
      value: summary.data?.upcoming,
      Icon: Clock3,
    },
    {
      label: "Overdue",
      value: summary.data?.overdue,
      Icon: AlertCircle,
    },
  ];

  const choices = useQuery({
    queryKey: [
      "appointments",
      "options",
      organizationId,
    ],
    queryFn: () => appointmentOptions(organizationId),
    enabled: !!form,
  });

  const records = useMemo(
    () =>
      appointments.data?.results.filter(
        (appointment) =>
          (!kind || appointment.kind === kind) &&
          `${appointment.title} ${appointment.contact_name} ${appointment.street} ${appointment.city}`
            .toLowerCase()
            .includes(search.toLowerCase())
      ) || [],
    [appointments.data, kind, search]
  );

  const dates = useMemo(
    () =>
      mode === "month"
        ? Array.from(
            {
              length:
                Math.ceil(
                  (((new Date(
                    day.getFullYear(),
                    day.getMonth(),
                    1
                  ).getDay() +
                    6) %
                    7) +
                    new Date(
                      day.getFullYear(),
                      day.getMonth() + 1,
                      0
                    ).getDate()) /
                    7
                ) * 7,
            },
            (_, i) =>
              addDays(
                startOfWeek(
                  new Date(
                    day.getFullYear(),
                    day.getMonth(),
                    1
                  )
                ),
                i
              )
          )
        : mode === "day"
          ? [day]
          : Array.from(
              { length: mode === "agenda" ? 28 : 7 },
              (_, i) => addDays(startOfWeek(day), i)
            ),
    [day, mode]
  );

  const refresh = async () => {
    await Promise.all([
      qc.invalidateQueries({
        queryKey: ["appointments", organizationId],
      }),
      qc.invalidateQueries({
        queryKey: [
          "appointments",
          "summary",
          organizationId,
        ],
      }),
      qc.invalidateQueries({
        queryKey: [
          "appointments",
          "linked",
          organizationId,
        ],
      }),
    ]);
  };

  const navigate = (delta: number) => {
    const next = new Date(day);

    if (mode === "month") {
      next.setMonth(next.getMonth() + delta);
    } else {
      next.setDate(
        next.getDate() *
          1 +
          delta *
            (mode === "day"
              ? 1
              : mode === "agenda"
                ? 28
                : 7)
      );
    }

    setDay(next);
    setChosen(null);
  };

  const edit = (appointment: Appointment) => {
    setEditing(appointment.id);

    setForm({
      kind: appointment.kind,
      title:
        appointment.title === appType(appointment.kind)
          ? ""
          : appointment.title,
      starts_at: localInput(
        new Date(appointment.starts_at)
      ),
      ends_at: localInput(
        new Date(appointment.ends_at)
      ),
      timezone: appointment.timezone,
      lead_id: appointment.lead_id,
      customer_id: appointment.customer_id,
      property_id: appointment.property_id,
      assignee_ids: appointment.assignee_ids,
      notes: appointment.notes,
      tags: appointment.tags,
      location_note: appointment.location_note,
    });

    setError("");
  };

  const begin = (date = day, hour?: number) => {
    setEditing(undefined);

    const draft = newDraft(date);

    if (hour !== undefined) {
      const start = new Date(date);
      start.setHours(hour, 0, 0, 0);

      draft.starts_at = localInput(start);
      draft.ends_at = localInput(
        new Date(start.getTime() + 3600000)
      );
    }

    setForm(draft);
    setError("");
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (!form) return;

    setBusy(true);
    setError("");

    try {
      if (
        !Number.isFinite(Date.parse(form.starts_at)) ||
        !Number.isFinite(Date.parse(form.ends_at))
      ) {
        throw new Error("Enter valid start and end times.");
      }

      const payload = {
        ...form,
        starts_at: new Date(
          form.starts_at
        ).toISOString(),
        ends_at: new Date(
          form.ends_at
        ).toISOString(),
      };

      if (
        new Date(payload.ends_at) <=
        new Date(payload.starts_at)
      ) {
        throw new Error(
          "End time must follow the start time."
        );
      }

      const saved = await saveAppointment(
        organizationId,
        payload,
        editing
      );

      setChosen(saved);
      setForm(null);
      await refresh();
    } catch (err) {
      setError(
        err instanceof Error && !("response" in err)
          ? err.message
          : getApiError(err)
      );
    } finally {
      setBusy(false);
    }
  };

  const transition = async (
    appointment: Appointment,
    status: string
  ) => {
    setBusy(true);
    setError("");

    try {
      const updated = await changeAppointmentStatus(
        organizationId,
        appointment.id,
        status
      );

      setChosen(updated);
      await refresh();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  };

  const selectedAppointment =
    (chosen &&
      records.find(
        (appointment) => appointment.id === chosen.id
      )) ||
    chosen;

  return (
    <section className="m6-page">
      <header className="m6-head">
        <div>
          <h1>Appointments</h1>
          <p>
            Schedule inspections, estimates, meetings and
            customer visits.
          </p>
        </div>
        <div className="m6-head-actions">
          <button type="button" onClick={() => void refresh()}>
            <RefreshCw size={14} />
            Refresh
          </button>
          {canWrite && (
            <button
              type="button"
              className="primary"
              onClick={() => begin()}
            >
              <Plus size={15} />
              New Appointment
            </button>
          )}
        </div>
      </header>

      {error && !form && (
        <p role="alert" className="m6-error">
          {error}
        </p>
      )}

      <div className="m6-statrow">
        {statCards.map(({ label, value, Icon }) => (
          <div className="m6-stat" key={label}>
            <div className="m6-stat-icon">
              <Icon size={21} />
            </div>
            <div>
              <small>{label}</small>
              <strong>
                {value == null ? "—" : value}
              </strong>
              <small>Saved appointments</small>
            </div>
          </div>
        ))}
      </div>

      <div className="m6-layout">
        <div className="m6-main">
          <div className="m6-toolbar">
            <div className="m6-segments">
              {(
                ["day", "week", "month", "agenda"] as const
              ).map((item) => (
                <button
                  type="button"
                  key={item}
                  className={
                    mode === item ? "active" : ""
                  }
                  onClick={() => setMode(item)}
                >
                  {item[0].toUpperCase() + item.slice(1)}
                </button>
              ))}
            </div>

            <div className="m6-date-nav">
              <button
                type="button"
                aria-label="Previous"
                onClick={() => navigate(-1)}
              >
                <ChevronLeft size={16} />
              </button>

              <strong>
                {mode === "month"
                  ? day.toLocaleDateString(undefined, {
                      month: "long",
                      year: "numeric",
                    })
                  : `${longDay(dates[0])}${
                      dates.length > 1
                        ? ` – ${longDay(
                            dates[dates.length - 1]
                          )}`
                        : ""
                    }`}
              </strong>

              <button
                type="button"
                aria-label="Next"
                onClick={() => navigate(1)}
              >
                <ChevronRight size={16} />
              </button>

              <button
                type="button"
                onClick={() => setDay(new Date())}
              >
                Today
              </button>
            </div>
          </div>

          <div className="m6-filters">
            <label>
              <Search size={15} />
              <input
                aria-label="Search appointments"
                placeholder="Search customer, address, appointment..."
                value={search}
                onChange={(event) =>
                  setSearch(event.target.value)
                }
              />
            </label>

            <select
              aria-label="Appointment type"
              value={kind}
              onChange={(event) =>
                setKind(event.target.value)
              }
            >
              <option value="">
                All appointment types
              </option>
              {types.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </div>

          {appointments.isError ? (
            <p role="alert" className="m6-error">
              {getApiError(appointments.error)}
            </p>
          ) : appointments.isLoading ? (
            <p className="m6-empty">
              Loading real appointments…
            </p>
          ) : mode === "day" || mode === "week" ? (
            <HourlyCalendar
              dates={dates}
              appointments={records}
              selectedId={chosen?.id}
              canWrite={canWrite}
              onSelect={setChosen}
              onAdd={begin}
            />
          ) : mode === "agenda" ? (
            <div className="m6-agenda">
              {records.length === 0 ? (
                <p className="m6-empty">
                  No saved appointments in this period.
                </p>
              ) : (
                records.map((appointment) => (
                  <button
                    type="button"
                    className="m6-agenda-row"
                    key={appointment.id}
                    onClick={() =>
                      setChosen(appointment)
                    }
                  >
                    <span>
                      {dateFormat(
                        appointment.starts_at,
                        {
                          weekday: "short",
                          month: "short",
                          day: "numeric",
                        }
                      )}{" "}
                      · {timeLabel(
                        appointment.starts_at
                      )}
                    </span>
                    <strong>
                      {appointment.title}
                    </strong>
                    <span>
                      {appointment.contact_name} ·{" "}
                      {appointment.street}
                    </span>
                    <em>{appointment.status}</em>
                  </button>
                ))
              )}
            </div>
          ) : (
            <div className={`m6-calendar m6-${mode}`}>
              <div className="m6-calendar-grid">
                {dates.map((date, index) => {
                  const key = dateValue(date);
                  const isToday =
                    key === dateValue(new Date());

                  const items = records
                    .filter(
                      (appointment) =>
                        dateValue(
                          new Date(
                            appointment.starts_at
                          )
                        ) === key
                    )
                    .sort((a, b) =>
                      a.starts_at.localeCompare(
                        b.starts_at
                      )
                    );

                  const outside =
                    date.getMonth() !== day.getMonth();

                  return (
                    <div
                      key={index}
                      className={`m6-day ${
                        isToday ? "today" : ""
                      } ${
                        outside ? "m6-outside" : ""
                      }`}
                    >
                      <div className="m6-day-heading">
                        <span>
                          {date.toLocaleDateString(
                            undefined,
                            { weekday: "short" }
                          )}
                        </span>
                        <strong>
                          {date.getDate()}
                        </strong>
                      </div>

                      <div className="m6-day-body">
                        {items.map(
                          (appointment) => (
                            <button
                              type="button"
                              key={appointment.id}
                              className={`m6-event ${
                                TYPE_COLORS[
                                  appointment.kind
                                ] || "gray"
                              } ${
                                chosen?.id ===
                                appointment.id
                                  ? "chosen"
                                  : ""
                              }`}
                              onClick={() =>
                                setChosen(appointment)
                              }
                            >
                              <b>
                                {timeLabel(
                                  appointment.starts_at
                                )}
                              </b>
                              <strong>
                                {appointment.title}
                              </strong>
                              <span>
                                {appointment.contact_name}
                              </span>
                              <small>
                                {appointment.street ||
                                  appointment.city}
                              </small>
                            </button>
                          )
                        )}

                        {items.length === 0 && (
                          <span className="m6-no-events">
                            No appointments
                          </span>
                        )}

                        {canWrite && (
                          <button
                            type="button"
                            className="m6-day-add"
                            onClick={() => begin(date)}
                          >
                            + Add
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {appointments.data?.limited && (
            <p className="m6-error">
              More than 500 appointments match this range.
              Narrow the date range.
            </p>
          )}

          {selectedAppointment && (
            <section className="m6-selected">
              <header>
                <div>
                  <b>
                    {selectedAppointment.title}
                  </b>
                  <span className="m6-status">
                    {selectedAppointment.status}
                  </span>
                  <p>
                    {dateFormat(
                      selectedAppointment.starts_at,
                      {
                        weekday: "long",
                        month: "short",
                        day: "numeric",
                        hour: "numeric",
                        minute: "2-digit",
                      }
                    )}{" "}
                    –{" "}
                    {timeLabel(
                      selectedAppointment.ends_at
                    )}
                  </p>
                </div>

                <div>
                  {canWrite && (
                    <button
                      type="button"
                      onClick={() =>
                        edit(selectedAppointment)
                      }
                    >
                      Edit
                    </button>
                  )}

                  {canWrite &&
                    ["scheduled", "confirmed"].includes(
                      selectedAppointment.status
                    ) && (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void transition(
                              selectedAppointment,
                              "completed"
                            )
                          }
                        >
                          Complete
                        </button>

                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void transition(
                              selectedAppointment,
                              selectedAppointment.status ===
                                "scheduled"
                                ? "confirmed"
                                : "cancelled"
                            )
                          }
                        >
                          {selectedAppointment.status ===
                          "scheduled"
                            ? "Confirm"
                            : "Cancel"}
                        </button>
                      </>
                    )}

                  <button
                    type="button"
                    onClick={() => setChosen(null)}
                  >
                    Close
                  </button>
                </div>
              </header>

              <div className="m6-selected-cols">
                <p>
                  <strong>Customer / Lead</strong>
                  {selectedAppointment.contact_name}
                  <small>
                    {selectedAppointment.contact_phone} ·{" "}
                    {selectedAppointment.contact_email}
                  </small>
                </p>

                <p>
                  <strong>Property</strong>
                  {selectedAppointment.street ||
                    "No address"}
                  <small>
                    {selectedAppointment.city}
                  </small>
                </p>

                <p>
                  <strong>Assigned team</strong>
                  {selectedAppointment.assignees.join(
                    ", "
                  ) || "Unassigned"}
                  <small>
                    {selectedAppointment.notes ||
                      "No notes recorded"}
                  </small>
                </p>
              </div>

              <nav
                className="m6-record-links"
                aria-label="Connected CRM records"
              >
                {selectedAppointment.lead_id && (
                  <Link
                    to={`/app/leads?lead=${encodeURIComponent(
                      selectedAppointment.lead_id
                    )}`}
                  >
                    Open linked Lead
                  </Link>
                )}

                {selectedAppointment.customer_id && (
                  <Link
                    to={`/app/customers?customer=${encodeURIComponent(
                      selectedAppointment.customer_id
                    )}`}
                  >
                    Open linked Customer
                  </Link>
                )}

                {selectedAppointment.property_id && (
                  <Link
                    to={`/app/properties?property=${encodeURIComponent(
                      selectedAppointment.property_id
                    )}&view=detail`}
                  >
                    Open linked Property
                  </Link>
                )}
              </nav>

              {selectedAppointment.events.length > 0 && (
                <details>
                  <summary>
                    Activity history (
                    {selectedAppointment.events.length})
                  </summary>
                  {selectedAppointment.events.map(
                    (item) => (
                      <p key={item.id}>
                        {dateFormat(item.at, {
                          dateStyle: "short",
                          timeStyle: "short",
                        })}{" "}
                        · {item.action} · {item.detail}
                      </p>
                    )
                  )}
                </details>
              )}
            </section>
          )}
        </div>

        <aside className="m6-side">
          <section className="m6-side-card">
            <h3>Calendar</h3>
            <div className="m6-mini-header">
              <button
                type="button"
                onClick={() => navigate(-1)}
              >
                <ChevronLeft size={14} />
              </button>
              <strong>
                {day.toLocaleDateString(undefined, {
                  month: "long",
                  year: "numeric",
                })}
              </strong>
              <button
                type="button"
                onClick={() => navigate(1)}
              >
                <ChevronRight size={14} />
              </button>
            </div>

            <div className="m6-mini-days">
              {["M", "T", "W", "T", "F", "S", "S"].map(
                (name, index) => (
                  <span
                    className="m6-mini-weekday"
                    key={index}
                  >
                    {name}
                  </span>
                )
              )}

              {Array.from(
                {
                  length:
                    (new Date(
                      day.getFullYear(),
                      day.getMonth(),
                      1
                    ).getDay() +
                      6) %
                    7,
                },
                (_, index) => (
                  <span key={`empty-${index}`} />
                )
              )}

              {Array.from(
                {
                  length: new Date(
                    day.getFullYear(),
                    day.getMonth() + 1,
                    0
                  ).getDate(),
                },
                (_, index) => (
                  <button
                    type="button"
                    key={index}
                    className={
                      index + 1 === day.getDate()
                        ? "active"
                        : ""
                    }
                    onClick={() => {
                      setDay(
                        new Date(
                          day.getFullYear(),
                          day.getMonth(),
                          index + 1
                        )
                      );
                      setMode("day");
                    }}
                  >
                    {index + 1}
                  </button>
                )
              )}
            </div>
          </section>

          <section className="m6-side-card m6-side-types">
            <h3>Appointment Types</h3>
            <div className="m6-type-filters">
              <button
                type="button"
                className={!kind ? "active" : ""}
                onClick={() => setKind("")}
              >
                All appointment types
              </button>

              {types.map(([value, label]) => (
                <button
                  type="button"
                  key={value}
                  className={
                    kind === value ? "active" : ""
                  }
                  onClick={() =>
                    setKind(kind === value ? "" : value)
                  }
                >
                  <span
                    className={`m6-type-dot ${
                      TYPE_COLORS[value]
                    }`}
                  />
                  <span>{label}</span>
                  <b>
                    {appointments.data?.results.filter(
                      (appointment) =>
                        appointment.kind === value
                    ).length ?? 0}
                  </b>
                </button>
              ))}
            </div>
          </section>

          <section className="m6-side-card">
            <h3>Upcoming appointments</h3>
            {records
              .filter(
                (appointment) =>
                  new Date(appointment.starts_at) >=
                    new Date() &&
                  ["scheduled", "confirmed"].includes(
                    appointment.status
                  )
              )
              .slice(0, 6)
              .map((appointment) => (
                <button
                  type="button"
                  key={appointment.id}
                  className="m6-upcoming"
                  onClick={() =>
                    setChosen(appointment)
                  }
                >
                  <b>{appointment.title}</b>
                  <span>
                    {appointment.contact_name}
                  </span>
                  <small>
                    {timeLabel(appointment.starts_at)} ·{" "}
                    {dateFormat(
                      appointment.starts_at,
                      {
                        month: "short",
                        day: "numeric",
                      }
                    )}
                  </small>
                </button>
              ))}

            {records.length === 0 && (
              <p>No saved appointments in this period.</p>
            )}
          </section>
        </aside>
      </div>

      {form && (
        <div
          className="m6-shade"
          onMouseDown={(event) => {
            if (
              event.target === event.currentTarget &&
              !busy
            ) {
              setForm(null);
            }
          }}
        >
          <section
            className="m6-modal"
            role="dialog"
            aria-modal="true"
            aria-label={
              editing
                ? "Edit appointment"
                : "Schedule appointment"
            }
          >
            <header>
              <div>
                <h2>
                  {editing
                    ? "Edit Appointment"
                    : "Schedule New Appointment"}
                </h2>
                <p>
                  Book inspections, estimates and customer
                  meetings using linked CRM records.
                </p>
              </div>
              <button
                type="button"
                disabled={busy}
                aria-label="Close"
                onClick={() => setForm(null)}
              >
                <X size={18} />
              </button>
            </header>

            <form onSubmit={save}>
              <div className="m6-form-scroll">
                <div className="m6-form-group">
                  <h3>
                    <span>1</span> Appointment Type
                  </h3>
                  <div className="m6-type-grid">
                    {types.map(([value, label]) => (
                      <button
                        type="button"
                        key={value}
                        className={
                          form.kind === value
                            ? "selected"
                            : ""
                        }
                        onClick={() =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  kind: value,
                                }
                              : old
                          )
                        }
                      >
                        <CalendarCheck size={18} />
                        {label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="m6-form-group">
                  <h3>
                    <span>2</span> Customer & Property
                  </h3>

                  <div className="m6-fields two">
                    <label>
                      Existing Customer
                      <select
                        value={form.customer_id || ""}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  customer_id:
                                    event.target.value ||
                                    null,
                                  lead_id: null,
                                  property_id: null,
                                }
                              : old
                          )
                        }
                      >
                        <option value="">
                          Select a customer
                        </option>
                        {choices.data?.customers.map(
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
                      OR Existing Lead
                      <select
                        value={form.lead_id || ""}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  lead_id:
                                    event.target.value ||
                                    null,
                                  customer_id: null,
                                  property_id: null,
                                }
                              : old
                          )
                        }
                      >
                        <option value="">
                          Select a lead
                        </option>
                        {choices.data?.leads.map(
                          (lead) => (
                            <option
                              key={lead.id}
                              value={lead.id}
                            >
                              {lead.name}
                            </option>
                          )
                        )}
                      </select>
                    </label>

                    <label className="wide">
                      Customer Property
                      <select
                        value={form.property_id || ""}
                        disabled={!form.customer_id}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  property_id:
                                    event.target.value ||
                                    null,
                                }
                              : old
                          )
                        }
                      >
                        <option value="">
                          No linked property selected
                        </option>
                        {choices.data?.properties
                          .filter(
                            (property) =>
                              property.customer_id ===
                              form.customer_id
                          )
                          .map((property) => (
                            <option
                              key={property.id}
                              value={property.id}
                            >
                              {property.street} ·{" "}
                              {property.city}
                            </option>
                          ))}
                      </select>
                    </label>
                  </div>
                </div>

                <div className="m6-form-group">
                  <h3>
                    <span>3</span> Date & Time
                  </h3>
                  <div className="m6-fields three">
                    <label>
                      Start
                      <input
                        type="datetime-local"
                        required
                        value={form.starts_at}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  starts_at:
                                    event.target.value,
                                }
                              : old
                          )
                        }
                      />
                    </label>

                    <label>
                      End
                      <input
                        type="datetime-local"
                        required
                        min={form.starts_at}
                        value={form.ends_at}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  ends_at:
                                    event.target.value,
                                }
                              : old
                          )
                        }
                      />
                    </label>

                    <label>
                      Timezone
                      <input
                        required
                        value={form.timezone}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  timezone:
                                    event.target.value,
                                }
                              : old
                          )
                        }
                      />
                    </label>
                  </div>
                </div>

                <div className="m6-form-group">
                  <h3>
                    <span>4</span> Assign Inspector / Team
                  </h3>
                  <div className="m6-member-grid">
                    {choices.data?.members.map(
                      (member) => (
                        <label key={member.id}>
                          <input
                            type="checkbox"
                            checked={form.assignee_ids.includes(
                              member.id
                            )}
                            onChange={(event) =>
                              setForm((old) =>
                                old
                                  ? {
                                      ...old,
                                      assignee_ids:
                                        event.target.checked
                                          ? [
                                              ...old.assignee_ids,
                                              member.id,
                                            ]
                                          : old.assignee_ids.filter(
                                              (id) =>
                                                id !==
                                                member.id
                                            ),
                                    }
                                  : old
                              )
                            }
                          />
                          <Users size={14} />
                          <span>
                            {member.name}
                            <small>
                              {member.role.replaceAll(
                                "_",
                                " "
                              )}
                            </small>
                          </span>
                        </label>
                      )
                    )}
                  </div>
                </div>

                <div className="m6-form-group">
                  <h3>
                    <span>5</span> Additional Details
                  </h3>
                  <div className="m6-fields two">
                    <label>
                      Appointment title (optional)
                      <input
                        maxLength={160}
                        placeholder="Defaults to appointment type"
                        value={form.title}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  title:
                                    event.target.value,
                                }
                              : old
                          )
                        }
                      />
                    </label>

                    <label>
                      Location instructions
                      <input
                        maxLength={255}
                        value={form.location_note}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  location_note:
                                    event.target.value,
                                }
                              : old
                          )
                        }
                      />
                    </label>

                    <label className="wide">
                      Internal notes
                      <textarea
                        rows={3}
                        maxLength={3000}
                        value={form.notes}
                        onChange={(event) =>
                          setForm((old) =>
                            old
                              ? {
                                  ...old,
                                  notes:
                                    event.target.value,
                                }
                              : old
                          )
                        }
                      />
                    </label>
                  </div>
                </div>

                <aside
                  className="m6-live-summary"
                  aria-label="Appointment summary"
                >
                  <h3>Appointment Summary</h3>

                  <div className="m6-summary-row">
                    <small>Appointment type</small>
                    <strong>{appType(form.kind)}</strong>
                  </div>

                  <div className="m6-summary-row">
                    <small>Start</small>
                    <strong>
                      {form.starts_at
                        ? new Date(
                            form.starts_at
                          ).toLocaleString()
                        : "Not selected"}
                    </strong>
                  </div>

                  <div className="m6-summary-row">
                    <small>End</small>
                    <strong>
                      {form.ends_at
                        ? new Date(
                            form.ends_at
                          ).toLocaleString()
                        : "Not selected"}
                    </strong>
                  </div>

                  <div className="m6-summary-row">
                    <small>Customer / Lead</small>
                    <strong>
                      {choices.data?.customers.find(
                        (customer) =>
                          customer.id ===
                          form.customer_id
                      )?.name ||
                        choices.data?.leads.find(
                          (lead) =>
                            lead.id === form.lead_id
                        )?.name ||
                        "Not selected"}
                    </strong>
                  </div>

                  <div className="m6-summary-row">
                    <small>Property</small>
                    <strong>
                      {choices.data?.properties.find(
                        (property) =>
                          property.id ===
                          form.property_id
                      )?.street || "Not selected"}
                    </strong>
                  </div>

                  <div className="m6-summary-row">
                    <small>Assigned team members</small>
                    <strong>
                      {form.assignee_ids.length}
                    </strong>
                  </div>

                  <div className="m6-summary-row">
                    <small>Timezone label</small>
                    <strong>
                      {form.timezone}
                    </strong>
                  </div>

                  <p className="m6-form-note">
                    Time inputs use your browser timezone.
                    Confirm the intended local time before
                    saving.
                  </p>
                </aside>

                <p className="m6-form-note">
                  Reminder sending is not enabled. No
                  emails or SMS are generated by
                  scheduling. Staff time conflicts are
                  checked on save.
                </p>

                {error && (
                  <p role="alert" className="m6-error">
                    {error}
                  </p>
                )}
              </div>

              <footer>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setForm(null)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="primary"
                  disabled={busy || choices.isLoading}
                >
                  {busy
                    ? "Saving…"
                    : editing
                      ? "Save Changes"
                      : "Schedule Appointment"}
                </button>
              </footer>
            </form>
          </section>
        </div>
      )}
    </section>
  );
}
