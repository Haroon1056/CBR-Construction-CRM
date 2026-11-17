
import { useState } from "react";
import type { Appointment } from "./appointmentsApi";

const START = 7;
const END = 19;
const HOUR_HEIGHT = 70;
const MIN_LANE_WIDTH = 146;

const pad = (n: number) => String(n).padStart(2, "0");

const dateKey = (d: Date) =>
  `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

const formatTime = (d: Date) =>
  d.toLocaleTimeString(undefined, {
    hour: "numeric",
    minute: "2-digit",
  });

const color: Record<string, string> = {
  roof_inspection: "blue",
  estimate_meeting: "orange",
  client_meeting: "purple",
  installation: "green",
  follow_up: "violet",
  other: "gray",
};

type Props = {
  dates: Date[];
  appointments: Appointment[];
  selectedId?: string;
  canWrite: boolean;
  onSelect: (appointment: Appointment) => void;
  onAdd: (day: Date, hour: number) => void;
};

type Event = {
  appointment: Appointment;
  start: number;
  end: number;
  lane: number;
  lanes: number;
};

function arrange(items: Appointment[]): Event[] {
  const sorted = items
    .map((appointment) => ({
      appointment,
      start: Date.parse(appointment.starts_at),
      end: Date.parse(appointment.ends_at),
    }))
    .filter(
      (item) =>
        Number.isFinite(item.start) &&
        Number.isFinite(item.end) &&
        item.end > item.start
    )
    .sort((a, b) => a.start - b.start || a.end - b.end);

  const groups: typeof sorted[] = [];
  let group: typeof sorted = [];
  let maxEnd = -Infinity;

  for (const item of sorted) {
    if (group.length && item.start >= maxEnd) {
      groups.push(group);
      group = [];
      maxEnd = -Infinity;
    }

    group.push(item);
    maxEnd = Math.max(maxEnd, item.end);
  }

  if (group.length) groups.push(group);

  const result: Event[] = [];

  for (const current of groups) {
    const ends: number[] = [];

    const lanes = current.map((item) => {
      let lane = ends.findIndex(
        (end) => end <= item.start
      );

      if (lane < 0) {
        lane = ends.length;
        ends.push(item.end);
      } else {
        ends[lane] = item.end;
      }

      return { ...item, lane };
    });

    for (const item of lanes) {
      result.push({
        ...item,
        lanes: ends.length,
      });
    }
  }

  return result;
}

export default function HourlyCalendar({
  dates,
  appointments,
  selectedId,
  canWrite,
  onSelect,
  onAdd,
}: Props) {
  const [today] = useState(() => dateKey(new Date()));

  // Layout each day independently.
  // Header and body use exactly the same column widths.
  const columnsData = dates.map((date) => {
    const midnight = new Date(date);
    midnight.setHours(0, 0, 0, 0);

    const next = new Date(midnight);
    next.setDate(next.getDate() + 1);

    const items = appointments.filter(
      (appointment) =>
        Date.parse(appointment.starts_at) < next.getTime() &&
        Date.parse(appointment.ends_at) > midnight.getTime()
    );

    const positioned = arrange(items);
    const lanes = Math.max(
      1,
      ...positioned.map((item) => item.lanes)
    );

    return {
      date,
      midnight,
      positioned,
      width:
        dates.length === 1
          ? 440
          : Math.max(148, lanes * MIN_LANE_WIDTH),
    };
  });

  const gridTemplateColumns =
    `62px ${columnsData.map((day) => `${day.width}px`).join(" ")}`;

  const height = (END - START) * HOUR_HEIGHT;

  return (
    <section
      className="m6-hourly m6-hourly-v2"
      aria-label="Hourly appointment calendar"
    >
      <div className="m6-hourly-scroller">
        <div
          className="m6-hourly-head"
          style={{ gridTemplateColumns }}
        >
          <div className="m6-hourly-timehead">
            TIME
          </div>

          {columnsData.map(({ date }) => (
            <div
              key={dateKey(date)}
              className={`m6-hourly-date ${
                dateKey(date) === today ? "today" : ""
              }`}
            >
              <span>
                {date.toLocaleDateString(undefined, {
                  weekday: "short",
                })}
              </span>
              <strong>
                {date.toLocaleDateString(undefined, {
                  month: "short",
                  day: "numeric",
                })}
              </strong>
            </div>
          ))}
        </div>

        <div
          className="m6-hourly-body"
          style={{ gridTemplateColumns }}
        >
          <div
            className="m6-hourly-times"
            style={{ height }}
          >
            {Array.from(
              { length: END - START },
              (_, i) => (
                <div
                  key={i}
                  style={{ top: i * HOUR_HEIGHT }}
                >
                  {formatTime(
                    new Date(2026, 0, 1, START + i)
                  )}
                </div>
              )
            )}
          </div>

          {columnsData.map(
            ({ date, midnight, positioned }) => (
              <div
                key={dateKey(date)}
                className={`m6-hourly-col ${
                  dateKey(date) === today ? "today" : ""
                }`}
                style={{ height }}
              >
                {Array.from(
                  { length: END - START },
                  (_, i) => (
                    <button
                      type="button"
                      key={i}
                      className="m6-hourly-slot"
                      disabled={!canWrite}
                      style={{
                        top: i * HOUR_HEIGHT,
                        height: HOUR_HEIGHT,
                      }}
                      onClick={() =>
                        onAdd(date, START + i)
                      }
                      aria-label={`Schedule ${date.toDateString()} at ${
                        START + i
                      }:00`}
                    />
                  )
                )}

                {positioned.map(
                  ({
                    appointment,
                    start,
                    end,
                    lane,
                    lanes,
                  }) => {
                    const shownStart = Math.max(
                      start,
                      midnight.getTime() +
                        START * 3600000
                    );

                    const shownEnd = Math.min(
                      end,
                      midnight.getTime() +
                        END * 3600000
                    );

                    if (shownEnd <= shownStart) {
                      return null;
                    }

                    const top =
                      ((shownStart -
                        midnight.getTime() -
                        START * 3600000) /
                        3600000) *
                      HOUR_HEIGHT;

                    const eventHeight = Math.max(
                      18,
                      ((shownEnd - shownStart) /
                        3600000) *
                        HOUR_HEIGHT -
                        3
                    );

                    const left = `calc(4px + ${lane} * (100% - 8px) / ${lanes})`;
                    const width = `calc((100% - 8px) / ${lanes} - 2px)`;

                    return (
                      <button
                        type="button"
                        key={appointment.id}
                        className={`m6-hourly-event ${
                          color[appointment.kind] || "gray"
                        } ${
                          selectedId === appointment.id
                            ? "chosen"
                            : ""
                        }`}
                        style={{
                          top,
                          height: eventHeight,
                          left,
                          width,
                          right: "auto",
                        }}
                        onClick={() =>
                          onSelect(appointment)
                        }
                        title={`${appointment.title} — ${appointment.contact_name} — ${appointment.status}`}
                        aria-label={`${appointment.title}, ${appointment.contact_name}, ${formatTime(
                          new Date(start)
                        )}`}
                      >
                        {eventHeight >= 30 && (
                          <b>
                            {formatTime(new Date(start))}
                          </b>
                        )}

                        <strong>
                          {appointment.title ||
                            "Appointment"}
                        </strong>

                        {eventHeight >= 58 && (
                          <span>
                            {appointment.contact_name ||
                              "No contact"}
                          </span>
                        )}
                      </button>
                    );
                  }
                )}
              </div>
            )
          )}
        </div>
      </div>

      <p className="m6-hourly-note">
        7 AM–7 PM · Scroll horizontally to see the full
        week. Busy days expand for readable appointment
        cards. Other times are available in Agenda.
      </p>
    </section>
  );
}
