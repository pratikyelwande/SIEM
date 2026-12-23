/** Pure client-side value generators for planned maintenance windows (no live interface changes). */

export function randomMac(rng: (buf: Uint8Array) => Uint8Array = (b) => crypto.getRandomValues(b)): string {
  const bytes = rng(new Uint8Array(6));
  // IEEE locally administered (bit 1 = 1), unicast (bit 0 = 0).
  bytes[0] = (bytes[0] & 0xfc) | 0x02;
  if (bytes.slice(1).every((v) => v === 0)) bytes[5] = 0x01;
  return Array.from(bytes, (v) => v.toString(16).padStart(2, "0")).join(":");
}

export function randomPrivateIp(
  rng: (buf: Uint8Array) => Uint8Array = (b) => crypto.getRandomValues(b),
): string {
  const b = rng(new Uint8Array(4));
  const choice = b[0] % 3;
  const host = 2 + (b[3] % 253); // 2..254 (avoid network, typical .1 gateway, broadcast)
  if (choice === 0) return `10.${b[1]}.${b[2]}.${host}/24`;
  if (choice === 1) return `172.${16 + (b[1] % 16)}.${b[2]}.${host}/24`;
  return `192.168.${b[2]}.${host}/24`;
}
