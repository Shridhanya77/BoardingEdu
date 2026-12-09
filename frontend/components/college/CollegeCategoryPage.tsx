"use client";

import Link from "next/link";
import { ArrowLeft, GraduationCap, Phone } from "lucide-react";
import EmptyState from "@/components/ui/EmptyState";
import {
  cmsColor,
  cmsStyleVariables,
  cmsText,
  useWebsiteConfig,
  websiteCategory,
} from "@/lib/website-config";

const CATEGORY_KEYS: Record<string, string> = {
  engineering: "ENGINEERING_COLLEGES",
  management: "MANAGEMENT_COLLEGES",
};

export default function CollegeCategoryPage({ categorySlug }: { categorySlug: string }) {
  const config = useWebsiteConfig();
  const categoryKey = CATEGORY_KEYS[categorySlug];
  const category = categoryKey ? websiteCategory(config, categoryKey) : null;
  const tokenPrefix = categorySlug === "engineering" ? "college.engineering" : "college.management";
  const collegeText = (suffix: string, fallback: string) =>
    cmsText(config, `${tokenPrefix}.${suffix}`, fallback);
  const sharedText = (key: string, fallback: string) => cmsText(config, key, fallback);

  const styleVars = {
    ...cmsStyleVariables(config),
    "--college-hero-bg": cmsColor(config, "style.college.hero.bg", "#12243a"),
    "--college-card-bg": cmsColor(config, "style.college.card.bg", "#ffffff"),
  } as React.CSSProperties;

  const heading =
    category?.heading?.trim()
    || collegeText("heading", categorySlug === "engineering" ? "Engineering colleges" : "Management colleges");
  const description =
    category?.description?.trim()
    || collegeText(
      "description",
      categorySlug === "engineering"
        ? "Explore engineering colleges across India."
        : "Explore management and business colleges.",
    );

  return (
    <main className="college-listing-page" style={styleVars}>
      <Link className="school-detail__back" href="/">
        <ArrowLeft size={15} /> {sharedText("auth.login.back", "Back to BoardingEdu")}
      </Link>
      <header className="college-listing-page__hero">
        <span className="section-eyebrow">
          {category?.display_name?.toUpperCase() || "COLLEGES"}
        </span>
        <h1>{heading}</h1>
        <p>{description}</p>
        {category?.show_contact && (category.tel_url || category.whatsapp_url) && (
          <div className="college-listing-page__contact">
            {category.tel_url && (
              <a href={category.tel_url}>
                <Phone size={16} aria-hidden /> {category.contact_phone}
              </a>
            )}
          </div>
        )}
      </header>
      <section className="college-listing-page__results" aria-labelledby="college-results-heading">
        <h2 id="college-results-heading" className="sr-only">{heading}</h2>
        <EmptyState
          icon={GraduationCap}
          title={sharedText("college.empty.title", "College listings are being added")}
          description={sharedText(
            "college.empty.description",
            "Check back soon or contact our team for counselling on college options.",
          )}
        />
        {category?.cta_url && (
          <p className="college-listing-page__cta">
            <Link className="primary-button" href={category.cta_url || "/counselling/"}>
              {category.cta_text || "Get counselling"}
            </Link>
          </p>
        )}
      </section>
    </main>
  );
}