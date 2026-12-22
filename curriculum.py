#!/usr/bin/env python3
"""
Curriculum pages: every Euclidia TPT listing, organized course > unit > lesson.

Reads data/catalog.json (built in the lesson-plan-generator repo by
course_plans/website_catalog/build_catalog.py from the live TPT store) and writes:

  curriculum/<course>.html            one page per full-year course
  curriculum/<course>/unit-<n>.html   one page per unit, every lesson with its links
  curriculum/catalog.json             compact list for the filter on shop.html
  the course cards on shop.html and index.html, between their BUILD markers

Lesson pictures come from images/lessons/<notes product number>/ (made by
make_lesson_pictures.py). A lesson without that folder gets a row with no picture.

Every Buy link goes to the TPT listing (lessons are sold only on TPT).
Called by build.py. Zero dependencies.
"""

import functools
import html
import json
import os
import re
from urllib.parse import urlencode

DATA_FILE = os.path.join("data", "catalog.json")
FIGURES_FILE = os.path.join("data", "lesson_figures.json")
PICTURES = os.path.join("images", "lessons")
PICTURES_URL = "images/lessons"
OUT_DIR = "curriculum"
SITE = "https://euclidiamath.com"

KIND_LABEL = {
    "notes": "Guided Notes",
    "worksheet": "Worksheet",
    "pair": "Notes + Worksheet",
    "bundle": "Bundle",
    "unit_test": "Unit Test",
    "full_year": "Full Year",
    "guide": "Pacing Guide",
    "sub_plans": "Sub Plans",
    "bell_ringers": "Bell Ringers",
    "exam": "Exam",
    "winter": "Snow Day Packet",  # (2026-12-21: the winter break packets were renamed)
    "groundhog": "Groundhog Day Activity",  # (2026-12-21)
    "christmas": "Christmas Activity",  # (owner 2026-12-06: games, color by number, crafts, escape rooms)
    "new_year": "New Year Activity",  # (2026-12-08: Welcome Back from Winter Break Math, New Years 2027)
    "other": "Resource",
}

# Headings for the "More for this course" groups
GROUP_LABEL = {
    "bundle": "Topic bundles", "sub_plans": "Sub plans", "bell_ringers": "Bell ringers", "exam": "Midterms and finals",
    "winter": "Snow day packets", "groundhog": "Groundhog Day activities", "christmas": "Christmas activities",
    "new_year": "New Year activities",
}

# The lesson shown on each course's card and at the top of its page (Guided Notes product number)
COURSE_COVER = {
    "grade6": "18340331", "grade7": "17369117", "grade8": "17958511", "prealgebra": "18338037", "algebra1": "18125842",
    "geometry": "18276278", "algebra2": "18188741", "ap_precalc": "18574861", "hs_topics": "17801469",
}


# Grade levels, as the listings are tagged on TPT (high school listings are tagged 9th to 12th as one group)
COURSE_GRADES = {
    "grade6": ["6th grade"],
    "grade7": ["7th grade"],
    "grade8": ["8th grade"],
    "prealgebra": ["7th grade", "8th grade"],
}
GRADE_LABEL = {"grade6": "6th grade", "grade7": "7th grade", "grade8": "8th grade", "prealgebra": "7th and 8th grade"}
GRADE_BAND = {"grade6": "middle", "grade7": "middle", "grade8": "middle", "prealgebra": "middle"}


def esc(text):
    return html.escape(str(text), quote=True)


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def picture_id(lesson):
    """The lesson's picture folder, or None when it has no pictures yet."""
    number = (lesson.get("notes") or {}).get("id")
    return number if number and os.path.exists(os.path.join(PICTURES, number, "thumb.webp")) else None


@functools.lru_cache(maxsize=None)
def figures():
    """How much is drawn in each lesson's best graph or diagram (0 for none)."""
    if not os.path.exists(FIGURES_FILE):
        return {}
    with open(FIGURES_FILE, encoding="utf-8") as f:
        return json.load(f)


def unit_cover(unit):
    """The pictured lesson with the fullest graph or diagram, else the first pictured lesson."""
    pictured = [x for x in unit.get("shared") or unit["lessons"] if picture_id(x)]
    size = figures()
    return max(pictured, key=lambda x: size.get(picture_id(x), 0), default=None)


