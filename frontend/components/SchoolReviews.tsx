"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Loader2, Send, Star } from "lucide-react";
import {
  reviews,
  ApiError,
  type ReviewListItem,
  type ReviewStatus,
  type SchoolRatingSummary,
} from "@/lib/api";
import { useAuth } from "@/lib/auth";
import ReviewSummaryPanel from "./ReviewSummaryPanel";
import TurnstileWidget from "@/components/TurnstileWidget";

type Props = {
  schoolId: string;
  schoolName: string;
  initialReviews: ReviewListItem[];
  initialSummary: SchoolRatingSummary | null;
};

type RatingCategory =
  | "academics_rating"
  | "facilities_rating"
  | "safety_rating"
  | "communication_rating";

function Stars({ value, size = 16 }: { value: number; size?: number }) {
  const rounded = Math.round(value);
  return (
    <span className="review-stars" aria-label={`${value} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          size={size}
          className={star <= rounded ? "review-stars__on" : "review-stars__off"}
          aria-hidden
        />
      ))}
    </span>
  );
}

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleDateString("en-IN", { year: "numeric", month: "short", day: "numeric" });
}

function reviewStatusMessage(status: ReviewStatus) {
  if (status === "PENDING") {
    return "Your review is awaiting moderation. You cannot submit another review for this school.";
  }
  if (status === "APPROVED") {
    return "Your review has been published. You cannot submit another review for this school.";
  }
  if (status === "REJECTED") {
    return "Your review was not published. The one-review limit still applies to this school.";
  }
  return "Your previous review was removed. The one-review limit still applies to this school.";
}

export default function SchoolReviews({
  schoolId,
  schoolName,
  initialReviews,
  initialSummary,
}: Props) {
  const { status: authStatus, user } = useAuth();
  const isParent = authStatus === "authenticated" && user?.role === "PARENT";
  const [summary] = useState<SchoolRatingSummary | null>(initialSummary);
  const [list, setList] = useState<ReviewListItem[]>(initialReviews);

  const [rating, setRating] = useState(5);
  const [categoryRatings, setCategoryRatings] = useState<
    Partial<Record<RatingCategory, number>>
  >({});
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [turnstileToken, setTurnstileToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [reviewStatus, setReviewStatus] = useState<ReviewStatus | null>(null);
  const [statusCheck, setStatusCheck] = useState<"checking" | "ready" | "failed">("checking");
  const [statusCheckError, setStatusCheckError] = useState<string | null>(null);
  const [statusCheckAttempt, setStatusCheckAttempt] = useState(0);

  useEffect(() => {
    if (!isParent) {
      setReviewStatus(null);
      setStatusCheck("ready");
      setStatusCheckError(null);
      return;
    }

    let active = true;
    setStatusCheck("checking");
    setStatusCheckError(null);
    reviews
      .mySubmission(schoolId)
      .then((result) => {
        if (!active) return;
        if (result.has_reviewed && !result.status) {
          setStatusCheckError("We couldn't verify your review status. Please try again.");
          setStatusCheck("failed");
          return;
        }
        setReviewStatus(result.has_reviewed ? result.status : null);
        setStatusCheck("ready");
      })
      .catch(() => {
        if (!active) return;
        setStatusCheckError(
          "We couldn't check whether you've already reviewed this school, so the review form is unavailable.",
        );
        setStatusCheck("failed");
      });

    return () => {
      active = false;
    };
  }, [isParent, schoolId, statusCheckAttempt]);

  const ratingCategories = [
    { field: "academics_rating", label: "Academics & teaching" },
    { field: "facilities_rating", label: "Facilities & campus" },
    { field: "safety_rating", label: "Safety & wellbeing" },
    { field: "communication_rating", label: "Communication & admissions" },
  ] as const;
  const ratedCategories = ratingCategories.filter(({ field }) => {
    const category = summary?.category_ratings?.[field];
    return category?.average != null && Boolean(category.count);
  });

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!isParent || statusCheck !== "ready" || reviewStatus !== null) return;
    if (rating < 1 || rating > 5) {
      setError("Please choose a rating between 1 and 5 stars.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await reviews.create({
        school: schoolId,
        rating,
        ...categoryRatings,
        title,
        body,
        cf_turnstile_token: turnstileToken,
      });
      setList((prev) => [created, ...prev]);
      setReviewStatus(created.status);
      setTitle("");
      setBody("");
      setRating(5);
      setCategoryRatings({});
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 400) {
          try {
            const existing = await reviews.mySubmission(schoolId);
            if (existing.has_reviewed && existing.status) {
              setReviewStatus(existing.status);
              setError(null);
              return;
            }
          } catch {
            setStatusCheckError(
              "We couldn't verify your review status. Please refresh the page and try again.",
            );
            setStatusCheck("failed");
            return;
          }
          setError("We couldn't submit your review. Please try again.");
        } else {
          setError(err.message);
        }
      } else {
        setError("We couldn't submit your review right now. Please try again shortly.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <div className="reviews-showcase">
        {summary && (
          <ReviewSummaryPanel
            summary={{
              average_rating: summary.average_rating,
              display_rating: summary.display_rating,
              rating_admin_managed: summary.rating_admin_managed,
              review_count: summary.review_count,
              actual_review_count: summary.actual_review_count,
              display_review_count: summary.display_review_count,
              review_count_admin_managed: summary.review_count_admin_managed,
              distribution: summary.distribution,
            }}
          />
        )}

        <div className="reviews-showcase__entries">
          {list.length === 0 ? (
            <p className="empty-state"><Star size={16} /> Be the first to review {schoolName}.</p>
          ) : (
            <ul className="reviews-list">
              {list.map((review) => (
                <li key={review.review_id} className="review-card">
                  <div className="review-card__head">
                    <span className="review-card__avatar" aria-hidden="true">
                      {review.author_name.trim().charAt(0).toUpperCase() || "P"}
                    </span>
                    <span className="review-card__author">
                      <strong>{review.author_name}</strong>
                      <small>{formatDate(review.created_at)} · {review.status === "APPROVED" ? "Approved review" : review.status === "PENDING" ? "Awaiting moderation" : "Not published"}</small>
                    </span>
                    {review.is_verified && <span className="review-card__verified"><CheckCircle2 size={13} /> Verified</span>}
                  </div>
                  <div className="review-card__rating">
                    <Stars value={review.rating} />
                    <strong>{review.rating.toFixed(1)} / 5</strong>
                  </div>
                  {review.title && <h3 className="review-card__title">{review.title}</h3>}
                  {review.body && <p className="review-card__body">{review.body}</p>}
                  {review.school_response?.trim() && (
                    <div className="review-card__response">
                      <strong>School response</strong>
                      <p>{review.school_response}</p>
                    </div>
                  )}
                  {review.status === "PENDING" && <p className="review-card__pending">Awaiting moderation</p>}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {ratedCategories.length > 0 && (
        <div className="reviews-category-ratings">
          {ratedCategories.map(({ field, label }) => {
            const category = summary?.category_ratings?.[field];
            return (
              <div className="reviews-category-ratings__item" key={field}>
                <span>{label}</span>
                <strong>{category?.average?.toFixed(1)} / 5</strong>
                <small>
                  {category?.count} parent rating{category?.count === 1 ? "" : "s"}
                </small>
              </div>
            );
          })}
        </div>
      )}

      <div className="review-form">
        <h3>{isParent && reviewStatus ? "Your review status" : "Write a review"}</h3>
        {isParent && statusCheck === "checking" ? (
          <p className="review-form__signin" role="status">
            <Loader2 size={16} className="spin" aria-hidden /> Checking your review eligibility…
          </p>
        ) : isParent && statusCheck === "failed" ? (
          <div className="form-error" role="alert">
            {statusCheckError}
            <button
              className="detail-button"
              type="button"
              onClick={() => setStatusCheckAttempt((attempt) => attempt + 1)}
            >
              Try again
            </button>
          </div>
        ) : isParent && reviewStatus ? (
          <p className="review-form__signin" role="status">
            <CheckCircle2 size={16} aria-hidden /> {reviewStatusMessage(reviewStatus)}
          </p>
        ) : isParent ? (
          <form onSubmit={onSubmit} noValidate>
            {error && <div className="form-error" role="alert">{error}</div>}
            <div className="review-form__rating" role="radiogroup" aria-label="Your rating">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  role="radio"
                  aria-checked={rating === star}
                  aria-label={`${star} star${star === 1 ? "" : "s"}`}
                  className={star <= rating ? "review-star-btn review-star-btn--on" : "review-star-btn"}
                  onClick={() => setRating(star)}
                  disabled={submitting}
                >
                  <Star size={22} aria-hidden />
                </button>
              ))}
            </div>
            <fieldset className="review-form__category-ratings">
              <legend>Rate specific areas (optional)</legend>
              {ratingCategories.map(({ field, label }) => (
                <label key={field}>
                  <span>{label}</span>
                  <select
                    value={categoryRatings[field] ?? ""}
                    onChange={(event) => {
                      const value = event.target.value;
                      setCategoryRatings((current) => {
                        const next = { ...current };
                        if (value) next[field] = Number(value);
                        else delete next[field];
                        return next;
                      });
                    }}
                    disabled={submitting}
                  >
                    <option value="">Not rated</option>
                    {[5, 4, 3, 2, 1].map((score) => (
                      <option value={score} key={score}>{score} out of 5</option>
                    ))}
                  </select>
                </label>
              ))}
            </fieldset>
            <label className="field">
              <span className="field__label">Title</span>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                disabled={submitting}
                maxLength={200}
                placeholder="A short summary"
              />
            </label>
            <label className="field">
              <span className="field__label">Your review</span>
              <textarea
                rows={4}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                disabled={submitting}
                placeholder="Share your experience with the admissions process, campus, and academics."
              />
            </label>
            <TurnstileWidget onToken={setTurnstileToken} />
            <button type="submit" className="primary-button" disabled={submitting}>
              {submitting ? (
                <><Loader2 size={16} className="spin" /> Submitting…</>
              ) : (
                <><Send size={16} /> Submit review</>
              )}
            </button>
          </form>
        ) : authStatus === "authenticated" ? (
          <p className="review-form__signin">
            A parent account is required to submit a review.
          </p>
        ) : authStatus === "guest" ? (
          <p className="review-form__signin">
            <Link href="/login">Log in</Link> to share your experience with other parents.
          </p>
        ) : (
          <p className="review-form__signin" role="status">Checking your account…</p>
        )}
      </div>
    </>
  );
}
