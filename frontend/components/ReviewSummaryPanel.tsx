import type { PublicRatingSummary } from "@/lib/api";
import { reviewSummaryCountLabels } from "@/lib/school-counts";
import { Star } from "lucide-react";

export default function ReviewSummaryPanel({
  summary,
  countsOnly = false,
}: {
  summary: PublicRatingSummary;
  countsOnly?: boolean;
}) {
  const rating = summary.display_rating ?? summary.average_rating;
  const isAdminManaged = summary.rating_admin_managed === true;
  const reviewCountLabels = reviewSummaryCountLabels(summary);
  if (countsOnly) {
    const displayedCount = reviewCountLabels.reviewCountAdminManaged
      ? reviewCountLabels.displayLabel
      : `${reviewCountLabels.actualReviewCount.toLocaleString("en-IN")} published reviews`;
    return (
      <aside
        className="review-summary-panel review-summary-panel--counts"
        aria-label="Published review counts by rating"
      >
        <div className="review-summary-panel__score">
          <strong>{displayedCount}</strong>
          {reviewCountLabels.reviewCountAdminManaged && (
            <span>{reviewCountLabels.actualLabel} by rating</span>
          )}
        </div>
        <ul className="review-summary-panel__distribution">
          {[5, 4, 3, 2, 1].map((star) => (
            <li key={star}>
              <span>{star} {star === 1 ? "star" : "stars"}</span>
              <span>{(summary.distribution[String(star)] ?? 0).toLocaleString("en-IN")}</span>
            </li>
          ))}
        </ul>
      </aside>
    );
  }

  return (
    <aside
      className="review-summary-panel"
      aria-label={[
        isAdminManaged ? "School rating with admin-managed display value" : "Published parent review rating",
        reviewCountLabels.reviewCountAdminManaged ? "review count with admin-managed display value" : "",
      ].filter(Boolean).join(" and ")}
    >
      <div className="review-summary-panel__score">
        <strong>{rating == null ? "—" : rating.toFixed(1)}</strong>
        {rating != null && (
          <span className="review-summary-panel__stars" aria-label={`${rating} out of 5 stars`}>
            {[1, 2, 3, 4, 5].map((star) => (
              <Star
                key={star}
                size={16}
                fill={star <= Math.round(rating) ? "currentColor" : "none"}
                aria-hidden
              />
            ))}
          </span>
        )}
        {isAdminManaged ? (
          <>
            <span>Admin-managed display rating</span>
            <span>
              Actual approved-review average:{" "}
              {summary.average_rating == null ? "not available" : `${summary.average_rating.toFixed(1)} / 5`}
            </span>
          </>
        ) : null}
        {reviewCountLabels.reviewCountAdminManaged ? (
          <>
            <span>{reviewCountLabels.displayLabel}</span>
            <span>Actual: {reviewCountLabels.actualLabel}</span>
          </>
        ) : (
          <span>
            {reviewCountLabels.actualReviewCount
              ? `Based on ${reviewCountLabels.actualLabel}`
              : reviewCountLabels.actualLabel}
          </span>
        )}
      </div>
      {summary.review_count > 0 && (
        <ul className="review-summary-panel__distribution">
          {[5, 4, 3, 2, 1].map((star) => {
            const count = summary.distribution[String(star)] ?? 0;
            const percent = Math.round((count / summary.review_count) * 100);
            return (
              <li key={star}>
                <span>{star}</span>
                <span className="review-summary-panel__bar" aria-hidden="true">
                  <span style={{ width: `${percent}%` }} />
                </span>
                <span>{percent}%</span>
              </li>
            );
          })}
        </ul>
      )}
    </aside>
  );
}
