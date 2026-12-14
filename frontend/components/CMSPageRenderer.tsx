"use client";

import { type ReactNode } from "react";
import Link from "next/link";
import Image from "next/image";
import { ArrowRight } from "lucide-react";
import { useWebsitePage } from "@/lib/website-config";
import CallbackRequestForm from "@/components/contact/CallbackRequestForm";

function text(value: unknown, fallback = "") {
  return typeof value === "string" ? value : fallback;
}

export default function CMSPageRenderer({
  slug,
  fallback,
}: {
  slug: string;
  fallback: ReactNode;
}) {
  const page = useWebsitePage(slug);

  if (!page) return <>{fallback}</>;

  const sections = page.sections
    .filter((section) => section.enabled && section.status === "PUBLISHED")
    .sort((left, right) => left.sort_order - right.sort_order)
    .map((section) => ({
      ...section,
      title: (section as { effective_title?: string }).effective_title || section.title,
      subtitle: (section as { effective_subtitle?: string }).effective_subtitle || section.subtitle,
      content: (section as { effective_content?: Record<string, unknown> }).effective_content || section.content,
      background_color:
        (section as { effective_background_color?: string }).effective_background_color || section.background_color,
    }));

  if (!sections.length) {
    if (fallback) return <>{fallback}</>;
    return (
      <main className="info-page">
        <section className="info-page__content">
          <h1>{page.title}</h1>
          {page.description && <p>{page.description}</p>}
        </section>
      </main>
    );
  }

  return (
    <div className="info-page cms-page-sections">
      {sections.map((section) => {
        const content = section.content || {};
        const style = {
          ...(section.background_color ? { backgroundColor: section.background_color } : {}),
          ...(section.section_type !== "IMAGE" && section.background_image_url
            ? {
                backgroundImage: `url("${section.background_image_url}")`,
                backgroundPosition: "center",
                backgroundSize: "cover",
              }
            : {}),
        };

        if (section.section_type === "HERO") {
          const buttonUrl = text(content.button_url, "/india/");
          const buttonLabel = text(content.button_label, "Explore schools");
          return (
            <section className="info-page__hero" style={style} key={section.section_id}>
              {text(content.eyebrow) && (
                <span className="info-page__eyebrow">{text(content.eyebrow)}</span>
              )}
              <h1>{section.title}</h1>
              {section.subtitle && <p>{section.subtitle}</p>}
              {text(content.description) && <p>{text(content.description)}</p>}
              {text(content.button_url) && (
                <Link className="info-page__primary-link" href={buttonUrl}>
                  {buttonLabel} <ArrowRight size={17} aria-hidden="true" />
                </Link>
              )}
            </section>
          );
        }

        if (section.section_type === "CTA") {
          const buttonUrl = text(content.button_url, "/contact/");
          return (
            <section className="info-page__cta" style={style} key={section.section_id}>
              <div>
                <span className="info-page__eyebrow">{text(content.eyebrow, "NEED A HAND?")}</span>
                <h2>{section.title}</h2>
                {section.subtitle && <p>{section.subtitle}</p>}
                {text(content.description) && <p>{text(content.description)}</p>}
              </div>
              {text(content.button_url) && (
                <Link className="info-page__secondary-link" href={buttonUrl}>
                  {text(content.button_label, "Contact us")} <ArrowRight size={17} aria-hidden="true" />
                </Link>
              )}
            </section>
          );
        }

        if (section.section_type === "FAQ") {
          const items = Array.isArray(content.items) ? content.items : [];
          return (
            <section className="info-page__content" style={style} key={section.section_id}>
              <h2>{section.title}</h2>
              {section.subtitle && <p>{section.subtitle}</p>}
              {items.map((item, index) => {
                const faq = item && typeof item === "object" ? item as Record<string, unknown> : {};
                return (
                  <article key={index}>
                    <h3>{text(faq.question)}</h3>
                    <p>{text(faq.answer)}</p>
                  </article>
                );
              })}
            </section>
          );
        }

        if (section.section_type === "CONTACT") {
          return (
            <section className="contact-page__callback" style={style} key={section.section_id}>
              <div className="contact-page__callback-intro">
                <h2>{section.title}</h2>
                {section.subtitle && <p>{section.subtitle}</p>}
                {text(content.callback_description) && <p>{text(content.callback_description)}</p>}
              </div>
              <CallbackRequestForm titleId={`contact-callback-title-${section.section_id}`} />
            </section>
          );
        }

        if (section.section_type === "IMAGE") {
          return (
            <figure className="info-page__content cms-page-section-image" style={style} key={section.section_id}>
              {section.background_image_url ? (
                <Image
                  src={section.background_image_url}
                  alt={section.background_image_alt || section.title}
                  width={1600}
                  height={900}
                  unoptimized
                />
              ) : null}
              {section.title && <figcaption>{section.title}</figcaption>}
            </figure>
          );
        }

        return (
          <section className="info-page__content" style={style} key={section.section_id}>
            {section.title && <h2>{section.title}</h2>}
            {section.subtitle && <p>{section.subtitle}</p>}
            {text(content.body) && <p>{text(content.body)}</p>}
          </section>
        );
      })}
    </div>
  );
}
