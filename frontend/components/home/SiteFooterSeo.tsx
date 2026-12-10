"use client";

import { useEffect, useMemo, useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ChevronDown, Phone, Mail, MapPin } from "lucide-react";
import CallbackRequestModal from "@/components/contact/CallbackRequestModal";
import type {
  BoardListItem,
  CityListItem,
  CountryListItem,
  LocationListItem,
  StateListItem,
} from "@/lib/api";
import { toSeoSlug, type HomeSchoolCategory } from "@/lib/seo-slugs";
import { boardListingPath, placeListingPath, schoolDirectoryPath } from "@/lib/school-urls";
import { SITE_EMAIL, SITE_PHONE, SITE_PHONE_DISPLAY } from "@/lib/site";
import { useListingSlugConfig } from "@/lib/listing-slug-context";
import { useWebsiteConfig } from "@/lib/website-config";

type Props = {
  cities?: CityListItem[];
  states?: StateListItem[];
  boards?: BoardListItem[];
  countries?: CountryListItem[];
  locations?: LocationListItem[];
  dataError?: string | null;
  showCallbackDock?: boolean;
};

type Category = {
  key: "day-school" | "boarding-school" | "day-boarding-school";
  label: string;
  category: HomeSchoolCategory | "day-boarding-school";
  accent: string;
};

const CATEGORIES: Category[] = [
  { key: "day-school", label: "Day Schools", category: "day-school", accent: "#17456b" },
  { key: "boarding-school", label: "Boarding Schools", category: "residential-school", accent: "#e8650f" },
  { key: "day-boarding-school", label: "Day Boarding Schools", category: "day-boarding-school", accent: "#2e7d32" },
];

const TOP_CITY_LIMIT = 8;

type StateGroup = {
  countrySlug: string;
  stateSlug: string;
  name: string;
  cities: CityListItem[];
};

function uniqueBy<T>(items: T[], keyOf: (item: T) => string): T[] {
  const seen = new Set<string>();
  const output: T[] = [];
  for (const item of items) {
    const key = keyOf(item);
    if (seen.has(key)) continue;
    seen.add(key);
    output.push(item);
  }
  return output;
}

function categoryHref(
  cat: Category,
  pathParts: { countrySlug: string; stateSlug?: string | null; citySlug?: string | null },
  listingSlugs: Parameters<typeof placeListingPath>[1],
): string {
  return placeListingPath({
    countrySlug: pathParts.countrySlug,
    stateSlug: pathParts.stateSlug,
    citySlug: pathParts.citySlug,
    category: cat.category,
  }, listingSlugs);
}