def course_cover(course):
    """(unit, lesson) shown for the course."""
    pictured = [(u, x) for u in course["units"] for x in u["lessons"] if picture_id(x)]
    for u, x in pictured:
        if picture_id(x) == COURSE_COVER.get(course["key"]):
            return u, x
    return pictured[0] if pictured else (None, None)


def shot(lesson, look=True, label="Look inside"):
    """The small picture in a row. With look, it opens the lesson's real pages."""
    number = picture_id(lesson)
    if not number:
        return ""
    img = (f'<img src="/{PICTURES_URL}/{number}/thumb.webp" alt="From the lesson {esc(lesson["name"])}" '
           f'width="480" height="300" loading="lazy" decoding="async">')
    if not look:
        return f'<div class="cur-shot">{img}</div>'
    return (f'<a class="cur-shot" href="/{PICTURES_URL}/{number}/notes.webp" data-look="{number}" '
            f'data-name="{esc(lesson["name"])}">{img}<span>{esc(label)}</span></a>')


def fan(lesson, more="", more_label=""):
    """Three real pages from one lesson, for the top of a page."""
    number = picture_id(lesson) if lesson else None
    if not number:
        return ""
    pages = (("notes", "Student notes"), ("teacher", "Teacher notes with answers"), ("worksheet", "Worksheet"))
    imgs = "".join(f'<img src="/{PICTURES_URL}/{number}/{key}.webp" alt="{label} for {esc(lesson["name"])}" '
                   f'width="800" height="1149" decoding="async">' for key, label in (pages[1], pages[2], pages[0]))
    extra = f' data-more="{esc(more)}" data-more-label="{esc(more_label)}"' if more else ""
    return (f'<a class="cur-fan" href="/{PICTURES_URL}/{number}/notes.webp" data-look="{number}" '
            f'data-name="{esc(lesson["name"])}"{extra}>{imgs}<span class="cur-fan-label">Look inside: {esc(lesson["name"])}</span></a>')


def tests_claimed(course):
    """A course still being posted (AP Precalculus) claims unit tests only once every unit shown has its test."""
    return not course.get("in_progress") or all(u.get("test") for u in course["units"])


def fine_print(course):
    """Small print at the foot of a course's pages (the College Board notice on AP pages)."""
    d = course.get("disclaimer")
    return f'<p class="cur-fine">{esc(d)}</p>' if d else ""


def tpt_link(item, place):
    """TPT URL with tracking tags so TPT's traffic report shows website clicks."""
    q = urlencode({"utm_source": "euclidiamath", "utm_medium": "website", "utm_campaign": place})
    return f"{item['url']}?{q}"


def price_text(item):
    p = item.get("price")
    if p is None:
        return ""
    return "Free" if p == 0 else f"${p:,.2f}"


def head(title, desc, path, extra_ld=None):
    ld = ""
    if extra_ld:
        ld = '<script type="application/ld+json">\n' + json.dumps(extra_ld, ensure_ascii=False, indent=1) + "\n</script>"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)} | Euclidia</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)} | Euclidia">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}/{path}">
<meta property="og:type" content="website">
<link rel="canonical" href="{SITE}/{path}">
<link rel="icon" type="image/svg+xml" href="/images/favicon.svg">
<link rel="stylesheet" href="/styles.css">
<link rel="stylesheet" href="/notebook.css">
<link rel="stylesheet" href="/curriculum.css">
{ld}
</head>
<body data-page="shop">
<a href="#main" class="skip-link">Skip to main content</a>
<main id="main">
"""


FOOT = """
</div></div>
</main>
<script src="/nav.js"></script>
<script src="/main.js"></script>
<script src="/look-inside.js"></script>
</body>
</html>
"""


def page_top(crumbs, title, lead, offers, picture):
    """The paper header, then the start of the page body."""
    plain = "" if picture else " is-plain"
    return (f'<header class="cur-head"><div class="cur-frame cur-head-grid{plain}"><div>'
            f'<p class="cur-eyebrow">{crumbs}</p><h1 class="cur-title">{esc(title)}</h1><p class="cur-lead">{esc(lead)}</p>'
            + (f'<div class="cur-offers">{"".join(offers)}</div>' if offers else "")
            + f'</div>{picture}</div></header>\n<div class="cur-body"><div class="cur-frame">\n')


def bundle_contents(unit):
    """What the bundle's own TPT title promises. If it names one lesson fewer than the unit has, the free one is left out."""
    title = unit["bundle"]["title"]
    count = re.search(r"(\d+) Lessons", title)
    if not count:
        return "The whole unit in one bundle."
    text = plural(int(count.group(1)), "lesson") + (" and the unit test." if "Unit Test" in title else ".")
    if int(count.group(1)) < len(unit["lessons"]):
        text += " The free lesson is separate."
    return text


