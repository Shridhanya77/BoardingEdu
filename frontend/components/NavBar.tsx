"use client";
import Link from "next/link";
import Image from "next/image";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import type { MouseEvent as ReactMouseEvent } from "react";
import {
  ArrowRight,
  ChevronDown,
  LogOut,
  Menu,
  Search,
  X,
} from "lucide-react";
import { useAuth, dashboardPathForRole } from "@/lib/auth";
import type { UserRole } from "@/lib/api";
import { usePreservedSidebarScroll } from "@/lib/use-preserved-sidebar-scroll";
import { schoolDirectoryPath } from "@/lib/school-urls";
import { useListingSlugConfig } from "@/lib/listing-slug-context";
import { requestSearchPalette } from "@/lib/search-palette";
import { INDIA_REGION_PICKER_REQUEST_EVENT } from "@/lib/india-regions";
import CounsellingModal from "@/components/home/CounsellingModal";
import { Button } from "@/components/ui/Button";
import { cmsText, useWebsiteConfig } from "@/lib/website-config";
import type { WebsiteNavigationItem } from "@/lib/api";

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "U";
  if (parts.length === 1) return parts[0]!.slice(0, 2).toUpperCase();
  return (parts[0]![0]! + parts[parts.length - 1]![0]!).toUpperCase();
}

type HeaderLink = { href: string; label: string; active: boolean };

type NavLink = {
  id: string;
  href: string;
  label: string;
  active: boolean;
  external: boolean;
  openInNewTab: boolean;
  children: NavLink[];
};

function navigationTree(items: WebsiteNavigationItem[], pathname: string): NavLink[] {
  const enabled = items.filter((item) => item.enabled);
  const toLink = (item: WebsiteNavigationItem): NavLink => ({
    id: item.item_id,
    href: item.url,
    label: item.label,
    active: item.url === "/" ? pathname === "/" : pathname.startsWith(item.url),
    external: item.external,
    openInNewTab: item.open_in_new_tab,
    children: enabled
      .filter((child) => child.parent === item.item_id)
      .sort((left, right) => left.sort_order - right.sort_order)
      .map(toLink),
  });
  return enabled
    .filter((item) => !item.parent)
    .sort((left, right) => left.sort_order - right.sort_order)
    .map(toLink);
}

function headerLinks(role: UserRole | null, pathname: string): HeaderLink[] {
  const home = pathname === "/" || pathname === "";
  const guides = pathname.startsWith("/guides");
  const compare = pathname.startsWith("/compare");
  const explore = pathname === "/india" || pathname.startsWith("/india/") || pathname.startsWith("/schools");
  const shared: HeaderLink[] = [
    { href: "/", label: "Home", active: home },
    { href: "/india/", label: "Explore Schools", active: explore || pathname === "/india" || pathname.startsWith("/india/") },
  ];
  if (!role || role === "PARENT") {
    return [
      ...shared,
      { href: "/guides/", label: "Guides", active: guides },
      { href: "/compare/", label: "Compare Schools", active: compare },
    ];
  }
  if (role === "SCHOOL_ADMIN") {
    return [
      ...shared,
      { href: "/dashboard/school/", label: "School dashboard", active: pathname.startsWith("/dashboard/school") },
    ];
  }
  if (role === "SCHOOL_CLAIMANT") {
    return [
      ...shared,
      { href: "/dashboard/school-claims/", label: "School claim status", active: pathname.startsWith("/dashboard/school-claims") },
    ];
  }
  return [
    ...shared,
    { href: "/dashboard/staff-admin/", label: "Staff dashboard", active: pathname.startsWith("/dashboard/staff-admin") },
    { href: "/dashboard/admin/", label: "Platform admin", active: pathname.startsWith("/dashboard/admin") },
  ];
}

