// What Mirror's Touch and Feel panes show of the sim's touch pads and air sensor, kept as Mirror wrote them
// (physical-ai sdk/apps/mirror/src/readings.ts), so the mirror and Mirror read the same messages the same way.

const airFields = [
  ['CO₂', 'ppm', 'co2_ppm'],
  ['PM2.5', 'µg/m³', 'pm2_5'],
  ['Temperature', '°C', 'temperature_c', 'temperature'],
  ['Humidity', '%', 'humidity_pct', 'humidity'],
] as const;

/** An air/state message as label and value rows, rounded to a tenth, in a fixed order. */
export function airReadings(message: unknown): [string, string][] {
  if (!message || typeof message !== 'object') return [];
  const data = message as Record<string, unknown>;
  return airFields.flatMap(([label, unit, ...keys]): [string, string][] => {
    const n = keys.map((key) => data[key]).find(Number.isFinite);
    return typeof n === 'number' ? [[label, Math.round(n * 10) / 10 + ' ' + unit]] : [];
  });
}

/** A controls/touch message in words: which pads are touched. */
export function touchReading(message: unknown) {
  const data = message as { active_names?: unknown; name?: unknown; source?: unknown };
  const names = Array.isArray(data?.active_names) ? data.active_names.filter((n) => typeof n === 'string') : [];
  const pad = names.join(', ') || data?.name || data?.source;
  return typeof pad === 'string' ? 'Touched · ' + pad : 'Touch detected';
}

/** A value with its long strings and lists cut short, to be shown: a camera frame's base64 is not read by a person. */
export function shortened(value: unknown, depth = 0): unknown {
  if (typeof value === 'string') return value.length > 160 ? `${value.slice(0, 48)}… (${value.length.toLocaleString('en')} characters)` : value;
  if (depth > 12 || value === null || typeof value !== 'object') return value;
  if (Array.isArray(value)) {
    const head = value.slice(0, 64).map((one) => shortened(one, depth + 1));
    return value.length > 64 ? [...head, `… ${value.length - 64} more`] : head;
  }
  return Object.fromEntries(Object.entries(value).map(([key, one]) => [key, shortened(one, depth + 1)]));
}
