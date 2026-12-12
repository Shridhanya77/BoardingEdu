"use client";

import { useEffect, useState } from "react";
import { BadgeCheck, Loader2, ShieldX } from "lucide-react";
import Image from "next/image";
import {
  API_BASE,
  dashboards,
  reviews as reviewApi,
  setSchoolVerification,
  type ReviewListItem,
  type SchoolEngagementManagementRecord,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  DashboardPanel,
  DashboardShell,
  DashboardState,
  EmptyTableRow,
  StatCard,
  useDashboardData,
} from "@/components/dashboard/DashboardShell";
import EnquiryManagement from "@/components/dashboard/EnquiryManagement";

export default function AdminDashboardPage() {
  const { data, loading, error, reload } = useDashboardData(dashboards.admin);
  const { user } = useAuth();
  const [busySchool, setBusySchool] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [pendingReviews, setPendingReviews] = useState<ReviewListItem[]>([]);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [busyReview, setBusyReview] = useState<string | null>(null);
  const [engagementRows, setEngagementRows] = useState<SchoolEngagementManagementRecord[]>([]);
  const [engagementError, setEngagementError] = useState<string | null>(null);
  const [engagementLoaded, setEngagementLoaded] = useState(false);
  const [engagementPage, setEngagementPage] = useState(1);
  const [engagementHasNext, setEngagementHasNext] = useState(false);
  const [engagementCount, setEngagementCount] = useState(0);
  const [engagementUpdatedAt, setEngagementUpdatedAt] = useState<Date | null>(null);

  async function loadPendingReviews() {
    setReviewError(null);
    try {
      const page = await reviewApi.moderationQueue();
      setPendingReviews(page.results);
    } catch (reason) {
      setReviewError(reason instanceof Error ? reason.message : "Reviews could not be loaded.");
    }
  }

  useEffect(() => {
    if (user?.role === "SUPER_ADMIN") void loadPendingReviews();
  }, [user?.role]);

  useEffect(() => {
    if (user?.role !== "SUPER_ADMIN") return;
    let active = true;
    let isFetching = false;
    const loadEngagement = async (showLoading = false) => {
      if (isFetching) return;
      isFetching = true;
      if (showLoading) setEngagementLoaded(false);
      try {
        const page = await dashboards.engagementManagement(engagementPage);
        if (!active) return;
        setEngagementRows(page.results);
        setEngagementHasNext(Boolean(page.next));
        setEngagementCount(page.count ?? 0);
        setEngagementUpdatedAt(new Date());
        setEngagementError(null);
      } catch (reason: unknown) {
        if (!active) return;
        setEngagementError(
          reason instanceof Error ? reason.message : "Engagement statistics could not be loaded.",
        );
      } finally {
        isFetching = false;
        if (active) setEngagementLoaded(true);
      }
    };

    void loadEngagement(true);
    const refreshInterval = window.setInterval(() => {
      void loadEngagement();
    }, 30_000);
    return () => {
      active = false;
      window.clearInterval(refreshInterval);
    };
  }, [engagementPage, user?.role]);

  async function decideReview(reviewId: string, decision: "approve" | "reject") {
    setBusyReview(reviewId);
    setReviewError(null);
    try {
      await reviewApi.moderate(reviewId, decision);
      setPendingReviews((current) => current.filter((review) => review.review_id !== reviewId));
    } catch (reason) {
      setReviewError(reason instanceof Error ? reason.message : "The review decision failed.");
    } finally {
      setBusyReview(null);
    }
  }

  async function decide(schoolId: string, schoolName: string, approve: boolean) {
    setBusySchool(schoolId);
    setActionError(null);
    try {
      await setSchoolVerification(
        schoolId,
        approve ? "VERIFIED" : "UNVERIFIED",
        approve
          ? `Verified by admin from the dashboard (${schoolName}).`
          : `Rejected by admin from the dashboard (${schoolName}).`,
      );
      reload();
    } catch (reason) {
      setActionError(
        reason instanceof Error ? reason.message : "The verification update failed.",
      );
    } finally {
      setBusySchool(null);
    }
  }

  return (
    <DashboardShell
      roles={["SUPER_ADMIN", "STAFF_ADMIN"]}
      eyebrow="ADMIN DASHBOARD"
      title="Platform overview"
      subtitle="Schools, users, enquiries and reviews across BoardingEdu."
    >
      <DashboardState loading={loading} error={error} onRetry={reload} />
      {(user?.role === "SUPER_ADMIN" || user?.role === "STAFF_ADMIN") && <EnquiryManagement />}

      {user?.role === "SUPER_ADMIN" && (
        <DashboardPanel
          title="Website Control Center"
          subtitle="Manage branding, pages, navigation, footer, legal content, media, SEO, email templates and platform settings."
        >
          <div className="dash-pills">
            {[
              ["Website Content", "websitepage"],
              ["Branding & Logos", "brandingsettings"],
              ["Header & Navigation", "navigationmenu"],
              ["Footer Management", "footersettings"],
              ["Legal & Policies", "legaldocument"],
              ["SEO Management", "seosettings"],
              ["Media Library", "mediaasset"],
              ["Email Templates", "emailtemplate"],
              ["Banners by page", "homepagebanner"],
              ["Editable Text", "managedtext"],
              ["Listing page content", "institutioncategoryconfig"],
              ["Social links", "socialprofile"],
              ["URL templates", "urltemplate"],
              ["Announcements", "announcement"],
              ["Platform Settings", "sitesettings"],
              ["Content Versions", "contentversion"],
              ["Audit Logs", "auditlog"],
            ].map(([label, model]) => (
              <a
                className="dash-pill"
                href={`${new URL(API_BASE).origin}/admin/website/${model}/`}
                key={label}
                target="_blank"
                rel="noopener noreferrer"
              >
                {label}
              </a>
            ))}
          </div>
          <p style={{ marginTop: "14px" }}>
            <a
              className="dash-action dash-action--approve"
              href={`${new URL(API_BASE).origin}/admin/`}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open Django Website Control Center
            </a>
          </p>
        </DashboardPanel>
      )}

      {user?.role === "SUPER_ADMIN" && (
        <DashboardPanel
          title="School Management"
          subtitle="Review ownership claims, resolve conflicting applicants, and manage approved school access."
        >
          <div className="dash-pills">
            <a
              className="dash-pill"
              href={`${new URL(API_BASE).origin}/admin/schools/schoolclaimrequest/`}
              target="_blank"
              rel="noopener noreferrer"
            >
              School Claim Requests
            </a>
            <a
              className="dash-pill"
              href={`${new URL(API_BASE).origin}/admin/schools/schoolownership/`}
              target="_blank"
              rel="noopener noreferrer"
            >
              School Ownership & Revocation
            </a>
            <a
              className="dash-pill"
              href={`${new URL(API_BASE).origin}/admin/schools/schoolclaimauditevent/`}
              target="_blank"
              rel="noopener noreferrer"
            >
              Claim Audit History
            </a>
          </div>
        </DashboardPanel>
      )}

      {user?.role === "SUPER_ADMIN" && (
        <DashboardPanel
          title="Popularity & Engagement Management"
        >
          <div className="dash-pills">
            {[
              ["Review moderation", "reviews/review"],
              ["Review reports", "reviews/reviewreport"],
              ["Review history", "reviews/reviewmoderationevent"],
              ["Review-count audit", "reviews/reviewcountaudit"],
              ["Promotion campaigns", "schools/featuredpromotion"],
              ["Promotion packages", "schools/promotionpackage"],
              ["Promotion history", "schools/featuredpromotionhistory"],
              ["Tracked engagement", "schools/schoolengagement"],
              ["View-count audit", "schools/schoolviewcountaudit"],
            ].map(([label, model]) => (
              <a
                className="dash-pill"
                href={`${new URL(API_BASE).origin}/admin/${model}/`}
                key={label}
                target="_blank"
                rel="noopener noreferrer"
              >
                {label}
              </a>
            ))}
          </div>
          {engagementError && <p className="dash-state dash-state--error" role="alert">{engagementError}</p>}
          {!engagementError && !engagementLoaded && (
            <p className="dash-state">Loading school engagement statistics…</p>
          )}
          {engagementUpdatedAt && (
            <p className="dash-state" aria-live="polite">
              Live counts · updated {engagementUpdatedAt.toLocaleTimeString()}
            </p>
          )}
          {engagementLoaded && engagementRows.length === 0 && (
            <p className="dash-state">No school engagement statistics are available.</p>
          )}
          {engagementRows.length > 0 && (
            <>
              <div className="dash-table-wrap">
                <table className="dash-table">
                  <thead>
                    <tr>
                      <th>School</th>
                      <th>Actual / display views</th>
                      <th>Actual / display reviews</th>
                      <th>Actual / display rating</th>
                      <th>Pending / rejected / reported</th>
                      <th>Daily / weekly / monthly views</th>
                      <th>Last viewed</th>
                      <th>Count settings last updated</th>
                      <th>Campaign reach / target</th>
                    </tr>
                  </thead>
                  <tbody>
                    {engagementRows.map((school) => (
                      <tr key={school.school_id}>
                        <td>
                          <span style={{ alignItems: "center", display: "inline-flex", gap: "8px" }}>
                            {school.school_logo_url ? (
                              <Image
                                src={school.school_logo_url}
                                alt=""
                                width={32}
                                height={32}
                                unoptimized
                                style={{ borderRadius: "50%", objectFit: "cover" }}
                              />
                            ) : null}
                            {school.school_name}
                          </span>
                        </td>
                        <td>
                          {school.actual_view_count.toLocaleString()} /{" "}
                          {school.display_view_count.toLocaleString()}
                        </td>
                        <td>
                          {school.actual_review_count.toLocaleString()} /{" "}
                          {school.display_review_count.toLocaleString()}
                        </td>
                        <td>
                          {school.actual_average_rating?.toFixed(2) ?? "—"} /{" "}
                          {school.display_rating?.toFixed(2) ?? "—"}
                        </td>
                        <td>{school.pending_reviews} / {school.rejected_reviews} / {school.reported_reviews}</td>
                        <td>{school.daily_views} / {school.weekly_views} / {school.monthly_views}</td>
                        <td>
                          {school.last_viewed
                            ? new Date(school.last_viewed).toLocaleDateString()
                            : "—"}
                        </td>
                        <td>
                          {(school.count_display_updated_by || school.count_display_updated_at) && (
                            <small>
                              Count settings: {school.count_display_updated_by ?? "—"} ·{" "}
                              {school.count_display_updated_at
                                ? new Date(school.count_display_updated_at).toLocaleString()
                                : "—"}
                            </small>
                          )}
                          {!school.count_display_updated_by && !school.count_display_updated_at && "—"}
                        </td>
                        <td>
                          {school.promotion
                            ? `${school.promotion.reach_count.toLocaleString()} / ${school.promotion.reach_target.toLocaleString()}`
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="dash-table__actions" aria-label="Engagement results pagination">
                <span>Page {engagementPage} · {engagementCount.toLocaleString()} schools</span>
                <button
                  className="dash-action"
                  type="button"
                  disabled={engagementPage === 1}
                  onClick={() => setEngagementPage((page) => Math.max(1, page - 1))}
                >
                  Previous
                </button>
                <button
                  className="dash-action"
                  type="button"
                  disabled={!engagementHasNext}
                  onClick={() => setEngagementPage((page) => page + 1)}
                >
                  Next
                </button>
              </div>
            </>
          )}
        </DashboardPanel>
      )}

      {data && (
        <>
          <div className="dash-stats">
            <StatCard
              label="Schools"
              value={data.schools.total}
              hint={`${data.schools.listed} publicly listed`}
              accent="blue"
            />
            <StatCard
              label="Pending verification"
              value={data.schools.pending_verification}
              hint="Needs an admin decision"
              accent="orange"
            />
            <StatCard label="Verified schools" value={data.schools.verified} accent="green" />
            <StatCard label="Cities covered" value={data.coverage.cities_covered} />
            <StatCard
              label="Users"
              value={data.users.total}
              hint={`${data.users.new_this_month} joined this month`}
            />
            <StatCard
              label="Enquiries"
              value={data.enquiries.total}
              hint={`${data.enquiries.this_month} this month`}
            />
            <StatCard
              label="Reviews"
              value={data.reviews.total}
              hint={`${data.reviews.by_status.PENDING ?? 0} pending moderation`}
            />
          <StatCard
            label="Counselling requests"
            value={data.counselling.total}
            hint={`${data.counselling.new} new`}
            accent="orange"
          />
          <StatCard label="Missing logos" value={data.data_quality.missing_logo} hint="Schools without a logo" accent="orange" />
          <StatCard label="Missing covers" value={data.data_quality.missing_cover} hint="No campus photograph" />
          <StatCard label="Missing boards" value={data.data_quality.missing_board} hint="No education board" />
          <StatCard label="Unpublished fees" value={data.data_quality.missing_published_fees} hint="No published fee structure" />
        </div>

        <DashboardPanel title="Schools by type" subtitle="Each school can belong to more than one type.">
          <div className="sa-bars">
            {data.school_types.map((row) => (
              <div key={row.type_name}>
                <span>{row.type_name}</span>
                <div>
                  <i style={{ width: `${Math.max(6, (row.total / Math.max(1, data.schools.total)) * 100)}%` }} />
                </div>
                <strong>{row.total}</strong>
              </div>
            ))}
          </div>
        </DashboardPanel>

        <DashboardPanel title="Data quality" subtitle="Missing information is not treated as unavailable. Open the school and fill it in.">
          <div className="dash-pills">
            <span className="dash-pill">Missing description <strong>{data.data_quality.missing_about}</strong></span>
            <span className="dash-pill">Missing contact <strong>{data.data_quality.missing_contact}</strong></span>
            <span className="dash-pill">Missing locality <strong>{data.data_quality.missing_locality}</strong></span>
            <span className="dash-pill">Unverified <strong>{data.data_quality.unverified}</strong></span>
          </div>
        </DashboardPanel>

        {user?.role === "SUPER_ADMIN" && (
          <DashboardPanel
            title="Pending school reviews"
            subtitle="Review content is immutable. Accept or reject only the moderation status."
          >
            {reviewError && <p className="dash-state dash-state--error" role="alert">{reviewError}</p>}
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr><th>School</th><th>Reviewer</th><th>Rating</th><th>Review</th><th>Decision</th></tr>
                </thead>
                <tbody>
                  {pendingReviews.length === 0 && (
                    <EmptyTableRow colSpan={5} message="No pending reviews." />
                  )}
                  {pendingReviews.map((review) => (
                    <tr key={review.review_id}>
                      <td>{review.school_name}</td>
                      <td>{review.author_name}</td>
                      <td>{review.rating} / 5</td>
                      <td>
                        {review.title && <strong>{review.title}<br /></strong>}
                        {review.body || "—"}
                      </td>
                      <td className="dash-table__actions">
                        <button
                          className="dash-action dash-action--approve"
                          type="button"
                          disabled={busyReview === review.review_id}
                          onClick={() => void decideReview(review.review_id, "approve")}
                        >
                          {busyReview === review.review_id
                            ? <Loader2 size={14} className="spin" aria-hidden />
                            : <BadgeCheck size={14} aria-hidden />}
                          Accept
                        </button>
                        <button
                          className="dash-action dash-action--reject"
                          type="button"
                          disabled={busyReview === review.review_id}
                          onClick={() => void decideReview(review.review_id, "reject")}
                        >
                          <ShieldX size={14} aria-hidden />
                          Reject
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DashboardPanel>
        )}

        <DashboardPanel title="Recently updated schools" subtitle="Latest profile activity across the platform.">
          <div className="dash-table-wrap">
            <table className="dash-table">
              <thead>
                <tr><th>School</th><th>City</th><th>Status</th></tr>
              </thead>
              <tbody>
                {data.recent_schools.map((school) => (
                  <tr key={school.school_id}>
                    <td>{school.school_name}<span className="sa-muted">{school.school_code}</span></td>
                    <td>{school.city_name}</td>
                    <td>{school.verification_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </DashboardPanel>

          <DashboardPanel title="Users by role" subtitle="Who is on the platform.">
            <div className="dash-pills">
              <span className="dash-pill">
                Parents <strong>{data.users.parents}</strong>
              </span>
              <span className="dash-pill">
                School admins <strong>{data.users.school_admins}</strong>
              </span>
              <span className="dash-pill">
                Staff admins <strong>{data.users.staff_admins}</strong>
              </span>
              <span className="dash-pill">
                Super admins <strong>{data.users.super_admins}</strong>
              </span>
            </div>
          </DashboardPanel>

          <DashboardPanel
            title="Schools awaiting verification"
            subtitle="Approve a school to list it publicly. School admins can complete their profile before approval."
          >
            {actionError && (
              <p className="dash-state dash-state--error" role="alert">
                {actionError}
              </p>
            )}
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr>
                    <th>School</th>
                    <th>Code</th>
                    <th>Location</th>
                    <th>Registered</th>
                    <th>Decision</th>
                  </tr>
                </thead>
                <tbody>
                  {data.pending_schools.length === 0 && (
                    <EmptyTableRow colSpan={5} message="Nothing pending — every school is reviewed." />
                  )}
                  {data.pending_schools.map((school) => (
                    <tr key={school.school_id}>
                      <td>{school.school_name}</td>
                      <td>{school.school_code}</td>
                      <td>
                        {[school.city_name, school.state_name].filter(Boolean).join(", ")}
                      </td>
                      <td>{new Date(school.created_at).toLocaleDateString("en-IN")}</td>
                      <td className="dash-table__actions">
                        <button
                          className="dash-action dash-action--approve"
                          type="button"
                          disabled={busySchool === school.school_id}
                          onClick={() => decide(school.school_id, school.school_name, true)}
                        >
                          {busySchool === school.school_id ? (
                            <Loader2 size={14} className="spin" aria-hidden />
                          ) : (
                            <BadgeCheck size={14} aria-hidden />
                          )}
                          Approve
                        </button>
                        <button
                          className="dash-action dash-action--reject"
                          type="button"
                          disabled={busySchool === school.school_id}
                          onClick={() => decide(school.school_id, school.school_name, false)}
                        >
                          <ShieldX size={14} aria-hidden />
                          Reject
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DashboardPanel>

          <DashboardPanel title="Recent enquiries" subtitle="Latest requests from families.">
            <div className="dash-table-wrap">
              <table className="dash-table">
                <thead>
                  <tr>
                    <th>Reference</th>
                    <th>School</th>
                    <th>Parent</th>
                    <th>Status</th>
                    <th>Received</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_enquiries.length === 0 && (
                    <EmptyTableRow colSpan={5} message="No enquiries have been submitted yet." />
                  )}
                  {data.recent_enquiries.map((enquiry) => (
                    <tr key={enquiry.enquiry_id}>
                      <td>{enquiry.enquiry_code}</td>
                      <td>{enquiry.school_name || "—"}</td>
                      <td>{enquiry.parent_name || "—"}</td>
                      <td>
                        <span className={`dash-badge dash-badge--${enquiry.status.toLowerCase()}`}>
                          {enquiry.status}
                        </span>
                      </td>
                      <td>{new Date(enquiry.created_at).toLocaleDateString("en-IN")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </DashboardPanel>
        </>
      )}
    </DashboardShell>
  );
}