export default function SiteFooterSeo({
  cities = [],
  states = [],
  boards = [],
  countries = [],
  dataError,
  showCallbackDock = true,
}: Props) {
  const [callbackOpen, setCallbackOpen] = useState(false);
  const [openPanels, setOpenPanels] = useState<Record<string, boolean>>({});
  const [openStates, setOpenStates] = useState<Record<string, boolean>>({});
  const websiteConfig = useWebsiteConfig();
  const listingSlugs = useListingSlugConfig();

  useEffect(() => {
    if (!showCallbackDock) setCallbackOpen(false);
  }, [showCallbackDock]);

  const togglePanel = (key: string) =>
    setOpenPanels((prev) => ({ ...prev, [key]: !prev[key] }));
  const toggleState = (key: string) =>
    setOpenStates((prev) => ({ ...prev, [key]: !prev[key] }));

  const uniqueCities = useMemo(() => uniqueBy(cities, (city) => city.city_id), [cities]);

  // Group cities by state, sorted by total schools desc
  const stateGroups = useMemo<StateGroup[]>(() => {
    const map = new Map<string, StateGroup>();
    const stateById = new Map(states.map((state) => [state.state_id, state]));
    const countryById = new Map(countries.map((country) => [country.country_id, country]));
    for (const city of uniqueCities) {
      if ((city.schools_count ?? 0) <= 0) continue;
      const state = stateById.get(city.state_id);
      if (!state) continue;
      const countrySlug =
        countryById.get(state.country_id)?.slug ?? toSeoSlug(state.country_name);
      const stateSlug = state.slug;
      const key = `${countrySlug}/${state.state_id}`;
      const group = map.get(key) ?? {
        countrySlug,
        stateSlug,
        name: state.state_name,
        cities: [],
      };
      group.cities.push(city);
      map.set(key, group);
    }
    return [...map.values()]
      .sort((a, b) => {
        const aTotal = a.cities.reduce((s, c) => s + (c.schools_count ?? 0), 0);
        const bTotal = b.cities.reduce((s, c) => s + (c.schools_count ?? 0), 0);
        return bTotal - aTotal || a.name.localeCompare(b.name);
      })
      .map((g) => ({
        ...g,
        cities: [...g.cities].sort(
          (a, b) => (b.schools_count ?? 0) - (a.schools_count ?? 0) || a.city_name.localeCompare(b.city_name),
        ),
      }));
  }, [countries, states, uniqueCities]);

  const popularCities = useMemo(
    () =>
      uniqueCities
        .filter((c) => (c.schools_count ?? 0) > 0)
        .sort((a, b) => (b.schools_count ?? 0) - (a.schools_count ?? 0))
        .slice(0, 12),
    [uniqueCities],
  );

  const topBoards = useMemo(
    () =>
      uniqueBy(boards, (board) => board.board_id)
        .filter((board) => board.status)
        .sort((left, right) => left.board_name.localeCompare(right.board_name)),
    [boards],
  );

  const brandName =
    typeof websiteConfig?.branding.brand_name === "string"
      ? websiteConfig.branding.brand_name
      : "BoardingEdu";
  const footerLogo =
    (typeof websiteConfig?.branding.footer_logo === "string" && websiteConfig.branding.footer_logo) ||
    (typeof websiteConfig?.branding.main_logo === "string" && websiteConfig.branding.main_logo) ||
    "/BoardingEdu_LOGO.jpeg";
  const footerDescription =
    typeof websiteConfig?.footer.company_description === "string"
      ? websiteConfig.footer.company_description
      : "Connecting Parents & Schools Across India";
  const copyrightText =
    typeof websiteConfig?.footer.copyright_text === "string"
      ? websiteConfig.footer.copyright_text
      : "© 2026 BoardingEdu Technologies Pvt. Ltd. · All rights reserved.";
  const footerPhone =
    typeof websiteConfig?.footer.phone === "string" && websiteConfig.footer.phone
      ? websiteConfig.footer.phone
      : SITE_PHONE;
  const footerEmail =
    typeof websiteConfig?.footer.email === "string" && websiteConfig.footer.email
      ? websiteConfig.footer.email
      : SITE_EMAIL;
  const footerAddress =
    typeof websiteConfig?.footer.address === "string" && websiteConfig.footer.address
      ? websiteConfig.footer.address
      : "India";
  const footerMenuLinks = websiteConfig?.footer_menu?.enabled
    ? websiteConfig.footer_menu.items
        .filter((item) => item.enabled)
        .sort((left, right) => left.sort_order - right.sort_order)
    : [];

  const renderStateCityPanel = (cat: Category) => (
    <div className="footer-accordion__sub">
      <div className="footer-state-list">
        {stateGroups.map((state) => {
          const stateKey = `${cat.key}-${state.stateSlug}`;
          const stateOpen = openStates[stateKey];
          return (
            <div key={stateKey} className="footer-state-item">
              <div className="footer-state-heading">
                <Link
                  className="footer-state-link"
                  aria-label={`Schools in ${state.name}: ${cat.label}`}
                  href={categoryHref(
                    cat,
                    { countrySlug: state.countrySlug, stateSlug: state.stateSlug },
                    listingSlugs,
                  )}
                >
                  {state.name}
                </Link>
                <button
                  type="button"
                  className="footer-state-toggle"
                  onClick={() => toggleState(stateKey)}
                  aria-label={`${stateOpen ? "Hide" : "Show"} cities in ${state.name}`}
                  aria-expanded={stateOpen}
                >
                  <ChevronDown size={14} className={`footer-chevron ${stateOpen ? "is-open" : ""}`} />
                </button>
              </div>
              {stateOpen && (
                <ul className="footer-city-list">
                  {state.cities.slice(0, TOP_CITY_LIMIT).map((city) => (
                    <li key={city.city_id}>
                      <Link
                        href={categoryHref(
                          cat,
                          {
                            countrySlug: state.countrySlug,
                            stateSlug: state.stateSlug,
                            citySlug: city.slug,
                          },
                          listingSlugs,
                        )}
                      >
                        {city.city_name}
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );

  const panels = [
    ...CATEGORIES.map((cat) => ({
      key: cat.key,
      title: cat.label,
      accent: cat.accent,
      content: renderStateCityPanel(cat),
    })),
    {
      key: "boards",
      title: "Browse by Board",
      accent: "#17456b",
      content: (
        <div className="footer-accordion__sub">
          <ul className="footer-flat-list footer-flat-list--boards">
            {topBoards.map((board) => (
              <li key={board.board_id}>
                <Link href={boardListingPath(board.slug, null, listingSlugs)}>{board.board_name}</Link>
              </li>
            ))}
          </ul>
        </div>
      ),
    },
    {
      key: "popular-cities",
      title: "Popular Cities",
      accent: "#e8650f",
      content: (
        <div className="footer-accordion__sub">
          <ul className="footer-flat-list">
            {popularCities.map((city) => (
              <li key={city.city_id}>
                <Link
                  href={placeListingPath({
                    countrySlug: city.country_slug ?? city.country_name,
                    stateSlug: city.state_slug ?? city.state_name,
                    citySlug: city.slug,
                  }, listingSlugs)}
                >
                  {city.city_name}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ),
    },
    {
      key: "about",
      title: "About & Resources",
      accent: "#17456b",
      content: (
        <div className="footer-accordion__sub">
          <ul className="footer-flat-list">
            {(footerMenuLinks.length
              ? footerMenuLinks.map((item) => ({ href: item.url, label: item.label, external: item.external, openInNewTab: item.open_in_new_tab }))
              : [
                  { href: "/about/", label: "About Us", external: false, openInNewTab: false },
                  { href: "/contact/", label: "Contact Us", external: false, openInNewTab: false },
                  { href: "/counselling/", label: "Counselling", external: false, openInNewTab: false },
                  { href: "/reviews/", label: "Reviews", external: false, openInNewTab: false },
                  { href: "/compare/", label: "Compare Schools", external: false, openInNewTab: false },
                  { href: schoolDirectoryPath(undefined, listingSlugs), label: "All Schools", external: false, openInNewTab: false },
                  { href: "/privacy/", label: "Privacy Policy", external: false, openInNewTab: false },
                  { href: "/terms/", label: "Terms of Use", external: false, openInNewTab: false },
                ]
            ).map((item) => (
              <li key={`${item.href}-${item.label}`}>
                <Link href={item.href} target={item.openInNewTab ? "_blank" : undefined} rel={item.external || item.openInNewTab ? "noopener noreferrer" : undefined}>
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ),
    },
  ];

  return (
    <footer className="seo-footer seo-footer--directory" id="sitemap">
      {dataError && <p className="seo-footer__error" role="status">{dataError}</p>}

      {/* Brand strip */}
      <div className="footer-brand-strip">
        <div className="footer-brand-strip__inner">
          <div className="footer-brand">
            <Image
              src={footerLogo}
              alt={brandName}
              className="footer-brand__logo"
              width={120}
              height={40}
              style={{ width: "120px", height: "auto" }}
            />
            <p className="footer-brand__tagline cms-safe-copy">
              {footerDescription}
            </p>
            {websiteConfig?.social_links?.length ? (
              <div className="cms-social-links">
                {websiteConfig.social_links
                  .slice()
                  .sort((left, right) => left.display_order - right.display_order)
                  .map((link) => (
                    <a
                      key={link.profile_id}
                      href={link.url}
                      target={link.open_in_new_tab ? "_blank" : undefined}
                      rel={link.open_in_new_tab ? "noopener noreferrer" : undefined}
                    >
                      {link.platform}
                    </a>
                  ))}
              </div>
            ) : null}
          </div>
          <div className="footer-contact">
            <a href={`tel:${footerPhone}`} className="footer-contact__item">
              <Phone size={16} />
              <span>{footerPhone}</span>
            </a>
            <a href={`mailto:${footerEmail}`} className="footer-contact__item">
              <Mail size={16} />
              <span>{footerEmail}</span>
            </a>
            <div className="footer-contact__item">
              <MapPin size={16} />
              <span>{footerAddress}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Accordion directory */}
      <nav className="footer-directory" aria-label="School directory and popular searches">
        <div className="footer-directory__grid">
          {panels.map((panel) => {
            const isOpen = openPanels[panel.key];
            return (
              <section key={panel.key} className="footer-accordion">
                <button
                  type="button"
                  className="footer-accordion__toggle"
                  onClick={() => togglePanel(panel.key)}
                  aria-expanded={isOpen}
                  style={{ borderColor: panel.accent }}
                >
                  <span className="footer-accordion__title">{panel.title}</span>
                  <ChevronDown
                    size={18}
                    className={`footer-accordion__chevron ${isOpen ? "is-open" : ""}`}
                    style={{ color: panel.accent }}
                  />
                </button>
                {isOpen && panel.content}
              </section>
            );
          })}
        </div>
      </nav>

      {/* Legal */}
      <div className="seo-footer__legal">
        <p>{copyrightText}</p>
        <nav aria-label="Legal">
          <Link href="/blogs/">Blogs</Link>
          <Link href="/privacy/">Privacy</Link>
          <Link href="/terms/">Terms</Link>
          <Link href="/about/">About</Link>
          <Link href="/contact/">Contact</Link>
        </nav>
      </div>

      {showCallbackDock && (
        <>
          <div className="callback-dock">
            <a className="callback-dock__phone" href={`tel:${SITE_PHONE}`} aria-label={`Call BoardingEdu at ${SITE_PHONE_DISPLAY}`}>
              <Phone size={18} />
            </a>
            <button type="button" className="callback-dock__action" onClick={() => setCallbackOpen(true)}>
              Request a Callback
            </button>
          </div>
          <CallbackRequestModal isOpen={callbackOpen} onClose={() => setCallbackOpen(false)} />
        </>
      )}
    </footer>
  );
}
