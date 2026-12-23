"""read_doc.py - eyes for ANY document: PDF, Word, PowerPoint, Excel, text and more.
Every piece remembers where it came from ("page 3", "slide 2", "part 4")."""
import html
import io
import re
import sys
import zipfile
from html.parser import HTMLParser

from pypdf import PdfReader

KINDS = ".pdf .docx .pptx .xlsx .odt .odp .ods .epub .txt .md .csv .tsv .json .html .htm .rtf"
ACCEPT = ",".join(KINDS.split())        # for the upload box on the web page
PART_WORDS = 300                        # documents without pages: one "part" = 300 words


class UnknownKind(ValueError):
    """We do not know how to read this kind of file."""


# ---------- small helpers ----------

def to_text(data):
    """Bytes -> text. Try UTF-8 first, then the old Windows way."""
    for code in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(code)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "ignore")


def xml_text(xml, line_tags):
    """Turn Office XML into plain text. line_tags end a line (a paragraph)."""
    xml = re.sub(r"</(?:%s)>" % line_tags, "\n", xml)
    xml = re.sub(r"<[^>]+>", "", xml)
    return html.unescape(xml)


class _HtmlEyes(HTMLParser):
    """Keeps the words of a web page, throws away scripts and styles."""
    def __init__(self):
        super().__init__()
        self.words, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        elif tag in ("p", "br", "div", "li", "h1", "h2", "h3", "tr"):
            self.words.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.words.append(data)


def html_text(page):
    eyes = _HtmlEyes()
    eyes.feed(page)
    return "".join(eyes.words)


def rtf_text(rtf):
    """A very simple RTF reader: drop the {\\commands}, keep the words."""
    rtf = re.sub(r"\\par[d]?", "\n", rtf)
    rtf = re.sub(r"\\'[0-9a-f]{2}", "", rtf)
    rtf = re.sub(r"\\[a-z]+-?\d* ?", "", rtf)
    return re.sub(r"[{}]", "", rtf)


def numbered(names, pattern):
    """slide10.xml must come after slide2.xml: sort by the number in the name."""
    found = [n for n in names if re.fullmatch(pattern, n)]
    return sorted(found, key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))


# ---------- one reader for every kind ----------

def pages_of(name, data):
    """Return a list of (where, text). where is like 'page 3' or 'slide 2'."""
    kind = "." + name.lower().rsplit(".", 1)[-1] if "." in name else ""
    if kind == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        return [(f"page {n}", p.extract_text() or "") for n, p in enumerate(reader.pages, 1)]
    if kind in (".docx", ".pptx", ".xlsx", ".odt", ".odp", ".ods", ".epub"):
        box = zipfile.ZipFile(io.BytesIO(data))
        names = box.namelist()
        read = lambda n: box.read(n).decode("utf-8", "ignore")   # noqa: E731
        if kind == ".docx":
            return [("", xml_text(read("word/document.xml"), "w:p"))]
        if kind == ".pptx":
            slides = numbered(names, r"ppt/slides/slide\d+\.xml")
            number = lambda n: re.search(r"(\d+)\.xml$", n).group(1)   # noqa: E731
            return [(f"slide {number(s)}", xml_text(read(s), "a:p")) for s in slides]
        if kind == ".xlsx":
            sheets = numbered(names, r"xl/worksheets/sheet\d+\.xml")
            shared = xml_text(read("xl/sharedStrings.xml"), "si") if "xl/sharedStrings.xml" \
                in names else ""
            cells = " ".join(xml_text(read(s), "c") for s in sheets)
            return [("", shared + "\n" + cells)]
        if kind == ".epub":
            chapters = sorted(n for n in names if n.endswith((".xhtml", ".html", ".htm")))
            return [(f"chapter {i}", html_text(read(c))) for i, c in enumerate(chapters, 1)]
        return [("", xml_text(read("content.xml"), "text:p|text:h"))]   # odt, odp, ods
    if kind in (".html", ".htm"):
        return [("", html_text(to_text(data)))]
    if kind == ".rtf":
        return [("", rtf_text(to_text(data)))]
    if kind in (".txt", ".md", ".csv", ".tsv", ".json"):
        return [("", to_text(data))]
    raise UnknownKind(f"I cannot read {kind or 'this kind of'} files yet.")


def read_doc(name, data):
    """name = the file name (for its kind), data = the bytes. Returns the pieces."""
    pages = []
    for where, text in pages_of(name, data):
        words = text.replace("\0", "").split()
        if where:
            pages.append((where, words))
        else:                                   # no pages: cut into parts of 300 words
            for i, start in enumerate(range(0, len(words), PART_WORDS), 1):
                pages.append((f"part {i}", words[start: start + PART_WORDS]))
    pieces = []
    for number, (where, words) in enumerate(pages, 1):
        # cut long pages into pieces of 180 words that overlap a little
        for start in range(0, len(words), 150):
            piece = " ".join(words[start: start + 180])
            if len(piece) > 80:
                pieces.append({"page": number, "where": where, "text": piece})
    if not pieces:
        raise ValueError("No text found. Is this a scan (only pictures)?")
    return pieces


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "practice_course.pdf"
    with open(path, "rb") as file:
        pieces = read_doc(path, file.read())
    print(len(pieces), "pieces")
    print(pieces[0]["where"], ":", pieces[0]["text"][:200])
