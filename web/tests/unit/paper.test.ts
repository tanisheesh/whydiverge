import { existsSync, readFileSync, statSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { PAPER, PAPER_BIBTEX } from "@/data/paper";

const root = (path: string) => resolve(process.cwd(), "..", path);
const read = (path: string) => readFileSync(root(path), "utf8").replaceAll("\r\n", "\n");

describe("the paper page", () => {
  it("has the title and the abstract of the draft", () => {
    const draft = read("docs/paper/draft.md");
    expect(draft.startsWith(`# ${PAPER.title}\n`)).toBe(true);
    const abstract = draft.match(/\*\*Abstract\.\*\*\s*([\s\S]+?)\n\s*---/)?.[1] ?? "";
    expect(PAPER.abstract).toBe(abstract.replaceAll(/\s+/g, " ").trim());
  });

  it("names the DOI that Zenodo gave to the paper", () => {
    expect(read("docs/paper/zenodo.json")).toContain(PAPER.doi);
    expect(read("README.md")).toContain(PAPER.doi);
    expect(PAPER_BIBTEX).toContain(`doi       = {${PAPER.doi}}`);
  });

  it("links to a PDF that exists", () => {
    const file = root(`web/public${PAPER.pdf}`);
    expect(existsSync(file)).toBe(true);
    expect(statSync(file).size).toBeGreaterThan(50_000);
    expect(readFileSync(file).subarray(0, 5).toString()).toBe("%PDF-");
  });
});
