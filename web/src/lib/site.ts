export const SITE_NAME = "whydiverge";
export const SITE_URL = (
  process.env.NEXT_PUBLIC_APP_URL || "https://whydiverge.tanisheesh.in"
).replace(/\/$/, "");
export const REPO_URL = "https://github.com/tanisheesh/whydiverge";
/** Stands for all versions, Zenodo resolves it to the latest one. */
export const DOI = "10.5281/zenodo.25622638";
export const TAGLINE = "Find out why two runs of a Python program differ";
export const DESCRIPTION =
  "whydiverge runs a flaky Python program again and again, finds the first difference between runs, and tests which clock, seed or thread causes it. Open source.";
export const CONTACT_EMAIL = "hi@tanisheesh.in";
/** The paper and the legal pages. */
export const LAST_UPDATED = "2026-12-27";
/** The home page and the API docs. */
export const HOME_UPDATED = "2026-12-28";

export function docUrl(path: string): string {
  return `${REPO_URL}/blob/main/${path}`;
}
