import { describe, expect, it } from "vitest";
import { reviewCountDisplayText, viewCountDisplayText } from "./school-counts";

const counts = {
  actual_review_count: 12,
  display_review_count: 18,
  review_count_admin_managed: false,
  actual_view_count: 20_001,
  display_view_count: 20_001,
  view_count_admin_managed: false,
};

describe("school count display text", () => {
  it("shows exact public review and view totals", () => {
    expect(reviewCountDisplayText(counts)).toBe("12 published reviews");
    expect(viewCountDisplayText(counts)).toBe("20,001 views");
  });

  it("identifies manual display values and preserves the actual totals", () => {
    expect(
      reviewCountDisplayText({
        ...counts,
        review_count_admin_managed: true,
      }),
    ).toBe("Admin-managed display count: 18; actual approved reviews: 12");
    expect(
      viewCountDisplayText({
        ...counts,
        view_count_admin_managed: true,
        display_view_count: 25_000,
      }),
    ).toBe("Admin-managed display count: 25,000; actual recorded views: 20,001");
  });
});
