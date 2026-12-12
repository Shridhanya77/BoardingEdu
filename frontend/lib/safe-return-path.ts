export function safeReturnPath(value: string | null | undefined): string {
  if (!value || !value.startsWith("/") || value.startsWith("//")) return "";
  try {
    const base = "https://boardingedu.invalid";
    const url = new URL(value, base);
    if (url.origin !== base) return "";
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return "";
  }
}
