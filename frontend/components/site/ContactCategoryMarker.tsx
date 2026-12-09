"use client";

import { useEffect } from "react";

export const CONTACT_CATEGORY_EVENT = "boardingedu:contact-category";

export default function ContactCategoryMarker({ categoryKey }: { categoryKey: string | null }) {
  useEffect(() => {
    window.dispatchEvent(new CustomEvent(CONTACT_CATEGORY_EVENT, { detail: categoryKey }));
    return () => {
      window.dispatchEvent(new CustomEvent(CONTACT_CATEGORY_EVENT, { detail: null }));
    };
  }, [categoryKey]);
  return null;
}