def year_contents(fy, n):
    """What the full year's own TPT title promises."""
    title = fy["title"]
    parts = [f"all {n} lessons"]
    if "Test" in title:
        parts.append("the unit tests")
    if "Pacing Guide" in title:
        parts.append("the pacing guide")
    text = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + ("," if len(parts) > 2 else "") + " and " + parts[-1]
    return text[0].upper() + text[1:] + "."


def offer(button, text):
    return f'<div class="cur-offer">{button}<p>{esc(text)}</p></div>'


def buy_button(item, label, place, cls="cur-btn"):
    if not item:
        return ""
    pt = price_text(item)
    return (f'<a class="{cls}" href="{esc(tpt_link(item, place))}" target="_blank" rel="noopener">'
            f'{esc(label)}<span>{esc(pt)}</span></a>')


def course_path(course):
    return f"curriculum/{course['slug']}.html"


def unit_path(course, unit):
    return f"curriculum/{course['slug']}/unit-{unit['num']}.html"


def unit_lessons(u):
    return u.get("lesson_count", len(u["lessons"]))


def lesson_count(course):
    return sum(unit_lessons(u) for u in course["units"])


def unit_href(course, u):
    ref = u.get("ref")
    if ref:
        return f"/curriculum/{ref['course_slug']}/unit-{ref['unit']}.html"
    return f"/{unit_path(course, u)}"


def is_topic_group(course):
    if course["key"] == "ap_precalc":  # numbered units, also before its tests are live
        return False
    return course.get("full_year") is None and not any(u.get("test") for u in course["units"])


def course_page(course):
    n = lesson_count(course)
    nu = len(course["units"])
    fy = course.get("full_year")
    guide = next((x for x in course["extras"] if x["kind"] == "guide"), None)
    topics = is_topic_group(course)
    if topics:
        lead = (f"{plural(n, 'lesson')} in {plural(nu, 'group')}. Each lesson has two parts: Guided Notes with Teacher Notes, "
                f"and a Worksheet with a worked answer key.")
    else:
        lead = (f"{plural(n, 'lesson')} in {plural(nu, 'unit')}. Each lesson has two parts: Guided Notes with Teacher Notes, "
                f"and a Worksheet with a worked answer key.")
        if tests_claimed(course):
            lead += " Every unit ends with a review and a unit test."
        if any(u.get("ref") for u in course["units"]):
            lead += " Units 2 to 11 are the same units as in 7th and 8th grade, so their links open those pages."
    desc = f"{course['name']}: {lead}"
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{course['name']} units",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": f"Unit {u['num']}: {u['name']}",
                               "url": SITE + unit_href(course, u)} for i, u in enumerate(course["units"])]}
    title = (f"{course['name']} Lessons: Guided Notes and Worksheets" if topics
             else f"{course['name']} Curriculum: {n} Lessons" + (", Unit Tests" if tests_claimed(course) else ""))
    out = [head(title, desc, course_path(course), ld)]
    offers = []
    place = "course-" + course["slug"]
    if fy:
        lp = fy.get("list_price")
        save = f" ${lp:,.0f} if bought one by one." if lp and fy.get("price") and lp > fy["price"] else ""
        offers.append(offer(buy_button(fy, "Full year on TPT", place, "cur-btn cur-btn-gold"),
                            year_contents(fy, n) + save))
    if guide:
        free = " Free." if guide.get("price") == 0 else ""
        offers.append(offer(buy_button(guide, "Pacing guide on TPT", place), f"The year at a glance, unit by unit and day by day.{free}"))
    cover_unit, cover = course_cover(course)
    picture = fan(cover, unit_href(course, cover_unit), f"Open Unit {cover_unit['num']} to buy it") if cover else ""
    if cover and topics:
        picture = fan(cover, unit_href(course, cover_unit), "See this lesson's prices")
    out.append(page_top(f'<a href="/shop.html">All courses</a> / {esc(course["name"])}', course["name"], lead, offers, picture))
    out.append(f'<h2 class="cur-h2">{"Topics" if topics else "Units"}</h2><ol class="cur-units">')
    for u in course["units"]:
        ub = u.get("bundle")
        label = "" if topics else f"Unit {u['num']}"
        meta = plural(unit_lessons(u), "lesson")
        if u.get("ref"):
            meta += f" · {u['ref']['course_name']} Unit {u['ref']['unit']}"
        elif u.get("note"):
            meta += f" · {u['note']}"
        cover = unit_cover(u)
        number = f'<span class="cur-unit-num">{esc(label)}</span>' if label else ""
        out.append(f'<li class="cur-unit{" has-picture" if cover else ""}">{shot(cover, look=False) if cover else ""}'
                   f'<div><h3>{number}<a href="{unit_href(course, u)}">{esc(u["name"])}</a></h3>'
                   f'<p class="cur-unit-meta">{esc(meta)}</p></div>'
                   f'{buy_button(ub, "Unit bundle", place, "cur-btn") if ub else ""}</li>')
    out.append("</ol>")
    extras = [x for x in course["extras"] if x["kind"] != "guide"]
    if extras:
        out.append(f'<h2 class="cur-h2">More for {esc(course["name"])}</h2>')
        out.append(extras_list(extras, place))
    out.append(fine_print(course))
    out.append(FOOT)
    return "".join(out)


