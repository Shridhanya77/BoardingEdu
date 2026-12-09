import type { WebsiteConfiguration } from "@/lib/api";

export function textValue(config: WebsiteConfiguration | null, key: string) {
  const match = config?.texts?.find((item) => item.key === key && item.status === "PUBLISHED");
  return match?.value || "";
}

export function cmsText(config: WebsiteConfiguration | null, key: string, fallback: string) {
  const match = config?.texts?.find((item) => item.key === key && item.status === "PUBLISHED");
  if (match?.value?.trim()) return match.value.trim();
  if (match?.default_value?.trim()) return match.default_value.trim();
  const value = textValue(config, key).trim();
  return value || fallback;
}

export function cmsColor(config: WebsiteConfiguration | null, key: string, fallback: string) {
  const match = config?.texts?.find((item) => item.key === key && item.status === "PUBLISHED");
  const raw = match?.value?.trim() || match?.default_value?.trim() || "";
  if (raw && /^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.test(raw)) return raw;
  return fallback;
}

export function websiteCategory(config: WebsiteConfiguration | null, categoryKey: string) {
  return config?.categories?.find((item) => item.category_key === categoryKey) ?? null;
}

export function schoolDetailUrlPattern(config: WebsiteConfiguration | null): string | undefined {
  const row = config?.url_templates?.find((item) => item.key === "school_detail");
  return row?.pattern?.trim() || undefined;
}

export function cmsStyleVariables(
  config: WebsiteConfiguration | null,
  keyPrefix = "style.",
): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const item of config?.texts ?? []) {
    if (!item.key.startsWith(keyPrefix) || item.field_type !== "COLOR") continue;
    const color = cmsColor(config, item.key, "");
    if (!color) continue;
    const cssName = item.key.replace(/\./g, "-").replace(/^style-/, "cms-style-");
    vars[`--${cssName}`] = color;
  }
  return vars;
}

export function publishedSection(
  page: { sections: Array<{ section_type: string; enabled: boolean; status: string }> } | null,
  type: string,
) {
  if (!page) return true;
  return page.sections.some((section) => (
    section.section_type === type && section.enabled && section.status === "PUBLISHED"
  ));
}