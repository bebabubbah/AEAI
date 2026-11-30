import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  if (process.env.AEAI_ALLOW_INDEXING === "true") {
    return { rules: { userAgent: "*", allow: "/", disallow: ["/admin", "/api"] } };
  }
  return { rules: { userAgent: "*", disallow: "/" } };
}
