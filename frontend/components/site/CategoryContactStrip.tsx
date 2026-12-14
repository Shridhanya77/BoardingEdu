"use client";

import { usePathname } from "next/navigation";
import { Phone } from "lucide-react";
import { useWebsiteConfig } from "@/lib/website-config";
import { useSchoolPageContact } from "./SchoolPageContactContext";

export default function CategoryContactStrip() {
  const pathname = usePathname();
  const config = useWebsiteConfig();
  const { marker } = useSchoolPageContact();
  const categoryKey = marker?.pathname === pathname ? marker.categoryKey : null;
  const excludedPaths = ["/login", "/signup", "/register", "/claim-school"];
  const hidden =
    pathname === "/" ||
    pathname === "" ||
    pathname.startsWith("/dashboard") ||
    excludedPaths.some((path) => pathname === path || pathname.startsWith(`${path}/`)) ||
    categoryKey === null;
  if (hidden || !config?.settings || config.settings.show_contact_strip === false) return null;

  const category = config.categories?.find((item) => item.category_key === categoryKey);
  if (category?.show_contact === false) return null;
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
