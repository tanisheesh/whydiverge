import recording from "@/data/demo-runs.json";

export type Control = "clock" | "hashseed";
export type SettingKey = keyof typeof recording.runs;

export interface RunPair {
  a: readonly string[];
  b: readonly string[];
}

export const demoSource: readonly string[] = recording.source;
export const demoOrigin = {
  python: recording.python,
  system: recording.system,
  recorded: recording.recorded,
};

export function settingKey(held: Record<Control, boolean>): SettingKey {
  if (held.clock && held.hashseed) return "clock,hashseed";
  if (held.clock) return "clock";
  return held.hashseed ? "hashseed" : "none";
}

export function pairsFor(key: SettingKey): RunPair[] {
  const runs = recording.runs[key];
  const pairs: RunPair[] = [];
  for (let index = 0; index + 1 < runs.length; index += 2) {
    pairs.push({ a: runs[index] ?? [], b: runs[index + 1] ?? [] });
  }
  return pairs;
}

/** Index of the first line that is not the same in both runs, or -1. */
export function firstDifference({ a, b }: RunPair): number {
  const length = Math.max(a.length, b.length);
  for (let index = 0; index < length; index += 1) {
    if (a[index] !== b[index]) return index;
  }
  return -1;
}

export function countDiffering(pairs: readonly RunPair[]): number {
  return pairs.filter((pair) => firstDifference(pair) !== -1).length;
}