def extras_list(items, place):
    groups = {}
    for x in items:
        groups.setdefault(GROUP_LABEL.get(x["kind"], "More resources"), []).append(x)
    out = ['<div class="cur-extras">']
    for label in sorted(groups):
        out.append(f'<details class="cur-group"><summary>{esc(label)} <span>({len(groups[label])})</span></summary><ul>')
        for x in groups[label]:
            out.append(f'<li><a href="{esc(tpt_link(x, place))}" target="_blank" rel="noopener">{esc(x["title"])}</a>'
                       f'<span class="cur-price">{esc(price_text(x))}</span></li>')
        out.append("</ul></details>")
    out.append("</div>")
    return "".join(out)


def unit_page(course, unit, prev_u, next_u):
    place = f"{course['slug']}-unit-{unit['num']}"
    n = len(unit["lessons"])
    has_test = not course.get("in_progress") or unit.get("test")
    desc = (f"{course['name']} Unit {unit['num']}: {unit['name']}. {plural(n, 'lesson')}, each with Guided Notes and a "
            f"Worksheet with answer key" + (", plus a unit review and test." if has_test else "."))
    items = []
    for l in unit["lessons"]:
        for x in (l["notes"], l["worksheet"], l["pair"]):
            if x:
                items.append(x)
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{course['name']} Unit {unit['num']}: {unit['name']}",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": l["name"]}
                              for i, l in enumerate(unit["lessons"])]}
    topics = is_topic_group(course)
    h1 = f"{course['name']}: {unit['name']}" if topics else f"Unit {unit['num']}: {unit['name']}"
    crumb = unit["name"] if topics else f"Unit {unit['num']}"
    out = [head(f"{course['name']} Unit {unit['num']}: {unit['name']}" if not topics else h1, desc, unit_path(course, unit), ld)]
    choice = "Buy one part, or both parts together." if topics or not unit.get("bundle") else \
        "Buy one part, both parts together, or the whole unit."
    note = f" A {unit['note']}." if unit.get("note") else ""
    lead = (f"{plural(n, 'lesson')}.{note} Each lesson has Guided Notes with Teacher Notes and a Worksheet "
            f"with a worked answer key. {choice}")
    offers = []
    if unit.get("bundle"):
        offers.append(offer(buy_button(unit["bundle"], "Unit bundle on TPT", place, "cur-btn cur-btn-gold"),
                            bundle_contents(unit)))
    if unit.get("test"):
        offers.append(offer(buy_button(unit["test"], "Review and test", place), "A review and a test, both with answer keys."))
    for b in unit.get("bundles", []):
        offers.append(offer(buy_button(b, "Bundle on TPT", place), b["title"]))
    out.append(page_top(f'<a href="/shop.html">All courses</a> / <a href="/{course_path(course)}">{esc(course["name"])}</a> / '
                        f'{esc(crumb)}', h1, lead, offers, fan(unit_cover(unit))))
    out.append('<h2 class="cur-h2">Lessons</h2><p class="cur-note">Answers are included with both parts, as PDF and Word files. '
               'Each price opens Teachers Pay Teachers (TPT), where you buy and download.</p><ol class="cur-lessons">')
    for l in unit["lessons"]:
        number = picture_id(l)
        same = f' data-buy="{number}"' if number else ""  # the viewer copies these buttons
        out.append(f'<li class="cur-lesson{" has-picture" if number else ""}">{shot(l)}'
                   f'<h3><span class="cur-lesson-num">{esc(l["num"])}</span>{esc(l["name"])}</h3>'
                   f'<div class="cur-lesson-buy"{same}>'
                   f'{buy_button(l["notes"], "Guided Notes", place)}'
                   f'{buy_button(l["worksheet"], "Worksheet", place)}'
                   f'{buy_button(l["pair"], "Notes + Worksheet", place, "cur-btn cur-btn-gold")}</div></li>')
    out.append("</ol>")
    nav = ['<div class="cur-pager" role="navigation" aria-label="Units">']
    if prev_u:
        nav.append(f'<a href="{unit_href(course, prev_u)}">&larr; {esc(prev_u["name"])}</a>')
    nav.append(f'<a href="/{course_path(course)}">All of {esc(course["name"])}</a>')
    if next_u:
        nav.append(f'<a href="{unit_href(course, next_u)}">{esc(next_u["name"])} &rarr;</a>')
    nav.append("</div>")
    out.append("".join(nav))
    out.append(fine_print(course))
    out.append(FOOT)
    return "".join(out)


