"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, BadgeCheck, Clock3, FileText, ShieldAlert } from "lucide-react";
import {
  apiErrorMessage,
  schoolClaims,
  type SchoolClaimStatus,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";

const CLAIM_STATUS_LABELS: Record<SchoolClaimStatus["status"], string> = {
  PENDING: "Under review",
  NEEDS_INFO: "Additional documents requested",
  APPROVED: "Approved",
  REJECTED: "Not approved",
};

export default function SchoolClaimsPage() {
  const router = useRouter();
  const { status, user } = useAuth();
  const dashboardHome = user?.role === "SCHOOL_ADMIN"
    ? "/dashboard/school/"
    : user?.role === "SCHOOL_CLAIMANT"
      ? "/"
      : "/dashboard/parent/";
  const [claims, setClaims] = useState<SchoolClaimStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [messages, setMessages] = useState<Record<string, string>>({});
  const [codes, setCodes] = useState<Record<string, string>>({});
  const [mobileCodes, setMobileCodes] = useState<Record<string, string>>({});
  const [mobileCodeRequested, setMobileCodeRequested] = useState<Record<string, boolean>>({});
  const [files, setFiles] = useState<Record<string, File | null>>({});
  const [documentKinds, setDocumentKinds] = useState<Record<string, string>>({});
  const [busyClaim, setBusyClaim] = useState<string | null>(null);

  const loadClaims = useCallback(async () => {
    setLoadError("");
    try {
      setClaims(await schoolClaims.mine());
    } catch (reason) {
      setLoadError(apiErrorMessage(reason));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (status === "guest") {
      router.replace(`/login/?next=${encodeURIComponent("/dashboard/school-claims/")}`);
    } else if (status === "authenticated") {
      void loadClaims();
    }
  }, [loadClaims, router, status]);

  async function requestEmailCode(claim: SchoolClaimStatus) {
    setBusyClaim(claim.claim_id);
    setMessages((current) => ({ ...current, [claim.claim_id]: "" }));
    try {
      const result = await schoolClaims.requestEmailCode(claim.claim_id);
      setMessages((current) => ({ ...current, [claim.claim_id]: result.detail }));
    } catch (reason) {
      setMessages((current) => ({ ...current, [claim.claim_id]: apiErrorMessage(reason) }));
    } finally {
      setBusyClaim(null);
    }
  }

  async function verifyEmail(claim: SchoolClaimStatus) {
    setBusyClaim(claim.claim_id);
    setMessages((current) => ({ ...current, [claim.claim_id]: "" }));
    try {
      const result = await schoolClaims.verifyCode(
        claim.claim_id,
        "email",
        codes[claim.claim_id] ?? "",
      );
      setMessages((current) => ({ ...current, [claim.claim_id]: result.detail }));
      setCodes((current) => ({ ...current, [claim.claim_id]: "" }));
      await loadClaims();
    } catch (reason) {
      setMessages((current) => ({ ...current, [claim.claim_id]: apiErrorMessage(reason) }));
    } finally {
      setBusyClaim(null);
    }
  }

  async function requestMobileCode(claim: SchoolClaimStatus) {
    setBusyClaim(claim.claim_id);
    try {
      const result = await schoolClaims.requestMobileCode(claim.claim_id);
      setMessages((current) => ({ ...current, [claim.claim_id]: result.detail }));
      setMobileCodeRequested((current) => ({ ...current, [claim.claim_id]: true }));
    } catch (reason) {
      setMessages((current) => ({ ...current, [claim.claim_id]: apiErrorMessage(reason) }));
    } finally {
      setBusyClaim(null);
    }
  }

  async function verifyMobile(claim: SchoolClaimStatus) {
    setBusyClaim(claim.claim_id);
    try {
      const result = await schoolClaims.verifyCode(
        claim.claim_id,
        "mobile",
        mobileCodes[claim.claim_id] ?? "",
      );
      setMessages((current) => ({ ...current, [claim.claim_id]: result.detail }));
      setMobileCodes((current) => ({ ...current, [claim.claim_id]: "" }));
      await loadClaims();
    } catch (reason) {
      setMessages((current) => ({ ...current, [claim.claim_id]: apiErrorMessage(reason) }));
    } finally {
      setBusyClaim(null);
    }
  }

  async function uploadDocument(claim: SchoolClaimStatus) {
    const file = files[claim.claim_id];
    if (!file) {
      setMessages((current) => ({ ...current, [claim.claim_id]: "Choose a document to upload." }));
      return;
    }
    const payload = new FormData();
    payload.append("kind", documentKinds[claim.claim_id] || "ADDITIONAL");
    payload.append("file", file);
    setBusyClaim(claim.claim_id);
    setMessages((current) => ({ ...current, [claim.claim_id]: "" }));
    try {
      await schoolClaims.uploadDocument(claim.claim_id, payload);
      setFiles((current) => ({ ...current, [claim.claim_id]: null }));
      setMessages((current) => ({ ...current, [claim.claim_id]: "Document uploaded for review." }));
      await loadClaims();
    } catch (reason) {
      setMessages((current) => ({ ...current, [claim.claim_id]: apiErrorMessage(reason) }));
    } finally {
      setBusyClaim(null);
    }
  }

  if (status === "idle" || status === "loading" || status === "guest") {
    return <main className="account-page"><p className="account-loading">Loading your claim requests…</p></main>;
  }

  return (
    <main className="account-page">
      <Link className="account-page__back" href={dashboardHome}>
        <ArrowLeft size={16} /> Back to your dashboard
      </Link>
      <section className="account-card account-card--wide claim-card">
        <aside className="account-card__intro">
          <span className="section-eyebrow">SCHOOL MANAGEMENT</span>
          <h1>Your school claims.</h1>
          <p>Track document checks, email verification, and the Super Admin’s final ownership decision.</p>
        </aside>
        <div className="account-card__content">
          <h2 className="account-card__section-title">Claim request status</h2>
          {loading && <p className="dash-state">Loading your applications…</p>}
          {loadError && <p className="form-error" role="alert">{loadError}</p>}
          {!loading && !loadError && claims.length === 0 && (
            <div className="claim-empty-state">
              <ShieldAlert size={25} aria-hidden />
              <h3>No claim requests yet</h3>
              <p>Start from a school’s profile to request ownership verification.</p>
              <Link className="primary-button" href="/schools/">Explore schools</Link>
            </div>
          )}
          <div className="school-claim-list">
            {claims.map((claim) => {
              const isResolved = claim.status === "APPROVED" || claim.status === "REJECTED";
              return (
                <article className="school-claim-card" key={claim.claim_id}>
                  <header className="school-claim-card__header">
                    <div>
                      <span className={`claim-status claim-status--${claim.status.toLowerCase()}`}>
                        {claim.status === "APPROVED" ? <BadgeCheck size={15} /> : <Clock3 size={15} />}
                        {CLAIM_STATUS_LABELS[claim.status]}
                      </span>
                      <h3>{claim.school_name}</h3>
                    </div>
                    <time dateTime={claim.submitted_at}>
                      {new Date(claim.submitted_at).toLocaleDateString()}
                    </time>
                  </header>

                  <dl className="claim-summary-grid">
                    <div><dt>Applicant</dt><dd>{claim.applicant_name}</dd></div>
                    <div><dt>Designation</dt><dd>{claim.designation_display}</dd></div>
                    <div><dt>Official email</dt><dd>{claim.official_email}</dd></div>
                    <div><dt>Mobile</dt><dd>{claim.mobile_number}</dd></div>
                  </dl>

                  {claim.conflict_detected && (
                    <p className="claim-conflict-note" role="status">
                      This school has competing claims. A Super Admin is reviewing the conflicting applications.
                    </p>
                  )}

                  {!isResolved && (
                    <div className="claim-verification-panel">
                      <h4>Verification</h4>
                      <div className="claim-verification-row">
                        <span>Email address</span>
                        <strong>{claim.email_verified ? "Verified" : "Not verified"}</strong>
                        {!claim.email_verified && (
                          <>
                            <button
                              className="detail-button"
                              type="button"
                              onClick={() => void requestEmailCode(claim)}
                              disabled={busyClaim === claim.claim_id}
                            >
                              Send email code
                            </button>
                            <label className="claim-code-entry">
                              <span className="sr-only">Email verification code</span>
                              <input
                                inputMode="numeric"
                                autoComplete="one-time-code"
                                pattern="[0-9]{6}"
                                maxLength={6}
                                value={codes[claim.claim_id] ?? ""}
                                onChange={(event) => setCodes((current) => ({
                                  ...current,
                                  [claim.claim_id]: event.target.value.replace(/\D/g, "").slice(0, 6),
                                }))}
                                placeholder="6-digit code"
                              />
                            </label>
                            <button
                              className="detail-button"
                              type="button"
                              onClick={() => void verifyEmail(claim)}
                              disabled={busyClaim === claim.claim_id || (codes[claim.claim_id] ?? "").length !== 6}
                            >
                              Verify
                            </button>
                          </>
                        )}
                      </div>
                      <div className="claim-verification-row">
                        <span>Mobile number</span>
                        <strong>{claim.mobile_verified ? "Verified" : "Optional"}</strong>
                        {!claim.mobile_verified && (
                          <>
                            <button
                              className="detail-button"
                              type="button"
                              onClick={() => void requestMobileCode(claim)}
                              disabled={busyClaim === claim.claim_id}
                            >
                              Send mobile code
                            </button>
                            {mobileCodeRequested[claim.claim_id] && (
                              <label className="claim-code-entry">
                                <span className="sr-only">Mobile verification code</span>
                                <input
                                  inputMode="numeric"
                                  autoComplete="one-time-code"
                                  pattern="[0-9]{6}"
                                  maxLength={6}
                                  value={mobileCodes[claim.claim_id] ?? ""}
                                  onChange={(event) => setMobileCodes((current) => ({
                                    ...current,
                                    [claim.claim_id]: event.target.value.replace(/\D/g, "").slice(0, 6),
                                  }))}
                                  placeholder="6-digit code"
                                />
                              </label>
                            )}
                            <button
                              className="detail-button"
                              type="button"
                              onClick={() => void verifyMobile(claim)}
                              disabled={busyClaim === claim.claim_id || !mobileCodeRequested[claim.claim_id] || (mobileCodes[claim.claim_id] ?? "").length !== 6}
                            >
                              Verify
                            </button>
                          </>
                        )}
                      </div>
                      <p className="claim-otp-note">These checks verify contact access only. They do not establish ownership.</p>
                    </div>
                  )}

                  <div className="claim-documents">
                    <h4><FileText size={16} /> Submitted documents</h4>
                    {claim.documents.length ? (
                      <ul>
                        {claim.documents.map((document) => (
                          <li key={document.document_id}>
                            <span>{document.kind_display}</span>
                            <strong>{document.original_name}</strong>
                          </li>
                        ))}
                      </ul>
                    ) : <p>No documents have been uploaded.</p>}
                  </div>

                  {claim.status === "NEEDS_INFO" && (
                    <div className="claim-additional-document">
                      <label className="field">
                        <span className="field__label">Document type</span>
                        <select
                          value={documentKinds[claim.claim_id] || "ADDITIONAL"}
                          onChange={(event) => setDocumentKinds((current) => ({
                            ...current,
                            [claim.claim_id]: event.target.value,
                          }))}
                        >
                          <option value="AUTHORIZATION">Authorization letter</option>
                          <option value="AFFILIATION">Institutional affiliation proof</option>
                          <option value="ADDITIONAL">Additional document</option>
                        </select>
                      </label>
                      <label className="field">
                        <span className="field__label">Upload requested document</span>
                        <input
                          type="file"
                          accept=".pdf,.jpg,.jpeg,.png"
                          onChange={(event) => setFiles((current) => ({
                            ...current,
                            [claim.claim_id]: event.target.files?.[0] ?? null,
                          }))}
                        />
                      </label>
                      <button
                        className="primary-button"
                        type="button"
                        onClick={() => void uploadDocument(claim)}
                        disabled={busyClaim === claim.claim_id}
                      >
                        Upload document
                      </button>
                    </div>
                  )}

                  {messages[claim.claim_id] && (
                    <p className="claim-inline-message" role="status">{messages[claim.claim_id]}</p>
                  )}

                  <div className="claim-history">
                    <h4>Request history</h4>
                    <ol>
                      {claim.history.map((event, index) => (
                        <li key={`${event.action}-${event.created_at}-${index}`}>
                          <time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString()}</time>
                          <span>{event.note || event.action.replace(/_/g, " ").toLowerCase()}</span>
                        </li>
                      ))}
                    </ol>
                  </div>

                  {claim.status === "APPROVED" && (
                    <div className="claim-approved-actions">
                      <p>Your representative account now has access to the existing school admin workspace.</p>
                      <Link className="primary-button" href="/dashboard/school/">Open School Admin</Link>
                      <Link className="detail-button" href="/dashboard/school/plans/">Explore subscription plans</Link>
                      <small>Claiming is free. Paid features remain subject to the existing subscription rules.</small>
                    </div>
                  )}
                  {claim.status === "REJECTED" && (
                    <p className="claim-rejected-note">The application was not approved. Contact BoardingEdu support if you believe this decision needs review.</p>
                  )}
                </article>
              );
            })}
          </div>
          <p className="account-card__hint">
            <Link href={dashboardHome}>Return to your dashboard</Link>
          </p>
        </div>
      </section>
    </main>
  );
}
