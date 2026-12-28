import type { MetadataRoute } from "next";
import { VIDEO } from "@/data/video";
import { HOME_UPDATED, LAST_UPDATED, SITE_URL } from "@/lib/site";

// Give a page its own date when it changes on its own. Never use the build time.
export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: SITE_URL, lastModified: HOME_UPDATED, changeFrequency: "monthly", priority: 1 },
    { url: `${SITE_URL}/paper`, lastModified: LAST_UPDATED, priority: 0.8 },
    {
      url: `${SITE_URL}${VIDEO.page}`,
      lastModified: HOME_UPDATED,
      priority: 0.7,
      videos: [
        {
          title: VIDEO.title,
          description: VIDEO.description,
          thumbnail_loc: `${SITE_URL}${VIDEO.poster}`,
          content_loc: `${SITE_URL}${VIDEO.src}`,
          publication_date: VIDEO.uploaded,
        },
      ],
    },
    { url: `${SITE_URL}/api-docs`, lastModified: HOME_UPDATED, priority: 0.3 },
    { url: `${SITE_URL}/privacy`, lastModified: LAST_UPDATED, priority: 0.3 },
    { url: `${SITE_URL}/terms`, lastModified: LAST_UPDATED, priority: 0.3 },
  ];
}
