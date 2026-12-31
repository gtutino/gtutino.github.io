#!/usr/bin/env python3

import html
import subprocess
import sys
from datetime import date, datetime, time, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "src"
OUTPUT = ROOT / "static"
SITE_TITLE = "gtutino;"
SITE_URL = "https://gtutino.github.io"


def markdown(path):
    text = path.read_text(encoding="utf-8")
    metadata = {}
    if text.startswith("---\n"):
        _, front_matter, text = text.split("---", 2)
        for line in front_matter.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                value = value.strip()
                if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                metadata[key.strip()] = value

    try:
        result = subprocess.run(
            ["pandoc", "--from=markdown+smart", "--to=html5", "--wrap=none"],
            input=text,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError as error:
        raise RuntimeError("Pandoc is required to build the site.") from error
    except subprocess.CalledProcessError as error:
        raise RuntimeError(error.stderr.strip() or "Pandoc failed.") from error
    return metadata, result.stdout.strip()


def page(template, title, body):
    return (
        template.replace("@@PAGE_TITLE@@", html.escape(title, quote=True))
        .replace("@@BODY@@", body)
    )


def post_path(path):
    return f"posts/{path.stem}.html"


def index_body(posts):
    entries = []
    for path, metadata, published in posts:
        category = metadata.get("category", "").strip()
        summary = metadata.get("summary", "").strip()
        category_html = (
            f'<span class="post-category">{html.escape(category)}</span>' if category else ""
        )
        summary_html = f"<p>{html.escape(summary)}</p>" if summary else ""
        entries.append(
            '      <article class="post">\n'
            '        <div class="post-meta">\n'
            f'          <time datetime="{published}">{published}</time>\n'
            f"          {category_html}\n"
            "        </div>\n"
            f'        <h2><a href="/{post_path(path)}">{html.escape(metadata["title"])}</a></h2>\n'
            f"        {summary_html}\n"
            "      </article>"
        )
    return (
        '<main id="main">\n'
        '  <section class="posts-section" id="posts" aria-label="Posts">\n'
        '    <div class="post-list">\n'
        + "\n".join(entries)
        + "\n    </div>\n  </section>\n</main>"
    )


def make_feed(posts):
    items = []
    for path, metadata, published in posts:
        url = f"{SITE_URL}/{post_path(path)}"
        pub_date = format_datetime(
            datetime.combine(published, time.min, timezone.utc), usegmt=True
        )
        summary = metadata.get("summary", "").strip()
        description = f"      <description>{xml_escape(summary)}</description>\n" if summary else ""
        items.append(
            "    <item>\n"
            f"      <title>{xml_escape(metadata['title'])}</title>\n"
            f"      <link>{xml_escape(url)}</link>\n"
            f"      <guid isPermaLink=\"true\">{xml_escape(url)}</guid>\n"
            f"      <pubDate>{pub_date}</pubDate>\n"
            f"{description}"
            "    </item>"
        )
    built_at = format_datetime(datetime.now(timezone.utc), usegmt=True)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{xml_escape(SITE_TITLE)}</title>\n"
        f"    <link>{xml_escape(SITE_URL)}/</link>\n"
        "    <language>en-us</language>\n"
        f'    <atom:link href="{xml_escape(SITE_URL)}/feed.xml" rel="self" type="application/rss+xml" />\n'
        f"    <lastBuildDate>{built_at}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def build():
    template = (SOURCE / "template.html").read_text(encoding="utf-8")
    stylesheet = (SOURCE / "styles.css").read_text(encoding="utf-8")

    posts = []
    for path in sorted((SOURCE / "posts").glob("*.md")):
        metadata, _ = markdown(path)
        published = date.fromisoformat(metadata["date"])
        posts.append((path, metadata, published))
    posts.sort(key=lambda post: post[2], reverse=True)

    write(OUTPUT / "index.html", page(template, "Home", index_body(posts)))

    about, about_html = markdown(SOURCE / "about.md")
    about_body = (
        '<main id="main" class="article-main content-main page-main">\n'
        '  <article class="full-post">\n'
        '    <header class="article-header">\n'
        f'      <h1>{html.escape(about["title"])}</h1>\n'
        "    </header>\n"
        f'    <div class="article-body">\n{about_html}\n    </div>\n'
        "  </article>\n"
        "</main>"
    )
    write(OUTPUT / "about.html", page(template, about["title"], about_body))

    for path, metadata, published in posts:
        category = metadata.get("category", "").strip()
        category_html = f'<p class="eyebrow">{html.escape(category)}</p>' if category else ""
        _, post_html = markdown(path)
        body = (
            '<main id="main" class="article-main content-main post-page">\n'
            '  <article class="full-post">\n'
            '    <header class="article-header">\n'
            f"      {category_html}\n"
            f'      <h1>{html.escape(metadata["title"])}</h1>\n'
            f'      <p class="article-date"><time datetime="{published}">{published}</time></p>\n'
            "    </header>\n"
            f'    <div class="article-body">\n{post_html}\n    </div>\n'
            "  </article>\n"
            "</main>"
        )
        write(
            OUTPUT / post_path(path),
            page(template, metadata["title"], body),
        )

    posts_output = OUTPUT / "posts"
    expected = {f"{path.stem}.html" for path, _, _ in posts}
    if posts_output.exists():
        for path in posts_output.glob("*.html"):
            if path.name not in expected:
                path.unlink()

    write(OUTPUT / "styles.css", stylesheet)
    write(OUTPUT / "feed.xml", make_feed(posts))
    print(f"Generated {len(posts) + 2} pages in static/")


if __name__ == "__main__":
    try:
        build()
    except (OSError, KeyError, ValueError, RuntimeError) as error:
        print(f"Build failed: {error}", file=sys.stderr)
        sys.exit(1)