def fill(path, name, content):
    """Replace what sits between <!-- BUILD:name:START --> and <!-- BUILD:name:END -->."""
    start, end = f"<!-- BUILD:{name}:START -->", f"<!-- BUILD:{name}:END -->"
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if start not in src or end not in src:
        print(f"  {path} has no {name} markers; skipping")
        return
    i, j = src.index(start) + len(start), src.index(end)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src[:i] + content + src[j:])


def course_card(c, level, short=False):
    """One course with a picture from a real lesson. level is its heading level on that page."""
    n = lesson_count(c)
    fy = c.get("full_year")
    _, cover = course_cover(c)
    pic = (f'<div class="cur-course-shot"><img src="/{PICTURES_URL}/{picture_id(cover)}/thumb.webp" '
           f'alt="From the lesson {esc(cover["name"])}" width="480" height="300" loading="lazy" decoding="async"></div>') if cover else ""
    what = plural(n, "lesson") if short or is_topic_group(c) else f"{plural(n, 'lesson')}, {plural(len(c['units']), 'unit')}"
    price = f"<p>Full year {esc(price_text(fy))}</p>" if fy else "<p>Single lessons and bundles</p>"
    go = "" if short else '<span class="cur-course-go">See every lesson <span aria-hidden="true">&rarr;</span></span>'
    wide = "" if fy else " is-wide"
    return (f'<a class="cur-course{wide}" href="/{course_path(c)}">{pic}<div class="cur-course-text"><h{level}>{esc(c["name"])}</h{level}>'
            f'<p>{esc(what)}</p>{"" if short else price}{go}</div></a>')


def write_course_cards(cat):
    cards = []
    for band, title in (("middle", "Middle school"), ("high", "High school")):
        group = [c for c in cat["courses"] if (GRADE_BAND.get(c["key"]) or "high") == band]
        cards.append(f'<h3 class="cur-band">{title}</h3><div class="cur-courses">' + "".join(course_card(c, 4) for c in group) + "</div>\n")
    fill("shop.html", "COURSES", "\n" + "".join(cards))
    full = [c for c in cat["courses"] if c.get("full_year")]
    fill("index.html", "COURSES", '\n<div class="cur-courses">' + "".join(course_card(c, 4, short=True) for c in full) + "</div>\n")
    words = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve"]
    count = f"{words[len(full)] if len(full) < len(words) else len(full)} full-year courses"
    for path in ("shop.html", "index.html"):  # the count can never fall behind the cards again
        fill(path, "COUNT", count)


