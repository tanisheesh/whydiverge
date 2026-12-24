"use client";

import { ButtonLink } from "@/components/ui/button-link";
import { MessagePage } from "@/components/ui/message-page";

interface ErrorPageProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function ErrorPage({ error, reset }: ErrorPageProps) {
  return (
    <MessagePage
      label={error.digest ? `Error ${error.digest}` : "Error"}
      title="This page could not be shown"
      text="Something failed while loading it. Try again, or go back to the home page."
    >
      <button
        type="button"
        onClick={reset}
        className="inline-flex min-h-11 items-center rounded-md bg-ink px-4 text-[15px] font-medium text-page transition-colors hover:bg-ink/85"
      >
        Try again
      </button>
      <ButtonLink href="/" variant="secondary">
        Go to the home page
      </ButtonLink>
    </MessagePage>
  );
}
