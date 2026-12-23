// UI preferences only. No session, workspace or telemetry data is persisted.
type Preference = "compact" | "reduceMotion";
export type Theme = "dark" | "light";

export function preference(key: Preference) {
  try {
    return localStorage.getItem("siem." + key) === "true";
  } catch {
    return false;
  }
}
export function remember(key: Preference, value: boolean) {
  try {
    localStorage.setItem("siem." + key, String(value));
  } catch {
    /* Storage may be disabled. Keep the current window usable. */
  }
}
export function theme(): Theme {
  try {
    return localStorage.getItem("siem.theme") === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}
export function applyTheme(next: Theme) {
  document.documentElement.dataset.theme = next;
  try {
    localStorage.setItem("siem.theme", next);
  } catch {
    /* Storage may be disabled. Keep the current window usable. */
  }
}