export default function NavBar() {
  const pathname = usePathname();
  const router = useRouter();
  const { user, status, logout } = useAuth();
  const websiteConfig = useWebsiteConfig();
  const listingSlugs = useListingSlugConfig();

  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [mobileExploreOpen, setMobileExploreOpen] = useState(false);
  const [counsellingOpen, setCounsellingOpen] = useState(false);
  const [hasScrolled, setHasScrolled] = useState(false);
  useEffect(() => {
    if (!websiteConfig) return;
    const branding = websiteConfig.branding;
    const primary = typeof branding.primary_color === "string" ? branding.primary_color : "";
    const secondary = typeof branding.secondary_color === "string" ? branding.secondary_color : "";
    const accent = typeof branding.accent_color === "string" ? branding.accent_color : "";
    const background = typeof branding.background_color === "string" ? branding.background_color : "";
    const font = typeof branding.font_family === "string" ? branding.font_family : "";
    const themeVars: Array<[string, unknown]> = [
      ["--cms-primary", branding.primary_color],
      ["--cms-secondary", branding.secondary_color],
      ["--cms-accent", branding.accent_color],
      ["--cms-background", branding.background_color],
      ["--cms-font", branding.font_family],
      ["--cms-heading-font", branding.heading_font],
      ["--cms-heading", branding.heading_color],
      ["--cms-surface", branding.surface_color],
      ["--cms-border", branding.border_color],
      ["--cms-nav-bg", branding.nav_background],
      ["--cms-nav-text", branding.nav_text],
      ["--cms-footer-bg", branding.footer_background],
      ["--cms-footer-text", branding.footer_text],
      ["--cms-button-text", branding.button_text],
      ["--cms-link", branding.link_color],
    ];
    themeVars.forEach(([name, value]) => {
      if (typeof value === "string" && value) document.documentElement.style.setProperty(name, value);
    });
    if (primary) document.documentElement.style.setProperty("--cms-primary", primary);
    if (secondary) document.documentElement.style.setProperty("--cms-secondary", secondary);
    if (accent) document.documentElement.style.setProperty("--cms-accent", accent);
    if (background) document.documentElement.style.setProperty("--cms-background", background);
    if (font) document.documentElement.style.setProperty("--cms-font", font);
    const text = typeof branding.text_color === "string" ? branding.text_color : "";
    const radius = typeof branding.button_radius === "number" ? branding.button_radius : null;
    const buttonBackground = typeof branding.button_background === "string" ? branding.button_background : "";
    if (text) {
      document.documentElement.style.setProperty("--cms-text", text);
      document.documentElement.style.setProperty("--ink", text);
    }
    if (typeof branding.surface_color === "string" && branding.surface_color) {
      document.documentElement.style.setProperty("--surface", branding.surface_color);
    }
    if (typeof branding.border_color === "string" && branding.border_color) {
      document.documentElement.style.setProperty("--line", branding.border_color);
    }
    if (buttonBackground) document.documentElement.style.setProperty("--cms-button-bg", buttonBackground);
    else document.documentElement.style.removeProperty("--cms-button-bg");
    if (radius !== null) document.documentElement.style.setProperty("--cms-radius", `${radius}px`);
    const favicon = typeof branding.favicon === "string" ? branding.favicon : "";
    if (favicon) {
      let link = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
      if (!link) {
        link = document.createElement("link");
        link.rel = "icon";
        document.head.appendChild(link);
      }
      link.href = favicon;
    }
  }, [websiteConfig]);
  const menuRef = useRef<HTMLDivElement>(null);
  const mobileNavigationRef = useRef<HTMLElement | null>(null);
  const mobileMenuToggleRef = useRef<HTMLButtonElement>(null);
  const counsellingTriggerRef = useRef<HTMLButtonElement>(null);
  const closeCounselling = useCallback(() => {
    setCounsellingOpen(false);
    if (window.matchMedia("(max-width: 900px)").matches) {
      mobileMenuToggleRef.current?.focus();
    } else {
      counsellingTriggerRef.current?.focus();
    }
  }, []);

  // Close dropdown when user clicks outside or navigates
  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);
  useEffect(() => {
    setMenuOpen(false);
    setMobileNavOpen(false);
    setMobileExploreOpen(false);
  }, [pathname]);
  useEffect(() => {
    if (!mobileNavOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") setMobileNavOpen(false);
    }
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileNavOpen]);

  const displayName = user
    ? `${user.first_name || ""} ${user.last_name || ""}`.trim() || user.username
    : "";
  const role = user?.role ?? null;
  const links = websiteConfig?.header?.enabled
    ? navigationTree(websiteConfig.header.items, pathname)
    : headerLinks(role, pathname).map((item) => ({
        id: item.href,
        href: item.href,
        label: item.label,
        active: item.active,
        external: false,
        openInNewTab: false,
        children: [] as NavLink[],
      }));
  const brandName =
    typeof websiteConfig?.branding.brand_name === "string"
      ? websiteConfig.branding.brand_name
      : "BoardingEdu";
  const headerLogo =
    (typeof websiteConfig?.branding.header_logo === "string" && websiteConfig.branding.header_logo) ||
    (typeof websiteConfig?.branding.main_logo === "string" && websiteConfig.branding.main_logo) ||
    "/BoardingEdu_LOGO.jpeg";
  const announcement = websiteConfig?.announcements?.[0];
  const announcementMessage =
    announcement && typeof announcement.message === "string" ? announcement.message : "";
  const announcementLinkUrl =
    announcement && typeof announcement.link_url === "string" ? announcement.link_url : "";
  const announcementLinkLabel =
    announcement && typeof announcement.link_label === "string" ? announcement.link_label : "";
  usePreservedSidebarScroll(
    mobileNavigationRef,
    "boardingedu:mobile-primary-navigation",
    `${pathname}:${mobileNavOpen}`,
  );
  const mobileExploreOptions = [
    { label: "Day Schools", href: schoolDirectoryPath("day-school", listingSlugs) },
    { label: "Boarding Schools", href: schoolDirectoryPath("residential-school", listingSlugs) },
  ];
  const showCounselling = !role || role === "PARENT";
  const dashboardHref = user ? dashboardPathForRole(user.role) : "/";
  const onHomePage = pathname === "/" || pathname === "";
  function requestExploreRegion(event: ReactMouseEvent<HTMLAnchorElement>) {
    if (!onHomePage) return;
    event.preventDefault();
    window.dispatchEvent(new Event(INDIA_REGION_PICKER_REQUEST_EVENT));
  }
  useEffect(() => {
    if (!onHomePage) {
      setHasScrolled(false);
      return;
    }

    const updateScrollState = () => setHasScrolled(window.scrollY > 24);
    updateScrollState();
    window.addEventListener("scroll", updateScrollState, { passive: true });
    return () => window.removeEventListener("scroll", updateScrollState);
  }, [onHomePage]);

  if (pathname.startsWith("/dashboard")) {
    return null;
  }

  return (
    <>
    {announcementMessage && (
      <div className="cms-announcement-bar" role="status">
        <span>{announcementMessage}</span>
        {announcementLinkUrl && (
          <Link href={announcementLinkUrl}>
            {announcementLinkLabel || "Learn more"}
          </Link>
        )}
      </div>
    )}
    <header
      className={`site-header site-header--sticky${onHomePage ? " site-header--hero" : ""}${hasScrolled ? " site-header--scrolled" : ""}`}
    >
      <Link className="brand" href="/" aria-label={`${brandName} home`}>
        <Image
          className="brand__image"
          src={headerLogo}
          alt={brandName}
          width={128}
          height={128}
        />
      </Link>

      <nav className="site-header__nav" aria-label="Primary">
        {links.map((item) => (
          <div className={item.children.length ? "cms-nav-menu" : undefined} key={item.id}>
            <Link
              className={`site-header__link${item.active ? " is-active" : ""}`}
              href={item.href}
              target={item.openInNewTab ? "_blank" : undefined}
              rel={item.external || item.openInNewTab ? "noopener noreferrer" : undefined}
              onClick={item.label === "Explore Schools" ? requestExploreRegion : undefined}
            >
              {item.label}
            </Link>
            {item.children.length > 0 && (
              <div className="cms-nav-menu__panel">
                {item.children.map((child) => (
                  <Link
                    key={child.id}
                    href={child.href}
                    target={child.openInNewTab ? "_blank" : undefined}
                    rel={child.external || child.openInNewTab ? "noopener noreferrer" : undefined}
                  >
                    {child.label}
                  </Link>
                ))}
              </div>
            )}
          </div>
        ))}
        {showCounselling && (
          <button
            ref={counsellingTriggerRef}
            type="button"
            className="site-header__link site-header__counselling"
            onClick={() => setCounsellingOpen(true)}
          >
            {cmsText(websiteConfig, "nav.counselling", "Get counselling")}
          </button>
        )}
      </nav>

      <div className="site-header__actions">
        <button
          className="site-header__search"
          type="button"
          onClick={requestSearchPalette}
          aria-label="Search schools"
        >
          <Search size={16} aria-hidden /> {cmsText(websiteConfig, "nav.search", "Search schools")}
        </button>
        {status === "loading" ? (
          <span className="header-action header-action--muted" aria-busy>Loading…</span>
        ) : user ? (
          <div className="user-menu" ref={menuRef}>
            <button
              className="user-menu__trigger"
              type="button"
              onClick={() => setMenuOpen((o) => !o)}
              aria-expanded={menuOpen}
              aria-haspopup="menu"
            >
              <span className="avatar" aria-hidden>
                {initials(displayName || user.username)}
              </span>
              <span className="user-menu__name">{displayName}</span>
              <span className="user-menu__role">{user.role_display}</span>
              <ChevronDown size={14} aria-hidden />
            </button>
            {menuOpen && (
              <div className="user-menu__dropdown" role="menu">
                <div className="user-menu__who">
                  <div className="avatar avatar--large" aria-hidden>
                    {initials(displayName || user.username)}
                  </div>
                  <div>
                    <strong>{displayName}</strong>
                    <span>{user.email}</span>
                  </div>
                </div>
                <div className="user-menu__links">
                  <Link href={dashboardHref} role="menuitem">
                    <Search size={14} /> {user.role_display} dashboard
                  </Link>
                  <div role="separator" className="sep" />
                  <button
                    type="button"
                    role="menuitem"
                    className="danger"
                    onClick={async () => {
                      await logout();
                      router.push("/");
                    }}
                  >
                    <LogOut size={14} /> Log out
                  </button>
                </div>
              </div>
            )}
          </div>
        ) : (
          <>
            <Button href="/login" variant="ghost" size="md" className="site-header__login">
              Log in
            </Button>
            <Button href="/signup" variant="primary" size="md">
              Register <ArrowRight size={14} />
            </Button>
          </>
        )}
      </div>
      <button
        ref={mobileMenuToggleRef}
        className="mobile-menu-toggle"
        type="button"
        aria-label={mobileNavOpen ? "Close navigation menu" : "Open navigation menu"}
        aria-controls="mobile-primary-navigation"
        aria-expanded={mobileNavOpen}
        onClick={() => {
          setMobileNavOpen((open) => !open);
          setMobileExploreOpen(false);
        }}
      >
        {mobileNavOpen ? <X size={22} aria-hidden /> : <Menu size={22} aria-hidden />}
      </button>
      {mobileNavOpen && (
        <>
          <button
            className="mobile-navigation__backdrop"
            type="button"
            aria-label="Close navigation menu"
            onClick={() => {
              setMobileNavOpen(false);
              setMobileExploreOpen(false);
            }}
          />
          <nav
            className="mobile-navigation"
            id="mobile-primary-navigation"
            aria-label="Mobile primary"
            ref={mobileNavigationRef}
          >
            {links.map((item) => item.label === "Explore Schools" ? (
              <div className="mobile-navigation__explore" key={item.id}>
                <button
                  className={`mobile-navigation__link mobile-navigation__explore-toggle${item.active ? " is-active" : ""}`}
                  type="button"
                  aria-expanded={onHomePage ? undefined : mobileExploreOpen}
                  aria-controls={onHomePage ? undefined : "mobile-explore-links"}
                  aria-haspopup={onHomePage ? "dialog" : undefined}
                  onClick={() => {
                    if (onHomePage) {
                      setMobileNavOpen(false);
                      window.dispatchEvent(new Event(INDIA_REGION_PICKER_REQUEST_EVENT));
                      return;
                    }
                    setMobileExploreOpen((open) => !open);
                  }}
                >
                  {item.label}
                  <ChevronDown size={16} aria-hidden />
                </button>
                {mobileExploreOpen && (
                  <div className="mobile-navigation__explore-links" id="mobile-explore-links">
                    {mobileExploreOptions.map((option) => (
                      <Link
                        className="mobile-navigation__type-link"
                        href={option.href}
                        key={option.href}
                        onClick={() => setMobileNavOpen(false)}
                        aria-current={
                          pathname === option.href || pathname === option.href.replace(/\/$/, "")
                            ? "page"
                            : undefined
                        }
                      >
                        {option.label}
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div key={item.id}>
                <Link
                  className={`mobile-navigation__link${item.active ? " is-active" : ""}`}
                  href={item.href}
                  onClick={() => setMobileNavOpen(false)}
                  aria-current={item.active ? "page" : undefined}
                >
                  {item.label}
                </Link>
                {item.children.map((child) => (
                  <Link
                    className="mobile-navigation__type-link"
                    href={child.href}
                    key={child.id}
                    onClick={() => setMobileNavOpen(false)}
                  >
                    {child.label}
                  </Link>
                ))}
              </div>
            ))}
            {showCounselling && (
              <button
                className="mobile-navigation__counselling"
                type="button"
                onClick={() => {
                  setMobileNavOpen(false);
                  setCounsellingOpen(true);
                }}
              >
                <Search size={16} aria-hidden /> Get counselling
              </button>
            )}
            {user ? (
              <>
              <Link href={dashboardHref} onClick={() => setMobileNavOpen(false)}>
                {user.role_display} dashboard
              </Link>
              <button
                className="mobile-navigation__logout"
                type="button"
                onClick={async () => {
                  await logout();
                  setMobileNavOpen(false);
                  router.push("/");
                }}
              >
                <LogOut size={16} aria-hidden /> Log out
              </button>
              </>
            ) : <>
              <Button href="/login" variant="secondary" size="sm" onClick={() => setMobileNavOpen(false)}>Log in</Button>
              <Button href="/signup" variant="primary" size="sm" onClick={() => setMobileNavOpen(false)}>Register</Button>
            </>}
          </nav>
        </>
      )}
      {counsellingOpen && <CounsellingModal onClose={closeCounselling} />}
    </header>
    </>
  );
}
