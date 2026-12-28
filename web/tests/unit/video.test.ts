import { readFileSync, statSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { VIDEO } from "@/data/video";

const publicFile = (path: string) => resolve(process.cwd(), `public${path}`);

describe("the demo video", () => {
  it("is an MP4 file under 5 MB with a poster", () => {
    expect(statSync(publicFile(VIDEO.src)).size).toBeLessThan(5_000_000);
    expect(readFileSync(publicFile(VIDEO.src)).subarray(4, 8).toString()).toBe("ftyp");
    expect(readFileSync(publicFile(VIDEO.poster)).subarray(0, 2).toString("hex")).toBe("ffd8");
  });

  it("plays in the readme, which also links to its page", () => {
    const readme = readFileSync(resolve(process.cwd(), "../README.md"), "utf8");
    const demo = readme.split("## Demo")[1]?.split("\n## ")[0] ?? "";
    // GitHub shows a player only for an uploaded file whose address is alone on its line.
    expect(demo).toMatch(/^https:\/\/github\.com\/user-attachments\/assets\/[0-9a-f-]{36}$/m);
    expect(demo).toContain('href="https://whydiverge.tanisheesh.in/video"');
  });
});
