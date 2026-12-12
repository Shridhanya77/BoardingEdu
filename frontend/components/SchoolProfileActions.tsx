"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";
import { ArrowLeftRight, ArrowRight, Bookmark, Check, Share2, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { apiErrorMessage, dashboards, schoolClaims, schoolDetailToListItem, type SchoolDetail } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSearchExperience } from "@/lib/search-experience";
import { trackSearchEvent } from "@/lib/search-analytics";
import { cmsColor, cmsText, useWebsiteConfig } from "@/lib/website-config";
import CmsText from "@/components/site/CmsText";
import { useSchoolEnquiry } from "./SchoolEnquiryDialog";

export function SchoolEnquiryButton({
  className,
  children,
}: {
  className: string;
  children: ReactNode;
}) {
  const enquiry = useSchoolEnquiry();

  return (
    <button className={className} type="button" onClick={() => enquiry?.open()}>
      {children}
    </button>
  );
}

export default function SchoolProfileActions({ school }: { school: SchoolDetail }) {
  const router = useRouter();
  const { status, user } = useAuth();
  const { comparedSchools, hydrated, toggleSchool } = useSearchExperience();
  const [message, setMessage] = useState("");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const compared = comparedSchools.some((item) => item.school_id === school.school_id);

  useEffect(() => {
    if (status !== "authenticated" || user?.role !== "PARENT") {
      setSaved(false);
      return;
    }
    let cancelled = false;
    dashboards.shortlistStatus(school.school_id)
      .then((result) => {
        if (!cancelled) setSaved(result.saved);
      })
      .catch(() => {
        if (!cancelled) setSaved(false);
      });
    return () => {
      cancelled = true;
    };
  }, [school.school_id, status, user?.role]);

  async function toggleShortlist() {
    if (status !== "authenticated") {
      const next = `${window.location.pathname}${window.location.search}`;
      router.push(`/login/?next=${encodeURIComponent(next)}`);
      return;
    }
    if (user?.role !== "PARENT") {
      setMessage("Sign in with a parent account to save schools.");
      return;
    }
    setSaving(true);
    try {
      if (saved) {
        await dashboards.removeShortlist(school.school_id);
        setSaved(false);
        setMessage("Removed from your shortlist.");
      } else {
        await dashboards.saveShortlist(school.school_id);
        setSaved(true);
        setMessage("Saved to your parent dashboard.");
      }
    } catch (reason) {
      setMessage(apiErrorMessage(reason));
    } finally {
      setSaving(false);
    }
  }

  function toggleCompare() {
    if (!compared && comparedSchools.length >= 3) {
      setMessage("You can compare up to three schools. Remove one from your comparison first.");
      return;
    }
    toggleSchool(schoolDetailToListItem(school));
    trackSearchEvent("school_compared", { selected: !compared });
    setMessage(compared ? "School removed from comparison." : "School added to comparison.");
  }

  async function shareProfile() {
    const shareData = {
      title: school.school_name,
      text: `Explore ${school.school_name} on BoardingEdu.`,
      url: window.location.href,
    };
    try {
      if (navigator.share) {
        await navigator.share(shareData);
        setMessage("School profile shared.");
      } else {
        await navigator.clipboard.writeText(shareData.url);
        setMessage("School profile link copied.");
      }
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setMessage("Could not share the link. Copy the page URL from your browser.");
    }
  }

  return (
    <>
    <div className="school-detail__extra-actions">
      <button
        className="detail-button"
        type="button"
        onClick={toggleCompare}
        disabled={!hydrated}
        aria-pressed={compared}
      >
        {compared ? <Check size={16} /> : <ArrowLeftRight size={16} />}
        {compared ? "Added to compare" : "Compare"}
      </button>
      <button
        className="detail-button"
        type="button"
        onClick={() => void toggleShortlist()}
        disabled={saving}
        aria-pressed={saved}
      >
        {saved ? <Check size={16} /> : <Bookmark size={16} />}
        {saved ? "Shortlisted" : "Shortlist"}
      </button>
      <button className="detail-button" type="button" onClick={shareProfile}>
        <Share2 size={16} /> Share
      </button>
      {compared && (
        <Link className="detail-button school-detail__compare-link" href="/compare/">
          <ArrowRight size={16} /> View comparison
        </Link>
      )}
      <span className="school-detail__action-status" role="status" aria-live="polite">
        {message}
      </span>
    </div>
    </>
  );
}

