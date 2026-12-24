import type { Metadata } from "next";
import { LegalLink, LegalPage } from "@/components/ui/legal-page";
import { CONTACT_EMAIL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description:
    "The whydiverge website has no accounts, cookies or analytics. The tool runs on your machine and sends nothing. This page explains hosting logs and contact.",
  alternates: { canonical: "/privacy" },
};

const SECTIONS = [
  {
    heading: "What this website collects",
    body: "Nothing that you enter, because there is nothing to enter. There are no accounts, forms, analytics or advertising trackers. The demo replays recorded runs and keeps your choices only in the open page.",
  },
  {
    heading: "What the tool collects",
    body: "whydiverge runs on your own machine and sends no data anywhere. Its recordings can contain values from your program, such as names or keys. They stay on your machine, by default in the .whydiverge folder of your project or in the folder you choose with -o, until you delete them. Check a recording or report before you share it.",
  },
  {
    heading: "Hosting and third parties",
    body: "The site is hosted by Vercel, which processes technical data such as IP address, browser and time of a request to deliver and protect it. The API Docs page also loads one script from the jsDelivr network, which sees the same kind of data.",
  },
  {
    heading: "Cookies and local storage",
    body: "This website sets no cookies. The API Docs page may keep its display settings in the local storage of your browser.",
  },
  {
    heading: "Contact",
    body: (
      <>
        For questions about your data, write to{" "}
        <LegalLink href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</LegalLink>.
      </>
    ),
  },
];

export default function PrivacyPage() {
  return <LegalPage title="Privacy Policy" sections={SECTIONS} />;
}
