import { expect, test } from "@playwright/test";

const apiBase = process.env.CMS_API_BASE || process.env.NEXT_PUBLIC_API_BASE || "";

test.describe("CMS API acceptance", () => {
  test.skip(!apiBase, "Set CMS_API_BASE or NEXT_PUBLIC_API_BASE to run CMS API checks.");

  test("public config exposes url templates and college categories", async ({ request }) => {
    const response = await request.get(`${apiBase.replace(/\/$/, "")}/website/public/config/`);
    expect(response.ok()).toBeTruthy();
    const body = await response.json();
    expect(Array.isArray(body.url_templates)).toBeTruthy();
    expect(body.url_templates.some((row: { key: string }) => row.key === "school_detail")).toBeTruthy();
    expect(body.categories.some((row: { category_key: string }) => row.category_key === "ENGINEERING_COLLEGES")).toBeTruthy();
  });

  test("character limit blocks overflow on managed text", async ({ request }) => {
    const config = await request.get(`${apiBase.replace(/\/$/, "")}/website/public/config/`);
    const texts = (await config.json()).texts as Array<{ key: string; max_characters: number }>;
    const hero = texts.find((row) => row.key === "home.hero.heading");
    test.skip(!hero, "home.hero.heading token missing");
    const login = await request.post(`${apiBase.replace(/\/$/, "")}/auth/login/`, {
      data: { username: process.env.CMS_SUPER_USER, password: process.env.CMS_SUPER_PASSWORD },
    });
    test.skip(!login.ok(), "Set CMS_SUPER_USER and CMS_SUPER_PASSWORD for write checks.");
    const token = (await login.json()).access as string;
    const patch = await request.patch(
      `${apiBase.replace(/\/$/, "")}/website/texts/${hero!.key}/`,
      {
        headers: { Authorization: `Bearer ${token}` },
        data: { value: "X".repeat(hero!.max_characters + 1) },
      },
    );
    expect(patch.status()).toBe(400);
    const body = await patch.json();
    expect(JSON.stringify(body)).toMatch(/Maximum allowed/i);
  });
});

test.describe("CMS frontend routes", () => {
  test("college engineering listing responds", async ({ request }) => {
    const response = await request.get("/colleges/engineering/");
    expect(response.status()).toBeLessThan(500);
  });

  test("reviews page serves with CMS-driven metadata title", async ({ page }) => {
    await page.goto("/reviews/");
    const title = await page.title();
    expect(title.length).toBeGreaterThan(0);
  });
});