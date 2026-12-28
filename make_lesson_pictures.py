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

A kindergarten to 5th grade lesson is one listing, and its folder has other pages:

  images/lessons/<id>/practice.webp   the first practice page
  images/lessons/<id>/play.webp       the first page of the game, craft or activity
  images/lessons/<id>/teacher.webp    the first teacher page
  images/lessons/<id>/thumb.webp      as above

A science lesson has notes.webp (Guided Notes, page 1; Together, page 1 in kindergarten), day2.webp (the hands-on, real data
or reading page), slides.webp (a page of its slides) and teacher.webp.

They come from the preview PDF on TPT, so its PREVIEW mark is on them. A free lesson has no
preview PDF, so its own pages are used. A page that is not in the preview is not shown.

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

import glob
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import fitz  # PyMuPDF
from PIL import Image

import curriculum

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "..", "lesson-plan-generator")
LISTINGS = os.path.join(SOURCE, "tpt_listings")
LEDGER = os.path.join(SOURCE, "course_plans", "ap_precalc", "ledger_ap.tsv")
# Built outside tpt_listings; the folder of the same name there holds an older version that was never posted.
ELSEWHERE = {"18460615": os.path.join(SOURCE, "course_plans", "std_dev_new")}
# The K to 5 courses: their folder in course_plans, and how the posting log there names their lessons.
ELEMENTARY = {"kindergarten": "k", "grade1": "g1", "grade2": "g2", "grade3": "g3", "grade4": "g4", "grade5": "g5",
              "sciencek": "sk", "science1": "s1", "science2": "s2", "science3": "s3", "science4": "s4", "science5": "s5",
              **{f"science{k}": k for k in ("msl", "mse", "msp", "hsb", "hsc", "hsp", "hse")}}
GRAMMAR = os.path.join(SOURCE, "course_plans", "ela_social_studies", "grammar")
HISTORY = os.path.join(SOURCE, "course_plans", "ela_social_studies", "history")
FIGURES = os.path.join(HERE, "data", "lesson_figures.json")
OUT = os.path.join(HERE, "images", "lessons")
PAGES = {"notes": ("notes", "preview_lesson_notes.png"), "teacher": ("notes", "preview_teacher_notes.png"),
         "worksheet": ("worksheet", "preview_worksheet.png"), "key": ("worksheet", "preview_answer_key.png")}
WIDTH, HEIGHT = 800, 1149  # one page, with the blank side margins trimmed
THUMB = (480, 300)
BLANK = 0.0014  # below this a picture is an empty grid, and the worked example says more
ZOOM = 330  # how much of the 612 point page width a thumb shows
THUMB_FROM = {"18697176": "practice"}  # K 6.7: its bingo card is blank until students fill it in
MARGIN = 28  # points of blank paper at the sides that a thumb never shows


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


def elementary_folders():
    """TPT product number of a K to 5 lesson -> the folder with the files of its listing."""
    found = {}
    for course, short in ELEMENTARY.items():
        for log in glob.glob(os.path.join(SOURCE, "course_plans", course, "POSTING_LOG.*")):
            with open(log, encoding="utf-8") as f:
                text = f.read()
            for unit, lesson, number in re.findall(rf"\b{short}_(\d+)_(\d+)[\s|]+(\d{{8}})\b", text):
                found[number] = os.path.join(SOURCE, "course_plans", course, "listing", f"lesson_{unit}_{lesson}")
    if os.path.exists(os.path.join(GRAMMAR, "POSTING_LOG.tsv")):  # 2nd to 5th grade Grammar and Vocabulary (2026-12-25)
        with open(os.path.join(GRAMMAR, "POSTING_LOG.tsv"), encoding="utf-8") as f:
            for g, unit, lesson, number in re.findall(r"\bela([k\d])_(\d+)_(\d+)\s+(\d{8})\b", f.read()):
                found[number] = os.path.join(GRAMMAR, "listing", f"g{g}", f"lesson_{unit}_{lesson}")
    if os.path.exists(os.path.join(HISTORY, "POSTING_LOG.tsv")):  # US History 5th and 8th, the Ancient World 6th (2026-12-27)
        with open(os.path.join(HISTORY, "POSTING_LOG.tsv"), encoding="utf-8") as f:
            for g, unit, lesson, number in re.findall(r"\bhist(\d)_(\d+)_(\d+)\s+(\d{8})\b", f.read()):
                found[number] = os.path.join(HISTORY, "listing", f"g{g}", f"lesson_{unit}_{lesson}")
    return found


