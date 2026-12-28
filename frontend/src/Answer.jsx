import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkBreaks from 'remark-breaks';

// Formatting only. The original answer remains unchanged in the result.
// Never render external images, raw HTML, or clickable links from generated text.
// Verified source links are rendered separately by the existing Sources component.
export default function Answer({ text }) {
  const markdown = typeof text === 'string'
    ? text.replace(/^([ \t]*)•[ \t]+/gm, '$1- ')
    : '';

  return (
    <div className="answer formatted-answer">
      <ReactMarkdown
        remarkPlugins={[remarkGfm, remarkBreaks]}
        skipHtml
        components={{
          a: ({ children }) => <span>{children}</span>,
          img: ({ alt }) => <span>{alt}</span>,
          table: ({ children }) => (
            <div className="answer-table-wrap">
              <table>{children}</table>
            </div>
          ),
        }}
      >
        {markdown}
      </ReactMarkdown>
    </div>
  );
}
