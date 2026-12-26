import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button-link";
import { CopyButton } from "@/components/ui/copy-button";
import { PAPER, PAPER_BIBTEX, PAPER_URL, paperJsonLd } from "@/data/paper";
import { SITE_URL } from "@/lib/site";

// Google Scholar reads the citation_* tags, and wants the PDF in the folder of the page.
export const metadata: Metadata = {
  title: "Paper: which source made two runs differ?",
  description:
    "Preprint on finding by experiment which clock, seed or thread makes two runs of a Python program differ, tested on 52 small programs and six real projects.",
  alternates: { canonical: "/paper" },
  other: {
    citation_title: PAPER.title,
    citation_author: "Poddar, Tanish",
    citation_publication_date: PAPER.published.replaceAll("-", "/"),
    citation_doi: PAPER.doi,
    citation_pdf_url: `${SITE_URL}${PAPER.pdf}`,
  },
};

export default function PaperPage() {
  return (
    <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5 py-14">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(paperJsonLd).replace(/</g, "\\u003c") }}
      />
      <h1 className="max-w-3xl text-3xl font-semibold tracking-tight">{PAPER.title}</h1>
      <p className="mt-3 text-sm text-quiet">
        Tanish Poddar, <time dateTime={PAPER.published}>{PAPER.published}</time>. Preprint.
      </p>
      <div className="mt-6 flex flex-wrap gap-3">
        <ButtonLink href={PAPER.pdf}>Read the PDF</ButtonLink>
        <ButtonLink href={PAPER_URL} variant="secondary">
          Record on Zenodo
        </ButtonLink>
      </div>
      <section className="mt-10 max-w-2xl">
        <h2 className="text-lg font-semibold">Abstract</h2>
        <p className="mt-2 leading-7 text-quiet">{PAPER.abstract}</p>
      </section>
      <section className="mt-10 max-w-2xl">
        <div className="flex items-center justify-between gap-4">
          <h2 className="text-lg font-semibold">Cite this paper</h2>
          <CopyButton text={PAPER_BIBTEX} />
        </div>
        <pre
          tabIndex={0}
          aria-label="BibTeX entry"
          className="mt-3 overflow-x-auto border border-line p-4 text-xs leading-6"
        >
          {PAPER_BIBTEX}
        </pre>
      </section>
    </main>
  );
}
