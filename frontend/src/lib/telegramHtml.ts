import { createElement } from "react";
import type { ReactNode } from "react";

// Tags Telegram supports in parse_mode=HTML (the subset we render in the preview)
const ALLOWED = new Set([
  "b",
  "strong",
  "i",
  "em",
  "u",
  "ins",
  "s",
  "strike",
  "del",
  "code",
  "pre",
  "a",
]);

const TAG_SPLIT = /(<\/?[a-zA-Z]+(?:\s[^>]*)?>)/g;

export function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function decodeEntities(text: string): string {
  return text
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, "&");
}

// Visible text length (tags removed, entities decoded): what Telegram counts for captions
export function visibleLength(html: string): number {
  return decodeEntities(html.replace(/<[^>]+>/g, "")).length;
}

interface Frame {
  tag: string | null;
  href?: string;
  children: ReactNode[];
}

function build(frame: Frame, key: number): ReactNode {
  const props = { key };
  switch (frame.tag) {
    case "b":
    case "strong":
      return createElement("strong", props, ...frame.children);
    case "i":
    case "em":
      return createElement("em", props, ...frame.children);
    case "u":
    case "ins":
      return createElement("u", props, ...frame.children);
    case "s":
    case "strike":
    case "del":
      return createElement("s", props, ...frame.children);
    case "code":
      return createElement(
        "code",
        { ...props, className: "rounded bg-black/30 px-1" },
        ...frame.children,
      );
    case "pre":
      return createElement(
        "pre",
        { ...props, className: "rounded bg-black/30 p-2 my-1" },
        ...frame.children,
      );
    case "a": {
      const safe = frame.href && /^(https?:|tg:|mailto:)/i.test(frame.href);
      return createElement(
        "a",
        {
          ...props,
          href: safe ? frame.href : undefined,
          target: "_blank",
          rel: "noopener noreferrer",
          className: "text-sky-400 hover:underline",
        },
        ...frame.children,
      );
    }
    default:
      return createElement("span", props, ...frame.children);
  }
}

// Renders the Telegram HTML subset as React nodes (never uses innerHTML)
export function renderTelegramHtml(source: string): ReactNode {
  const stack: Frame[] = [{ tag: null, children: [] }];
  let key = 0;

  const closeTop = () => {
    const frame = stack.pop() as Frame;
    stack[stack.length - 1].children.push(build(frame, key++));
  };

  for (const part of source.split(TAG_SPLIT)) {
    if (!part) continue;

    const tagMatch = part.match(/^<(\/?)([a-zA-Z]+)((?:\s[^>]*)?)>$/);
    const name = tagMatch?.[2].toLowerCase();

    if (tagMatch && name && ALLOWED.has(name)) {
      if (tagMatch[1] === "/") {
        if (stack.length > 1 && stack[stack.length - 1].tag === name) {
          closeTop();
        }
      } else {
        const href = tagMatch[3].match(/href\s*=\s*"([^"]*)"/i)?.[1];
        stack.push({ tag: name, href, children: [] });
      }
    } else {
      stack[stack.length - 1].children.push(decodeEntities(part));
    }
  }

  while (stack.length > 1) closeTop();
  return stack[0].children;
}
