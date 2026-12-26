import { Split } from "lucide-react";
import Link from "next/link";
import { REPO_URL, SITE_NAME, docUrl } from "@/lib/site";

const LINK = "inline-flex min-h-10 items-center text-quiet transition-colors hover:text-ink";

export function SiteHeader() {
  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-5 py-2">
        <Link href="/" className="inline-flex min-h-10 items-center gap-2 font-mono font-medium">
          <Split aria-hidden="true" size={20} strokeWidth={1.75} className="text-accent" />
          {SITE_NAME}
        </Link>
        <nav aria-label="Main" className="flex items-center gap-4 text-sm sm:gap-6">
          <Link href="/#results" className={`${LINK} max-sm:hidden`}>
            Results
          </Link>
          <Link href="/#install" className={`${LINK} max-sm:hidden`}>
            Install
          </Link>
          <Link href="/paper" className={LINK}>
            Paper
          </Link>
          <a href={docUrl("docs/USAGE.md")} className={LINK}>
            Usage
          </a>
          <a href={REPO_URL} className={LINK}>
            GitHub
          </a>
        </nav>
      </div>
    </header>
  );
}
