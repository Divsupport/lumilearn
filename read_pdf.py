"""Eyes. Read a PDF and remember which page every piece came from."""
import sys

from pypdf import PdfReader


def read_pdf(path):
    pieces = []
    for number, page in enumerate(PdfReader(path).pages, 1):
        words = (page.extract_text() or "").replace("\0", "").split()
        # cut long pages into pieces of 180 words that overlap a little
        for start in range(0, len(words), 150):
            piece = " ".join(words[start: start + 180])
            if len(piece) > 80:
                pieces.append({"page": number, "text": piece})
    if not pieces:
        raise ValueError("No text found. Is this PDF a scan (only pictures)?")
    return pieces


if __name__ == "__main__":
    pieces = read_pdf(sys.argv[1] if len(sys.argv) > 1 else "practice_course.pdf")
    print(len(pieces), "pieces")
    print("Page", pieces[0]["page"], ":", pieces[0]["text"][:200])
