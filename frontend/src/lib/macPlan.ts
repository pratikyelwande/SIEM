export type MacReadings = {
  previous: string | null;
  previous_at: string | null;
  latest: string | null;
  latest_at: string | null;
  matched_at: string | null;
};

export function macError(value: string, current?: string | null) {
  const mac = value.trim().toLowerCase().replace(/-/g, ":");
  if (!/^([0-9a-f]{2}:){5}[0-9a-f]{2}$/.test(mac))
    return "Enter six pairs of hexadecimal digits, such as 02:00:00:00:00:01.";
  if (mac === "00:00:00:00:00:00" || parseInt(mac.slice(0, 2), 16) & 1)
    return "Choose a nonzero unicast MAC.";
  if (current && mac === current.toLowerCase())
    return "This is already the last observed MAC. Choose a different requested value.";
  return "";
}

export function planState(
  start: string,
  end: string,
  readings: MacReadings,
  now: number,
) {
  if (readings.matched_at) return "Requested change observed";
  if (now < Date.parse(start)) return "Scheduled · waiting for the window";
  const ended = now >= Date.parse(end);
  if (!readings.latest_at)
    return ended
      ? "Ended · no reading during the window"
      : "Waiting for a new agent reading";
  if (!readings.latest) return "MAC unavailable in the latest reading";
  return ended ? "Ended · no matching change" : "No matching change yet";
}
