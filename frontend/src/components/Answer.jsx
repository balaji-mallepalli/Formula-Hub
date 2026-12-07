import ReactMarkdown from 'react-markdown'

// One article id, optionally with a lettered sub-point: "B1.6.4", "A2.1.4.a", "A2.1.4(a)"
const ID = String.raw`[A-F]\d{1,2}(?:\.\d{1,2}){0,3}(?:\.[a-z]|\([a-z]\))?`
// "[B1.6.4]" or "[B1.6.4, C4.1]" in the model's answer
const CITATION_RE = new RegExp(String.raw`\[(${ID}(?:\s*[,;]\s*${ID})*)\]`, 'g')

// Turn each cited article into a markdown link with a "cite:" address, so the
// custom <a> renderer below can draw it as a chip.
function linkCitations(text) {
  return text.replace(CITATION_RE, (_, ids) =>
    ids
      .split(/\s*[,;]\s*/)
      // Encode so "(a)" in an id can't break the markdown link syntax
      .map((id) => `[${id}](cite:${encodeURIComponent(id)})`)
      .join(' '),
  )
}

// Find the retrieved source for a cited id: "B1.6.4" belongs to chunk "B1.6".
// Prefer the longest (most specific) matching article.
function findSource(cited, sources) {
  const id = cited.replace(/(\.[a-z]|\([a-z]\))$/, '') // "A2.1.4.a" -> "A2.1.4"
  return sources
    .filter((s) => id === s.article || id.startsWith(s.article + '.') || s.article.startsWith(id + '.'))
    .sort((a, b) => b.article.length - a.article.length)[0]
}

export default function Answer({ text, sources }) {
  const components = {
    a({ href, children }) {
      if (href?.startsWith('cite:')) {
        const source = findSource(decodeURIComponent(href.slice(5)), sources)
        const chip =
          'mx-0.5 inline-block rounded bg-f1-red/15 px-1.5 text-xs font-semibold text-f1-red align-middle'
        return source ? (
          <a
            href={source.url}
            target="_blank"
            rel="noreferrer"
            title={`${source.heading} - ${source.section}, page ${source.page}`}
            className={`${chip} hover:bg-f1-red hover:text-white`}
          >
            {children}
          </a>
        ) : (
          <span className={chip}>{children}</span>
        )
      }
      return (
        <a href={href} target="_blank" rel="noreferrer" className="text-f1-red underline">
          {children}
        </a>
      )
    },
    p: ({ children }) => <p className="mb-3 last:mb-0">{children}</p>,
    ul: ({ children }) => <ul className="mb-3 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>,
    ol: ({ children }) => <ol className="mb-3 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>,
    strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
  }

  return (
    <ReactMarkdown
      components={components}
      // Allow our "cite:" links; everything else goes through the default safe check
      urlTransform={(url) => (url.startsWith('cite:') || /^https?:/.test(url) ? url : '')}
    >
      {linkCitations(text)}
    </ReactMarkdown>
  )
}
