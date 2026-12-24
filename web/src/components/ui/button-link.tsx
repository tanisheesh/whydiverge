import type { ReactNode } from "react";

interface ButtonLinkProps {
  href: string;
  variant?: "primary" | "secondary";
  children: ReactNode;
}

const BASE =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 text-[15px] font-medium transition-colors";
const VARIANTS = {
  primary: "bg-ink text-page hover:bg-ink/85",
  secondary: "border border-line text-ink hover:bg-panel",
} as const;

export function ButtonLink({ href, variant = "primary", children }: ButtonLinkProps) {
  const external = href.startsWith("http");
  return (
    <a
      href={href}
      className={`${BASE} ${VARIANTS[variant]}`}
      {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
    >
      {children}
    </a>
  );
}
