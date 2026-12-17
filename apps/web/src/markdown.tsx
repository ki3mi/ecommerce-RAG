import { Fragment, type ReactNode } from 'react';

/**
 * Intérprete mínimo de Markdown para las respuestas del chat.
 *
 * Convierte el texto generado por el LLM en nodos React: nunca se usa
 * `dangerouslySetInnerHTML`, de modo que cualquier HTML incrustado en la
 * respuesta se muestra como texto literal (sin ejecutar scripts ni imágenes).
 * Soporta negrita, cursiva, código inline, listas con guion y saltos de línea.
 */

const BOLD = /\*\*([^*]+)\*\*/g;
const ITALIC = /(^|[^*])\*([^*\n]+)\*/g;
const CODE = /`([^`]+)`/g;
const LIST_ITEM = /^\s*[-*]\s+/;

function inline(text: string, keyBase: string): ReactNode[] {
  // Negrita → cursiva → código, en ese orden de prioridad.
  const nodes: ReactNode[] = [];
  let rest = text;
  let offset = 0;

  const pattern = new RegExp(`${BOLD.source}|${ITALIC.source}|${CODE.source}`, 'g');
  let match = pattern.exec(rest);
  while (match !== null) {
    if (match.index > offset) nodes.push(rest.slice(offset, match.index));
    const [full, bold, italicPre, italic, code] = match;
    const key = `${keyBase}-${match.index}`;
    if (bold !== undefined) {
      nodes.push(<strong key={key}>{bold}</strong>);
    } else if (italic !== undefined) {
      nodes.push(
        <Fragment key={key}>
          {italicPre}
          <em>{italic}</em>
        </Fragment>,
      );
    } else if (code !== undefined) {
      nodes.push(<code key={key}>{code}</code>);
    } else {
      nodes.push(full);
    }
    offset = match.index + full.length;
    match = pattern.exec(rest);
  }
  if (offset < rest.length) nodes.push(rest.slice(offset));
  return nodes;
}

function block(lines: string[], keyBase: string): ReactNode {
  const isList = lines.length > 0 && lines.every((line) => LIST_ITEM.test(line));
  if (isList) {
    return (
      <ul key={keyBase}>
        {lines.map((line, index) => (
          <li key={`${keyBase}-${index}`}>{inline(line.replace(LIST_ITEM, ''), `${keyBase}-${index}`)}</li>
        ))}
      </ul>
    );
  }
  return (
    <p key={keyBase}>
      {lines.map((line, index) => (
        <Fragment key={`${keyBase}-${index}`}>
          {index > 0 && <br />}
          {inline(line, `${keyBase}-${index}`)}
        </Fragment>
      ))}
    </p>
  );
}

export function ChatText({ text }: { text: string }) {
  const blocks = text.replace(/\r\n/g, '\n').split(/\n{2,}/);
  return (
    <>
      {blocks.map((paragraph, index) => block(paragraph.split('\n'), `b${index}`))}
    </>
  );
}
