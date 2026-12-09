# CMS audit — BoardingEdu / AdmissionTeam

Last updated: 2026-12-09. This document is the Phase 1 inventory for website-wide Django Super Admin control.

## Architecture (current)

| Layer | Implementation |
|--------|----------------|
| Text/colour tokens | `backend/apps/website/text_registry.py` — fixed limits and **original defaults in code** |
| Overrides | `ManagedText.value` (blank → default); `PageSection` title/subtitle/content/background overrides |
| Public API | `GET /api/website/public/config/` (+ `GET /api/website/pages/<slug>/`) |
| Frontend | `frontend/lib/website-config.ts` (`cmsText`, `cmsColor`, `publishedSection`) |
| SEO | `SEOSettings` + `WebsitePage` fields; layout uses `cms-metadata.ts` |
| URLs | `NavigationItem.url`, `RedirectRule`, `UrlTemplate` (pattern dry-run) |
| Restore | API: `ManagedTextViewSet.clear_override`, `restore_defaults` (field/group/page/website); `WebsitePageViewSet.restore_defaults` |

**Not done globally:** per-component button hover/padding tokens, live responsive preview UI, college routes (inactive), institution-level SEO overrides, full dashboard label CMS.

---

## Frontend routes

| Route | Primary components | CMS today | Hardcoded / missing |
|--------|-------------------|-----------|---------------------|
| `/` | `SchoolDiscovery` (home mode) | Homepage `ManagedText` (`home.*`), hero `PageSection`, banners, branding, nav, footer | FAQ Q&A bodies (school API), some carousel copy, parent tools card bodies |
| `/schools`, `/schools/...` | `SchoolDiscovery` (listing) | `listing.*` texts, 3 listing colours, listing `WebsitePage` sections | Dynamic H1 from geography (by design); load-more/pagination labels; many filter option labels from DB; error/loading strings |
| `/[...segments]` city/state/board | `SchoolDiscovery` | Same as listing + optional city/state `PageSection` | Breadcrumb labels from geography data; category segment titles |
| School profile (segments) | `SchoolProfile` | `profile.*` shell labels, school record data | Tab bodies, fee tables, gallery from API; most panel subtitles; enquiry form field labels |
| `/counselling` | `CMSPageRenderer`, `CounsellingSection` | Page sections + `counselling.*` form strings | Field placeholders, success/error messages |
| `/about`, `/contact` | `CMSPageRenderer` | `WebsitePage` sections + SEO on page | Minor layout chrome |
| `/compare` | `ComparePage` | SEO via `cmsMetadataForPath`; `compare.back` | Most compare workspace copy, table row labels, empty states |
| `/reviews` | TBD | Minimal | Page copy, SEO |
| `/fee-calculator` | Fee calculator UI | Minimal | Headings, labels, SEO |
| `/guides`, `/guides/[slug]` | Guide pages | Content from blog/guide API | Shell chrome, SEO |
| `/blogs/*` | Blog | Blog models (separate app) | Not in `website` CMS |
| `/login`, `/signup/*` | Auth forms | Branding logos/colours partial | All form labels, legal links text |
| `/privacy`, `/terms`, `/cookies` | Legal | `LegalDocument` API | — |
| `/grievance` | Form page | Partial | Copy, SEO |
| `/verify-otp`, `/reset-password` | Auth flows | Branding only | Copy |
| `/dashboard/parent/*` | Parent dashboard | Minimal | Nav labels inside app, section titles |
| `/dashboard/school/*` | School admin | Minimal | Same |
| `/dashboard/staff-admin` | Staff | Minimal | Same |
| `/dashboard/admin` | Super routes | N/A | — |
| `/unsubscribe/[token]` | Email prefs | None | Copy |

---

## Backend CMS models (existing — do not duplicate)

- **Site & theme:** `SiteSettings`, `BrandingSettings`, `FooterSettings`
- **Structure:** `WebsitePage`, `PageSection`, `ManagedText`
- **Nav & URLs:** `NavigationMenu`, `NavigationItem`, `RedirectRule`, `UrlTemplate`
- **Media & SEO:** `MediaAsset`, `SEOSettings`
- **Marketing:** `HomepageBanner`, `Announcement`, `InstitutionCategoryConfig` (college categories)
- **Ops:** `ContentVersion`, `AuditLog`, `EmailTemplate`, `LegalDocument`, `SocialProfile`

---

## Text registry groups (code-defined)

| Group | Key prefix | Wired on frontend |
|--------|------------|-------------------|
| Homepage | `home.*` | `SchoolDiscovery` home sections |
| School listing | `listing.*` | Filters, sort, cards, toolbar, empty states, type tiles |
| School profile | `profile.*` | `SchoolProfile` + `CmsText` |
| Counselling | `counselling.*` | `CounsellingSection` |
| Navigation | `nav.*` | `NavBar` |
| Compare | `compare.*` | Back link; SEO fallbacks; headings pending |

---

## Character limits

- Defined only in `text_registry.py` (`limit` per token).
- Enforced in `validate_managed_text()` (API + model `clean`).
- Django admin: readonly `max_characters`, counter widget on override field (`ManagedTextAdminForm`).

---

## Restore defaults

| Scope | Mechanism |
|--------|-----------|
| Single field | Admin action “Clear override” or `POST .../texts/<key>/clear_override/` |
| Page | `POST .../pages/<slug>/restore_defaults/` (sections + text prefix map) |
| Group / website | `POST .../texts/restore_defaults/` with `scope` |

Original defaults are **never** overwritten when saving overrides.

---

## Mandatory acceptance tests (status)

| # | Page | Status |
|---|------|--------|
| 1 | Homepage | Partially verified (hero text + metadata) |
| 2 | School listing | Partial (filters, sort, cards, colours) — not every string |
| 3 | College listing | Routes `/colleges/engineering/`, `/colleges/management/` + `InstitutionCategoryConfig` (empty until college DB) |
| 4 | School profile | Partial (section headings, disclaimer) |
| 5 | College profile | N/A |
| 6 | Counselling | Partial (form title/intro/submit) |
| 7 | Web Apps | Not audited in frontend routes |
| 8–9 | State/city pages | Partial (listing CMS + optional hero sections) |
| 10–11 | Dashboards | Not connected |
| 12 | Navigation | Connected (API menu + `nav.*` labels) |
| 13 | Footer | Connected via `FooterSettings` + footer menu |
| 14 | Branding | Connected via `BrandingSettings` + CSS vars in `NavBar` |
| 15 | SEO | Root + static routes via `cmsMetadataForPath`; school profiles use `cms_seo` overrides + URL template |

---

## Recommended implementation order

1. Expand `text_registry` + frontend wiring for remaining listing/profile/compare strings.
2. Add `generateMetadata` + `SEOSettings` seeds per static route (`/schools`, `/counselling`, `/compare`, …).
3. Dynamic school profiles: optional `SEOSettings` path template or per-school CMS overlay (without replacing school data).
4. `InstitutionCategoryConfig` + college tokens when college URLs ship.
5. Admin UX: Unfold grouping, per-field restore button calling existing APIs.
6. Automated E2E checklist for the 15 acceptance scenarios.