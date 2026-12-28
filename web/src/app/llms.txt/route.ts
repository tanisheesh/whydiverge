import { VIDEO } from "@/data/video";
import { CONTACT_EMAIL, DESCRIPTION, REPO_URL, SITE_NAME, SITE_URL, docUrl } from "@/lib/site";

// Keep the pages in step with sitemap.ts.
const LLMS_TXT = `# ${SITE_NAME}

> ${DESCRIPTION}

whydiverge is a command line tool for Python 3.12 and newer. It is installed with \`uv tool install git+https://github.com/tanisheesh/whydiverge\` and is not on PyPI. It reports how many runs agreed and which divergence rate that rules out. It does not prove that a program always behaves the same.

## Pages

- [Home](${SITE_URL}/): what the tool does, recorded example runs, measured results and limits
- [Paper](${SITE_URL}/paper): the preprint, with abstract, PDF and citation
- [Demo video](${SITE_URL}${VIDEO.page}): ${VIDEO.description}
- [API Docs](${SITE_URL}/api-docs): the health endpoint of this website
- [Privacy Policy](${SITE_URL}/privacy): what the website processes
- [Terms of Use](${SITE_URL}/terms): terms and licence

## Documentation

- [Usage](${docUrl("docs/USAGE.md")}): all commands and options
- [Results](${docUrl("docs/RESULTS.md")}): all measured tables
- [Architecture](${docUrl("docs/ARCHITECTURE.md")}): how the tool works and what it cannot do
- [Prior art](${docUrl("docs/research/PRIOR_ART.md")}): related tools and papers

## Source and author

- [GitHub repository](${REPO_URL})
- [Tanish Poddar](https://tanisheesh.in), ${CONTACT_EMAIL}
- [Sponsor](https://github.com/sponsors/tanisheesh)
`;

export const dynamic = "force-static";

export function GET() {
  return new Response(LLMS_TXT, {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "public, max-age=3600",
    },
  });
}
