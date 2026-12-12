"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ArrowLeft, FileText, ShieldCheck } from "lucide-react";
import { ApiError, apiErrorMessage, schoolClaims, schools, type SchoolDetail } from "@/lib/api";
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
  const { status, user } = useAuth();
  const [school, setSchool] = useState<SchoolDetail | null>(null);
  const [loadingSchool, setLoadingSchool] = useState(true);
  const [pageError, setPageError] = useState("");
  const [formError, setFormError] = useState("");
  const [submissionError, setSubmissionError] = useState<unknown>(null);
  const [submitting, setSubmitting] = useState(false);
  const [authorizationFile, setAuthorizationFile] = useState<File | null>(null);
  const [affiliationFile, setAffiliationFile] = useState<File | null>(null);
  const [form, setForm] = useState({
    applicant_name: "",
    designation: "PRINCIPAL",
    official_email: "",
    mobile_number: "",
    relationship: "",
    explanation: "",
  });

  const returnPath = `/claim-school/${encodeURIComponent(schoolId)}/`;

  useEffect(() => {
    if (status === "guest") {
      router.replace(`/login/?next=${encodeURIComponent(returnPath)}`);
    }
  }, [returnPath, router, status]);

  useEffect(() => {
    if (!user) return;
    setForm((current) => ({
      ...current,
      applicant_name:
        current.applicant_name ||
        [user.first_name, user.last_name].filter(Boolean).join(" "),
      official_email: current.official_email || user.email,
      mobile_number: current.mobile_number || user.phone,
    }));
  }, [user]);

  useEffect(() => {
    let active = true;
    setLoadingSchool(true);
    schools.retrieve(schoolId)
      .then((result) => {
        if (active) {
          setSchool(result);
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
    if (!authorizationFile) {
      setFormError("Upload an authorization letter to continue.");
      return;
    }
    if (form.applicant_name.trim().split(/\s+/).length < 2) {
      setFormError("Enter your full name.");
      return;
    }
    if (status !== "authenticated" || !user) {
      router.push(`/login/?next=${encodeURIComponent(returnPath)}`);
      return;
    }
    const payload = new FormData();
    Object.entries(form).forEach(([key, value]) => payload.append(key, value));
    payload.append("authorization_document", authorizationFile);
    if (affiliationFile) payload.append("affiliation_document", affiliationFile);

    setSubmitting(true);
    try {
      const claim = await schoolClaims.create(schoolId, payload);
      router.push(`/dashboard/school-claims/?submitted=${encodeURIComponent(claim.claim_id)}`);
    } catch (reason) {
      setSubmissionError(reason);
      setFormError(apiErrorMessage(reason));
    } finally {
      setSubmitting(false);
    }
  }

  if (status === "idle" || status === "loading" || status === "guest") {
    return <main className="account-page"><p className="account-loading">Preparing your claim application…</p></main>;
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
          <p>Provide your details and evidence of authorization. A BoardingEdu Super Admin reviews every claim before school access is granted.</p>
        </aside>
        <div className="account-card__content">
          {loadingSchool && <p className="dash-state">Loading school details…</p>}
          {pageError && <p className="form-error" role="alert">{pageError}</p>}
          {school && (
            <>
              <div className="claim-school-summary">
                <span>School listing</span>
                <strong>{school.school_name}</strong>
                <small>{school.school_types_detail.map((type) => type.type_name).join(" · ") || "School"}</small>
              </div>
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

                <div className="row-2">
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
                </div>

                <div className="row-2">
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
                </div>

                <label className="field">
                  <span className="field__label">Additional explanation</span>
                  <textarea
                    rows={4}
                    maxLength={3000}
                    value={form.explanation}
                    onChange={(event) => updateField("explanation", event.target.value)}
                    placeholder="Share any context that will help us verify your authority."
                  />
                </label>

                <label className="field">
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
                </label>

                <label className="field">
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
                </label>

                <p className="claim-security-note">
                  <ShieldCheck size={17} aria-hidden />
                  Email verification confirms access to the address only. It does not grant ownership; approval is made by a Super Admin after document review.
                </p>
                <button className="primary-button" type="submit" disabled={submitting || loadingSchool}>
                  <ShieldCheck size={16} />
                  {submitting ? "Submitting claim…" : "Submit claim for review"}
                </button>
                <p className="account-card__hint">
                  You can track verification and review status from your <Link href="/dashboard/school-claims/">claim requests</Link>.
                </p>
              </form>
            </>
          )}
        </div>
      </section>
    </main>
  );
}
