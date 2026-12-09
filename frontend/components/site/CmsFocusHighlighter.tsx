"use client";

import { useEffect } from "react";
import { useSearchParams } from "next/navigation";

/**
 * When Django admin opens deployed preview with ?cms_focus= or ?cms_category=,
 * scroll to the matching element and outline it briefly.
 */
export default function CmsFocusHighlighter() {
  const searchParams = useSearchParams();

  useEffect(() => {
    const focusKey = searchParams.get("cms_focus");
    const categoryKey = searchParams.get("cms_category");
    const categoryField = searchParams.get("cms_category_field") || "contact_call_label";
    const section = searchParams.get("cms_section");

    let target: Element | null = null;
    if (focusKey) {
      target = document.querySelector(`[data-cms-key="${CSS.escape(focusKey)}"]`);
    } else if (categoryKey) {
      target = document.querySelector(
        `[data-cms-category="${CSS.escape(categoryKey)}"][data-cms-category-field="${CSS.escape(categoryField)}"]`,
      );
    } else if (section) {
      target = document.querySelector(`[data-cms-section="${CSS.escape(section)}"]`);
    }
    if (!target) return;

    target.scrollIntoView({ behavior: "smooth", block: "center" });
    target.classList.add("cms-focus-highlight");
    const timer = window.setTimeout(() => {
      target?.classList.remove("cms-focus-highlight");
    }, 12000);
    return () => window.clearTimeout(timer);
  }, [searchParams]);

  return null;
}