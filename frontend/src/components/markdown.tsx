"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const ARABIC_RUN = /([؀-ۿ][؀-ۿ\s،؟]*[؀-ۿ؟]|[؀-ۿ])/g;

/** Wrap runs of Arabic inside plain text so they get Arabic typography and isolated bidi. */
function withArabic(text: string): React.ReactNode[] {
  const parts = text.split(ARABIC_RUN);
  return parts.map((p, i) =>
    i % 2 === 1 ? (
      <bdi key={i} lang="ar" className="font-arabic text-[1.15em]">{p}</bdi>
    ) : (
      p
    ),
  );
}

function mapChildren(children: React.ReactNode): React.ReactNode {
  if (typeof children === "string") return withArabic(children);
  if (Array.isArray(children)) return children.map((c, i) => (typeof c === "string" ? <span key={i}>{withArabic(c)}</span> : c));
  return children;
}

export function Markdown({ children }: { children: string }) {
  return (
    <div className="prose-aeai">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p>{mapChildren(children)}</p>,
          li: ({ children }) => <li>{mapChildren(children)}</li>,
          td: ({ children }) => <td>{mapChildren(children)}</td>,
          th: ({ children }) => <th>{mapChildren(children)}</th>,
          strong: ({ children }) => <strong>{mapChildren(children)}</strong>,
          em: ({ children }) => <em>{mapChildren(children)}</em>,
          a: ({ children, href }) => <a href={href} className="text-emerald-700 underline" rel="noreferrer">{children}</a>,
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  );
}

/** Plain text with embedded Arabic properly wrapped (no markdown). */
export function MixedText({ children, className }: { children: string; className?: string }) {
  return <span className={className}>{withArabic(children)}</span>;
}
