
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  CalendarDays,
  Clock3,
  ExternalLink,
  MapPin,
  Plus,
} from "lucide-react";

import { api, getApiError } from "../../lib/api";
import type { Appointment } from "./appointmentsApi";
import "./linked-appointments.css";

type RecordType = "lead" | "customer" | "property";

type Response = {
  results: Appointment[];
  limited?: boolean;
};

type LinkedResponse = Response & {
  fetchedAt: number;
};

type Props = {
  organizationId: string;
  recordType: RecordType;
  recordId: string;
  title?: string;
  compact?: boolean;
};

const label = (date: string) =>
  new Date(date).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });

export default function LinkedAppointments({
  organizationId,
  recordType,
  recordId,
  title = "Upcoming Appointments",
  compact = true,
}: Props) {
  const query = useQuery({
    queryKey: [
      "appointments",
      "linked",
      organizationId,
      recordType,
      recordId,
    ],

    enabled: Boolean(organizationId && recordId),

    queryFn: async (): Promise<LinkedResponse> => {
      const now = new Date();

      // The backend limits the permitted date range.
      // This window covers 1 previous day + 120 future days.
      const from = new Date(
        now.getTime() - 1 * 86400000
      ).toISOString();

      const to = new Date(
        now.getTime() + 120 * 86400000
      ).toISOString();

      const { data } = await api.get<Response>(
        "/appointments/",
        {
          headers: {
            "X-Organization-ID": organizationId,
          },
          params: {
            [`${recordType}_id`]: recordId,
            from,
            to,
          },
        }
      );

      return {
        ...data,
        fetchedAt: now.getTime(),
      };
    },

    staleTime: 10000,
    refetchOnMount: "always",
    retry: false,
  });

  const cutoff = query.data?.fetchedAt ?? 0;

  const upcoming = (query.data?.results ?? [])
    .filter(
      (appointment) =>
        new Date(appointment.ends_at).getTime() >=
          cutoff &&
        ["scheduled", "confirmed"].includes(
          appointment.status
        )
    )
    .sort(
      (a, b) =>
        new Date(a.starts_at).getTime() -
        new Date(b.starts_at).getTime()
    );

  const shown = compact
    ? upcoming.slice(0, 3)
    : upcoming;

  return (
    <section className="m6-related" aria-label={title}>
      <header className="m6-related-head">
        <div>
          <CalendarDays size={16} />
          <strong>{title}</strong>

          {upcoming.length > 0 && (
            <span className="m6-related-count">
              {upcoming.length}
            </span>
          )}
        </div>

        <Link
          to="/app/appointments"
          title="Open appointment calendar"
        >
          <ExternalLink size={14} />
          Calendar
        </Link>
      </header>

      {query.isLoading ? (
        <p className="m6-related-state">
          Loading appointments…
        </p>
      ) : query.isError ? (
        <p role="alert" className="m6-related-error">
          {getApiError(query.error)}
        </p>
      ) : shown.length > 0 ? (
        <div className="m6-related-list">
          {shown.map((appointment) => (
            <article
              className="m6-related-item"
              key={appointment.id}
            >
              <span className="m6-related-rail" />

              <div className="m6-related-content">
                <div className="m6-related-line">
                  <strong title={appointment.title}>
                    {appointment.title}
                  </strong>

                  <span
                    className={`m6-related-status ${
                      appointment.status
                    }`}
                  >
                    {appointment.status}
                  </span>
                </div>

                <span className="m6-related-meta">
                  <Clock3 size={12} />
                  {label(appointment.starts_at)}
                </span>

                {(appointment.street ||
                  appointment.city) && (
                  <span className="m6-related-meta">
                    <MapPin size={12} />
                    {[
                      appointment.street,
                      appointment.city,
                    ]
                      .filter(Boolean)
                      .join(", ")}
                  </span>
                )}

                {appointment.assignees.length > 0 && (
                  <small>
                    Assigned:{" "}
                    {appointment.assignees.join(", ")}
                  </small>
                )}
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="m6-related-empty">
          <CalendarDays size={24} />
          <strong>No upcoming appointments</strong>
          <span>
            Appointments linked to this {recordType}
            will appear here.
          </span>
        </div>
      )}

      <footer>
        <Link to="/app/appointments">
          <Plus size={13} />
          Open calendar to schedule
        </Link>

        {query.data?.limited && (
          <small>Showing the first 500 matches.</small>
        )}
      </footer>
    </section>
  );
}
