import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";

import { middleware, resolveRedirect } from "@/middleware";

describe("URL template rewrites", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("rewrites a configured static route to its existing page handler", async () => {
    vi.stubGlobal("fetch", vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      const body = url.endsWith("/website/public/redirects/")
        ? []
        : {
            url_templates: [{ key: "about", pattern: "/about-us/", applicable: true }],
            categories: [],
          };
      return new Response(JSON.stringify(body), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    }));

    const response = await middleware(
      new NextRequest("https://boardingu.example/about-us/"),
    );

    expect(response.headers.get("x-middleware-rewrite")).toBe(
      "https://boardingu.example/about/",
    );
  });

  it("substitutes route tokens when resolving a templated redirect", () => {
    expect(resolveRedirect({
      enabled: true,
      source_path: "/old/{slug}/",
      destination_path: "/new/{slug}/",
    }, "/old/green-valley/")).toBe("/new/green-valley/");
  });
});
