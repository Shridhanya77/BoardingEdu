import { beforeEach, describe, expect, it, vi } from "vitest";
import type {
  CityListItem,
  CountryListItem,
  PaginatedResponse,
  StateListItem,
} from "./api";

vi.mock("./api", () => ({
  fetchAllPages: vi.fn((page: { results: unknown[] }) => Promise.resolve(page.results)),
  geography: {
    countries: vi.fn(),
    states: vi.fn(),
    cities: vi.fn(),
  },
  schools: {
    boards: vi.fn(),
    list: vi.fn(),
  },
  blogs: {
    categories: vi.fn(),
    list: vi.fn(),
  },
}));

import { blogs, geography, schools } from "./api";
import { getSitemapEntries } from "./sitemap-data";

function page<T>(results: T[]): PaginatedResponse<T> {
  return { count: results.length, next: null, previous: null, results };
}

function city(state: StateListItem, schoolsCount: number): CityListItem {
  return {
    city_id: `city-${state.state_id}`,
    state_id: state.state_id,
    state_code: state.state_code,
    state_name: state.state_name,
    country_id: state.country_id,
    country_code: state.country_code,
    country_name: state.country_name,
    country_slug: "india",
    state_slug: state.slug,
    city_code: "CT",
    city_name: "Test City",
    schools_count: schoolsCount,
    featured_schools_count: 0,
    slug: "test-city",
    status: true,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  };
}

describe("getSitemapEntries", () => {
  beforeEach(() => {
    vi.mocked(geography.countries).mockResolvedValue(page<CountryListItem>([
      {
        country_id: "country-in",
        country_code: "IN",
        country_name: "India",
        slug: "india",
        status: true,
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    ]));
    const activeState: StateListItem = {
      state_id: "state-active",
      country_id: "country-in",
      country_code: "IN",
      country_name: "India",
      state_code: "MH",
      state_name: "Maharashtra",
      slug: "maharashtra",
      status: true,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    };
    const inactiveState: StateListItem = {
      ...activeState,
      state_id: "state-inactive",
      state_code: "XX",
      state_name: "Inactive State",
      slug: "inactive-state",
      status: false,
    };
    const emptyState: StateListItem = {
      ...activeState,
      state_id: "state-empty",
      state_code: "YY",
      state_name: "Empty State",
      slug: "empty-state",
    };
    vi.mocked(geography.states).mockResolvedValue(page([activeState, inactiveState, emptyState]));
    vi.mocked(geography.cities).mockResolvedValue(page([
      city(activeState, 3),
      city(inactiveState, 2),
      city(emptyState, 0),
    ]));
    vi.mocked(schools.boards).mockResolvedValue(page([]));
    vi.mocked(schools.list).mockResolvedValue(page([]));
    vi.mocked(blogs.categories).mockResolvedValue(page([]));
    vi.mocked(blogs.list).mockResolvedValue(page([]));
  });

  it("includes active, populated state landing pages and excludes inactive or empty states", async () => {
    const entries = await getSitemapEntries();
    const urls = entries.map((entry) => entry.url);

    expect(urls.some((url) => url.endsWith("/india/maharashtra/"))).toBe(true);
    expect(urls.some((url) => url.endsWith("/india/maharashtra/boarding-schools/"))).toBe(true);
    expect(urls.some((url) => url.includes("inactive-state"))).toBe(false);
    expect(urls.some((url) => url.includes("empty-state"))).toBe(false);
  });
});
