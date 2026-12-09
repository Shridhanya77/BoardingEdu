"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Phone } from "lucide-react";
import { CONTACT_CATEGORY_EVENT } from "@/components/site/ContactCategoryMarker";
import { useWebsiteConfig } from "@/lib/website-config";

export default function CategoryContactStrip() {
  const pathname = usePathname();
  const config = useWebsiteConfig();
  const [categoryKey, setCategoryKey] = useState<string | null>(null);

  useEffect(() => {
    function onCategory(event: Event) {
      const detail = (event as CustomEvent<string | null>).detail;
      setCategoryKey(detail || null);
    }
    window.addEventListener(CONTACT_CATEGORY_EVENT, onCategory);
    return () => window.removeEventListener(CONTACT_CATEGORY_EVENT, onCategory);
  }, []);

  const hidden =
    pathname.startsWith("/dashboard") || pathname === "/" || pathname === "";
  if (hidden || !config?.settings || config.settings.show_contact_strip === false) return null;

  const category = config.categories?.find((item) => item.category_key === categoryKey && item.show_contact);
  const phone = category?.contact_phone || String(config.settings.support_phone || config.footer?.phone || "");
  if (!phone) return null;
  const digits = phone.replace(/\D/g, "");
  const telNumber = digits.length === 10 ? `+91${digits}` : `+${digits}`;
  const tel = category?.tel_url || `tel:${telNumber}`;
  const callLabel = (category?.contact_call_label || "").trim() || "Call for Admission";
  return (
    <aside
      className="category-contact-strip"
      aria-label={callLabel}
      data-cms-category={categoryKey ?? undefined}
      data-cms-category-field="contact_call_label"
    >
      <a href={tel} aria-label={`${callLabel} at ${phone}`}>
        <Phone size={22} aria-hidden="true" />
        <span>
          {callLabel}
          {": "}
          {phone}
        </span>
      </a>
    </aside>
  );
}
