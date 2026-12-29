import { defineCollection, z } from "astro:content";

const pages = defineCollection({
  type: "data",
  schema: z
    .object({
      seo: z
        .object({
          title: z.string().optional(),
          description: z.string().optional(),
        })
        .optional(),
      nav: z
        .array(
          z.object({
            label: z.string(),
            href: z.string(),
          }),
        )
        .optional(),
      sections: z.array(
        z
          .object({
            type: z.string(),
          })
          .passthrough(),
      ),
    })
    .passthrough(),
});

const markdown = defineCollection({
  type: "content",
  schema: z.object({}).passthrough(),
});

const desktopRelease = z.object({
  product: z.string(),
  version: z.string(),
  buildNumber: z.number().int().positive(),
  minimumMacos: z.string(),
  architectures: z.array(z.string()).min(1),
  dmg: z.object({
    filename: z.string(),
    url: z.string().url(),
    sha256: z.string().regex(/^[0-9a-f]{64}$/),
  }),
});

// A product as its release publishes it: every file with its address and
// digest. Written by the release, never by hand.
const releasedProduct = z.object({
  product: z.string(),
  version: z.string(),
  // The tool's build of the version, from its second build on.
  buildNumber: z.number().int().positive().optional(),
  tag: z.string(),
  cliVersion: z.string().optional(),
  sourceCommit: z.string().optional(),
  unsigned: z.array(z.string()).optional(),
  files: z
    .array(
      z.object({
        target: z.string(),
        form: z.string(),
        kind: z.string(),
        name: z.string(),
        url: z.string().url(),
        bytes: z.number().int().nonnegative(),
        sha256: z.string().regex(/^[0-9a-f]{64}$/),
      }),
    )
    .min(1),
});

const releases = defineCollection({
  type: "data",
  schema: z.union([desktopRelease, releasedProduct]),
});

export const collections = { pages, markdown, releases };
