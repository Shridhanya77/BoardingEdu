import { describe, expect, it } from "vitest";
import { formatCompactNumber } from "./number-format";

describe("compact number formatting", () => {
  it("uses compact counts for school views", () => {
    expect(formatCompactNumber(80000)).toBe("80K");
    expect(formatCompactNumber(1200000)).toBe("1.2M");
  });
});
