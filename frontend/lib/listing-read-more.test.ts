import { describe, expect, it } from "vitest";
import {
  listingReadMoreCategory,
  listingReadMoreCopy,
  listingReadMoreDetails,
} from "./listing-read-more";

describe("listing read more managed copy", () => {
  it("chooses a category-specific template with a general fallback", () => {
    expect(listingReadMoreCategory("day-school", "boarding-school")).toBe("day");
    expect(listingReadMoreCategory(null, "boarding-school")).toBe("boarding");
    expect(listingReadMoreCategory(null, "day-boarding-school")).toBe("general");
  });

  it("uses the category-specific text and substitutes dynamic listing labels", () => {
    const copy = listingReadMoreCopy(
      (key, fallback) =>
        key === "listing.read_more.day.heading"
          ? "Explore {category} near {place}"
          : fallback,
      "day",
      { category: "CBSE day schools", place: "Pune" },
    );

    expect(copy.heading).toBe("Explore CBSE day schools near Pune");
    expect(copy.description).toBe(
      "Browse CBSE day schools and day boarding schools in Pune. Compare fees, boards, and facilities.",
    );
  });

  it("uses general copy as the fallback and leaves unsupported placeholders literal", () => {
    const copy = listingReadMoreCopy(
      (_key, fallback) => fallback,
      "general",
      { category: "schools", place: "India" },
    );

    expect(copy.heading).toBe("Read more about schools in India");
    expect(copy.description).toBe(
      "Browse schools in India. Compare fees, boards, and facilities.",
    );
  });

  it("uses admin-managed long-form copy while filling in live listing values", () => {
    const copy = listingReadMoreDetails(
      (key, fallback) =>
        key === "listing.read_more.details.overview"
          ? "{count} {school_word} for {category} near {place}"
          : fallback,
      {
        category: "boarding schools",
        place: "Pune",
        count: "42",
        school_word: "schools",
      },
    );

    expect(copy.sectionLabel).toBe("SCHOOL DIRECTORY GUIDE");
    expect(copy.overview).toBe("42 schools for boarding schools near Pune");
    expect(copy.rankingsHeading).toBe("Explore popular, reviewed, and affordable schools");
  });
});
