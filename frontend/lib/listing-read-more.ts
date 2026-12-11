export type ListingReadMoreCategory = "day" | "boarding" | "general";
export type ListingReadMoreSchoolType =
  | "day-school"
  | "boarding-school"
  | "day-boarding-school";

type ListingReadMoreFields = {
  heading: string;
  description: string;
};

type ListingReadMoreValues = {
  category: string;
  place: string;
};

type ListingReadMoreTokenValues = ListingReadMoreValues & {
  count: string;
  school_word: string;
  popular_count: string;
  reviewed_count: string;
  affordable_count: string;
};

export type ListingRankingReadMoreType = "popular" | "review_fee";

type ListingRankingReadMoreValues = ListingReadMoreValues & {
  popular_count: string;
  reviewed_count: string;
  affordable_count: string;
};

export type ListingReadMoreDetails = {
  sectionLabel: string;
  overviewHeading: string;
  overview: string;
  filtersHeading: string;
  filtersEmpty: string;
  popularHeading: string;
  rankingsHeading: string;
  rankingsCopy: string;
  admissionsCopy: string;
};

type ListingReadMoreDetailsValues = ListingReadMoreValues & {
  count: string;
  school_word: string;
};

type ListingReadMoreToken = keyof ListingReadMoreTokenValues;

type TextLookup = (key: string, fallback: string) => string;

const templates: Record<ListingReadMoreCategory, ListingReadMoreFields> = {
  day: {
    heading: "Read more about {category} in {place}",
    description:
      "Browse {category} and day boarding schools in {place}. Compare fees, boards, and facilities.",
  },
  boarding: {
    heading: "Read more about {category} in {place}",
    description:
      "Browse {category} and day boarding schools in {place}. Compare fees, boards, and facilities.",
  },
  general: {
    heading: "Read more about {category} in {place}",
    description: "Browse {category} in {place}. Compare fees, boards, and facilities.",
  },
};

const detailKeys: Record<keyof ListingReadMoreDetails, string> = {
  sectionLabel: "section_label",
  overviewHeading: "overview_heading",
  overview: "overview",
  filtersHeading: "filters_heading",
  filtersEmpty: "filters_empty",
  popularHeading: "popular_heading",
  rankingsHeading: "rankings_heading",
  rankingsCopy: "rankings_copy",
  admissionsCopy: "admissions_copy",
};

const detailFallbacks: ListingReadMoreDetails = {
  sectionLabel: "SCHOOL DIRECTORY GUIDE",
  overviewHeading: "What this listing includes",
  overview:
    "This page brings together {category} in {place}. The current filters match {count} {school_word}.",
  filtersHeading: "Filters applied to these results",
  filtersEmpty:
    "Results can be narrowed by location, education board, school type, annual fee, and gender using the filters above.",
  popularHeading: "Popular schools in these results",
  rankingsHeading: "Explore popular, reviewed, and affordable schools",
  rankingsCopy:
    "The sections above highlight popular schools, schools with published parent reviews, and schools with listed annual fees. Use them to compare available information, then open individual school profiles for published boards, grades, facilities, and contact options. Rankings and review totals have different purposes: popularity reflects engagement, while reviews are based on published parent feedback.",
  admissionsCopy:
    "School fees and admission availability can change. Confirm current fees, eligibility, and admission timelines directly with each school before making a decision.",
};

const rankingTemplates: Record<
  ListingRankingReadMoreType,
  Record<ListingReadMoreCategory, ListingReadMoreFields>
> = {
  popular: {
    day: {
      heading: "Read more about popular {category} in {place}",
      description:
        "The panel above shows {popular_count} popular listings for {category} in {place}, ranked by recent directory engagement. Compare published school details and confirm admissions information directly with each school.",
    },
    boarding: {
      heading: "Read more about popular {category} in {place}",
      description:
        "The panel above shows {popular_count} popular listings for {category} in {place}, ranked by recent directory engagement. Compare published school details and confirm admissions information directly with each school.",
    },
    general: {
      heading: "Read more about popular {category} in {place}",
      description:
        "The panel above shows {popular_count} popular listings for {category} in {place}, ranked by recent directory engagement. Compare published school details and confirm admissions information directly with each school.",
    },
  },
  review_fee: {
    day: {
      heading: "Read more about reviews and fees for {category} in {place}",
      description:
        "The panels above rank {reviewed_count} by published parent review counts and compare {affordable_count} with listed annual fees in {place}. Confirm current fees and admission availability directly with each school.",
    },
    boarding: {
      heading: "Read more about reviews and fees for {category} in {place}",
      description:
        "The panels above rank {reviewed_count} by published parent review counts and compare {affordable_count} with listed annual fees in {place}. Confirm current fees and admission availability directly with each school.",
    },
    general: {
      heading: "Read more about reviews and fees for {category} in {place}",
      description:
        "The panels above rank {reviewed_count} by published parent review counts and compare {affordable_count} with listed annual fees in {place}. Confirm current fees and admission availability directly with each school.",
    },
  },
};

function interpolate(
  template: string,
  values: Partial<ListingReadMoreTokenValues> = {},
) {
  return template.replace(
    /\{(category|place|count|school_word|popular_count|reviewed_count|affordable_count)\}/g,
    (match, token: ListingReadMoreToken) => values[token] ?? match,
  );
}

export function listingReadMoreCategory(
  homeCategory: "day-school" | "residential-school" | null,
  selectedSchoolType: ListingReadMoreSchoolType | null,
): ListingReadMoreCategory {
  if (homeCategory === "day-school" || selectedSchoolType === "day-school") return "day";
  if (homeCategory === "residential-school" || selectedSchoolType === "boarding-school") {
    return "boarding";
  }
  return "general";
}

export function listingReadMoreCopy(
  lookup: TextLookup,
  categoryType: ListingReadMoreCategory,
  values: ListingReadMoreValues,
): ListingReadMoreFields {
  const keys = {
    heading: `listing.read_more.${categoryType}.heading`,
    description: `listing.read_more.${categoryType}.description`,
  };
  const fallback = templates[categoryType];

  return {
    heading: interpolate(lookup(keys.heading, fallback.heading), values),
    description: interpolate(lookup(keys.description, fallback.description), values),
  };
}

export function listingReadMoreDetails(
  lookup: TextLookup,
  values: ListingReadMoreDetailsValues,
): ListingReadMoreDetails {
  const text = (field: keyof ListingReadMoreDetails) => {
    const key = `listing.read_more.details.${detailKeys[field]}`;
    return lookup(key, detailFallbacks[field]);
  };

  return {
    sectionLabel: text("sectionLabel"),
    overviewHeading: text("overviewHeading"),
    overview: interpolate(text("overview"), values),
    filtersHeading: text("filtersHeading"),
    filtersEmpty: text("filtersEmpty"),
    popularHeading: text("popularHeading"),
    rankingsHeading: text("rankingsHeading"),
    rankingsCopy: text("rankingsCopy"),
    admissionsCopy: text("admissionsCopy"),
  };
}

export function listingRankingReadMoreCopy(
  lookup: TextLookup,
  type: ListingRankingReadMoreType,
  category: ListingReadMoreCategory,
  values: ListingRankingReadMoreValues,
): ListingReadMoreFields {
  const keys = {
    heading: `listing.read_more.${type}.${category}.heading`,
    description: `listing.read_more.${type}.${category}.description`,
  };
  const fallback = rankingTemplates[type][category];

  return {
    heading: interpolate(lookup(keys.heading, fallback.heading), values),
    description: interpolate(lookup(keys.description, fallback.description), values),
  };
}
