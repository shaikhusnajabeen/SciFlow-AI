"use client";

import type { ReactNode } from "react";

interface MarkdownReportProps {
  content: string;
}

type Alignment = "left" | "center" | "right";

function isSafeUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}

/**
 * Pure React inline Markdown renderer (no dangerouslySetInnerHTML).
 * Supports **bold**, *italic*, `code`, [label](https://...), and bare http(s) URLs.
 */
function renderInline(text: string, keyPrefix: string): ReactNode[] {
  const tokenRegex =
    /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^)\s]+\)|\*[^*\n]+\*|https?:\/\/[^\s)<>]+)/g;
  const nodes: ReactNode[] = [];
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let tokenIdx = 0;

  while ((match = tokenRegex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    const key = `${keyPrefix}-t-${tokenIdx++}`;

    if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      nodes.push(
        <strong key={key} className="font-semibold text-slate-900">
          {renderInline(token.slice(2, -2), key)}
        </strong>
      );
    } else if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      nodes.push(
        <code
          key={key}
          className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[0.85em] text-slate-800 print:border print:border-slate-300 print:bg-slate-50"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("[")) {
      const linkMatch = token.match(/^\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)$/);
      if (linkMatch && isSafeUrl(linkMatch[2])) {
        nodes.push(
          <a
            key={key}
            href={linkMatch[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="break-words text-blue-700 underline decoration-blue-300 underline-offset-2 hover:text-blue-900 print:text-slate-900"
          >
            {linkMatch[1]}
          </a>
        );
      } else {
        nodes.push(token);
      }
    } else if (token.startsWith("*") && token.endsWith("*") && token.length > 2) {
      nodes.push(
        <em key={key} className="italic text-slate-800">
          {renderInline(token.slice(1, -1), key)}
        </em>
      );
    } else if (token.startsWith("http://") || token.startsWith("https://")) {
      const trimmed = token.replace(/[.,;]+$/, "");
      const trailing = token.slice(trimmed.length);
      if (isSafeUrl(trimmed)) {
        nodes.push(
          <a
            key={key}
            href={trimmed}
            target="_blank"
            rel="noopener noreferrer"
            className="break-all text-blue-700 underline decoration-blue-300 underline-offset-2 hover:text-blue-900 print:text-slate-900"
          >
            {trimmed}
          </a>
        );
        if (trailing) nodes.push(trailing);
      } else {
        nodes.push(token);
      }
    } else {
      nodes.push(token);
    }

    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

function splitTableRow(line: string): string[] {
  let trimmed = line.trim();
  if (trimmed.startsWith("|")) trimmed = trimmed.slice(1);
  if (trimmed.endsWith("|")) trimmed = trimmed.slice(0, -1);
  return trimmed.split("|").map((cell) => cell.trim());
}

function isTableSeparatorLine(line: string): boolean {
  const cells = splitTableRow(line);
  return cells.length > 0 && cells.every((c) => /^:?-{2,}:?$/.test(c));
}

function parseAlignments(separatorLine: string): Alignment[] {
  return splitTableRow(separatorLine).map((cell) => {
    const left = cell.startsWith(":");
    const right = cell.endsWith(":");
    if (left && right) return "center";
    if (right) return "right";
    return "left";
  });
}

function alignClass(alignment: Alignment): string {
  if (alignment === "center") return "text-center";
  if (alignment === "right") return "text-right";
  return "text-left";
}

export function MarkdownReport({ content }: MarkdownReportProps) {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;
  let blockKey = 0;

  while (i < lines.length) {
    const rawLine = lines[i];
    const line = rawLine.trim();

    if (!line) {
      i += 1;
      continue;
    }

    const key = `b-${blockKey++}`;

    // Fenced code block
    if (line.startsWith("```")) {
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      blocks.push(
        <pre
          key={key}
          className="report-code my-4 overflow-x-auto rounded-lg border border-slate-200 bg-slate-900 p-3.5 font-mono text-xs leading-5 text-slate-100 print:overflow-visible print:whitespace-pre-wrap print:break-words print:bg-slate-50 print:text-[8.5pt] print:text-slate-900"
        >
          <code>{codeLines.join("\n")}</code>
        </pre>
      );
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(line)) {
      blocks.push(<hr key={key} className="my-6 border-slate-200" />);
      i += 1;
      continue;
    }

    // Heading (# .. ####)
    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const text = headingMatch[2].trim();
      if (level === 1) {
        blocks.push(
          <h1
            key={key}
            className="report-heading mb-4 mt-2 border-b border-slate-200 pb-3 text-2xl font-bold tracking-tight text-slate-900 print:text-[18pt]"
          >
            {renderInline(text, key)}
          </h1>
        );
      } else if (level === 2) {
        blocks.push(
          <h2
            key={key}
            className="report-heading mb-2.5 mt-7 border-b border-slate-100 pb-1.5 text-lg font-semibold text-slate-900 print:mt-5 print:border-slate-300 print:text-[12.5pt]"
          >
            {renderInline(text, key)}
          </h2>
        );
      } else if (level === 3) {
        blocks.push(
          <h3
            key={key}
            className="report-heading mb-2 mt-5 text-base font-semibold text-slate-800 print:text-[11pt]"
          >
            {renderInline(text, key)}
          </h3>
        );
      } else {
        blocks.push(
          <h4
            key={key}
            className="report-heading mb-1.5 mt-4 text-sm font-semibold text-slate-800 print:text-[10pt]"
          >
            {renderInline(text, key)}
          </h4>
        );
      }
      i += 1;
      continue;
    }

    // Blockquote
    if (line.startsWith(">")) {
      const quoteLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
        i += 1;
      }
      blocks.push(
        <blockquote
          key={key}
          className="report-quote my-4 rounded-r-lg border-l-4 border-blue-500 bg-blue-50/60 px-4 py-3 text-sm leading-6 text-slate-800 print:border-slate-500 print:bg-slate-50 print:text-[9.5pt]"
        >
          {renderInline(quoteLines.join(" "), key)}
        </blockquote>
      );
      continue;
    }

    // Markdown table
    if (
      rawLine.includes("|") &&
      i + 1 < lines.length &&
      isTableSeparatorLine(lines[i + 1])
    ) {
      const headers = splitTableRow(rawLine);
      const alignments = parseAlignments(lines[i + 1]);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].includes("|") && lines[i].trim() !== "") {
        rows.push(splitTableRow(lines[i]));
        i += 1;
      }
      blocks.push(
        <div
          key={key}
          className="report-table-wrap my-4 overflow-x-auto rounded-lg border border-slate-200 print:overflow-visible print:rounded-none print:border-slate-400"
        >
          <table className="report-table min-w-full border-collapse text-xs print:w-full print:text-[8.5pt]">
            <thead className="bg-slate-50 print:bg-slate-100">
              <tr>
                {headers.map((h, hIdx) => (
                  <th
                    key={`${key}-h-${hIdx}`}
                    className={`border-b border-slate-200 px-3 py-2 font-semibold text-slate-700 print:border-slate-400 print:px-2 print:py-1.5 ${alignClass(alignments[hIdx] ?? "left")}`}
                  >
                    {renderInline(h, `${key}-h-${hIdx}`)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 bg-white print:divide-slate-300">
              {rows.map((row, rIdx) => (
                <tr key={`${key}-r-${rIdx}`} className="print:break-inside-avoid">
                  {headers.map((_, cIdx) => (
                    <td
                      key={`${key}-r-${rIdx}-c-${cIdx}`}
                      className={`px-3 py-2 text-slate-700 print:px-2 print:py-1.5 ${alignClass(alignments[cIdx] ?? "left")}`}
                    >
                      {renderInline(row[cIdx] ?? "", `${key}-r-${rIdx}-c-${cIdx}`)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // Unordered list
    if (/^[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ul
          key={key}
          className="my-2.5 list-disc space-y-1.5 pl-6 text-sm leading-6 text-slate-800 print:text-[9.5pt] print:leading-5"
        >
          {items.map((item, idx) => (
            <li key={`${key}-li-${idx}`} className="break-words">
              {renderInline(item, `${key}-li-${idx}`)}
            </li>
          ))}
        </ul>
      );
      continue;
    }

    // Ordered list (used for References and numbered steps)
    if (/^\d+\.\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ol
          key={key}
          className="my-2.5 list-decimal space-y-2 pl-6 text-sm leading-6 text-slate-800 print:text-[9.5pt] print:leading-5"
        >
          {items.map((item, idx) => (
            <li key={`${key}-ol-${idx}`} className="break-words print:break-inside-avoid">
              {renderInline(item, `${key}-ol-${idx}`)}
            </li>
          ))}
        </ol>
      );
      continue;
    }

    // Paragraph (join consecutive plain text lines)
    const paraLines: string[] = [line];
    i += 1;
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^(#{1,4}\s+|>|[-*]\s+|\d+\.\s+|```|(-{3,}|\*{3,}|_{3,})$)/.test(lines[i].trim()) &&
      !(lines[i].includes("|") && i + 1 < lines.length && isTableSeparatorLine(lines[i + 1]))
    ) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    blocks.push(
      <p
        key={key}
        className="my-2.5 break-words text-sm leading-7 text-slate-800 print:text-[10pt] print:leading-6"
      >
        {renderInline(paraLines.join(" "), key)}
      </p>
    );
  }

  return <div className="markdown-report">{blocks}</div>;
}
