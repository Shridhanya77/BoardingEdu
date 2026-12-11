# CMS admin coverage — what Super Admin can change today

Use this checklist when asking “can admin change X on the live site?”  
**Yes** = editable in Django Super Admin and wired to the frontend.  
**Partial** = some strings or only via a related model.  
**No** = hardcoded or owned by another app (schools, blogs, etc.).

## Global setup (required for live preview)

| Setting | Admin location | Purpose |
|---------|----------------|---------|
| Deployed site URL | **Website → Site settings → Frontend base URL** (or env `PUBLIC_FRONTEND_URL`) | Live preview opens production/staging, not localhost |
| Contact strip on/off | Site settings → Show contact strip | Hides category contact floater |

Preview links append query params: `cms_focus` (managed text), `cms_category` + `cms_category_field` (institution category), `cms_section` (page slug). The live site scrolls and highlights the matching element.

---

## School profile URLs (`/admin/website/institutionseooverride/`)

| Field | Purpose | Editable |
|-------|---------|----------|
| **Predefined placeholders** (read-only) | Shows `{country}`, `{state}`, `{city}`, `{slug}` and related listing tokens | Reference |
| **Active URL template** (read-only) | Current `school_detail` pattern from URL templates | Reference |
| **School profile slug** | Renames `{slug}` in the profile URL; old URL gets a 301 redirect | **Yes** |
| Resolved profile URL / live preview | Confirms path before publish | Read-only |
| canonical_path | Optional full-path SEO override (advanced) | **Yes** |

The same slug field exists on **Schools → School**; changing it there also creates redirects.

---

## Institution categories (`/admin/website/institutioncategoryconfig/`)

| Field | Frontend | Editable |
|-------|----------|----------|
| **Listing slug** | Final URL segment for typed listings (e.g. `/india/.../schools/` instead of `boarding-schools/`); nav, discovery, board/region paths, legacy slug redirects | **Yes** |
| **Contact call label** | Floating strip: “{label}: {phone}” | **Yes** |
| Contact phone / WhatsApp | Strip + category API | **Yes** |
| show_contact | Strip visibility per category | **Yes** |
| display_name, heading, subtitle, description | Category tiles / college pages (where wired) | **Yes** |
| CTA text / URL | College listing CTA | **Yes** |
| SEO title, meta description, canonical_path | Route metadata (college routes) | **Yes** |

**Listing slug:** Edit under the **URLs** fieldset on each institution category (Boarding Schools, Day Schools, Day Boarding Schools, etc.). Use lowercase letters, numbers, and hyphens only. Saving creates a redirect from `/schools/{old-slug}/` to `/schools/{new-slug}/`; place URLs such as `/india/maharashtra/pune/boarding-schools/` automatically redirect to the new segment when users visit old links.

**Not** on category admin: global nav/footer (see below).

---

## Managed text tokens (`/admin/website/managedtext/`)

Groups in code (`text_registry.py`). Limits are fixed in code.

| Group | Example keys | Wired on site |
|-------|----------------|---------------|
| Homepage | `home.hero.*`, `home.compare.*`, … | **Yes** (`SchoolDiscovery` home) |
| School listing | `listing.filters.*`, `listing.card.*`, `listing.read_more.*`, toolbar | **Yes** |
| School profile | `profile.panel.*`, disclaimer | **Partial** (section headings; body from school API) |
| Compare | `compare.*` | **Partial** (main chrome; table rows still hardcoded) |
| Counselling | `counselling.form.*` | **Partial** |
| Reviews | `reviews.page.*` | **Yes** (page title/description) |
| Auth | `auth.login.*` | **Partial** (login shell; errors hardcoded) |
| Fee calculator | `fee.calculator.*` | **Partial** (hero only) |
| College listing | `college.*` | **Yes** (shell) |
| Navigation | `nav.*` | **Partial** (some labels; menu items = Navigation) |
| Theme components | `style.*` (colours) | **Partial** (compare/login/college/listing colours) |

Tokens **not** in registry cannot be edited via Managed Text until added in code (by design).

### Listing page "Read more" copy

