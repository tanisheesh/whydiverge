import { Play } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { Section } from "@/components/ui/section";
import { VIDEO } from "@/data/video";

// Google lists a video only from a page that is about it, so the player is on its own page.
export function DemoVideo() {
  return (
    <Section id="video" title="Want the short version?" intro={VIDEO.description}>
      <Link
        href={VIDEO.page}
        className="relative block overflow-hidden rounded-md border border-line"
      >
        <Image
          src={VIDEO.poster}
          alt="A frame of the demo video: two runs of the same program print different lines."
          width={1280}
          height={720}
          sizes="(min-width: 1024px) 984px, 100vw"
          className="w-full"
        />
        <span className="absolute bottom-4 left-4 inline-flex min-h-11 items-center gap-2 rounded-md bg-accent px-4 text-[15px] font-medium text-accent-ink">
          <Play aria-hidden="true" size={16} />
          Watch the 23-second video
        </span>
      </Link>
    </Section>
  );
}
