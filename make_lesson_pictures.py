#!/usr/bin/env python3
"""
Lesson pictures: the real first pages a teacher sees before buying.

For every lesson in data/catalog.json this writes a small folder named after the
TPT product number of its Guided Notes:

  images/lessons/<id>/notes.webp      student Guided Notes, page 1
  images/lessons/<id>/teacher.webp    Teacher Notes with answers, page 1
  images/lessons/<id>/worksheet.webp  Worksheet, page 1
  images/lessons/<id>/key.webp        Worksheet answer key, page 1
  images/lessons/<id>/thumb.webp      the small picture in the lists, zoomed in on a
                                      graph, a diagram or the first worked example

It also writes data/lesson_figures.json (how much is drawn in each lesson's best
picture, 0 for none), which curriculum.py uses to pick good covers for the units.

These are the same pages already public in each lesson's TPT preview. A lesson is
matched by product number, never by name. curriculum.py shows a picture only when
the folder exists, so a new lesson without pictures still gets a normal row.

Run on the owner's computer (needs Pillow and PyMuPDF), from this folder:
  py make_lesson_pictures.py          add pictures for lessons that have none
  py make_lesson_pictures.py --all    redo every picture

The lesson files live in the lesson-plan-generator folder, two levels up. The site
build does not need this script: the finished pictures are saved with the site.
"""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import fitz  # PyMuPDF
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "..", "lesson-plan-generator")
LISTINGS = os.path.join(SOURCE, "tpt_listings")
LEDGER = os.path.join(SOURCE, "course_plans", "ap_precalc", "ledger_ap.tsv")
# Built outside tpt_listings; the folder of the same name there holds an older version that was never posted.
ELSEWHERE = {"18460615": os.path.join(SOURCE, "course_plans", "std_dev_new")}
FIGURES = os.path.join(HERE, "data", "lesson_figures.json")
OUT = os.path.join(HERE, "images", "lessons")
PAGES = {"notes": ("notes", "preview_lesson_notes.png"), "teacher": ("notes", "preview_teacher_notes.png"),
         "worksheet": ("worksheet", "preview_worksheet.png"), "key": ("worksheet", "preview_answer_key.png")}
WIDTH, HEIGHT = 800, 1149  # one page, with the blank side margins trimmed
THUMB = (480, 300)
BLANK = 0.0014  # below this a picture is an empty grid, and the worked example says more
ZOOM = 330  # how much of the 612 point page width a thumb shows


def folders_by_product():
    """TPT product number of the Guided Notes -> folder holding notes/ and worksheet/."""
    found = {}
    for name in sorted(os.listdir(LISTINGS)):
        post = os.path.join(LISTINGS, name, "split", "post.json")
        if os.path.exists(post):
            with open(post, encoding="utf-8") as f:
                number = json.load(f).get("id")
            if number:
                found[str(number)] = os.path.join(LISTINGS, name, "split")
    if os.path.exists(LEDGER):  # AP lessons: the posting log has the numbers
        with open(LEDGER, encoding="utf-8") as f:
            for line in f:
                cells = line.rstrip("\n").split("\t")
                if len(cells) > 3 and cells[2].endswith("__notes") and cells[3].isdigit():
                    found[cells[3]] = os.path.join(LISTINGS, cells[2][: -len("__notes")], "split")
    found.update(ELSEWHERE)
    return found


def page(path):
    img = Image.open(path).convert("RGB")
    trim = round(img.width * 84 / 1700)
    return img.crop((trim, 0, img.width - trim, img.height)).resize((WIDTH, HEIGHT), Image.LANCZOS)


def drawn(png, box):
    """Share of a picture that is ink or color, so a finished graph beats a blank grid."""
    img = Image.open(png).convert("RGB")
    dots = img.width / 612
    part = img.crop(tuple(round(v * dots) for v in box)).resize((200, 125)).convert("HSV")
    pixels = part.get_flattened_data() if hasattr(part, "get_flattened_data") else part.getdata()
    return sum(1 for _, s, v in pixels if v < 150 or s > 60) / (200 * 125)


