const BLOCK_START = /^(#{1,6}\s|```|\s*([-*_])\s*\2\s*\2\s*$|\s*>|\s*[-*+]\s+|\s*\d+[.)]\s+)/;

function appendText(parent, value) {
  if (value) parent.append(document.createTextNode(value));
}

function renderInline(parent, source) {
  const pattern = /(\[[^\]]+\]\((?:https?:\/\/|mailto:)[^)]+\)|`[^`]+`|\*\*[^*]+\*\*|__[^_]+__|~~[^~]+~~|\*[^*]+\*|_[^_]+_)/g;
  let lastIndex = 0;
  let match;

  while ((match = pattern.exec(source)) !== null) {
    appendText(parent, source.slice(lastIndex, match.index));
    const token = match[0];
    let node;

    if (token.startsWith("`")) {
      node = document.createElement("code");
      node.className = "inline-code";
      node.textContent = token.slice(1, -1);
    } else if (token.startsWith("**") || token.startsWith("__")) {
      node = document.createElement("strong");
      renderInline(node, token.slice(2, -2));
    } else if (token.startsWith("~~")) {
      node = document.createElement("del");
      renderInline(node, token.slice(2, -2));
    } else if (token.startsWith("*") || token.startsWith("_")) {
      node = document.createElement("em");
      renderInline(node, token.slice(1, -1));
    } else {
      const linkMatch = token.match(/^\[([^\]]+)\]\((https?:\/\/|mailto:)([^)]+)\)$/);
      if (linkMatch) {
        node = document.createElement("a");
        node.textContent = linkMatch[1];
        node.href = linkMatch[2] + linkMatch[3];
        node.target = "_blank";
        node.rel = "noopener noreferrer";
      } else {
        node = document.createTextNode(token);
      }
    }

    parent.append(node);
    lastIndex = pattern.lastIndex;
  }

  appendText(parent, source.slice(lastIndex));
}

function isSpecialBlock(line) {
  return BLOCK_START.test(line);
}

export function renderMarkdown(source, onCopyCode) {
  const fragment = document.createDocumentFragment();
  const lines = String(source ?? "").replace(/\r\n?/g, "\n").split("\n");
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index++;
      continue;
    }

    if (line.trimStart().startsWith("```")) {
      const language = line.trim().slice(3).trim().split(/\s+/)[0] || "";
      index++;
      const codeLines = [];
      while (index < lines.length && !lines[index].trimStart().startsWith("```")) {
        codeLines.push(lines[index]);
        index++;
      }
      if (index < lines.length) index++;

      const block = document.createElement("div");
      block.className = "code-block";
      const header = document.createElement("div");
      header.className = "code-block-header";
      const languageLabel = document.createElement("span");
      languageLabel.textContent = language || "Code";
      const copy = document.createElement("button");
      copy.type = "button";
      copy.className = "code-copy-btn";
      copy.textContent = "نسخ الكود";
      const codeText = codeLines.join("\n");
      copy.addEventListener("click", () => onCopyCode?.(codeText, "code"));
      header.append(languageLabel, copy);
      const pre = document.createElement("pre");
      const code = document.createElement("code");
      if (/^[a-z0-9_+-]{1,24}$/i.test(language)) code.classList.add(`language-${language}`);
      code.textContent = codeText;
      pre.append(code);
      block.append(header, pre);
      fragment.append(block);
      continue;
    }

    const heading = line.match(/^(#{1,6})\s+(.+)$/);
    if (heading) {
      const element = document.createElement(`h${heading[1].length}`);
      renderInline(element, heading[2].trim());
      fragment.append(element);
      index++;
      continue;
    }

    if (/^\s*([-*_])\s*\1\s*\1\s*$/.test(line)) {
      fragment.append(document.createElement("hr"));
      index++;
      continue;
    }

    if (/^\s*>/.test(line)) {
      const quote = document.createElement("blockquote");
      while (index < lines.length && /^\s*>/.test(lines[index])) {
        const paragraph = document.createElement("p");
        renderInline(paragraph, lines[index].replace(/^\s*>\s?/, ""));
        quote.append(paragraph);
        index++;
      }
      fragment.append(quote);
      continue;
    }

    const unordered = line.match(/^\s*[-*+]\s+(.+)$/);
    const ordered = line.match(/^\s*\d+[.)]\s+(.+)$/);
    if (unordered || ordered) {
      const list = document.createElement(ordered ? "ol" : "ul");
      while (index < lines.length) {
        const itemMatch = lines[index].match(ordered ? /^\s*\d+[.)]\s+(.+)$/ : /^\s*[-*+]\s+(.+)$/);
        if (!itemMatch) break;
        const item = document.createElement("li");
        renderInline(item, itemMatch[1]);
        list.append(item);
        index++;
      }
      fragment.append(list);
      continue;
    }

    const paragraphLines = [];
    while (index < lines.length && lines[index].trim() && !isSpecialBlock(lines[index])) {
      paragraphLines.push(lines[index]);
      index++;
    }
    const paragraph = document.createElement("p");
    paragraphLines.forEach((part, partIndex) => {
      if (partIndex) paragraph.append(document.createElement("br"));
      renderInline(paragraph, part);
    });
    fragment.append(paragraph);
  }

  return fragment;
}
