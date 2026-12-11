import { formatCompactNumber } from "@/lib/number-format";
import type { SchoolListItem } from "@/lib/api";

type SchoolCountValues = Pick<
  SchoolListItem,
  | "actual_review_count"
  | "display_review_count"
  | "review_count_admin_managed"
  | "actual_view_count"
  | "display_view_count"
  | "view_count_admin_managed"
>;

export function reviewCountDisplayText(school: SchoolCountValues) {
  if (school.review_count_admin_managed) {
    return `Admin-managed display count: ${formatCompactNumber(school.display_review_count)}; actual approved reviews: ${formatCompactNumber(school.actual_review_count)}`;
  }
  const count = school.actual_review_count;
  return `${formatCompactNumber(count)} published review${count === 1 ? "" : "s"}`;
}

export function viewCountDisplayText(school: SchoolCountValues) {
  if (school.view_count_admin_managed) {
    return `Admin-managed display count: ${formatCompactNumber(school.display_view_count)}; actual recorded views: ${formatCompactNumber(school.actual_view_count)}`;
  }
  return `${formatCompactNumber(school.actual_view_count)} views`;
}
