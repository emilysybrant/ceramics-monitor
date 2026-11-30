import hashlib
import html
import os
import re
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

URL = "https://www.evanstonartcenter.org/school/dept/adult-classes-department/ceramics"
STATE_DIR = Path(".page-state")
SNAPSHOT_FILE = STATE_DIR / "snapshot.sha256"

# The live page places the department introduction and class listings between
# these headings. Excluding everything outside this region avoids alerts from
# global navigation, class-search filters, and unrelated page furniture.
SECTION_START = "Welcome to the Ceramics Department!"
SECTION_END = "Class Search"


class VisiblePageParser(HTMLParser):
    """Collect page text and links in document order, ignoring non-visible content."""

    IGNORED = {"script", "style", "noscript", "svg", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignored_depth = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in self.IGNORED:
            self.ignored_depth += 1
        if not self.ignored_depth and tag == "a":
            href = attrs.get("href", "").strip()
            if href:
                self.parts.append(" LINK:" + href)

    def handle_endtag(self, tag):
        if tag in self.IGNORED and self.ignored_depth:
            self.ignored_depth -= 1

    def handle_data(self, data):
        if not self.ignored_depth:
            value = re.sub(r"\\s+", " ", data).strip()
            if value:
                self.parts.append(value)


def fetch_page():
    request = urllib.request.Request(
        URL,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; CeramicsPageChangeMonitor/3.0)",
            "Accept": "text/html,application/xhtml+xml",
            "Cache-Control": "no-cache",
        },
    )
    last_error = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                status = response.status
                content_type = response.headers.get("Content-Type", "")
                body = response.read()
            if status != 200:
                raise RuntimeError(f"Unexpected HTTP status: {status}")
            if "html" not in content_type.lower():
                raise RuntimeError(f"Unexpected content type: {content_type}")
            if len(body) < 1000:
                raise RuntimeError(f"Page response was unexpectedly small ({len(body)} bytes)")
            return body.decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, RuntimeError) as error:
            last_error = error
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
    raise SystemExit(f"Could not fetch a valid ceramics page after 3 attempts: {last_error}")


def extract_department_content(source):
    parser = VisiblePageParser()
    parser.feed(source)

    start_index = next(
        (i for i, part in enumerate(parser.parts) if SECTION_START.casefold() in part.casefold()),
        None,
    )
    if start_index is None:
        raise SystemExit(f"Could not find section start marker {SECTION_START!r}; refusing to update snapshot.")

    end_index = next(
        (i for i in range(start_index + 1, len(parser.parts))
         if SECTION_END.casefold() in parser.parts[i].casefold()),
        None,
    )
    if end_index is None:
        raise SystemExit(f"Could not find section end marker {SECTION_END!r}; refusing to update snapshot.")

    section = parser.parts[start_index:end_index]
    # Keep the marker text in the fingerprint and preserve every class/instructor
    # link in the section. Require multiple links so a partial/error page cannot
    # silently become the new baseline.
    link_count = sum(1 for part in section if part.startswith(" LINK:"))
    canonical = html.unescape(" ".join(section))
    canonical = re.sub(r"\\s+", " ", canonical).strip()

    if len(canonical) < 500 or link_count < 5:
        raise SystemExit(
            f"Department section looks incomplete (text={len(canonical)}, links={link_count}); "
            "refusing to update the saved baseline."
        )

    return canonical, link_count


raw_html = fetch_page()
canonical, link_count = extract_department_content(raw_html)
digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
previous = SNAPSHOT_FILE.read_text(encoding="utf-8").strip() if SNAPSHOT_FILE.exists() else ""
has_baseline = bool(previous)
changed = has_baseline and previous != digest
catch_up = os.environ.get("CATCH_UP", "").lower() == "true"
should_notify = changed or catch_up

STATE_DIR.mkdir(parents=True, exist_ok=True)
(STATE_DIR / "current.sha256").write_text(digest + "\\n", encoding="utf-8")

with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
    output.write(f"page_changed={'true' if should_notify else 'false'}\\n")
    output.write(f"has_baseline={'true' if has_baseline else 'false'}\\n")

print(
    f"Fetched {len(raw_html)} HTML characters; monitored department section "
    f"({len(canonical)} normalized characters, {link_count} links); fingerprint: {digest}"
)
if should_notify:
    print("Department content change detected; notification required.")
elif not has_baseline:
    print("No prior snapshot exists; this run will establish the initial baseline.")
else:
    print("No meaningful department-content change detected.")
