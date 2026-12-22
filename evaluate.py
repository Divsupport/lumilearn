"""The exam.
Run:  uv run evaluate.py search      or      uv run evaluate.py quiz"""
import csv
import sys

from read_pdf import read_pdf
from search import Search

pieces = read_pdf("practice_course.pdf")
which = sys.argv[1] if len(sys.argv) > 1 else "search"

if which == "search":
    finder = Search([p["text"] for p in pieces])
    exam = list(csv.DictReader(open("exam.csv")))
    first = top3 = 0
    for item in exam:
        pages = [pieces[i]["page"] for i, _ in finder.find(item["question"], 3)]
        first += pages[0] == int(item["page"])
        top3 += int(item["page"]) in pages
    print(f"Right page first:        {first / len(exam):.0%}")
    print(f"Right page in the top 3: {top3 / len(exam):.0%}")
else:
    from quiz import make_question
    made = [make_question(p) for p in pieces]
    good = [q for q in made if q]
    print(f"{len(good)} of {len(made)} questions passed the automatic checks.")
    with open("rate_me.csv", "w", newline="") as file:
        out = csv.writer(file)
        out.writerow(["page", "question", "options", "right answer", "good? (yes/no)"])
        for q in good:
            out.writerow([q["page"], q["question"], " / ".join(q["options"]),
                          q["options"][q["right_option"]], ""])
    print("Now open rate_me.csv and judge every question yourself.")