def page_name(pdf_page):
    """teacher, practice or play, from the heading of a K to 5 page (notes, day2 or slides in science). None for any other page."""
    head = " ".join(b[4] for b in pdf_page.get_text("blocks") if b[1] < 110)
    if re.search(r"\bLesson \d+\.\d+:", head):
        return "teacher"
    if re.search(r"answer key|finished", head, re.IGNORECASE):
        return None
    if re.match(r"\s*Anchor Chart\b", head):
        return "chart"
    if re.search(r"\n\s*Cards:", head) and "Grade ELA" in pdf_page.get_text():
        return "day2"
    if re.search(r"\n\s*(?:Write|Cards):", head) and re.search(r"US History|The Ancient World", pdf_page.get_text()):
        return "day2"
    if re.search(r"\bPractice \d", head):
        return "practice"
    if "PowerPoint slides" in head:
        return "slides"
    if re.search(r"\b(?:Guided Notes|Together), page \d", head):
        return "notes"
    if re.search(r"\n\s*(?:Hands-On|Real Data|Science Reading|A True Story|Make a Plan)\b", head):
        return "day2"
    return "play" if re.search(r"\bPlay\s+\|", head) else None


def elementary_view(pdf_page):
    """(score, left, top) of the fullest part of a page for the thumb, in page points."""
    dots = 0.5
    pix = pdf_page.get_pixmap(dpi=round(72 * dots), colorspace=fitz.csGRAY)
    gray = Image.frombytes("L", (pix.width, pix.height), pix.samples).point(lambda v: 255 if v < 170 else 0)
    high = ZOOM * THUMB[1] / THUMB[0]
    boxes = [d["rect"] for d in pdf_page.get_drawings() if d["rect"].width > 100 and d["rect"].height > 60 and d["rect"].y0 > 60]
    best = None
    for box in boxes or [fitz.Rect(MARGIN + 8, 100, 0, 0)]:
        x = min(max(box.x0 - 8, MARGIN), 612 - MARGIN - ZOOM)
        y = min(max(box.y0 - 8, 0), 792 - 40 - high)
        part = gray.crop((round(x * dots), round(y * dots), round((x + ZOOM) * dots), round((y + high) * dots)))
        quarters = [part.crop((c * part.width // 3, r * part.height // 2, (c + 1) * part.width // 3, (r + 1) * part.height // 2))
                    for r in range(2) for c in range(3)]
        ink = sorted(sum(q.histogram()[128:]) / (q.width * q.height) for q in quarters)
        score = ink[1] + sum(ink) / len(ink)  # full everywhere beats one dark corner
        if best is None or score > best[0]:
            best = (score, x, y)
    return best


def make_elementary(job):
    number, folder = job
    own = glob.glob(os.path.join(folder, "euclidia_*.pdf"))
    if not own:  # a science listing is a ZIP: its PDF is in the unit's folder
        unit, lesson = re.search(r"lesson_(\d+)_(\d+)$", folder).groups()
        own = glob.glob(os.path.join(folder, "..", "..", "units", f"u{unit}", f"*Lesson_{unit}_{lesson}_*.pdf"))
        if folder.startswith((GRAMMAR, HISTORY)):
            own = glob.glob(os.path.join(HISTORY if folder.startswith(HISTORY) else GRAMMAR, "out", os.path.basename(os.path.dirname(folder)), f"*_Lesson_{unit}_{lesson}_*.pdf"))
    if len(own) != 1:
        return number, None, f"{folder}: {len(own)} lesson files"
    preview = os.path.join(folder, "preview.pdf")
    with fitz.open(own[0]) as lesson, fitz.open(preview if os.path.exists(preview) else own[0]) as shown:
        clean = {p.get_text().strip(): p.number for p in lesson}
        pages = {}
        for p in shown:
            name = page_name(p)
            if name and name not in pages:
                pages[name] = p
        if not {"practice", "notes"} & set(pages) or "teacher" not in pages or ("notes" in pages and len(pages) < 4):
            return number, None, f"{folder}: found only {', '.join(pages) or 'nothing'}"
        out = os.path.join(OUT, number)
        os.makedirs(out, exist_ok=True)
        for name, p in pages.items():
            pix = p.get_pixmap(dpi=200)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            trim = round(img.width * 84 / 1700)
            img.crop((trim, 0, img.width - trim, img.height)).resize((WIDTH, HEIGHT), Image.LANCZOS).save(
                os.path.join(out, name + ".webp"), quality=30, method=5)
        views = []
        for name in ("chart",) if "chart" in pages else ("practice", "play", "notes", "day2"):
            if THUMB_FROM.get(number, name) != name:
                continue
            if name == "play" and views and views[0][0] > 0.02 and "Spinner" in pages.get(name, lesson[0]).get_text()[:200]:
                continue  # the same few spinners return in many lessons
            if name in pages:  # the thumb comes from the same page of the lesson itself, without the PREVIEW mark
                same = clean.get(re.sub(r"\s*PREVIEW\s*$", "", pages[name].get_text()).strip())
                if same is None:
                    return number, None, f"{folder}: the {name} page of the preview is not in the lesson"
                views.append((*elementary_view(lesson[same]), same))
        score, x, y, same = max(views)
        clip = fitz.Rect(x, y, x + ZOOM, y + ZOOM * THUMB[1] / THUMB[0])
        if "chart" in pages:  # an ELA lesson: the top of its anchor chart, with the title
            clip = fitz.Rect(0, 0, 612, 612 * THUMB[1] / THUMB[0])
        pix = lesson[same].get_pixmap(dpi=200, clip=clip)
        Image.frombytes("RGB", (pix.width, pix.height), pix.samples).resize(THUMB, Image.LANCZOS).save(
            os.path.join(out, "thumb.webp"), quality=55, method=5)
    return number, round(score * 1000), None


def draw(job):
    number, folder, elementary = job
    return (make_elementary if elementary else make)((number, folder))


def main():
    os.chdir(HERE)  # curriculum.py reads data/ from here
    lessons, young = {}, set()
    for course in curriculum.load_catalog()["courses"]:
        for unit in course["units"]:
            for lesson in unit["lessons"]:
                item = lesson.get("whole") or lesson.get("notes")
                if item:
                    lessons[item["id"]] = lesson["name"]
                if lesson.get("whole"):
                    young.add(item["id"])
    folders = {**folders_by_product(), **elementary_folders()}
    redo = "--all" in sys.argv
    jobs, unknown = [], []
    for number, name in lessons.items():
        if number not in folders:
            unknown.append(f"{name} ({number})")
        elif redo or not os.path.exists(os.path.join(OUT, number, "thumb.webp")):
            jobs.append((number, folders[number], number in young))
    problems, figures = [], {}
    if os.path.exists(FIGURES) and not redo:
        with open(FIGURES, encoding="utf-8") as f:
            figures = json.load(f)
    if jobs:
        with ProcessPoolExecutor(max_workers=min(8, os.cpu_count() or 2)) as pool:
            for number, score, problem in pool.map(draw, jobs, chunksize=4):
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
