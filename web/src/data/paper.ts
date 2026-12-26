import { SITE_URL } from "@/lib/site";

/** The preprint. tests/unit/paper.test.ts compares it with docs/paper/draft.md and zenodo.json. */
export const PAPER = {
  title: "Which source of non-determinism made these two runs differ?",
  abstract:
    "Two runs of the same program can differ because of the clock, random numbers, hash seeds, thread scheduling and other sources. A static scan lists candidates, and a trace shows where runs part, but neither shows which source is responsible. We present whydiverge, a tool that tests this for Python programs by experiment. It holds sources fixed, runs the program again, and uses delta debugging to find a minimal set of controls that makes the runs agree. Each result states the divergence rate that it rules out. The parts of the method are known, and we contribute their combination and its evaluation. On 52 small programs with known causes, the tool finds exactly the right set for 51 on Windows and all 52 on Linux, and raises the precision of a static scan from 70% to 99%. Earlier versions did worse, and the tool was corrected on the same programs. On six real projects, no output differed in 29 pairs of runs with all controls on. In PySyncObj on Windows, the control flow still differs. In NetworkX, a fixed seed is not enough, because one algorithm also depends on string hashing. Rare causes are the main limit: in simulated searches, a cause that shows in 5% of the runs is almost always found, one that shows in 1% usually is not. An answer takes hundreds of program runs, and tight loops run 16 to 39 times slower.",
  doi: "10.5281/zenodo.25671232",
  published: "2026-12-27",
  pdf: "/paper.pdf",
} as const;

export const PAPER_URL = `https://doi.org/${PAPER.doi}`;

export const PAPER_BIBTEX = `@misc{tanisheesh_whydiverge_paper,
  author    = {Poddar, Tanish},
  title     = {${PAPER.title}},
  year      = {${PAPER.published.slice(0, 4)}},
  publisher = {Zenodo},
  doi       = {${PAPER.doi}},
  url       = {${PAPER_URL}},
  note      = {Preprint}
}`;

export const paperJsonLd = {
  "@context": "https://schema.org",
  "@type": "ScholarlyArticle",
  headline: PAPER.title,
  abstract: PAPER.abstract,
  datePublished: PAPER.published,
  creativeWorkStatus: "Preprint",
  identifier: PAPER_URL,
  url: `${SITE_URL}/paper`,
  license: "https://creativecommons.org/licenses/by/4.0/",
  author: {
    "@type": "Person",
    name: "Tanish Poddar",
    url: "https://tanisheesh.in",
    sameAs: "https://orcid.org/0009-0008-3809-4192",
  },
};
