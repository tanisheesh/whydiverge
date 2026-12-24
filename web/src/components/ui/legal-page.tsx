import type { ReactNode } from "react";
import { LAST_UPDATED, SITE_URL } from "@/lib/site";

interface LegalPageProps {
  title: string;
  sections: readonly { heading: string; body: ReactNode }[];
}

export function LegalPage({ title, sections }: LegalPageProps) {
  return (
    <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5 py-14">
      <h1 className="text-3xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-3 text-sm text-quiet">
        Last updated {LAST_UPDATED}. Applies to {new URL(SITE_URL).host}.
      </p>
      {sections.map(({ heading, body }) => (
        <section key={heading} className="mt-10 max-w-2xl">
          <h2 className="text-lg font-semibold">{heading}</h2>
          <p className="mt-2 leading-7 text-quiet">{body}</p>
        </section>
      ))}
    </main>
  );
}

export function LegalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} className="text-ink underline decoration-accent underline-offset-4">
      {children}
    </a>
  );
}
