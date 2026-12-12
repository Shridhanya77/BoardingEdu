"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, LogIn, UserRound, Lock } from "lucide-react";
import { ApiError, apiErrorMessage } from "@/lib/api";
import { dashboardPathForRole, useAuth } from "@/lib/auth";
import { safeReturnPath } from "@/lib/safe-return-path";
import TurnstileWidget from "@/components/TurnstileWidget";
import { cmsStyleVariables, cmsText, useWebsiteConfig } from "@/lib/website-config";

export default function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const redirectTo = safeReturnPath(params.get("next"));
  const isSchoolClaimFlow =
    redirectTo.startsWith("/claim-school/") ||
    redirectTo.startsWith("/dashboard/school-claims");
  const claimApplicationPath = redirectTo.startsWith("/claim-school/")
    ? redirectTo
    : "/schools/";
  const signupHref = redirectTo
    ? `/signup/?next=${encodeURIComponent(redirectTo)}`
    : "/signup";

  const websiteConfig = useWebsiteConfig();
  const authText = (key: string, fallback: string) => cmsText(websiteConfig, key, fallback);
  const { login, logout, error, clearError, status } = useAuth();

  const [accountType, setAccountType] = useState<"parent" | "claimant" | "school" | "admin">(
    isSchoolClaimFlow ? "claimant" : "parent",
  );
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    clearError?.();
    setFormError(null);
    if (!username.trim() || !password) {
      setFormError("Please enter your email or username and password.");
      return;
    }
    setSubmitting(true);
    try {
      const me = await login(username.trim(), password, turnstileToken);
      if ("otp_required" in me) {
        const email = me.email || (username.includes("@") ? username.trim() : "");
        const nextParam = redirectTo ? `&next=${encodeURIComponent(redirectTo)}` : "";
        router.push(`/verify-otp/?purpose=${me.purpose}&email=${encodeURIComponent(email)}${nextParam}`);
        return;
      }
      const roleMatches = accountType === "parent"
        ? me.role === "PARENT"
        : accountType === "claimant"
          ? me.role === "SCHOOL_CLAIMANT"
        : accountType === "school"
          ? me.role === "SCHOOL_ADMIN"
          : me.role === "STAFF_ADMIN" || me.role === "SUPER_ADMIN";
      if (!roleMatches) {
        await logout();
        setFormError(
          accountType === "parent"
            ? "This account is not a parent account. Choose School admin or Staff / platform admin."
            : accountType === "claimant"
              ? "This account is not a school claim applicant account. Choose the account type you registered with."
            : accountType === "school"
              ? "This account is not a school-admin account. Choose Parent or Staff / platform admin."
              : "This account is not a staff or platform-admin account. Choose Parent or School admin.",
        );
        return;
      }
      // Each role lands on its own dashboard unless a specific page was requested.
      router.push(redirectTo || dashboardPathForRole(me.role));
    } catch (err) {
      if (err instanceof ApiError) {
        const message = apiErrorMessage(err);
        setFormError(
          err.status === 401 && /invalid|no active account/i.test(message)
            ? "Email/username or password is incorrect. Please try again."
            : message,
        );
      } else {
        setFormError("Login failed. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  const busy = submitting || status === "loading";
  const finalError = formError ?? error ?? null;
  const resetPasswordHref = username.trim().includes("@")
    ? `/reset-password/?email=${encodeURIComponent(username.trim())}`
    : "/reset-password";

  return (
    <main className="account-page" style={cmsStyleVariables(websiteConfig) as React.CSSProperties}>
      <Link className="account-page__back" href="/">
        <ArrowLeft size={16} /> {authText("auth.login.back", "Back to BoardingEdu")}
      </Link>

      <section className="account-card">
        <aside className="account-card__intro">
          <span className="section-eyebrow">{authText("auth.login.eyebrow", "BOARDINGEDU LOGIN")}</span>
          <h1>{authText("auth.login.heading", "Welcome back.")}</h1>
          <p>{authText("auth.login.intro", "Sign in to continue your school journey. Choose the account type you registered with.")}</p>
        </aside>
        <div className="account-card__content">
          {params.get("registered") && (
            <div className="account-status__success" role="status">
              {params.get("registered") === "school"
                ? "School registration complete. Sign in now; school features will be available after the school is reviewed."
                : "Registration complete. You can now sign in."}
            </div>
          )}
          <div className="account-role-choice" role="group" aria-label="Choose account type">
            {([
              ...(isSchoolClaimFlow
                ? [["claimant", "School claim applicant", "Track an existing school claim"] as const]
                : []),
              ["parent", "Parent", "Find and compare schools"],
              ["school", "School admin", "Manage your school profile"],
              ["admin", "Staff / platform admin", "Manage BoardingEdu"],
            ] as const).map(([value, label, description]) => (
              <button
                key={value}
                type="button"
                className={accountType === value ? "is-active" : ""}
                aria-pressed={accountType === value}
                onClick={() => {
                  setAccountType(value);
                  setFormError(null);
                }}
              >
                <strong>{label}</strong>
                <span>{description}</span>
              </button>
            ))}
          </div>

          <form className="account-form" onSubmit={onSubmit} noValidate>
            {finalError && (
              <div className="form-error" role="alert">{finalError}</div>
            )}
            <label className="field">
              <span className="field__label">{authText("auth.login.email_label", "Email or username")}</span>
              <span className="field__wrap">
                <UserRound size={18} className="field__icon" aria-hidden />
                <input
                  type="text"
                  autoComplete="username"
                  autoFocus
                  placeholder="you@example.com or your_username"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  disabled={busy}
                  required
                />
              </span>
            </label>

            <TurnstileWidget onToken={setTurnstileToken} />

            <label className="field">
              <span className="field__label">{authText("auth.login.password_label", "Password")}</span>
              <span className="field__wrap">
                <Lock size={18} className="field__icon" aria-hidden />
                <input
                  type="password"
                  autoComplete="current-password"
                  placeholder="8+ characters"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={busy}
                  required
                />
              </span>
            </label>

            <button
              type="submit"
              className="primary-button"
              disabled={busy}
            >
              <LogIn size={16} />
              {busy ? "Signing you in…" : authText("auth.login.submit", "Sign in")}
            </button>

            {(accountType === "parent" || accountType === "claimant") && (
              <p className="account-card__hint">
                <Link href={resetPasswordHref}>Forgot your password?</Link>
              </p>
            )}
            <p className="account-card__hint">
              {isSchoolClaimFlow
                ? <>New to school claims? <Link href={claimApplicationPath}>Create a dedicated school claim account</Link>. This does not create a school listing.</>
                : accountType === "parent"
                  ? <>New to BoardingEdu? <Link href={signupHref}>Create a parent account</Link>.</>
                : accountType === "school"
                  ? <>New school admin? <Link href="/signup/school">Register your school</Link>.</>
                  : "Staff and platform-admin accounts are created by the BoardingEdu team."}
            </p>
          </form>
        </div>
      </section>
    </main>
  );
}
