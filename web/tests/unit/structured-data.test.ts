import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

import { DOI } from "@/lib/site";
import { homeJsonLd, videoJsonLd } from "@/lib/structured-data";

const read = (path: string) => readFileSync(resolve(process.cwd(), "..", path), "utf8");

describe("the video", () => {
  it("is described only on its own page", () => {
    expect(JSON.stringify(homeJsonLd)).not.toContain("VideoObject");
    expect(videoJsonLd.url).toBe("https://whydiverge.tanisheesh.in/video");
    expect(videoJsonLd.contentUrl).toBe("https://whydiverge.tanisheesh.in/whydiverge-demo.mp4");
  });
});

describe("the DOI", () => {
  it("is the same on the page, in the citation file and in the README", () => {
    expect(read("CITATION.cff")).toContain(`doi: "${DOI}"`);
    expect(read("README.md")).toContain(`https://doi.org/${DOI}`);
  });

  it("identifies the source code in the structured data", () => {
    const code = homeJsonLd["@graph"].find((item) => item["@type"] === "SoftwareSourceCode");
    expect(code).toMatchObject({ identifier: `https://doi.org/${DOI}` });
  });
});
