"use client";

import Link from "next/link";
import Image from "next/image";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft, FileText, ShieldCheck } from "lucide-react";
import { ApiError, apiErrorMessage, schoolClaims, schools, type SchoolDetail } from "@/lib/api";
import TurnstileWidget from "@/components/TurnstileWidget";
import { useAuth } from "@/lib/auth";

const MAX_FILE_BYTES = 10 * 1024 * 1024;
const ACCEPTED_FILE_TYPES = ".pdf,.jpg,.jpeg,.png";

function fieldError(error: unknown, field: string) {
  if (!(error instanceof ApiError) || !error.body || typeof error.body !== "object") return "";
  const value = (error.body as Record<string, unknown>)[field];
  if (Array.isArray(value)) return value.map(String).join(" ");
  return typeof value === "string" ? value : "";
}

export default function ClaimSchoolPage() {
  const { schoolId } = useParams<{ schoolId: string }>();
  const router = useRouter();
  const { status: authStatus, user } = useAuth();
  const [school, setSchool] = useState<SchoolDetail | null>(null);
  const [claimStatus, setClaimStatus] = useState<
    "UNCLAIMED" | "PENDING" | "ADDITIONAL_INFORMATION_REQUIRED" | "VERIFIED" | null
  >(null);
  const [loadingSchool, setLoadingSchool] = useState(true);
  const [pageError, setPageError] = useState("");
  const [formError, setFormError] = useState("");
  const [submissionError, setSubmissionError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");
  const [authorizationFile, setAuthorizationFile] = useState<File | null>(null);
  const [affiliationFile, setAffiliationFile] = useState<File | null>(null);
  const [form, setForm] = useState({
    applicant_name: "",
    username: "",
    designation: "PRINCIPAL",
    official_email: "",
    mobile_number: "",
    relationship: "",
    explanation: "",
    password: "",
    password_confirm: "",
  });
  const canSubmitApplication =
    authStatus === "authenticated" &&
    (user?.role === "SCHOOL_CLAIMANT" || user?.role === "SCHOOL_ADMIN");
  const authReady = authStatus !== "idle" && authStatus !== "loading";

  useEffect(() => {
    let active = true;
    setLoadingSchool(true);
    Promise.all([
      schools.retrieve(schoolId),
      schoolClaims.availability(schoolId),
    ])
      .then(([result, availability]) => {
        if (active) {
          setSchool(result);
          setClaimStatus(availability.claim_status);
          setPageError("");
        }
      })
      .catch((reason: unknown) => {
        if (active) setPageError(apiErrorMessage(reason));
      })
      .finally(() => {
        if (active) setLoadingSchool(false);
      });
    return () => {
      active = false;
    };
  }, [schoolId]);

  useEffect(() => {
    if (!canSubmitApplication || !user) return;
    setForm((current) => ({
      ...current,
      applicant_name: [user.first_name, user.last_name].filter(Boolean).join(" "),
      official_email: user.email,
      mobile_number: user.phone,
    }));
  }, [canSubmitApplication, user]);

  function updateField<K extends keyof typeof form>(key: K, value: (typeof form)[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setFormError("");
    setSubmissionError(null);
  }

  function chooseFile(file: File | null, kind: "authorization" | "affiliation") {
    setFormError("");
    if (file && file.size > MAX_FILE_BYTES) {
      setFormError("Each document must be 10 MB or smaller.");
      return;
    }
    if (kind === "authorization") setAuthorizationFile(file);
    else setAffiliationFile(file);
  }

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    setSubmissionError(null);
    if (form.applicant_name.trim().split(/\s+/).length < 2) {
      setFormError("Enter your full name.");
      return;
    }
    if (!canSubmitApplication && form.password !== form.password_confirm) {
      setFormError("Passwords do not match.");
      return;
    }
    if (!canSubmitApplication && !turnstileToken && process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY) {
      setFormError("Complete the security check before continuing.");
      return;
    }
    if (canSubmitApplication && !authorizationFile) {
      setFormError("Upload an authorization letter to continue.");
      return;
    }

    const payload = new FormData();
    if (canSubmitApplication) {
      payload.append("applicant_name", form.applicant_name);
      payload.append("designation", form.designation);
      payload.append("official_email", form.official_email);
      payload.append("mobile_number", form.mobile_number);
      payload.append("relationship", form.relationship);
      payload.append("explanation", form.explanation);
      if (authorizationFile) payload.append("authorization_document", authorizationFile);
      if (affiliationFile) payload.append("affiliation_document", affiliationFile);
    } else {
      payload.append("applicant_name", form.applicant_name);
      payload.append("username", form.username);
      payload.append("official_email", form.official_email);
      payload.append("mobile_number", form.mobile_number);
      payload.append("password", form.password);
      payload.append("password_confirm", form.password_confirm);
      if (turnstileToken) payload.append("cf_turnstile_token", turnstileToken);
    }

    setSubmitting(true);
    try {
      if (canSubmitApplication) {
        await schoolClaims.create(schoolId, payload);
        router.push("/dashboard/school-claims/");
      } else {
        const result = await schoolClaims.register(schoolId, payload);
        const next = `/claim-school/${encodeURIComponent(schoolId)}/?step=application`;
        router.push(
          `/verify-otp/?purpose=register&email=${encodeURIComponent(result.email)}&next=${encodeURIComponent(next)}`,
        );
      }
    } catch (reason) {
      setSubmissionError(reason);
      setFormError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="account-page">
      <Link className="account-page__back" href="/">
        <ArrowLeft size={16} /> Back to BoardingEdu
      </Link>
      <section className="account-card account-card--wide claim-card">
        <aside className="account-card__intro">
          <span className="section-eyebrow">SCHOOL OWNERSHIP VERIFICATION</span>
          <h1>Claim your school.</h1>
          <p>Use this dedicated existing-school claim journey. A BoardingEdu Super Admin reviews every claim before school access is granted.</p>
        </aside>
        <div className="account-card__content">
          {loadingSchool && <p className="dash-state">Loading school details…</p>}
          {pageError && <p className="form-error" role="alert">{pageError}</p>}
          {school && !authReady && <p className="dash-state">Checking your account…</p>}
          {school && authReady && (
            <>
              <div className="claim-school-summary">
                {school.school_logo_url && (
                  <Image
                    src={school.school_logo_url}
                    alt={`${school.school_name} logo`}
                    width={56}
                    height={56}
                    unoptimized
                  />
                )}
                <div>
                  <span>Existing school listing · ID {school.school_id}</span>
                  <strong>{school.school_name}</strong>
                  <small>
                    {school.school_types_detail.map((type) => type.type_name).join(" · ") || "School"}
                    {" · "}
                    {[school.address, school.city_detail.city_name, school.state_detail.state_name]
                      .filter(Boolean)
                      .join(", ")}
                  </small>
                </div>
              </div>
              {claimStatus !== "UNCLAIMED" ? (
                <div className="claim-empty-state" role="status">
                  <h2>
                    {claimStatus === "VERIFIED"
                      ? "This school has already been claimed."
                      : claimStatus === "ADDITIONAL_INFORMATION_REQUIRED"
                        ? "This school’s claim needs additional information."
                        : "This school’s claim is under review."}
                  </h2>
                  <p>
                    {claimStatus === "VERIFIED"
                      ? "Contact BoardingEdu if you believe you are the rightful representative."
                      : "A claim is already active for this school. Please contact BoardingEdu for assistance."}
                  </p>
                  <Link className="primary-button" href="/contact/">Contact BoardingEdu</Link>
                </div>
              ) : (
              <form className="account-form account-form--grid" onSubmit={submit} noValidate>
                {formError && <p className="form-error" role="alert">{formError}</p>}
                <label className="field">
                  <span className="field__label">Applicant full name <em>*</em></span>
                  <input
                    autoComplete="name"
                    value={form.applicant_name}
                    onChange={(event) => updateField("applicant_name", event.target.value)}
                    required
                  />
                  {fieldError(submissionError, "applicant_name") && <span className="field__error">{fieldError(submissionError, "applicant_name")}</span>}
                </label>

                {!canSubmitApplication && (
                  <label className="field">
                    <span className="field__label">Claim account username <em>*</em></span>
                    <input
                      autoComplete="username"
                      value={form.username}
                      onChange={(event) => updateField("username", event.target.value)}
                      required
                    />
                    {fieldError(submissionError, "username") && <span className="field__error">{fieldError(submissionError, "username")}</span>}
                  </label>
                )}

                <div className="row-2">
                  <label className="field">
                    <span className="field__label">Official school email <em>*</em></span>
                    <input
                      type="email"
                      autoComplete="email"
                      value={form.official_email}
                      onChange={(event) => updateField("official_email", event.target.value)}
                      required
                    />
                    {fieldError(submissionError, "official_email") && <span className="field__error">{fieldError(submissionError, "official_email")}</span>}
                  </label>
                  <label className="field">
                    <span className="field__label">Mobile number <em>*</em></span>
                    <input
                      type="tel"
                      autoComplete="tel"
                      placeholder="+91 98765 43210"
                      value={form.mobile_number}
                      onChange={(event) => updateField("mobile_number", event.target.value)}
                      required
                    />
                    {fieldError(submissionError, "mobile_number") && <span className="field__error">{fieldError(submissionError, "mobile_number")}</span>}
                  </label>
                </div>

                {!canSubmitApplication && (
                <div className="row-2">
                  <label className="field">
                    <span className="field__label">Create password <em>*</em></span>
                    <input
                      type="password"
                      autoComplete="new-password"
                      minLength={8}
                      value={form.password}
                      onChange={(event) => updateField("password", event.target.value)}
                      required
                    />
                    {fieldError(submissionError, "password") && <span className="field__error">{fieldError(submissionError, "password")}</span>}
                  </label>
                  <label className="field">
                    <span className="field__label">Confirm password <em>*</em></span>
                    <input
                      type="password"
                      autoComplete="new-password"
                      minLength={8}
                      value={form.password_confirm}
                      onChange={(event) => updateField("password_confirm", event.target.value)}
                      required
                    />
                    {fieldError(submissionError, "password_confirm") && <span className="field__error">{fieldError(submissionError, "password_confirm")}</span>}
                  </label>
                </div>
                )}

                {canSubmitApplication && <div className="row-2">
                  <label className="field">
                    <span className="field__label">Official designation <em>*</em></span>
                    <select
                      value={form.designation}
                      onChange={(event) => updateField("designation", event.target.value)}
                      required
                    >
                      <option value="PRINCIPAL">Principal</option>
                      <option value="DIRECTOR">Director</option>
                      <option value="OWNER">Owner</option>
                      <option value="ADMINISTRATOR">Administrator</option>
                      <option value="REPRESENTATIVE">Authorized Representative</option>
                    </select>
                  </label>
                </div>}

                {canSubmitApplication && <div className="row-2">
                  <label className="field">
                    <span className="field__label">Relationship with the school <em>*</em></span>
                    <input
                      value={form.relationship}
                      onChange={(event) => updateField("relationship", event.target.value)}
                      placeholder="For example, Principal since 2020"
                      required
                    />
                    {fieldError(submissionError, "relationship") && <span className="field__error">{fieldError(submissionError, "relationship")}</span>}
                  </label>
                </div>}

                {canSubmitApplication && <label className="field">
                  <span className="field__label">Additional explanation</span>
                  <textarea
                    rows={4}
                    maxLength={3000}
                    value={form.explanation}
                    onChange={(event) => updateField("explanation", event.target.value)}
                    placeholder="Share any context that will help us verify your authority."
                  />
                </label>}

                {canSubmitApplication && <label className="field">
                  <span className="field__label">Authorization letter <em>*</em></span>
                  <span className="claim-file-input">
                    <FileText size={18} aria-hidden />
                    <input
                      type="file"
                      accept={ACCEPTED_FILE_TYPES}
                      onChange={(event) => chooseFile(event.target.files?.[0] ?? null, "authorization")}
                      required
                    />
                  </span>
                  <small>PDF, JPG, JPEG, or PNG · up to 10 MB · required</small>
                </label>}

                {canSubmitApplication && <label className="field">
                  <span className="field__label">Institutional affiliation proof</span>
                  <span className="claim-file-input">
                    <FileText size={18} aria-hidden />
                    <input
                      type="file"
                      accept={ACCEPTED_FILE_TYPES}
                      onChange={(event) => chooseFile(event.target.files?.[0] ?? null, "affiliation")}
                    />
                  </span>
                  <small>Optional supporting document · PDF, JPG, JPEG, or PNG · up to 10 MB</small>
                </label>}

                <p className="claim-security-note">
                  <ShieldCheck size={17} aria-hidden />
                  {canSubmitApplication
                    ? "Your account email is verified. A Super Admin reviews your application before granting school access."
                    : "This creates a claim-only account, separate from parent registration. Verify your email before submitting a claim application."}
                </p>
                {!canSubmitApplication && <TurnstileWidget onToken={setTurnstileToken} />}
                <button className="primary-button" type="submit" disabled={submitting || loadingSchool}>
                  <ShieldCheck size={16} />
                  {submitting
                    ? canSubmitApplication ? "Submitting claim…" : "Creating account…"
                    : canSubmitApplication ? "Submit claim for review" : "Continue to email verification"}
                </button>
                {!canSubmitApplication && <p className="account-card__hint">
                  Already have a claim account? <Link href={`/login/?next=${encodeURIComponent(`/claim-school/${schoolId}/?step=application`)}`}>Sign in to continue</Link>.
                </p>}
              </form>
              )}
            </>
          )}
        </div>
      </section>
    </main>
  );
}