Edit listing copy under **Website → Managed Text**, group **School listing**:

| Category | Heading key | Expanded guide intro key |
|----------|-------------|-----------------|
| Day schools | `listing.read_more.day.heading` | `listing.read_more.day.description` |
| Boarding schools | `listing.read_more.boarding.heading` | `listing.read_more.boarding.description` |
| General / other school type | `listing.read_more.general.heading` | `listing.read_more.general.description` |

Use `{category}` and `{place}` in the heading or expanded guide intro to retain the current listing subject and
location. Publish the managed text entry for it to appear publicly; blank overrides use the registered default.

The compact **Read more** under the School Directory heading has a separate editable body
with a 10,000-character limit. Edit `listing.read_more.{day|boarding|general}.content`
for the relevant listing category. Supported placeholders are `{category}`, `{place}`,
`{result_summary}`, and `{popular_schools}`; the last two are generated from the current
listing, with matching school names remaining linked. This controls only that compact
section's body; the expanded guide and ranking Read More sections remain separate.

The expanded guide below the listing/ranking cards is also editable in the same **School listing** group. Its shared
copy keys are under `listing.read_more.details.*` (overview, applied-filter labels, popular-schools heading,
ranking explanation, and admissions guidance). The overview supports `{category}`, `{place}`, `{count}`, and
`{school_word}` placeholders. Filter labels, result totals, and school names/links remain live data rather than
editable copy.

Two additional expandable sections follow the ranking panels: one after **Top 10 Popular Schools**, and one after
the **Most Reviewed / Most Affordable** pair. Their category-specific heading/description keys are
`listing.read_more.popular.{day|boarding|general}.*` and
`listing.read_more.review_fee.{day|boarding|general}.*`. Supported placeholders are `{category}`, `{place}`,
`{popular_count}`, `{reviewed_count}`, and `{affordable_count}`. The count placeholders are populated from the live
ranking lists (the review and affordability values include the listing subject, e.g. "8 boarding schools").
School rows, counts, and links remain generated from the current listing.

---

## Other website admin models

| Model | What it controls | Coverage |
|-------|------------------|----------|
| **Branding** | Logos, colours, fonts | **Yes** (header/footer/button CSS vars) |
| **Footer settings** | Footer copy, contact | **Yes** |
| **Navigation menus** | Labels, URLs, order | **Yes** |
| **Website pages + sections** | About, contact, counselling templates | **Yes** (CMSPageRenderer) |
| **SEO settings** | Per-path title/description | **Yes** (static routes) |
| **Institution SEO override** | Per-school title, canonical, robots | **Yes** (school profile metadata) |
| **Redirects / URL templates** | Redirects; allowed URL patterns with **predefined placeholder** reference per template | **Yes** (patterns only if frontend serves them) |
| **Homepage banners** | Promotional banners | **Yes** |
| **Legal documents** | Privacy, terms | **Yes** (legal API) |
| **Email templates** | OTP emails | **Yes** (backend email only) |

---

## Not CMS-managed (by design)

| Area | Why |
|------|-----|
| Individual school facts (fees, facilities, photos) | School / institution dashboard + `schools` API |
| Blog posts | `blogs` app |
| Guides (API content) | Guide content API |
| Parent/school/staff dashboard UI | Mostly hardcoded |
| Compare table row labels, fee form field labels | Not yet tokenised |
| Validation / API error messages | Code |
| School FAQ items on homepage | Schools FAQ API |

---

## How to verify a change

1. Set **Frontend base URL** to your deployed Next.js URL.  
2. Publish the change (Managed Text → Published; category → save).  
3. Open **Deployed preview** link in admin (or wait ~30s on site).  
4. For text tokens, use preview with `?cms_focus=<key>` to see the highlight.

---

## Gaps to close next (if you want 100% copy control)

1. Tokenise compare table, fee calculator form, signup/reset-password.  
2. Add `data-cms-key` to remaining `cmsText()` call sites (not only `CmsText` component).  
3. Dashboard label groups in `text_registry`.  
4. Optional: institution category WhatsApp strip label (same pattern as `contact_call_label`).