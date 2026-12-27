import { readFileSync } from "node:fs";
import { join } from "node:path";
import { load } from "js-yaml";

/**
 * A file of a released product, as `src/content/releases/<product>.yaml` names
 * it: written by the release from what the download domain serves, and read
 * here so that no page carries a second copy of an address or a digest.
 */
export type ReleasedFile = {
  target: string;
  form: string;
  kind: string;
  name: string;
  url: string;
  bytes: number;
  sha256: string;
};

export type ProductRelease = {
  product: string;
  version: string;
  tag: string;
  cliVersion?: string;
  sourceCommit?: string;
  /** What is not signed, in the release's words. */
  unsigned?: string[];
  files: ReleasedFile[];
};

export type ReleaseProduct = "manage" | "cli";

export function loadRelease(product: ReleaseProduct): ProductRelease {
  const path = join(
    process.cwd(),
    "src",
    "content",
    "releases",
    `${product}.yaml`,
  );
  const parsed = load(readFileSync(path, "utf8"));
  if (!isProductRelease(parsed)) {
    throw new Error(`Invalid release metadata: ${path}`);
  }
  return parsed;
}

/** A released file by its target, form and (where a form has more than one
 * file) kind; without a kind, the first of the form. */
export function releaseFile(
  product: ReleaseProduct,
  target: string,
  form: string,
  kind?: string,
): ReleasedFile {
  const release = loadRelease(product);
  const file = release.files.find(
    (item) =>
      item.target === target &&
      item.form === form &&
      (!kind || item.kind === kind),
  );
  if (!file) {
    throw new Error(
      `${product} ${release.version} has no file for ${target} (${form}${kind ? `, ${kind}` : ""})`,
    );
  }
  return file;
}

function isProductRelease(value: unknown): value is ProductRelease {
  if (!value || typeof value !== "object") return false;
  const release = value as Partial<ProductRelease>;
  return (
    typeof release.product === "string" &&
    typeof release.version === "string" &&
    typeof release.tag === "string" &&
    Array.isArray(release.files) &&
    release.files.every(
      (file) =>
        file &&
        typeof file.target === "string" &&
        typeof file.form === "string" &&
        typeof file.kind === "string" &&
        typeof file.name === "string" &&
        typeof file.url === "string" &&
        typeof file.sha256 === "string",
    )
  );
}
