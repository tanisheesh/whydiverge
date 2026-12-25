import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  ATTRIBUTE_OUTPUT,
  BENCHMARK_PROGRAMS,
  CONTROLS,
  PYSYNCOBJ,
  REAL_PROJECTS,
  RESULTS,
} from "@/data/content";
import { demoSource } from "@/lib/demo";
import { DESCRIPTION } from "@/lib/site";

const read = (path: string) =>
  readFileSync(new URL(`../../../${path}`, import.meta.url), "utf8").replaceAll("\r\n", "\n");

function benchmarkSection(platform: string): string {
  const after = read("docs/RESULTS.md").split(`## Benchmark on \`${platform}\``)[1] ?? "";
  return after.split("\n## ")[0] ?? "";
}

function cells(section: string, firstCell: string): string[] {
  const row = section.split("\n").find((line) => line.startsWith(`| ${firstCell} |`)) ?? "";
  return row.split("|").map((cell) => cell.trim());
}

function measured(platform: string): string[] {
  const section = benchmarkSection(platform);
  const scan = cells(section, "scan, all findings");
  const both = cells(section, "scan + attribute");
  const sets = ["one cause", "two causes", "three causes", "decoys only"].map((group) =>
    (cells(section, group)[2] ?? "").match(/\d+/g)!.slice(0, 2).map(Number),
  );
  const total = (part: 0 | 1) => sets.reduce((sum, set) => sum + (set[part] ?? 0), 0);
  return [
    (scan[3] ?? "").split(" ")[0] ?? "",
    (both[3] ?? "").split(" ")[0] ?? "",
    (both[4] ?? "").split(" ")[0] ?? "",
    `${total(0)} of ${total(1)}`,
    section.match(/programs with causes: median (\d+)/)?.[1] ?? "",
  ];
}

describe("facts on the page", () => {
  it("match the generated results", () => {
    expect(RESULTS.map((row) => row.windows)).toEqual(measured("win32"));
    expect(RESULTS.map((row) => row.linux)).toEqual(measured("linux"));
  });

  it("match the results for PySyncObj on Windows", () => {
    const section = read("docs/RESULTS.md").split("### pysyncobj on `win32`")[1] ?? "";
    const pairs = (setting: string, column: number) =>
      cells(section, setting)[column]?.match(/^\d+ of \d+/)?.[0];
    expect(PYSYNCOBJ.outputUntraced).toBe(pairs("untraced", 2));
    expect(PYSYNCOBJ.outputControlled).toBe(pairs("all controls", 2));
    expect(PYSYNCOBJ.flowControlled).toBe(pairs("all controls", 3));
  });

  it("match the results for every real project", () => {
    for (const name of REAL_PROJECTS)
      for (const platform of ["win32", "linux"]) {
        const start = `### ${name.toLowerCase()} on \`${platform}\``;
        const section = read("docs/RESULTS.md").split(start)[1] ?? "";
        expect(cells(section, "all controls")[2]).toMatch(/^0 of 29 /);
      }
  });

  it("name the size of the benchmark", () => {
    for (const { windows, linux } of [RESULTS[3]])
      expect([windows, linux].every((cell) => cell.endsWith(`of ${BENCHMARK_PROGRAMS}`))).toBe(
        true,
      );
  });

  it("show output that the usage guide has too", () => {
    const usage = read("docs/USAGE.md").split("\n");
    for (const line of ATTRIBUTE_OUTPUT) expect(usage).toContain(line);
  });

  it("list the controls that the usage guide lists", () => {
    const usage = read("docs/USAGE.md");
    for (const { name } of CONTROLS) expect(usage).toContain(`| \`${name}\` |`);
  });

  it("show the current example program", () => {
    expect(demoSource).toEqual(read("examples/orders.py").trimEnd().split("\n"));
  });

  it("have a description that search results do not cut", () => {
    expect(DESCRIPTION.length).toBeGreaterThanOrEqual(150);
    expect(DESCRIPTION.length).toBeLessThanOrEqual(160);
  });
});
