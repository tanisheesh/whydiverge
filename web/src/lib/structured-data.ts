import { VIDEO } from "@/data/video";
import { DESCRIPTION, DOI, REPO_URL, SITE_NAME, SITE_URL } from "@/lib/site";

const AUTHOR_ID = "https://tanisheesh.in/#person";
const LICENSE = "https://www.gnu.org/licenses/gpl-3.0.html";

const AUTHOR = {
  "@type": "Person",
  "@id": AUTHOR_ID,
  name: "Tanish Poddar",
  url: "https://tanisheesh.in",
  sameAs: [
    "https://github.com/tanisheesh",
    "https://linkedin.com/in/tanisheesh",
    "https://orcid.org/0009-0008-3809-4192",
  ],
};

export const homeJsonLd = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": `${SITE_URL}/#website`,
      url: SITE_URL,
      name: SITE_NAME,
      description: DESCRIPTION,
      inLanguage: "en",
      publisher: { "@id": AUTHOR_ID },
    },
    {
      "@type": "SoftwareApplication",
      "@id": `${SITE_URL}/#software`,
      name: SITE_NAME,
      url: SITE_URL,
      description: DESCRIPTION,
      applicationCategory: "DeveloperApplication",
      operatingSystem: "Windows, Linux",
      softwareRequirements: "Python 3.12 or newer",
      license: LICENSE,
      isAccessibleForFree: true,
      offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
      author: { "@id": AUTHOR_ID },
    },
    {
      "@type": "SoftwareSourceCode",
      name: SITE_NAME,
      codeRepository: REPO_URL,
      identifier: `https://doi.org/${DOI}`,
      programmingLanguage: "Python",
      license: LICENSE,
      author: { "@id": AUTHOR_ID },
    },
    AUTHOR,
  ],
};

export const videoJsonLd = {
  "@context": "https://schema.org",
  "@type": "VideoObject",
  name: VIDEO.title,
  description: VIDEO.description,
  url: `${SITE_URL}${VIDEO.page}`,
  uploadDate: `${VIDEO.uploaded}T00:00:00+05:30`,
  duration: VIDEO.duration,
  contentUrl: `${SITE_URL}${VIDEO.src}`,
  thumbnailUrl: `${SITE_URL}${VIDEO.poster}`,
  publisher: AUTHOR,
};
