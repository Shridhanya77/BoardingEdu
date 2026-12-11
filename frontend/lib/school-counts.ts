import type { SchoolListItem } from "@/lib/api";
import { formatCompactNumber } from "./number-format";

const countFormatter = new Intl.NumberFormat("en-IN");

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
  const count = school.review_count_admin_managed
    ? school.display_review_count
    : school.actual_review_count;
  return countFormatter.format(count);
}

export function viewCountDisplayText(school: SchoolCountValues) {
  const count = school.view_count_admin_managed
    ? school.display_view_count
    : school.actual_view_count;
  return formatCompactNumber(count);
}