def best_view(folder):
    """(score, picture file, centre x, top y) of the most telling part of the first pages, in page points."""
    best = None
    for part, pdf, img in (("notes", "lesson_notes", "preview_lesson_notes"), ("worksheet", "worksheet", "preview_worksheet")):
        path = os.path.join(folder, part, "files", pdf + ".pdf")
        if not os.path.exists(path):
            continue
        with fitz.open(path) as doc:
            for n in range(min(2, len(doc))):
                png = os.path.join(folder, part, img + ("_p2" if n else "") + ".png")
                if not os.path.exists(png):
                    continue
                size = doc[n].rect.width * doc[n].rect.height
                for info in doc[n].get_image_info():
                    x0, y0, x1, y1 = info["bbox"]
                    share = (x1 - x0) * (y1 - y0) / size
                    if not ((y0 > 140 or n) and x1 - x0 > 60 and y1 - y0 > 20 and 0.012 < share < 0.4):
                        continue
                    score = min(share, 0.06) * drawn(png, (x0, y0, x1, y1))
                    if best is None or score > best[0]:
                        best = (score, png, (x0 + x1) / 2, (y0 + y1) / 2 - ZOOM * THUMB[1] / THUMB[0] / 2)
            if part == "notes":
                top = next((b[1] - 8 for b in doc[0].get_text("blocks") if "EXAMPLE 1" in b[4].upper()), 130)
                example = (0, os.path.join(folder, part, img + ".png"), 34 + ZOOM / 2, top)
    return best if best and best[0] >= BLANK else example


def make(job):
    number, folder = job
    src = {k: os.path.join(folder, a, b) for k, (a, b) in PAGES.items()}
    missing = [k for k, p in src.items() if not os.path.exists(p)]
    if missing:
        return number, None, f"{folder}: no {', '.join(missing)}"
    out = os.path.join(OUT, number)
    os.makedirs(out, exist_ok=True)
    for k, path in src.items():
        page(path).save(os.path.join(out, k + ".webp"), quality=30, method=5)
    score, png, x, y = best_view(folder)
    img = Image.open(png).convert("RGB")
    dots = img.width / 612
    w, h = ZOOM * dots, ZOOM * THUMB[1] / THUMB[0] * dots
    left = min(max(x * dots - w / 2, 28 * dots), img.width - 28 * dots - w)
    top = min(max(y * dots, 0), img.height - h)
    img.crop((round(left), round(top), round(left + w), round(top + h))).resize(THUMB, Image.LANCZOS).save(
        os.path.join(out, "thumb.webp"), quality=55, method=5)
    return number, round(score * 10000), None


def main():
    with open(os.path.join(HERE, "data", "catalog.json"), encoding="utf-8") as f:
        courses = json.load(f)["courses"]
    lessons = {}
    for course in courses:
        for unit in course["units"]:
            for lesson in unit["lessons"]:
                if lesson.get("notes"):
                    lessons[lesson["notes"]["id"]] = lesson["name"]
    folders = folders_by_product()
    redo = "--all" in sys.argv
    jobs, unknown = [], []
    for number, name in lessons.items():
        if number not in folders:
            unknown.append(f"{name} ({number})")
        elif redo or not os.path.exists(os.path.join(OUT, number, "thumb.webp")):
            jobs.append((number, folders[number]))
    problems, figures = [], {}
    if os.path.exists(FIGURES) and not redo:
        with open(FIGURES, encoding="utf-8") as f:
            figures = json.load(f)
    if jobs:
        with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            for number, score, problem in pool.map(make, jobs, chunksize=4):
                if problem:
                    problems.append(problem)
                else:
                    figures[number] = score
        with open(FIGURES, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dict(sorted(figures.items())), f, indent=0)
            f.write("\n")
    print(f"{len(lessons)} lessons, {len(jobs) - len(problems)} pictured now, {len(unknown)} not found, {len(problems)} incomplete")
    for line in unknown + problems:
        print("  no pictures:", line)


if __name__ == "__main__":
    main()
