import { Section } from "@/components/ui/section";
import { POSTS } from "@/data/posts";

export function ProjectPosts() {
  return (
    <Section
      id="posts"
      title="Posts about this project"
      intro="How a fixed seed still gave 58 different answers in 58 runs, and what the tool got wrong on the way."
    >
      <ul className="flex flex-wrap gap-x-6 gap-y-3">
        {POSTS.map(({ site, href }) => (
          <li key={site}>
            <a
              href={href}
              className="inline-flex min-h-10 items-center text-ink underline decoration-accent decoration-1 underline-offset-4"
            >
              Read it on {site}
            </a>
          </li>
        ))}
      </ul>
    </Section>
  );
}
