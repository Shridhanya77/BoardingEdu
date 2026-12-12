import { afterEach, describe, expect, it, vi } from "vitest";
import { schoolClaims } from "./api";

describe("school claim registration request", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("lets the browser set the multipart content type and boundary", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          detail: "Verify your email.",
          otp_required: true,
          purpose: "register",
          email: "representative@example.edu",
          school_id: "school-id",
        }),
        { status: 201, headers: { "Content-Type": "application/json" } },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const payload = new FormData();
    payload.append("official_email", "representative@example.edu");
    await schoolClaims.register("school-id", payload);

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(new Headers(init.headers).get("Content-Type")).toBeNull();
  });
});
