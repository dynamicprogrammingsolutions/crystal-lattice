/**
 * Closes what is still open in Markdown that is not complete yet, so that
 * the user does not see raw markup while a reply arrives.
 *
 * A code fence with no closing fence gets one at the end. A bold mark with
 * no partner gets one where its paragraph ends, which is not necessarily the
 * end of the text. What is complete is returned as it is.
 */
export function closeIncompleteMarkdown(source: string): string {
  const lines = source.split('\n');
  let inFence = false;
  // A bold mark is open in the paragraph being read; a blank line ends that paragraph.
  let boldOpen = false;
  let paragraphHasText = false;
  for (const line of lines) {
    if (FENCE.test(line)) {
      inFence = !inFence;
      continue;
    }
    if (inFence) {
      continue;
    }
    if (line.trim() === '') {
      boldOpen = false;
      paragraphHasText = false;
      continue;
    }
    paragraphHasText = true;
    if ((line.match(/\*\*/g)?.length ?? 0) % 2 === 1) {
      boldOpen = !boldOpen;
    }
  }
  if (inFence) {
    lines.push('```');
    return lines.join('\n');
  }
  if (boldOpen && paragraphHasText) {
    for (let index = lines.length - 1; index >= 0; index -= 1) {
      if (lines[index].trim() !== '') {
        lines[index] += '**';
        break;
      }
    }
  }
  return lines.join('\n');
}

const FENCE = /^[ \t]*(?:`{3,}|~{3,})/;
const DISPLAY_MATH_ON_ONE_LINE = /^[ \t]*\$\$([^$\n]+)\$\$[ \t]*$/;

/**
 * Puts display math that is written on one line, `$$ … $$`, into the form
 * with its fences on lines of their own, which is the one the parser treats
 * as a display block rather than as math inside a paragraph. Models write
 * both. Code blocks are left as they are.
 */
export function normalizeDisplayMath(source: string): string {
  let inFence = false;
  return source
    .split('\n')
    .map((line) => {
      if (FENCE.test(line)) {
        inFence = !inFence;
        return line;
      }
      if (inFence) {
        return line;
      }
      const match = DISPLAY_MATH_ON_ONE_LINE.exec(line);
      return match ? `$$\n${match[1].trim()}\n$$` : line;
    })
    .join('\n');
}
