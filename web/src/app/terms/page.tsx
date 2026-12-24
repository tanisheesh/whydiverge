import type { Metadata } from "next";
import { LegalLink, LegalPage } from "@/components/ui/legal-page";
import { CONTACT_EMAIL, REPO_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Terms of Use",
  description:
    "Terms for the whydiverge website and tool: lawful use, the GPL-3.0 licence of the source code, no warranty, and what to check before you run the tool.",
  alternates: { canonical: "/terms" },
};

const SECTIONS = [
  {
    heading: "Use of the website",
    body: "Use the site lawfully. Do not disrupt it or try to get around its protection.",
  },
  {
    heading: "Use of the tool",
    body: "whydiverge runs the command you give it, and it runs it many times. You are responsible for what that command does. Do not use it on programs that send messages, move money or delete data.",
  },
  {
    heading: "Licence",
    body: (
      <>
        The source code is at{" "}
        <LegalLink href={REPO_URL}>github.com/tanisheesh/whydiverge</LegalLink> under the GNU
        General Public License, version 3 (GPL-3.0).
      </>
    ),
  },
  {
    heading: "No warranty",
    body: "The website and the tool are provided as they are, without warranty of any kind. Check a result yourself before you rely on it.",
  },
  {
    heading: "Contact",
    body: (
      <>
        Send questions about these terms to{" "}
        <LegalLink href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</LegalLink>.
      </>
    ),
  },
];

export default function TermsPage() {
  return <LegalPage title="Terms of Use" sections={SECTIONS} />;
}
