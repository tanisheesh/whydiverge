import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { POSTS } from "@/data/posts";

const readme = readFileSync(resolve(process.cwd(), "../README.md"), "utf8");
const section = readme.split("## Posts about this project")[1]?.split("\n## ")[0] ?? "";

describe("the posts about the project", () => {
  it("are the same on the website and in the readme", () => {
    const badges = [...section.matchAll(/<a href="([^"]+)"><img [^>]*alt="([^"]+)"><\/a>/g)];
    expect(badges.map(([, href, site]) => ({ site, href }))).toEqual([...POSTS]);
  });

  it("have one secure link for each site", () => {
    expect(new Set(POSTS.map(({ site }) => site)).size).toBe(POSTS.length);
    expect(new Set(POSTS.map(({ href }) => href)).size).toBe(POSTS.length);
    expect(POSTS.every(({ href }) => new URL(href).protocol === "https:")).toBe(true);
  });
});
