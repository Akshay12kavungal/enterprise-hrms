import React from "react";

function renderInline(text, keyPrefix = "inl") {
  const parts = [];
  const regex = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let lastIndex = 0;
  let match;
  let idx = 0;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      parts.push(
        <strong key={`${keyPrefix}-${idx++}`} className="font-semibold text-slate-900 dark:text-white">
          {token.slice(2, -2)}
        </strong>
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      parts.push(
        <code
          key={`${keyPrefix}-${idx++}`}
          className="rounded bg-slate-200/80 px-1 py-0.5 font-mono text-[11px] text-indigo-700 dark:bg-slate-800 dark:text-indigo-300"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("*") && token.endsWith("*")) {
      parts.push(
        <em key={`${keyPrefix}-${idx++}`} className="italic">
          {token.slice(1, -1)}
        </em>
      );
    }
    lastIndex = regex.lastIndex;
  }
  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }
  return parts;
}

function parseTable(lines, startIdx) {
  const headerLine = lines[startIdx];
  const sepLine = lines[startIdx + 1];
  if (!headerLine || !sepLine || !sepLine.includes("---")) return null;

  const splitRow = (line) =>
    line
      .trim()
      .replace(/^\||\|$/g, "")
      .split("|")
      .map((cell) => cell.trim());

  const headers = splitRow(headerLine);
  const rows = [];
  let i = startIdx + 2;
  while (i < lines.length && lines[i].trim().startsWith("|")) {
    rows.push(splitRow(lines[i]));
    i++;
  }
  return { headers, rows, nextIdx: i };
}

export function MarkdownContent({ content }) {
  if (!content) return null;
  const lines = String(content).split("\n");
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    // Fenced code block
    if (trimmed.startsWith("```")) {
      const lang = trimmed.slice(3).trim();
      const codeLines = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++; // skip closing fence
      blocks.push(
        <div key={`code-${i}`} className="my-2 overflow-hidden rounded-lg border border-slate-200 dark:border-slate-700">
          {lang && (
            <div className="bg-slate-100 px-3 py-1 text-[10px] font-medium uppercase text-slate-500 dark:bg-slate-800 dark:text-slate-400">
              {lang}
            </div>
          )}
          <pre className="overflow-x-auto bg-slate-900 p-3 text-xs text-slate-100">
            <code>{codeLines.join("\n")}</code>
          </pre>
        </div>
      );
      continue;
    }

    // Markdown table
    if (trimmed.startsWith("|")) {
      const tbl = parseTable(lines, i);
      if (tbl) {
        blocks.push(
          <div
            key={`tbl-${i}`}
            className="my-2 overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700"
          >
            <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-700">
              <thead className="bg-slate-100/90 dark:bg-slate-800/80">
                <tr>
                  {tbl.headers.map((h, hi) => (
                    <th
                      key={hi}
                      className="px-2.5 py-1.5 text-left font-semibold text-slate-700 whitespace-nowrap dark:text-slate-200"
                    >
                      {renderInline(h, `th-${i}-${hi}`)}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white dark:divide-slate-800 dark:bg-slate-900/50">
                {tbl.rows.map((row, ri) => (
                  <tr key={ri}>
                    {row.map((cell, ci) => (
                      <td
                        key={ci}
                        className="px-2.5 py-1.5 text-slate-700 whitespace-nowrap dark:text-slate-300"
                      >
                        {renderInline(cell, `td-${i}-${ri}-${ci}`)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        i = tbl.nextIdx;
        continue;
      }
    }

    // Headings
    if (trimmed.startsWith("### ")) {
      blocks.push(
        <h4 key={`h4-${i}`} className="mt-2.5 mb-1 text-xs font-semibold uppercase tracking-wide text-slate-800 dark:text-slate-100">
          {renderInline(trimmed.slice(4), `h4i-${i}`)}
        </h4>
      );
      i++;
      continue;
    }
    if (trimmed.startsWith("## ") || trimmed.startsWith("# ")) {
      const text = trimmed.replace(/^#+\s+/, "");
      blocks.push(
        <h3 key={`h3-${i}`} className="mt-2.5 mb-1 text-sm font-semibold text-slate-900 dark:text-white">
          {renderInline(text, `h3i-${i}`)}
        </h3>
      );
      i++;
      continue;
    }

    // Blockquote
    if (trimmed.startsWith("> ")) {
      const quoteLines = [];
      while (i < lines.length && lines[i].trim().startsWith("> ")) {
        quoteLines.push(lines[i].trim().slice(2));
        i++;
      }
      blocks.push(
        <blockquote
          key={`bq-${i}`}
          className="my-2 border-l-2 border-indigo-400 bg-indigo-50/50 py-1.5 pl-3 pr-2 text-xs text-slate-700 dark:border-indigo-500 dark:bg-indigo-950/30 dark:text-slate-300"
        >
          {renderInline(quoteLines.join(" "), `bqi-${i}`)}
        </blockquote>
      );
      continue;
    }

    // Unordered list
    if (/^[-*]\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ""));
        i++;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="my-1.5 list-disc space-y-1 pl-4 text-xs leading-relaxed">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item, `li-${i}-${idx}`)}</li>
          ))}
        </ul>
      );
      continue;
    }

    // Default paragraph
    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith("#") &&
      !lines[i].trim().startsWith("|") &&
      !lines[i].trim().startsWith("```") &&
      !lines[i].trim().startsWith("> ") &&
      !/^[-*]\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim());
      i++;
    }
    blocks.push(
      <p key={`p-${i}`} className="my-1 text-xs leading-relaxed">
        {renderInline(paraLines.join(" "), `pi-${i}`)}
      </p>
    );
  }

  return <div className="space-y-1">{blocks}</div>;
}