def filter_rows(cat):
    rows, seen = [], set()

    def add(x, course, unit=None, lesson=None):
        """lesson: the lesson this is a part of, for its picture."""
        if not x or x["id"] in seen:
            return
        seen.add(x["id"])
        row = {"t": x["title"], "u": tpt_link(x, "shop-filter"), "p": price_text(x), "k": x["kind"],
               "c": course, "n": unit, "g": grades}
        if lesson and picture_id(lesson):
            row["i"], row["l"] = picture_id(lesson), lesson["name"]
        rows.append(row)

    for c in cat["courses"]:
        grades = COURSE_GRADES.get(c["key"], ["High school"])
        add(c.get("full_year"), c["name"])
        for u in c["units"]:
            add(u.get("bundle"), c["name"], u["num"])
            add(u.get("test"), c["name"], u["num"])
            for b in u.get("bundles", []):
                add(b, c["name"])
            for l in u["lessons"]:
                for x in (l["notes"], l["worksheet"], l["pair"]):
                    add(x, c["name"], u["num"], l)
        for x in c["extras"]:
            add(x, c["name"])
    names = {"prealgebra": "Pre-Algebra", "hs_extra": "High School", "other": "Other", "k2": "K to 2nd Grade",
             "grade1": "1st Grade Math", "grade2": "2nd Grade", "grade3": "3rd Grade", "grade4": "4th Grade",
             "grade5": "5th Grade", "elementary": "1st to 5th Grade", "kindergarten": "Kindergarten Math"}
    elem = {f"grade{n}": [f"{w} grade"] for n, w in ((1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (5, "5th"))}
    elem["elementary"] = ["1st grade", "2nd grade", "3rd grade", "4th grade", "5th grade"]
    for k, items in cat.get("more", {}).items():
        # the K to 2 elf kit (2026-12-07); 1st to 5th grade New Year items (2026-12-08); Kindergarten Math (2026-12-09)
        grades = {"k2": ["Kindergarten", "1st grade", "2nd grade"], "kindergarten": ["Kindergarten"],
                  **elem}.get(k, ["High school"])
        for x in items:
            add(x, names.get(k, k))
    return rows


def build():
    """Write every curriculum page; return sitemap entries."""
    if not os.path.exists(DATA_FILE):
        print(f"  {DATA_FILE} not found; skipping curriculum pages")
        return []
    with open(DATA_FILE, encoding="utf-8") as f:
        cat = json.load(f)
    urls = []
    os.makedirs(OUT_DIR, exist_ok=True)
    home = {(c["slug"], u["num"]): u["lessons"] for c in cat["courses"] for u in c["units"]}
    for course in cat["courses"]:
        for u in course["units"]:
            if u.get("ref"):  # taught in another course: show a picture from there
                u["shared"] = home.get((u["ref"]["course_slug"], u["ref"]["unit"]), [])
    for course in cat["courses"]:
        os.makedirs(os.path.join(OUT_DIR, course["slug"]), exist_ok=True)
        with open(course_path(course), "w", encoding="utf-8") as f:
            f.write(course_page(course))
        urls.append((f"{SITE}/{course_path(course)}", "weekly", "0.8"))
        units = course["units"]
        for i, u in enumerate(units):
            if u.get("ref"):
                continue  # Pre-Algebra units 2 to 11 are 7th and 8th grade units: link, no copy
            with open(unit_path(course, u), "w", encoding="utf-8") as f:
                f.write(unit_page(course, u, units[i - 1] if i else None, units[i + 1] if i + 1 < len(units) else None))
            urls.append((f"{SITE}/{unit_path(course, u)}", "weekly", "0.7"))
    write_course_cards(cat)
    rows = filter_rows(cat)
    with open(os.path.join(OUT_DIR, "catalog.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    bare = sum(1 for c in cat["courses"] for u in c["units"] for l in u["lessons"] if not picture_id(l))
    if bare:
        print(f"  {bare} lessons have no pictures yet (run make_lesson_pictures.py)")
    print(f"  wrote {len(cat['courses'])} course pages, {len(urls) - len(cat['courses'])} unit pages, "
          f"{len(rows)} catalog rows")
    return urls


if __name__ == "__main__":
    build()
