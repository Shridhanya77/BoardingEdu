"use client";

import { useEffect, useState } from "react";
import {
  dashboards,
  type EnquiryNote,
  type EnquiryStatus,
  type ManagedEnquiry,
} from "@/lib/api";
import { DashboardPanel } from "@/components/dashboard/DashboardShell";

const STATUSES: EnquiryStatus[] = [
  "NEW",
  "CONTACTED",
  "ASSIGNED",
  "IN_PROGRESS",
  "CALL_BACK",
  "CONVERTED",
  "CLOSED",
  "CLOSED_LOST",
  "SPAM",
];

function downloadCsv(filename: string, csv: string) {
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export default function EnquiryManagement() {
  const [rows, setRows] = useState<ManagedEnquiry[]>([]);
  const [count, setCount] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [plan, setPlan] = useState("");
  const [subscriptionStatus, setSubscriptionStatus] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [notes, setNotes] = useState<EnquiryNote[]>([]);
  const [notifications, setNotifications] = useState<{ audience: string; recipient: string; status: string; created_at: string }[]>([]);

  function queryString() {
    const params = new URLSearchParams();
    if (q.trim()) params.set("q", q.trim());
    if (status) params.set("status", status);
    if (plan.trim()) params.set("plan", plan.trim());
    if (subscriptionStatus) params.set("subscription_status", subscriptionStatus);
    if (dateFrom) params.set("date_from", dateFrom);
    if (dateTo) params.set("date_to", dateTo);
    const text = params.toString();
    return text ? `?${text}` : "";
  }

  function load() {
    setLoading(true);
    setError(null);
    dashboards.adminEnquiries(queryString())
      .then((payload) => {
        setRows(payload.results);
        setCount(payload.count);
      })
      .catch((reason: unknown) => {
        setError(reason instanceof Error ? reason.message : "Enquiries could not be loaded.");
      })
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    load();
    // Filters are applied when the administrator submits the form.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!selected) {
      setNotes([]);
      setNotifications([]);
      return;
    }
    let cancelled = false;
    dashboards.adminEnquiryNotifications(selected)
      .then((payload) => {
        if (!cancelled) setNotifications(payload.notifications);
      })
      .catch(() => {
        if (!cancelled) setNotifications([]);
      });
    dashboards.adminEnquiryNotes(selected)
      .then((payload) => {
        if (!cancelled) setNotes(payload.notes);
      })
      .catch(() => {
        if (!cancelled) setNotes([]);
      });
    return () => {
      cancelled = true;
    };
  }, [selected]);

  const open = rows.find((row) => row.enquiry_id === selected) ?? null;

  return (
    <DashboardPanel
      title="Enquiry management"
      subtitle="Every parent enquiry on BoardingEdu, including schools without a subscription."
    >
      <form
        className="dash-filters"
        onSubmit={(event) => {
          event.preventDefault();
          load();
        }}
      >
        <input value={q} onChange={(event) => setQ(event.target.value)} placeholder="Search parent, school, or enquiry ID" aria-label="Search enquiries" />
        <select value={status} onChange={(event) => setStatus(event.target.value)} aria-label="Enquiry status">
          <option value="">All statuses</option>
          {STATUSES.map((item) => <option key={item} value={item}>{item}</option>)}
        </select>
        <input value={plan} onChange={(event) => setPlan(event.target.value)} placeholder="Subscription plan" aria-label="Subscription plan" />
        <select value={subscriptionStatus} onChange={(event) => setSubscriptionStatus(event.target.value)} aria-label="Subscription status">
          <option value="">Any subscription</option>
          <option value="ACTIVE">Active</option>
          <option value="EXPIRED">Expired</option>
          <option value="CANCELLED">Cancelled</option>
          <option value="PENDING">Pending</option>
          <option value="NONE">No subscription</option>
        </select>
        <input type="date" value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} aria-label="From date" />
        <input type="date" value={dateTo} onChange={(event) => setDateTo(event.target.value)} aria-label="To date" />
        <button type="submit">Apply filters</button>
        <button
          type="button"
          onClick={() => {
            dashboards.exportAdminEnquiries(queryString())
              .then((file) => downloadCsv(file.filename, file.csv))
              .catch((reason: unknown) => {
                setError(reason instanceof Error ? reason.message : "Export failed.");
              });
          }}
        >
          Export
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
      {loading && <p>Loading enquiries…</p>}
      <p>{count} enquiries</p>
      <div className="dash-table-wrap">
        <table className="dash-table">
          <thead>
            <tr>
              <th>Enquiry ID</th>
              <th>Parent</th>
              <th>Email</th>
              <th>Phone</th>
              <th>School</th>
              <th>Location</th>
              <th>Plan</th>
              <th>Subscription</th>
              <th>Status</th>
              <th>Submitted</th>
              <th>Email delivery</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && !loading && (
              <tr><td colSpan={12}>No enquiries match these filters.</td></tr>
            )}
            {rows.map((row) => (
              <tr key={row.enquiry_id}>
                <td>{row.enquiry_code}</td>
                <td>{row.parent_name || "—"}</td>
                <td>{row.parent_email || "—"}</td>
                <td>{row.parent_phone || "—"}</td>
                <td>{row.school_name || "—"}</td>
                <td>{row.school_location || "—"}</td>
                <td>{row.subscription_plan || "—"}</td>
                <td>{row.subscription_status || "—"}</td>
                <td>
                  <select
                    aria-label={`Status for ${row.enquiry_code}`}
                    value={row.status}
                    onChange={(event) => {
                      const next = event.target.value as EnquiryStatus;
                      dashboards.updateAdminEnquiryStatus(row.enquiry_id, next)
                        .then(() => load())
                        .catch((reason: unknown) => {
                          setError(reason instanceof Error ? reason.message : "Status update failed.");
                        });
                    }}
                  >
                    {STATUSES.map((item) => <option key={item} value={item}>{item}</option>)}
                  </select>
                </td>
                <td>{new Date(row.created_at).toLocaleString()}</td>
                <td>
                  Parent {row.email_notifications?.parent || "—"} · School {row.email_notifications?.school || "—"} · Platform {row.email_notifications?.platform || "—"}
                </td>
                <td><button type="button" onClick={() => setSelected(row.enquiry_id)}>View</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {open && (
        <article>
          <h3>Enquiry {open.enquiry_code}</h3>
          <p>{open.message || "No message."}</p>
          <p>{open.parent_name} · {open.parent_email || "No email"} · {open.parent_phone || "No phone"}</p>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              const form = event.currentTarget;
              const body = String(new FormData(form).get("note") || "").trim();
              if (!body) return;
              dashboards.addAdminEnquiryNote(open.enquiry_id, body)
                .then((payload) => {
                  setNotes(payload.notes);
                  form.reset();
                })
                .catch((reason: unknown) => {
                  setError(reason instanceof Error ? reason.message : "The note could not be saved.");
                });
            }}
          >
            <label>
              Internal note
              <textarea name="note" rows={3} />
            </label>
            <button type="submit">Save note</button>
          </form>
          <ul>
            {notes.map((note) => (
              <li key={note.note_id}>{note.author_name}: {note.body}</li>
            ))}
          </ul>
          <h4>Email notification history</h4>
          <ul>
            {notifications.length === 0 && <li>No email notifications recorded.</li>}
            {notifications.map((item) => (
              <li key={`${item.audience}-${item.recipient}-${item.created_at}`}>
                {item.audience || "Email"} to {item.recipient}: {item.status}
              </li>
            ))}
          </ul>
        </article>
      )}
    </DashboardPanel>
  );
}
