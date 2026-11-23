import Markdown, { defaultUrlTransform } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import { Copy } from 'lucide-react';
import { memo } from 'react';
import 'katex/dist/katex.min.css';

const remarkPlugins = [remarkGfm, remarkMath];
const rehypePlugins = [[rehypeKatex, { trust: false, maxExpand: 500, maxSize: 10 }]];

// Accept LaTeX delimiters used by older answers, without changing examples inside code.
const latexOrCode = /(^[ \t]{0,3}([\x60~]{3,})[^\n]*(?:\n[\s\S]*?)(?:^[ \t]{0,3}\2[\x60~]*[ \t]*$|$(?![\s\S])))|(\x60+)[^\n]*?\3|\\\((.+?)\\\)|\\\[([\s\S]+?)\\\]/gm;

function normalizeMath(text) {
  return text.replace(latexOrCode, (match, fence, marker, inlineCode, inline, display) => {
    if (inline !== undefined) return '$' + inline + '$';
    if (display !== undefined) return '\n\n$$\n' + display.trim() + '\n$$\n\n';
    return match;
  });
}

function MessageContent({ text, onCopy, copyLabel, plain = false }) {
  const message = String(text ?? '');
  if (plain) return <div className="message-content message-plain">{message}</div>;

  return (
    <div className="message-content">
      <Markdown
        remarkPlugins={remarkPlugins}
        rehypePlugins={rehypePlugins}
        skipHtml
        disallowedElements={['img']}
        urlTransform={(url) => {
          const safe = defaultUrlTransform(url);
          return /^(https?:\/\/|#)/i.test(safe) ? safe : '';
        }}
        components={{
          a: ({ href, children }) => href
            ? <a href={href} target={href.startsWith('#') ? undefined : '_blank'} rel="noopener noreferrer">{children}</a>
            : <span>{children}</span>,
          table: ({ children }) => <div className="message-table-scroll" tabIndex={0}><table>{children}</table></div>,
          pre: ({ node, children }) => {
            const code = node.children[0];
            const language = code?.properties?.className?.find((name) => name.startsWith('language-'))?.slice(9);
            const value = code?.children?.[0]?.value;
            return (
              <div className="code-block">
                <div className="code-block-tools">
                  <span>{language || 'Code'}</span>
                  {typeof value === 'string' && onCopy && (
                    <button type="button" className="message-tool-button" onClick={() => onCopy(value)}>
                      <Copy size={15} aria-hidden="true" />{copyLabel}
                    </button>
                  )}
                </div>
                <pre tabIndex={0}>{children}</pre>
              </div>
            );
          },
        }}
      >
        {normalizeMath(message)}
      </Markdown>
    </div>
  );
}

export default memo(MessageContent);
