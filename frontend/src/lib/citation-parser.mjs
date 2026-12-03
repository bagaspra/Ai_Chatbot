/**
 * Pure parser transforming inline `[Sumber: file, section, page]` tags inside
 * assistant Markdown into compact numbered reference links `[1](#sumber-1)`
 * paired with structured metadata for accessible tooltip/popover rendering.
 */

const CITATION_REGEX = /\[Sumber:\s*([^\]]+)\]/gi;
const COLLAPSED_BOLD_REGEX = /\*{4,}/g;

/**
 * Normalize Markdown artifacts that LLMs occasionally emit, such as two bold
 * spans collapsed into `****`. The split keeps both spans readable instead of
 * silently merging two headings.
 *
 * @param {string} markdown
 */
export function normalizeMarkdown(markdown) {
  if (!markdown || typeof markdown !== "string") {
    return "";
  }
  return markdown.replace(COLLAPSED_BOLD_REGEX, "**\n\n**");
}

/**
 * Parse the inner text of `[Sumber: ...]` into structured fields.
 *
 * @param {string} rawInner
 */
function parseCitationFields(rawInner) {
  const parts = rawInner
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);

  if (parts.length === 0) {
    return {
      raw: rawInner.trim(),
      sourceFile: "Dokumen Operasional",
      section: "",
      pageOrPart: "",
    };
  }

  const sourceFile = parts[0];
  const pageOrPart = parts.length >= 3 ? parts[parts.length - 1] : "";
  const section =
    parts.length >= 3
      ? parts.slice(1, -1).join(", ")
      : parts.length === 2
        ? parts[1]
        : "";

  return {
    raw: rawInner.trim(),
    sourceFile,
    section,
    pageOrPart,
  };
}

/**
 * Extract and deduplicate inline `[Sumber: ...]` citations from Markdown text.
 *
 * @param {string} markdown
 * @returns {{
 *   formattedMarkdown: string,
 *   citations: Array<{ index: number, raw: string, sourceFile: string, section: string, pageOrPart: string }>
 * }}
 */
export function extractInlineCitations(markdown) {
  if (!markdown || typeof markdown !== "string") {
    return { formattedMarkdown: "", citations: [] };
  }

  /** @type {Map<string, { index: number, raw: string, sourceFile: string, section: string, pageOrPart: string }>} */
  const byKey = new Map();
  /** @type {Array<{ index: number, raw: string, sourceFile: string, section: string, pageOrPart: string }>} */
  const citations = [];

  const formattedMarkdown = normalizeMarkdown(markdown).replace(CITATION_REGEX, (_match, inner) => {
    const cleaned = String(inner).trim();
    const key = cleaned.toLowerCase();
    let entry = byKey.get(key);
    if (!entry) {
      const fields = parseCitationFields(cleaned);
      entry = {
        index: citations.length + 1,
        ...fields,
      };
      byKey.set(key, entry);
      citations.push(entry);
    }
    return ` [${entry.index}](#sumber-${entry.index})`;
  });

  return { formattedMarkdown, citations };
}
