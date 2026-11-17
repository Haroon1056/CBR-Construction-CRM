
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  CalendarDays,
  House,
  UsersRound,
  Wrench,
  ClipboardCheck,
  Hammer,
  PhoneCall,
  MapPin,
  ArrowRight,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

import { api, getApiError } from "../../../lib/api";
import type { Appointment } from "../../appointments/appointmentsApi";
import "./dashboard-today-schedule.css";

type ScheduleResponse = {
  results: Appointment[];
  limited?: boolean;
};

type Props = {
  organizationId?: string;
};

type AppointmentStyle = {
  Icon: LucideIcon;
  color: string;
};

const APPOINTMENT_STYLES: Record<string, AppointmentStyle> = {
  roof_inspection: {
    Icon: House,
    color: "blue",
  },
  estimate_meeting: {
    Icon: ClipboardCheck,
    color: "purple",
  },
  client_meeting: {
    Icon: UsersRound,
    color: "orange",
  },
  installation: {
    Icon: Hammer,
    color: "green",
  },
  follow_up: {
    Icon: PhoneCall,
    color: "violet",
  },
  other: {
    Icon: Wrench,
    color: "slate",
  },
};

function getAppointmentStyle(
  appointment: Appointment
): AppointmentStyle {
  return (
    APPOINTMENT_STYLES[appointment.kind] || {
      Icon: CalendarDays,
      color: "blue",
    }
  );
}

function formatTime(value: string): string {
  return new Date(value).toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatAddress(appointment: Appointment): string {
  const street = appointment.street?.trim() || "";
  const city = appointment.city?.trim() || "";

  if (street && city) return `${street}, ${city}`;
  if (street) return street;
  if (city) return city;

  return appointment.contact_name || "Location not specified";
}

export default function DashboardTodaySchedule({
  organizationId,
}: Props) {
  const query = useQuery({
    queryKey: [
      "appointments",
      "dashboard-today",
      organizationId,
    ],
    enabled: Boolean(organizationId),

    queryFn: async (): Promise<ScheduleResponse> => {
      const start = new Date();
      start.setHours(0, 0, 0, 0);

      const end = new Date(start);
      end.setDate(end.getDate() + 1);

      const { data } = await api.get<ScheduleResponse>(
        "/appointments/",
        {
          headers: {
            "X-Organization-ID": organizationId!,
          },
          params: {
            from: start.toISOString(),
            to: end.toISOString(),
          },
        }
      );

      return data;
    },

    staleTime: 15000,
    refetchOnMount: "always",
    refetchOnWindowFocus: true,
  });

  const appointments = [...(query.data?.results || [])]
    .filter(
      (appointment) => appointment.status !== "cancelled"
    )
    .sort(
      (a, b) =>
        Date.parse(a.starts_at) - Date.parse(b.starts_at)
    );

  return (
    <div className="cbr-today-schedule">
      <div className="cbr-schedule-content">
        {!organizationId ? (
          <div className="cbr-schedule-empty">
            Select a workspace.
          </div>
        ) : query.isPending ? (
          <div className="cbr-schedule-loading">
            {[1, 2, 3].map((item) => (
              <div
                className="cbr-schedule-skeleton"
                key={item}
              >
                <span />
                <i />
                <div>
                  <b />
                  <small />
                </div>
              </div>
            ))}
          </div>
        ) : query.isError ? (
          <div className="cbr-schedule-error" role="alert">
            {getApiError(query.error)}
          </div>
        ) : appointments.length === 0 ? (
          <div className="cbr-schedule-empty">
            <CalendarDays size={22} />
            <strong>No appointments today</strong>
            <span>
              Scheduled appointments will appear here.
            </span>
          </div>
        ) : (
          <div className="cbr-schedule-rows">
            {appointments.map((appointment) => {
              const { Icon, color } =
                getAppointmentStyle(appointment);

              return (
                <Link
                  to="/app/appointments"
                  className="cbr-schedule-row"
                  key={appointment.id}
                  title={`${appointment.title} — ${formatAddress(
                    appointment
                  )}`}
                >
                  <span className="cbr-schedule-row-time">
                    {formatTime(appointment.starts_at)}
                  </span>

                  <span
                    className={`cbr-schedule-row-icon ${color}`}
                  >
                    <Icon size={15} strokeWidth={2.3} />
                  </span>

                  <span className="cbr-schedule-row-details">
                    <strong>
                      {appointment.title || "Appointment"}
                    </strong>

                    <small>
                      <MapPin size={10} strokeWidth={1.8} />
                      <span>
                        {formatAddress(appointment)}
                      </span>
                    </small>
                  </span>
                </Link>
              );
            })}
          </div>
        )}
      </div>

      <Link
        to="/app/appointments"
        className="cbr-schedule-view-all"
      >
        <span>View Full Schedule</span>
        <ArrowRight size={13} />
      </Link>

      {query.data?.limited && (
        <span className="cbr-schedule-limit">
          Showing available results. Open calendar
          for more.
        </span>
      )}
    </div>
  );
}
