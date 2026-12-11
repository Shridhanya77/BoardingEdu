export const SCHOOL_VIEW_RECORDED_EVENT = "boardingedu:school-view-recorded";

export type SchoolViewCounts = {
  actual: number;
  displayed: number;
  adminManaged: boolean;
};

export function incrementSchoolViewCounts(counts: SchoolViewCounts): SchoolViewCounts {
  return {
    ...counts,
    actual: counts.actual + 1,
    displayed: counts.adminManaged ? counts.displayed : counts.displayed + 1,
  };
}

export function announceSchoolViewRecorded(schoolId: string) {
  if (typeof window !== "undefined") {
    window.dispatchEvent(
      new CustomEvent(SCHOOL_VIEW_RECORDED_EVENT, { detail: { schoolId } }),
    );
  }
}

export function subscribeToSchoolViewRecorded(
  schoolId: string,
  onRecorded: () => void,
) {
  if (typeof window === "undefined") return () => {};

  const handleRecorded = (event: Event) => {
    if (!(event instanceof CustomEvent)) return;
    const detail: unknown = event.detail;
    if (
      detail &&
      typeof detail === "object" &&
      "schoolId" in detail &&
      detail.schoolId === schoolId
    ) {
      onRecorded();
    }
  };

  window.addEventListener(SCHOOL_VIEW_RECORDED_EVENT, handleRecorded);
  return () => window.removeEventListener(SCHOOL_VIEW_RECORDED_EVENT, handleRecorded);
}