export function SchoolClaimPrompt({ school }: { school: SchoolDetail }) {
  const config = useWebsiteConfig();
  const [claimStatus, setClaimStatus] = useState<
    "UNCLAIMED" | "PENDING" | "ADDITIONAL_INFORMATION_REQUIRED" | "VERIFIED" | null
  >(null);
  const [claimAvailabilityLoaded, setClaimAvailabilityLoaded] = useState(false);
  const [claimAvailabilityError, setClaimAvailabilityError] = useState("");

  useEffect(() => {
    let cancelled = false;
    schoolClaims.availability(school.school_id)
      .then(({ claim_status }) => {
        if (cancelled) return;
        setClaimStatus(claim_status);
        setClaimAvailabilityError("");
        setClaimAvailabilityLoaded(true);
      })
      .catch(() => {
        if (cancelled) return;
        setClaimStatus(null);
        setClaimAvailabilityError("Claim options are temporarily unavailable.");
        setClaimAvailabilityLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, [school.school_id]);

  const enabled = cmsText(config, "profile.claim.enabled", "true").toLowerCase() !== "false";
  if (!enabled || !claimAvailabilityLoaded) return null;

  const claimColors = {
    "--school-claim-surface": cmsColor(config, "profile.claim.color.surface", "#F0F8F3"),
    "--school-claim-border": cmsColor(config, "profile.claim.color.border", "#CDE4D5"),
    "--school-claim-heading": cmsColor(config, "profile.claim.color.heading", "#143C2F"),
    "--school-claim-body": cmsColor(config, "profile.claim.color.body", "#4E665D"),
    "--school-claim-icon-bg": cmsColor(config, "profile.claim.color.icon_bg", "#D9F0E2"),
    "--school-claim-icon": cmsColor(config, "profile.claim.color.icon", "#0F6B46"),
    "--school-claim-button": cmsColor(config, "profile.claim.color.button_bg", "#0F5132"),
    "--school-claim-button-text": cmsColor(config, "profile.claim.color.button_text", "#FFFFFF"),
    "--school-claim-button-hover": cmsColor(config, "profile.claim.color.button_hover", "#0B3D27"),
  } as CSSProperties;

  const claimPath = `/claim-school/${encodeURIComponent(school.school_id)}/`;
  const statusHeading = claimStatus === "VERIFIED"
    ? cmsText(config, "profile.claim.verified", "This school has already been claimed by an authorized representative.")
    : cmsText(config, "profile.claim.pending", "Your school's claim application is currently under review. Please contact BoardingEdu for assistance.");

  return (
    <div className="school-claim-prompt-wrap">
      {claimStatus === "UNCLAIMED" && (
        <section className="school-claim-prompt" style={claimColors} aria-labelledby="school-claim-heading">
          <div className="school-claim-prompt__icon" aria-hidden="true">
            <ShieldCheck size={26} strokeWidth={1.8} />
          </div>
          <div className="school-claim-prompt__content">
            <span className="school-claim-prompt__eyebrow">
              <CmsText token="profile.claim.eyebrow" fallback="FOR SCHOOL REPRESENTATIVES" />
            </span>
            <h2 id="school-claim-heading">
              <CmsText
                token="profile.claim.heading"
                fallback="Are you the owner or an authorized representative of this school?"
              />
            </h2>
            <p>
              <CmsText
                token="profile.claim.description"
                fallback="Claim your school's profile on BoardingEdu to manage your institution's information, photographs, admission details, facilities and parent enquiries."
              />
            </p>
            <span className="school-claim-prompt__note">
              <CmsText
                token="profile.claim.note"
                fallback="Free to claim. Ownership is approved by BoardingEdu."
              />
            </span>
          </div>
          <Link className="school-claim-prompt__button" href={claimPath}>
            <CmsText token="profile.claim.button" fallback="Claim Your School" />
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </section>
      )}
      {(claimStatus === "PENDING" || claimStatus === "ADDITIONAL_INFORMATION_REQUIRED") && (
        <section className="school-claim-prompt school-claim-prompt--status" style={claimColors} aria-label="School claim status">
          <div className="school-claim-prompt__icon" aria-hidden="true">
            <ShieldCheck size={24} strokeWidth={1.8} />
          </div>
          <div className="school-claim-prompt__content">
            <span className="school-claim-prompt__eyebrow">
              <CmsText token="profile.claim.eyebrow" fallback="FOR SCHOOL REPRESENTATIVES" />
            </span>
            <h2>{statusHeading}</h2>
          </div>
          <Link className="school-claim-prompt__button" href="/contact/">
            <CmsText token="profile.claim.contact" fallback="Contact BoardingEdu" />
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </section>
      )}
      {claimStatus === "VERIFIED" && (
        <section className="school-claim-prompt school-claim-prompt--status" style={claimColors} aria-label="School claim status">
          <div className="school-claim-prompt__icon" aria-hidden="true">
            <ShieldCheck size={24} strokeWidth={1.8} />
          </div>
          <div className="school-claim-prompt__content">
            <span className="school-claim-prompt__eyebrow">
              <CmsText token="profile.claim.eyebrow" fallback="FOR SCHOOL REPRESENTATIVES" />
            </span>
            <h2>{statusHeading}</h2>
          </div>
          <Link className="school-claim-prompt__button" href="/contact/">
            <CmsText token="profile.claim.contact" fallback="Contact BoardingEdu" />
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </section>
      )}
      {claimAvailabilityError && (
        <section className="school-claim-prompt school-claim-prompt--status" style={claimColors} role="status">
          <div className="school-claim-prompt__icon" aria-hidden="true">
            <ShieldCheck size={24} strokeWidth={1.8} />
          </div>
          <div className="school-claim-prompt__content">
            <span className="school-claim-prompt__eyebrow">
              <CmsText token="profile.claim.eyebrow" fallback="FOR SCHOOL REPRESENTATIVES" />
            </span>
            <h2>
              <CmsText
                token="profile.claim.unavailable"
                fallback="Claim options are temporarily unavailable."
              />
            </h2>
          </div>
          <Link className="school-claim-prompt__button" href="/contact/">
            <CmsText token="profile.claim.contact" fallback="Contact BoardingEdu" />
            <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </section>
      )}
    </div>
  );
}
