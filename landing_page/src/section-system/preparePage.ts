import type { PageDocument } from "../content/pageTypes";
import { loadMarkdown } from "../content/markdown";
import { resolvePublicUrlPlaceholders } from "../config/publicUrls";
import { releaseFile } from "../content/loadRelease";
import { sectionDefinitionByType } from "./registry";

export function preparePage(page: PageDocument): PageDocument {
  const prepared = {
    ...page,
    sections: page.sections.flatMap((section) => {
      const definition = sectionDefinitionByType.get(section.type);
      if (!definition) {
        return [section];
      }
      const prepared =
        definition.prepare?.(section, { loadMarkdown }) ?? section;
      return [prepared as PageDocument["sections"][number]];
    }),
  };
  return resolvePublicUrlValues(prepared) as PageDocument;
}

/**
 * `$release:<product>:<target>:<form>[:<kind>]` in an authored link names a
 * released file; its address comes from the release metadata, never from the
 * author.
 */
function resolveReleasePlaceholders(value: string): string {
  return value.replace(
    /\$release:([a-z]+):([a-z0-9-]+):([a-z-]+)(?::([a-z-]+))?/g,
    (_match, product: string, target: string, form: string, kind?: string) =>
      releaseFile(product as "manage" | "cli", target, form, kind).url,
  );
}

function resolvePublicUrlValues(value: unknown): unknown {
  if (typeof value === "string") {
    return resolveReleasePlaceholders(resolvePublicUrlPlaceholders(value));
  }
  if (Array.isArray(value)) {
    return value.map((item) => resolvePublicUrlValues(item));
  }
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, item]) => [
        key,
        resolvePublicUrlValues(item),
      ]),
    );
  }
  return value;
}
