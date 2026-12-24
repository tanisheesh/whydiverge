import { describe, expect, it } from "vitest";
import { countDiffering, demoSource, firstDifference, pairsFor, settingKey } from "@/lib/demo";

describe("firstDifference", () => {
  it("returns -1 for equal runs", () => {
    expect(firstDifference({ a: ["x", "y"], b: ["x", "y"] })).toBe(-1);
    expect(firstDifference({ a: [], b: [] })).toBe(-1);
  });

  it("returns the first line that differs, not a later one", () => {
    expect(firstDifference({ a: ["x", "1", "2"], b: ["x", "3", "4"] })).toBe(1);
  });

  it("counts a missing line as a difference", () => {
    expect(firstDifference({ a: ["x"], b: ["x", "y"] })).toBe(1);
  });
});

describe("recorded runs", () => {
  it("chooses the recording for each setting", () => {
    expect(settingKey({ clock: false, hashseed: false })).toBe("none");
    expect(settingKey({ clock: true, hashseed: false })).toBe("clock");
    expect(settingKey({ clock: false, hashseed: true })).toBe("hashseed");
    expect(settingKey({ clock: true, hashseed: true })).toBe("clock,hashseed");
  });

  it("agree only when both causes are held", () => {
    expect(countDiffering(pairsFor("none"))).toBeGreaterThan(0);
    expect(countDiffering(pairsFor("clock"))).toBeGreaterThan(0);
    expect(countDiffering(pairsFor("hashseed"))).toBeGreaterThan(0);
    expect(countDiffering(pairsFor("clock,hashseed"))).toBe(0);
  });

  it("have the lines that the page points to", () => {
    expect(demoSource[4]).toContain("time.perf_counter");
    expect(demoSource[9]).toContain("in urgent");
    expect(demoSource[12]).toContain("time.time_ns");
    expect(demoSource[15]).toContain("time.perf_counter");
  });
});
