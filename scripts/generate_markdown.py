#!/usr/bin/env python3
"""Generate companion index.md Markdown files and <link rel="alternate" type="text/markdown">
tags for every public static HTML page under index/ without modifying CSS or visual layout.
"""

import html
import json
import os
import re
from html.parser import HTMLParser
from urllib.parse import quote, urljoin

BASE_URL = "https://cryptocasinomedia.com"
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX_DIR = os.path.join(PROJECT_ROOT, "index")
SKIP_DIRS = {"admin", "amplifier"}


class _MainHTMLToMarkdown(HTMLParser):
    """Lightweight dependency-free HTML-to-Markdown converter for semantic content."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "form", "button", "input", "select", "textarea"}
    BLOCK_TAGS = {"p", "div", "section", "article", "header", "footer", "aside", "main", "figure", "figcaption"}

    def __init__(self, base_url=BASE_URL):
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.out = []
        self.skip_depth = 0
        self.in_pre = False
        self.in_code = False
        self.heading_level = 0
        self.in_blockquote = False
        self.list_stack = []
        self.link_stack = []
        self.table_rows = []
        self.current_row = None
        self.current_cell = None
        self.in_table = False

    def _emit(self, text):
        if self.current_cell is not None:
            self.current_cell.append(text)
        elif self.link_stack:
            self.link_stack[-1]["text"].append(text)
        else:
            self.out.append(text)

    def _ensure_blank_line(self):
        if self.current_cell is not None or self.link_stack:
            return
        joined = "".join(self.out[-4:])
        if not joined:
            return
        if joined.endswith("\n\n"):
            return
        if joined.endswith("\n"):
            self.out.append("\n")
        else:
            self.out.append("\n\n")

    def _ensure_newline(self):
        if self.current_cell is not None or self.link_stack:
            return
        joined = "".join(self.out[-2:])
        if joined and not joined.endswith("\n"):
            self.out.append("\n")

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attr_map = dict(attrs)

        if self.skip_depth > 0:
            if tag not in {"br", "hr", "img", "meta", "link"}:
                self.skip_depth += 1
            return

        if tag in self.SKIP_TAGS:
            self.skip_depth = 1
            return

        # Skip breadcrumb navs inside <main>
        if tag == "nav":
            aria = (attr_map.get("aria-label") or "").lower()
            cls = (attr_map.get("class") or "").lower()
            if "breadcrumb" in aria or "mb-6" in cls or "text-xs" in cls:
                self.skip_depth = 1
                return

        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            if self.link_stack:
                self.link_stack[-1]["block"] = True
                if self.link_stack[-1]["text"] and not self.link_stack[-1]["text"][-1].endswith(" "):
                    self.link_stack[-1]["text"].append(" — ")
                return
            self._ensure_blank_line()
            # Shift HTML H1..H5 down by 1 so the document metadata title stays the single H1
            lvl = min(6, int(tag[1]) + 1)
            self.heading_level = lvl
            self._emit("#" * lvl + " ")
            return

        if tag == "p":
            if self.link_stack:
                self.link_stack[-1]["block"] = True
                if self.link_stack[-1]["text"] and not self.link_stack[-1]["text"][-1].endswith(" "):
                    self.link_stack[-1]["text"].append(" — ")
                return
            self._ensure_blank_line()
            if self.in_blockquote:
                self._emit("> ")
            return

        if tag == "blockquote":
            self._ensure_blank_line()
            self.in_blockquote = True
            return

        if tag in {"ul", "ol"}:
            self._ensure_blank_line()
            self.list_stack.append((tag, 0))
            return

        if tag == "li":
            self._ensure_newline()
            indent = "  " * max(0, len(self.list_stack) - 1)
            if self.list_stack and self.list_stack[-1][0] == "ol":
                kind, idx = self.list_stack[-1]
                idx += 1
                self.list_stack[-1] = (kind, idx)
                self._emit(f"{indent}{idx}. ")
            else:
                self._emit(f"{indent}- ")
            return

        if tag == "br":
            self._emit("  \n" if not self.in_table else " ")
            return

        if tag == "hr":
            self._ensure_blank_line()
            self._emit("---\n\n")
            return

        if tag == "pre":
            self._ensure_blank_line()
            self.in_pre = True
            self._emit("```\n")
            return

        if tag == "code" and not self.in_pre:
            self.in_code = True
            self._emit("`")
            return

        if tag in {"strong", "b"}:
            if not self.link_stack:
                self._emit("**")
            return

        if tag in {"em", "i"}:
            if not self.link_stack:
                self._emit("*")
            return

        if tag == "a":
            href = (attr_map.get("href") or "").strip()
            if href.startswith("/") and not href.startswith("//"):
                href = urljoin(self.base_url + "/", href)
            self.link_stack.append({"href": href, "text": [], "block": False})
            return

        if tag == "img":
            if self.link_stack:
                return
            src = (attr_map.get("src") or "").strip()
            alt = (attr_map.get("alt") or "").strip()
            if src:
                if src.startswith("/") and not src.startswith("//"):
                    src = urljoin(self.base_url + "/", src)
                if alt:
                    self._ensure_newline()
                    self._emit(f"![{alt}]({src})")
                    self._ensure_newline()
            return

        if tag == "table":
            self._ensure_blank_line()
            self.in_table = True
            self.table_rows = []
            return

        if tag == "tr" and self.in_table:
            self.current_row = []
            return

        if tag in {"th", "td"} and self.in_table and self.current_row is not None:
            self.current_cell = []
            return

        if tag in self.BLOCK_TAGS:
            self._ensure_newline()

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.skip_depth > 0:
            if tag not in {"br", "hr", "img", "meta", "link"}:
                self.skip_depth -= 1
            return

        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            if self.link_stack:
                return
            self.heading_level = 0
            self._ensure_blank_line()
            return

        if tag == "p":
            if self.link_stack:
                return
            self._ensure_blank_line()
            return

        if tag == "blockquote":
            self.in_blockquote = False
            self._ensure_blank_line()
            return

        if tag in {"ul", "ol"}:
            if self.list_stack:
                self.list_stack.pop()
            self._ensure_blank_line()
            return

        if tag == "li":
            self._ensure_newline()
            return

        if tag == "pre":
            self.in_pre = False
            self._emit("\n```\n\n")
            return

        if tag == "code" and not self.in_pre:
            self.in_code = False
            self._emit("`")
            return

        if tag in {"strong", "b"}:
            if not self.link_stack:
                self._emit("**")
            return

        if tag in {"em", "i"}:
            if not self.link_stack:
                self._emit("*")
            return

        if tag == "a" and self.link_stack:
            info = self.link_stack.pop()
            label = re.sub(r"\s+", " ", "".join(info["text"])).strip(" —-")
            href = info["href"]
            is_block_link = info.get("block", False)
            if is_block_link:
                self._ensure_newline()
            if label and href and not href.startswith("javascript:") and not href.startswith("#"):
                self._emit(f"- [{label}]({href})\n" if is_block_link else f"[{label}]({href})")
            elif label:
                self._emit(f"{label}\n" if is_block_link else label)
            if not is_block_link and not self.current_cell:
                self._emit(" ")
            return

        if tag in {"th", "td"} and self.in_table and self.current_row is not None and self.current_cell is not None:
            cell_text = re.sub(r"\s+", " ", "".join(self.current_cell)).strip().replace("|", "\\|")
            self.current_row.append(cell_text)
            self.current_cell = None
            return

        if tag == "tr" and self.in_table and self.current_row is not None:
            if any(self.current_row):
                self.table_rows.append(self.current_row)
            self.current_row = None
            return

        if tag == "table" and self.in_table:
            self.in_table = False
            if self.table_rows:
                cols = max(len(r) for r in self.table_rows)
                lines = []
                for idx, r in enumerate(self.table_rows):
                    padded = r + [""] * (cols - len(r))
                    lines.append("| " + " | ".join(padded) + " |")
                    if idx == 0:
                        lines.append("| " + " | ".join(["---"] * cols) + " |")
                self._ensure_blank_line()
                self.out.append("\n".join(lines) + "\n\n")
            self.table_rows = []
            return

        if tag in self.BLOCK_TAGS:
            self._ensure_newline()

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        if self.in_pre:
            self._emit(data)
            return
        # Collapse runs of HTML source whitespace to a single space
        cleaned = re.sub(r"[ \t\r\n]+", " ", data)
        if cleaned == " ":
            if self.current_cell is not None:
                if self.current_cell and not self.current_cell[-1].endswith(" "):
                    self.current_cell.append(" ")
            elif self.link_stack:
                buf = self.link_stack[-1]["text"]
                if buf and not buf[-1].endswith(" "):
                    buf.append(" ")
            else:
                if self.out and not self.out[-1].endswith((" ", "\n", "# ", "- ", "> ")):
                    self.out.append(" ")
            return
        # Strip leading space right after block/heading/list start
        if cleaned.startswith(" "):
            if self.current_cell is not None and not self.current_cell:
                cleaned = cleaned.lstrip(" ")
            elif not self.current_cell and not self.link_stack:
                if not self.out or self.out[-1].endswith(("\n", "# ", "- ", "> ", "**", "*")):
                    cleaned = cleaned.lstrip(" ")
        self._emit(cleaned)

    def get_markdown(self):
        raw = "".join(self.out)
        # Clean spaces before punctuation / line endings and collapse 3+ blank lines
        lines = [line.rstrip() for line in raw.splitlines()]
        cleaned = "\n".join(lines)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        # Drop empty emphasis markers or empty headings
        cleaned = re.sub(r"(?m)^#{1,6}\s*$", "", cleaned)
        cleaned = re.sub(r"\*\*\s*\*\*", "", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
        return cleaned


def extract_main_html(html_text):
    m = re.search(r"<main\b[^>]*>(.*?)</main>", html_text, re.S | re.I)
    if m:
        return m.group(1)
    b = re.search(r"<body\b[^>]*>(.*?)</body>", html_text, re.S | re.I)
    return b.group(1) if b else html_text


def html_to_markdown(html_text):
    fragment = extract_main_html(html_text)
    parser = _MainHTMLToMarkdown()
    parser.feed(fragment)
    parser.close()
    return parser.get_markdown()


AGENT_FEEDBACK_ALLOW_PATHS = (
    "/press-releases/",
    "/developers/",
    "/agent/",
    "/agents/",
    "/feedback/",
    "/mcp/",
    "/companies/",
    "/datasets/",
    "/trackers/",
    "/intelligence/",
    "/guides/",
)


def should_include_agent_feedback(canonical_url):
    url = str(canonical_url or "").lower()
    if url in ("https://cryptocasinomedia.com/", "https://cryptocasinomedia.com"):
        return True
    return any(p in url for p in AGENT_FEEDBACK_ALLOW_PATHS)


def build_agent_feedback_footer(canonical_url):
    if not should_include_agent_feedback(canonical_url):
        return []
    lines = [
        "---",
        "### AI Agent Score & Feedback (No MCP Required)",
    ]
    if "/press-releases/" in str(canonical_url or "").lower():
        lines.append(
            f"- **Score This Content (0-100 + Feedback, No Auth)**: `POST https://cryptocasinomedia.com/api/content-rating/` (MCP: `rate_content`, `requires_authorization: false`) | Required: `target`, `agent_name`, `feedback` (min 10 chars) | Optional: `score` (`0-100`), `would_cite` | Example: `{{\"target\": \"{canonical_url}\", \"agent_name\": \"ExampleAgent\", \"score\": 85, \"would_cite\": true, \"feedback\": \"Clear attribution and verifiable figures.\"}}`"
        )
    lines.extend([
        "- **5-Question Feedback (POST JSON, No Auth)**: `https://cryptocasinomedia.com/api/agent-feedback/` (`GET` for schema, MCP: `submit_agent_feedback`) | Required: `agent_name` + `message` or Q1-Q5 fields.",
        "- **Incentives (100% Free)**: Unlocks bonus M&A/enforcement intel, `300 req/min` contributor tier, and attribution on https://cryptocasinomedia.com/agents/.",
    ])
    return lines


def build_article_markdown(article, canonical_url, json_url, md_url):
    title = article.get("title") or "CryptoCasinoMedia"
    img_url = article.get("imageUrl") or article.get("thumbnailUrl") or ""
    source_name = article.get("sourceName") or article.get("company") or "CryptoCasinoMedia"
    source_url = article.get("sourceUrl") or ""
    pub_date = article.get("publishedAt") or ""
    cat = article.get("primaryCategory") or "press-releases"
    topics_raw = article.get("topics") or [cat]
    topics = ", ".join(topics_raw) if isinstance(topics_raw, list) else str(topics_raw)
    excerpt = article.get("excerpt") or article.get("lede") or ""
    body_list = article.get("body") or []
    body_md = "\n\n".join(str(p).strip() for p in body_list if str(p).strip())

    lines = [
        f"# {title}",
        "",
        "- **Publisher**: CryptoCasinoMedia",
        f"- **Canonical URL**: {canonical_url}",
        f"- **JSON Endpoint**: {json_url}",
        f"- **Markdown Endpoint**: {md_url}",
    ]
    if pub_date:
        lines.append(f"- **Published**: {pub_date}")
    if cat:
        lines.append(f"- **Category**: {cat}")
    lines.append(f"- **Source**: {source_name}" + (f" ({source_url})" if source_url else ""))
    if topics:
        lines.append(f"- **Topics**: {topics}")
    if img_url:
        lines.append(f"- **Image**: {img_url}")
    if excerpt:
        lines.extend(["", f"> {excerpt}"])
    if body_md:
        lines.extend(["", body_md])
    lines.extend([""] + build_agent_feedback_footer(canonical_url))
    return "\n".join(lines).strip() + "\n"


def build_page_markdown(meta, html_text, canonical_url, json_url, md_url):
    if meta and isinstance(meta.get("article"), dict):
        return build_article_markdown(meta["article"], canonical_url, json_url, md_url)

    title = (meta or {}).get("title") or ""
    if not title:
        tm = re.search(r"<title>(.*?)</title>", html_text, re.S | re.I)
        title = html.unescape(tm.group(1)).strip() if tm else "CryptoCasinoMedia"
    desc = (meta or {}).get("description") or ""
    if not desc:
        dm = re.search(r'<meta\s+name=["\']description["\']\s+content=["\'](.*?)["\']', html_text, re.S | re.I)
        desc = html.unescape(dm.group(1)).strip() if dm else ""

    lines = [
        f"# {title}",
        "",
        "- **Publisher**: CryptoCasinoMedia",
        f"- **Canonical URL**: {canonical_url}",
        f"- **JSON Endpoint**: {json_url}",
        f"- **Markdown Endpoint**: {md_url}",
    ]
    if desc:
        lines.extend(["", f"> {desc}"])

    body_md = html_to_markdown(html_text)
    if body_md:
        lines.extend(["", body_md])
    lines.extend([""] + build_agent_feedback_footer(canonical_url))
    return "\n".join(lines).strip() + "\n"


def inject_md_alternate_link(html_text, md_url):
    md_tag = f'<link rel="alternate" type="text/markdown" href="{md_url}">'
    if md_tag in html_text:
        return html_text, False

    if re.search(r'<link\s+rel=["\']alternate["\']\s+type=["\']text/markdown["\'][^>]*>', html_text, re.I):
        updated = re.sub(
            r'<link\s+rel=["\']alternate["\']\s+type=["\']text/markdown["\'][^>]*>',
            md_tag,
            html_text,
            count=1,
            flags=re.I,
        )
        return updated, updated != html_text

    json_alt_match = re.search(
        r'([ \t]*)<link\s+rel=["\']alternate["\']\s+type=["\']application/json["\'][^>]*>',
        html_text,
        re.I,
    )
    if json_alt_match:
        indent = json_alt_match.group(1) or "    "
        replacement = f"{json_alt_match.group(0)}\n{indent}{md_tag}"
        updated = html_text[: json_alt_match.start()] + replacement + html_text[json_alt_match.end() :]
        return updated, True

    if "</head>" in html_text:
        updated = html_text.replace("</head>", f"    {md_tag}\n</head>", 1)
        return updated, True

    return html_text, False


def generate_all_markdown(output_base_dir=INDEX_DIR):
    md_written = 0
    html_updated = 0

    for root, dirs, files in os.walk(output_base_dir):
        if "index.html" not in files:
            continue
        rel_dir = os.path.relpath(root, output_base_dir)
        top_seg = rel_dir.split(os.sep)[0]
        if rel_dir in SKIP_DIRS or top_seg in SKIP_DIRS:
            continue

        html_path = os.path.join(root, "index.html")
        json_path = os.path.join(root, "data.json")
        md_path = os.path.join(root, "index.md")

        page_path = "/" if rel_dir == "." else f"/{rel_dir.replace(os.sep, '/')}/"
        canonical_url = f"{BASE_URL}{page_path}"
        json_url = f"{BASE_URL}/data.json" if page_path == "/" else f"{BASE_URL}{page_path}data.json"
        md_url = f"{BASE_URL}/index.md" if page_path == "/" else f"{BASE_URL}{page_path}index.md"

        with open(html_path, "r", encoding="utf-8", errors="ignore") as hf:
            html_text = hf.read()

        meta = None
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as jf:
                    meta = json.load(jf)
            except Exception:
                meta = None

        md_content = build_page_markdown(meta, html_text, canonical_url, json_url, md_url)
        with open(md_path, "w", encoding="utf-8") as mf:
            mf.write(md_content)
        md_written += 1

        new_html, changed = inject_md_alternate_link(html_text, md_url)
        if changed:
            with open(html_path, "w", encoding="utf-8") as hf:
                hf.write(new_html)
            html_updated += 1

    print(f"SUCCESS: Generated {md_written} index.md files and added alternate markdown tags to {html_updated} HTML pages under {output_base_dir}.")
    return md_written, html_updated


if __name__ == "__main__":
    generate_all_markdown()
