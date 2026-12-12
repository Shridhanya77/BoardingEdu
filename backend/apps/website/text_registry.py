"""Fixed CMS text/color tokens — limits and defaults are defined in code only."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextTokenSpec:
    key: str
    label: str
    group: str
    default: str
    limit: int
    field_type: str = "TEXT"  # TEXT | COLOR


def _specs() -> tuple[TextTokenSpec, ...]:
    return (
        # Homepage (defaults match the live AdmissionTeam / BoardingEdu UI)
        TextTokenSpec("home.hero.kicker", "Homepage kicker", "Homepage", "MADE FOR YOUR SCHOOL SEARCH", 48),
        TextTokenSpec("home.hero.heading", "Homepage heading", "Homepage", "Find the Right School", 70),
        TextTokenSpec("home.hero.heading_highlight", "Homepage heading highlight", "Homepage", "for Your Child", 40),
        TextTokenSpec(
            "home.hero.description",
            "Homepage description",
            "Homepage",
            "Compare school fees, boards, and facilities. Find the right fit for your child.",
            220,
        ),
        TextTokenSpec("home.hero.search_placeholder", "Search placeholder", "Homepage", "Search a school, city, state, or board", 80),
        TextTokenSpec("home.explore.heading", "Explore heading", "Homepage", "Find What You're Looking For", 70),
        TextTokenSpec("home.process.eyebrow", "How it works eyebrow", "Homepage", "A CLEARER SCHOOL SEARCH", 48),
        TextTokenSpec("home.process.heading", "How it works heading", "Homepage", "How BoardingEdu works", 70),
        TextTokenSpec("home.compare.eyebrow", "Compare eyebrow", "Homepage", "YOUR SHORTLIST, SIDE BY SIDE", 48),
        TextTokenSpec("home.compare.heading", "Compare heading", "Homepage", "Compare schools", 70),
        TextTokenSpec(
            "home.compare.description",
            "Compare description",
            "Homepage",
            "Shortlist up to three schools, then compare what matters to your family.",
            220,
        ),
        TextTokenSpec("home.states.eyebrow", "States eyebrow", "Homepage", "EXPLORE BY STATE", 48),
        TextTokenSpec("home.states.heading", "States heading", "Homepage", "Top states for school search", 80),
        TextTokenSpec("home.cities.eyebrow", "Cities eyebrow", "Homepage", "SCHOOL LOCATIONS", 48),
        TextTokenSpec("home.cities.heading", "Cities heading", "Homepage", "Top cities for school search", 80),
        TextTokenSpec("home.boards.eyebrow", "Boards eyebrow", "Homepage", "EXPLORE CURRICULA", 48),
        TextTokenSpec("home.boards.heading", "Boards heading", "Homepage", "Browse by board", 70),
        TextTokenSpec("home.featured.eyebrow", "Featured schools eyebrow", "Homepage", "A FEW PLACES TO BEGIN", 48),
        TextTokenSpec("home.featured.heading", "Featured schools heading", "Homepage", "Featured schools", 70),
        TextTokenSpec("home.featured.button", "Featured schools button", "Homepage", "Browse the directory", 40),
        TextTokenSpec("home.talk.eyebrow", "Talk to us eyebrow", "Homepage", "NEED A HAND?", 40),
        TextTokenSpec("home.talk.heading", "Talk to us heading", "Homepage", "Talk to our team", 70),
        TextTokenSpec(
            "home.talk.description",
            "Talk to us description",
            "Homepage",
            "Questions about your school search? We're happy to help.",
            180,
        ),
        TextTokenSpec("home.schools_cta.eyebrow", "School CTA eyebrow", "Homepage", "FOR SCHOOLS", 40),
        TextTokenSpec("home.schools_cta.heading", "School CTA heading", "Homepage", "Are You a School?", 70),
        TextTokenSpec(
            "home.schools_cta.description",
            "School CTA description",
            "Homepage",
            "Showcase your school, connect with parents, and manage admission enquiries through BoardingEdu.",
            240,
        ),
        TextTokenSpec("home.schools_cta.primary", "School CTA primary button", "Homepage", "List Your School", 25),
        TextTokenSpec("home.schools_cta.secondary", "School CTA secondary button", "Homepage", "Talk to us", 25),
        TextTokenSpec("home.faq.eyebrow", "FAQ eyebrow", "Homepage", "FAQ", 24),
        TextTokenSpec("home.faq.heading", "FAQ heading", "Homepage", "Common questions", 70),
        TextTokenSpec("home.reviews.eyebrow", "Reviews eyebrow", "Homepage", "PARENT VOICES", 40),
        TextTokenSpec("home.reviews.heading", "Reviews heading", "Homepage", "Reviews from school communities", 80),
        TextTokenSpec(
            "home.trust.heading",
            "Trust heading",
            "Homepage",
            "Information you can explore with confidence",
            90,
        ),
        TextTokenSpec(
            "home.trust.description",
            "Trust description",
            "Homepage",
            "Making school discovery clearer for parents. Explore school information and compare available details before making a decision.",
            240,
        ),
        TextTokenSpec("home.counsel.heading", "Counselling prompt heading", "Homepage", "Need help choosing the right school?", 80),
        TextTokenSpec(
            "home.counsel.description",
            "Counselling prompt description",
            "Homepage",
            "Talk to an admission counsellor and get a shortlist based on class, city, and school type.",
            220,
        ),
        TextTokenSpec("home.counsel.button", "Counselling prompt button", "Homepage", "Book expert counselling", 48),
        TextTokenSpec("home.categories.eyebrow", "Categories eyebrow", "Homepage", "EXPLORE", 32),
        TextTokenSpec("home.categories.heading", "Categories heading", "Homepage", "Explore schools by category", 70),
        TextTokenSpec("home.tools.eyebrow", "Parent tools eyebrow", "Homepage", "PARENT TOOLS", 40),
        TextTokenSpec("home.tools.heading", "Parent tools heading", "Homepage", "Two quick checks before you shortlist", 80),
        # School listing
        TextTokenSpec("listing.filters.heading", "Filters heading", "School listing", "Refine your search", 60),
        TextTokenSpec("listing.filters.clear", "Clear filters", "School listing", "Clear all", 25),
        TextTokenSpec("listing.filters.school_type", "School type legend", "School listing", "School type", 35),
        TextTokenSpec("listing.filters.board", "Board legend", "School listing", "Education board", 35),
        TextTokenSpec("listing.filters.fee", "Fee legend", "School listing", "Annual fee", 35),
        TextTokenSpec(
            "listing.filters.fee_help",
            "Fee helper",
            "School listing",
            "Published fee details for the current academic year",
            180,
        ),
        TextTokenSpec("listing.filters.gender", "Gender legend", "School listing", "Gender", 35),
        TextTokenSpec("listing.toolbar.filters", "Filters button", "School listing", "Filters", 25),
        TextTokenSpec("listing.toolbar.grid", "Grid view label", "School listing", "Grid", 20),
        TextTokenSpec("listing.toolbar.list", "List view label", "School listing", "List", 20),
        TextTokenSpec("listing.toolbar.map", "Map view label", "School listing", "Map", 20),
        TextTokenSpec("listing.toolbar.sort_aria", "Sort control aria", "School listing", "Sort schools", 40),
        TextTokenSpec("listing.results.region_aria", "Results region aria", "School listing", "School results", 40),
        TextTokenSpec("listing.empty.title", "No results title", "School listing", "No schools found", 60),
        TextTokenSpec(
            "listing.empty.search",
            "No results (search)",
            "School listing",
            "No schools matched your search. Try a city or shorter search.",
            180,
        ),
        TextTokenSpec("listing.region.heading", "Region hint heading", "School listing", "Browse all of India", 60),
        TextTokenSpec(
            "listing.region.description",
            "Region hint description",
            "School listing",
            "Schools load below. Optional: pick a region to narrow results faster.",
            180,
        ),
        TextTokenSpec("listing.region.button", "Region hint button", "School listing", "Choose region", 25),
        TextTokenSpec("listing.sort.featured", "Sort: recommended", "School listing", "Recommended", 35),
        TextTokenSpec("listing.sort.rating", "Sort: rating", "School listing", "Highest rated", 35),
        TextTokenSpec("listing.sort.reviews", "Sort: reviews", "School listing", "Most popular", 35),
        TextTokenSpec("listing.sort.fee_low", "Sort: fee low", "School listing", "Annual fees: low to high", 45),
        TextTokenSpec("listing.sort.fee_high", "Sort: fee high", "School listing", "Annual fees: high to low", 45),
        TextTokenSpec("listing.sort.newest", "Sort: newest", "School listing", "Newest established", 45),
        TextTokenSpec("listing.sort.oldest", "Sort: oldest", "School listing", "Oldest established", 45),
        TextTokenSpec("listing.sort.name_az", "Sort: name A-Z", "School listing", "Name: A to Z", 35),
        TextTokenSpec("listing.sort.name_za", "Sort: name Z-A", "School listing", "Name: Z to A", 35),
        TextTokenSpec("listing.card.enquire", "School card enquire", "School listing", "Enquire", 25),
        TextTokenSpec("listing.card.details", "School card details", "School listing", "View details", 25),
        TextTokenSpec(
            "listing.read_more.day.heading",
            "Read More heading - Day Schools",
            "School listing",
            "Read more about {category} in {place}",
            160,
        ),
        TextTokenSpec(
            "listing.read_more.day.description",
            "Read More copy - Day Schools",
            "School listing",
            "Browse {category} and day boarding schools in {place}. Compare fees, boards, and facilities.",
            300,
        ),
        TextTokenSpec(
            "listing.read_more.day.content",
            "Read More body - Day Schools",
            "School listing",
            "Browse {category} and day boarding schools in {place}. Compare fees, boards, and facilities. {result_summary}{popular_schools}Use the directory filters to narrow schools by location, board, school type, fee range, and gender. Review each school profile for published facilities, grade information, and contact options, and confirm current admissions details directly with the school.",
            10000,
        ),
        TextTokenSpec(
            "listing.read_more.boarding.heading",
            "Read More heading - Boarding Schools",
            "School listing",
            "Read more about {category} in {place}",
            160,
        ),
        TextTokenSpec(
            "listing.read_more.boarding.description",
            "Read More copy - Boarding Schools",
            "School listing",
            "Browse {category} and day boarding schools in {place}. Compare fees, boards, and facilities.",
            300,
        ),
        TextTokenSpec(
            "listing.read_more.boarding.content",
            "Read More body - Boarding Schools",
            "School listing",
            "Browse {category} and day boarding schools in {place}. Compare fees, boards, and facilities. {result_summary}{popular_schools}Use the directory filters to narrow schools by location, board, school type, fee range, and gender. Review each school profile for published facilities, grade information, and contact options, and confirm current admissions details directly with the school.",
            10000,
        ),
        TextTokenSpec(
            "listing.read_more.general.heading",
            "Read More heading - General listings",
            "School listing",
            "Read more about {category} in {place}",
            160,
        ),
        TextTokenSpec(
            "listing.read_more.general.description",
            "Read More copy - General listings",
            "School listing",
            "Browse {category} in {place}. Compare fees, boards, and facilities.",
            300,
        ),
        TextTokenSpec(
            "listing.read_more.general.content",
            "Read More body - General listings",
            "School listing",
            "Browse {category} in {place}. Compare fees, boards, and facilities. {result_summary}{popular_schools}Use the directory filters to narrow schools by location, board, school type, fee range, and gender. Review each school profile for published facilities, grade information, and contact options, and confirm current admissions details directly with the school.",
            10000,
        ),
        TextTokenSpec(
            "listing.read_more.details.section_label",
            "Read More section label",
            "School listing",
            "SCHOOL DIRECTORY GUIDE",
            80,
        ),
        TextTokenSpec(
            "listing.read_more.details.overview_heading",
            "Read More overview heading",
            "School listing",
            "What this listing includes",
            100,
        ),
        TextTokenSpec(
            "listing.read_more.details.overview",
            "Read More overview copy",
            "School listing",
            "This page brings together {category} in {place}. The current filters match {count} {school_word}.",
            300,
        ),
        TextTokenSpec(
            "listing.read_more.details.filters_heading",
            "Read More filters heading",
            "School listing",
            "Filters applied to these results",
            100,
        ),
        TextTokenSpec(
            "listing.read_more.details.filters_empty",
            "Read More filter guidance",
            "School listing",
            "Results can be narrowed by location, education board, school type, annual fee, and gender using the filters above.",
            300,
        ),
        TextTokenSpec(
            "listing.read_more.details.popular_heading",
            "Read More popular schools heading",
            "School listing",
            "Popular schools in these results",
            100,
        ),
        TextTokenSpec(
            "listing.read_more.details.rankings_heading",
            "Read More rankings heading",
            "School listing",
            "Explore popular, reviewed, and affordable schools",
            120,
        ),
        TextTokenSpec(
            "listing.read_more.details.rankings_copy",
            "Read More rankings copy",
            "School listing",
            "The sections above highlight popular schools, schools with published parent reviews, and schools with listed annual fees. Use them to compare available information, then open individual school profiles for published boards, grades, facilities, and contact options. Rankings and review totals have different purposes: popularity reflects engagement, while reviews are based on published parent feedback.",
            500,
        ),
        TextTokenSpec(
            "listing.read_more.details.admissions_copy",
            "Read More admissions guidance",
            "School listing",
            "School fees and admission availability can change. Confirm current fees, eligibility, and admission timelines directly with each school before making a decision.",
            300,
        ),
        TextTokenSpec(
            "listing.read_more.popular.day.heading",
            "Popular schools Read More heading - Day Schools",
            "School listing",
            "Read more about popular {category} in {place}",
            180,
        ),
        TextTokenSpec(
            "listing.read_more.popular.day.description",
            "Popular schools Read More copy - Day Schools",
            "School listing",
            "Explore {popular_count} popular {category} in {place}. This selection is ranked by recent directory engagement; compare each school's published profile and confirm admissions details directly with the school.",
            500,
        ),
        TextTokenSpec(
            "listing.read_more.popular.boarding.heading",
            "Popular schools Read More heading - Boarding Schools",
            "School listing",
            "Read more about popular {category} in {place}",
            180,
        ),
        TextTokenSpec(
            "listing.read_more.popular.boarding.description",
            "Popular schools Read More copy - Boarding Schools",
            "School listing",
            "Explore {popular_count} popular {category} in {place}. This selection is ranked by recent directory engagement; compare each school's published profile and confirm admissions details directly with the school.",
            500,
        ),
        TextTokenSpec(
            "listing.read_more.popular.general.heading",
            "Popular schools Read More heading - General listings",
            "School listing",
            "Read more about popular {category} in {place}",
            180,
        ),
        TextTokenSpec(
            "listing.read_more.popular.general.description",
            "Popular schools Read More copy - General listings",
            "School listing",
            "Explore {popular_count} popular {category} in {place}. This selection is ranked by recent directory engagement; compare each school's published profile and confirm admissions details directly with the school.",
            500,
        ),
        TextTokenSpec(
            "listing.read_more.review_fee.day.heading",
            "Reviews and fees Read More heading - Day Schools",
            "School listing",
            "Read more about reviews and fees for {category} in {place}",
            180,
        ),
        TextTokenSpec(
            "listing.read_more.review_fee.day.description",
            "Reviews and fees Read More copy - Day Schools",
            "School listing",
            "The panels above rank {reviewed_count} by published parent review counts and compare {affordable_count} with listed annual fees in {place}. Confirm current fees and admission availability directly with each school.",
            500,
        ),
        TextTokenSpec(
            "listing.read_more.review_fee.boarding.heading",
            "Reviews and fees Read More heading - Boarding Schools",
            "School listing",
            "Read more about reviews and fees for {category} in {place}",
            180,
        ),
        TextTokenSpec(
            "listing.read_more.review_fee.boarding.description",
            "Reviews and fees Read More copy - Boarding Schools",
            "School listing",
            "The panels above rank {reviewed_count} by published parent review counts and compare {affordable_count} with listed annual fees in {place}. Confirm current fees and admission availability directly with each school.",
            500,
        ),
        TextTokenSpec(
            "listing.read_more.review_fee.general.heading",
            "Reviews and fees Read More heading - General listings",
            "School listing",
            "Read more about reviews and fees for {category} in {place}",
            180,
        ),
        TextTokenSpec(
            "listing.read_more.review_fee.general.description",
            "Reviews and fees Read More copy - General listings",
            "School listing",
            "The panels above rank {reviewed_count} by published parent review counts and compare {affordable_count} with listed annual fees in {place}. Confirm current fees and admission availability directly with each school.",
            500,
        ),
        TextTokenSpec("listing.type.day.title", "Day schools tile", "School listing", "Day Schools", 65),
        TextTokenSpec(
            "listing.type.day.description",
            "Day schools description",
            "School listing",
            "Regular school hours, with students travelling home at the end of the day.",
            180,
        ),
        TextTokenSpec("listing.type.boarding.title", "Boarding schools tile", "School listing", "Boarding Schools", 65),
        TextTokenSpec(
            "listing.type.boarding.description",
            "Boarding schools description",
            "School listing",
            "Compare day boarding and full boarding schools with residential care.",
            180,
        ),
        TextTokenSpec("listing.color.card_bg", "Listing card background", "School listing", "#ffffff", 7, "COLOR"),
        TextTokenSpec("listing.color.filter_heading", "Filter heading colour", "School listing", "#12243a", 7, "COLOR"),
        TextTokenSpec("listing.color.primary_button_bg", "Listing primary button", "School listing", "#0f3d2e", 7, "COLOR"),
        # School profile shell labels
        TextTokenSpec("profile.back_link", "Back link", "School profile", "Back to schools", 40),
        TextTokenSpec("profile.panel.overview", "Overview heading", "School profile", "Overview", 60),
        TextTokenSpec("profile.panel.admissions", "Admissions heading", "School profile", "Admission documents", 60),
        TextTokenSpec("profile.panel.facilities", "Facilities heading", "School profile", "Campus & facilities", 60),
        TextTokenSpec("profile.panel.reviews", "Reviews heading", "School profile", "Reviews", 60),
        TextTokenSpec("profile.panel.location", "Location heading", "School profile", "Location & address", 60),
        TextTokenSpec("profile.claim.enabled", "Claim section visibility", "School claim", "true", 5),
        TextTokenSpec("profile.claim.eyebrow", "Claim section eyebrow", "School claim", "FOR SCHOOL REPRESENTATIVES", 48),
        TextTokenSpec(
            "profile.claim.heading",
            "Claim section heading",
            "School claim",
            "Are you the owner or an authorized representative of this school?",
            120,
        ),
        TextTokenSpec(
            "profile.claim.description",
            "Claim section description",
            "School claim",
            "Claim your school's profile on BoardingEdu to manage your institution's information, photographs, admission details, facilities and parent enquiries.",
            260,
        ),
        TextTokenSpec("profile.claim.button", "Claim section button", "School claim", "Claim Your School", 40),
        TextTokenSpec(
            "profile.claim.note",
            "Claim section note",
            "School claim",
            "Free to claim. Ownership is approved by BoardingEdu.",
            100,
        ),
        TextTokenSpec(
            "profile.claim.unavailable",
            "Claim options unavailable message",
            "School claim",
            "Claim options are temporarily unavailable.",
            100,
        ),
        TextTokenSpec(
            "profile.claim.pending",
            "Pending claim message",
            "School claim",
            "Your school's claim application is currently under review. Please contact BoardingEdu for assistance.",
            180,
        ),
        TextTokenSpec(
            "profile.claim.verified",
            "Claimed school message",
            "School claim",
            "This school has already been claimed by an authorized representative.",
            160,
        ),
        TextTokenSpec(
            "profile.claim.contact",
            "Claim support link",
            "School claim",
            "Contact BoardingEdu",
            40,
        ),
        TextTokenSpec("profile.claim.color.surface", "Claim card background", "School claim", "#F0F8F3", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.border", "Claim card border", "School claim", "#CDE4D5", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.heading", "Claim heading text", "School claim", "#143C2F", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.body", "Claim body text", "School claim", "#4E665D", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.icon_bg", "Claim icon background", "School claim", "#D9F0E2", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.icon", "Claim icon color", "School claim", "#0F6B46", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.button_bg", "Claim button background", "School claim", "#0F5132", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.button_text", "Claim button text", "School claim", "#FFFFFF", 7, "COLOR"),
        TextTokenSpec("profile.claim.color.button_hover", "Claim button hover background", "School claim", "#0B3D27", 7, "COLOR"),
        TextTokenSpec(
            "profile.panel.location_help",
            "Location helper",
            "School profile",
            "Contact the school to confirm visiting details.",
            180,
        ),
        TextTokenSpec("profile.recommendations.heading", "Recommendations heading", "School profile", "Families also explore", 60),
        TextTokenSpec(
            "profile.disclaimer",
            "Profile disclaimer",
            "School profile",
            "BoardingEdu shares directory information for discovery. Please verify fees, admission requirements, and facilities with the school.",
            240,
        ),
        # Counselling
        TextTokenSpec("counselling.form.title", "Counselling form title", "Counselling", "Request a call", 60),
        TextTokenSpec(
            "counselling.form.intro",
            "Counselling form intro",
            "Counselling",
            "Share a few details and our counsellor will call you back. Fields marked * are required.",
            220,
        ),
        TextTokenSpec("counselling.submit", "Counselling submit", "Counselling", "Get Free Counselling →", 40),
        # Navigation / chrome
        TextTokenSpec("nav.counselling", "Header counselling", "Navigation", "Get counselling", 25),
        TextTokenSpec("nav.search", "Header search", "Navigation", "Search schools", 25),
        # Compare
        TextTokenSpec("compare.page.title", "Compare page title", "Compare", "Compare Schools", 70),
        TextTokenSpec(
            "compare.page.description",
            "Compare page intro",
            "Compare",
            "Compare selected day and boarding schools side by side, including boards, fees, and location details.",
            180,
        ),
        TextTokenSpec("compare.back", "Back to search", "Compare", "Back to school search", 40),
        TextTokenSpec("compare.empty.title", "Compare empty title", "Compare", "No schools to compare yet", 60),
        TextTokenSpec(
            "compare.empty.description",
            "Compare empty description",
            "Compare",
            "Shortlist schools from search results, then open compare to see them side by side.",
            180,
        ),
        TextTokenSpec("compare.eyebrow", "Compare eyebrow", "Compare", "SCHOOL COMPARISON WORKSPACE", 48),
        TextTokenSpec("compare.heading.main", "Compare main heading", "Compare", "Find the right fit, side by side.", 70),
        TextTokenSpec("compare.heading.shortlist", "Compare shortlist heading", "Compare", "Compare your shortlisted schools.", 70),
        TextTokenSpec(
            "compare.intro.main",
            "Compare intro",
            "Compare",
            "Build a shortlist and explore the details that matter most to your family.",
            180,
        ),
        TextTokenSpec(
            "compare.intro.shortlist",
            "Compare shortlist intro",
            "Compare",
            "Choose only from schools saved in your parent dashboard.",
            180,
        ),
        TextTokenSpec("compare.clear", "Clear comparison", "Compare", "Clear comparison", 25),
        TextTokenSpec("compare.builder.heading", "Compare builder heading", "Compare", "Choose schools to compare", 60),
        # Reviews
        TextTokenSpec("reviews.page.heading", "Reviews page heading", "Reviews", "School reviews and ratings", 70),
        TextTokenSpec(
            "reviews.page.description",
            "Reviews page description",
            "Reviews",
            "Explore published reviews shared by parents about schools across India.",
            180,
        ),
        # Auth
        TextTokenSpec("auth.login.eyebrow", "Login eyebrow", "Auth", "BOARDINGEDU LOGIN", 40),
        TextTokenSpec("auth.login.heading", "Login heading", "Auth", "Welcome back.", 60),
        TextTokenSpec(
            "auth.login.intro",
            "Login intro",
            "Auth",
            "Sign in to continue your school journey. Choose the account type you registered with.",
            180,
        ),
        TextTokenSpec("auth.login.submit", "Login submit", "Auth", "Sign in", 25),
        TextTokenSpec("auth.login.back", "Login back link", "Auth", "Back to BoardingEdu", 40),
        TextTokenSpec("auth.login.email_label", "Login email label", "Auth", "Email or username", 35),
        TextTokenSpec("auth.login.password_label", "Login password label", "Auth", "Password", 25),
        # Fee calculator
        TextTokenSpec("fee.calculator.heading", "Fee calculator heading", "Fee calculator", "School fee calculator", 70),
        TextTokenSpec(
            "fee.calculator.intro",
            "Fee calculator intro",
            "Fee calculator",
            "Compare published annual fees by grade. Variable charges are marked separately.",
            180,
        ),
        # College listings (shell — listings populate when college records exist)
        TextTokenSpec("college.engineering.heading", "Engineering colleges heading", "College listing", "Engineering colleges", 70),
        TextTokenSpec(
            "college.engineering.description",
            "Engineering colleges description",
            "College listing",
            "Explore engineering colleges across India. Compare courses, fees, and admission details as listings are added.",
            220,
        ),
        TextTokenSpec("college.management.heading", "Management colleges heading", "College listing", "Management colleges", 70),
        TextTokenSpec(
            "college.management.description",
            "Management colleges description",
            "College listing",
            "Explore management and business colleges. Compare programmes and fees as listings are added.",
            220,
        ),
        TextTokenSpec(
            "college.empty.title",
            "College empty title",
            "College listing",
            "College listings are being added",
            60,
        ),
        TextTokenSpec(
            "college.empty.description",
            "College empty description",
            "College listing",
            "Check back soon or contact our team for counselling on college options.",
            180,
        ),
        # Per-surface design tokens (colour overrides)
        TextTokenSpec("style.compare.cta.bg", "Compare CTA background", "Theme components", "#0f3d2e", 7, "COLOR"),
        TextTokenSpec("style.compare.cta.text", "Compare CTA text", "Theme components", "#ffffff", 7, "COLOR"),
        TextTokenSpec("style.auth.submit.bg", "Login submit background", "Theme components", "#0f3d2e", 7, "COLOR"),
        TextTokenSpec("style.auth.submit.text", "Login submit text", "Theme components", "#ffffff", 7, "COLOR"),
        TextTokenSpec("style.reviews.accent", "Reviews accent colour", "Theme components", "#c9a24d", 7, "COLOR"),
        TextTokenSpec("style.college.hero.bg", "College hero background", "Theme components", "#12243a", 7, "COLOR"),
        TextTokenSpec("style.college.card.bg", "College card background", "Theme components", "#ffffff", 7, "COLOR"),
    )


TEXT_REGISTRY: dict[str, TextTokenSpec] = {spec.key: spec for spec in _specs()}


def registry_limit(key: str, fallback: int = 80) -> int:
    return TEXT_REGISTRY[key].limit if key in TEXT_REGISTRY else fallback


def registry_default(key: str) -> str:
    return TEXT_REGISTRY[key].default if key in TEXT_REGISTRY else ""


def registry_group(key: str) -> str:
    return TEXT_REGISTRY[key].group if key in TEXT_REGISTRY else "General"


def registry_label(key: str) -> str:
    return TEXT_REGISTRY[key].label if key in TEXT_REGISTRY else key


def effective_text_value(default_value: str, override_value: str) -> str:
    if override_value is not None and str(override_value).strip():
        return str(override_value).strip()
    return (default_value or "").strip()


def is_overridden(default_value: str, override_value: str) -> bool:
    return bool(str(override_value or "").strip()) and str(override_value).strip() != (default_value or "").strip()


def effective_managed_text(record) -> str:
    default = getattr(record, "default_value", "") or registry_default(getattr(record, "key", ""))
    return effective_text_value(default, getattr(record, "value", ""))