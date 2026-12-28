#!/usr/bin/env python3
"""
Curriculum pages: every Euclidia TPT listing, organized course > unit > lesson.

Reads data/catalog.json (built in the lesson-plan-generator repo by
course_plans/website_catalog/build_catalog.py from the live TPT store) and writes:

  curriculum/<course>.html            one page per full-year course
  curriculum/<course>/unit-<n>.html   one page per unit, every lesson with its links
  curriculum/catalog.json             compact list for the filter on shop.html
  the course cards on shop.html and index.html, between their BUILD markers

The kindergarten to 5th grade math courses, science, grammar and social studies: the catalog lists their TPT listings
without units, so data/elementary_courses.json says which listing is which lesson. Titles, links and
prices always come from the catalog. One listing there is one whole lesson. A lesson of social studies has its
own name as a third entry, because several TPT titles begin with the same words.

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
ELEMENTARY_FILE = os.path.join("data", "elementary_courses.json")
FIGURES_FILE = os.path.join("data", "lesson_figures.json")
PICTURES = os.path.join("images", "lessons")
PICTURES_URL = "images/lessons"
OUT_DIR = "curriculum"
SITE = "https://euclidiamath.com"

KIND_LABEL = {
    "lesson": "Lesson",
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
    "season": "Seasonal Activity",  # (2026-12-24: penguins, snow, 100th day, Lunar New Year)
    "other": "Resource",
}

# Headings for the "More for this course" groups
GROUP_LABEL = {
    "bundle": "Topic bundles", "sub_plans": "Sub plans", "bell_ringers": "Bell ringers", "exam": "Midterms and finals",
    "winter": "Snow day packets", "groundhog": "Groundhog Day activities", "christmas": "Christmas activities",
    "new_year": "New Year activities",
    "season": "Seasonal activities",
}

# The lesson shown on each course's card and at the top of its page (Guided Notes product number, or the whole lesson's)
COURSE_COVER = {
    "kindergarten": "18696909", "grade1": "18727409", "grade2": "18782017", "grade3": "18798481", "grade4": "18815351",
    "grade5": "18899126", "sciencek": "18930825", "science1": "18936281", "science2": "18938039", "science3": "18941764", "science4": "18942978", "science5": "18927582",
    "sciencemsl": "18948737", "sciencemse": "18949958", "sciencemsp": "18947511", "sciencehsp": "18951748", "sciencehsc": "18954239", "sciencehse": "18955160", "sciencehsb": "18957741",
    "grade6": "18340331", "grade7": "17369117", "grade8": "17958511", "prealgebra": "18338037", "algebra1": "18125842",
    "geometry": "18276278", "algebra2": "18188741", "ela2": "18962292", "ela3": "18962753", "ela4": "18963310", "ela5": "18963677", "ela1": "18964457", "elak": "18964762", "ela6": "18965098", "ela7": "18965262", "ela8": "18965544", "ap_precalc": "18574861", "hs_topics": "17801469",
    "hist5": "18974801", "hist6": "18976042", "hist8": "18979196",
}


# Grade levels, as the listings are tagged on TPT (high school listings are tagged 9th to 12th as one group)
COURSE_GRADES = {
    "kindergarten": ["Kindergarten"],
    "grade1": ["1st grade"],
    "grade2": ["2nd grade"],
    "grade3": ["3rd grade"],
    "grade4": ["4th grade"],
    "grade5": ["5th grade"],
    "sciencek": ["Kindergarten"],
    "science1": ["1st grade"],
    "science2": ["2nd grade"],
    "science3": ["3rd grade"],
    "science4": ["4th grade"],
    "science5": ["5th grade"],
    "elak": ["Kindergarten"], "ela1": ["1st grade"], "ela6": ["6th grade"], "ela7": ["7th grade"], "ela8": ["8th grade"],
    "ela2": ["2nd grade"], "ela3": ["3rd grade"], "ela4": ["4th grade"], "ela5": ["5th grade"],
    "hist5": ["5th grade"], "hist6": ["6th grade"], "hist8": ["8th grade"],
    "sciencemsl": ["6th grade", "7th grade", "8th grade"],
    "sciencemse": ["6th grade", "7th grade", "8th grade"],
    "sciencemsp": ["6th grade", "7th grade", "8th grade"],
    "grade6": ["6th grade"],
    "grade7": ["7th grade"],
    "grade8": ["8th grade"],
    "prealgebra": ["7th grade", "8th grade"],
}
GRADE_LABEL = {"grade6": "6th grade", "grade7": "7th grade", "grade8": "8th grade", "prealgebra": "7th and 8th grade"}
GRADE_BAND = {"grade6": "middle", "grade7": "middle", "grade8": "middle", "prealgebra": "middle"}
BANDS = (("elementary", "elementary", "Kindergarten to 5th grade"), ("middle", "middle-school", "Middle school"),
         ("high", "high-school", "High school"), ("science", "science", "Science"),
         ("ela", "ela", "English language arts"), ("social", "social-studies", "Social studies"))  # (band, link target on shop.html, heading)

# How each lesson ends, in the words of the full-year listings on TPT
LESSON_ENDS = {"kindergarten": "a game", "grade1": "a game or craft", "grade2": "a game or craft"}

# The pictured pages of a lesson, in the order of the viewer's buttons (look-inside.js knows the same names)
LOOK_PAGES = {"notes": "Student notes", "teacher": "Teacher notes with answers", "worksheet": "Worksheet", "key": "Answer key"}
FAN = ("teacher", "worksheet", "play", "day2", "notes", "practice", "chart")  # at the top of a page, the last one lies on top
ELEMENTARY_PAGES = {"chart": "Anchor chart", "notes": "Student notes", "day2": "Day 2 page", "slides": "Slides",  # a science lesson
                    "practice": "Practice page", "play": "Play page", "teacher": "Teacher page"}


def esc(text):
    return html.escape(str(text), quote=True)


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def lesson_name(title):
    """A lesson's name from its TPT title. The price already says Free, so the name does not."""
    name = re.sub(r"\bfree\b", "", title.split(" | ")[0], flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", name).replace(" :", ":").strip()


def load_catalog():
    """data/catalog.json, with the kindergarten to 5th grade listings arranged as courses.

    A listing named in the unit lists but gone from the catalog is left out. A listing the
    lists do not name yet is shown under "More for ..." on its course page.
    """
    with open(DATA_FILE, encoding="utf-8") as f:
        cat = json.load(f)
    lists = []
    if os.path.exists(ELEMENTARY_FILE):
        with open(ELEMENTARY_FILE, encoding="utf-8") as f:
            lists = json.load(f)
    courses = []
    for c in lists:
        items = {x["id"]: x for x in cat.get("more", {}).pop(c["key"], [])}
        if not items:
            continue

        def take(number, kind):
            x = items.pop(number, None)
            if x is None:
                print(f"  {c['name']}: listing {number} is not in the catalog, so it is left out")
            return x and {**x, "kind": kind}

        units = []
        for u in c["units"]:
            whole = [(num, take(number, "lesson"), own) for num, number, *own in u["lessons"]]
            units.append({"num": u["num"], "name": u["name"], "bundle": take(u["bundle"], "bundle"),
                          "test": take(u["check"], "unit_test"),
                          "lessons": [{"num": num, "name": own[0] if own else lesson_name(x["title"]), "whole": x,
                                       "notes": None, "worksheet": None, "pair": None} for num, x, own in whole if x]})
        year = next((x for x in items.values() if x["kind"] == "full_year"), None)
        extras = [{**x, "kind": "christmas"} if x["kind"] == "lesson" and "Christmas" in x["title"] else x
                  for x in items.values() if x is not year]
        new = [x["title"] for x in extras if x["kind"] == "lesson"]
        if new:
            print(f"  {c['name']}: {len(new)} lessons have no unit yet (add them to {ELEMENTARY_FILE}): {'; '.join(new)}")
        courses.append({"key": c["key"], "name": c["name"], "slug": c["slug"], "elementary": True,
                        "full_year": year, "units": units, "extras": extras})
    cat["courses"] = courses + cat["courses"]
    known = {(c["slug"], u["num"]): u for c in cat["courses"] for u in c["units"]}
    for u in (u for c in cat["courses"] for u in c["units"] if u.get("ref")):  # Pre-Algebra borrows units of 7th and 8th grade
        u["ref_lessons"] = known[u["ref"]["course_slug"], u["ref"]["unit"]]["lessons"]
    return cat


def lesson_parts(lesson):
    """The TPT listings a lesson is sold as: one whole lesson, or notes, worksheet and pair."""
    return [x for x in (lesson.get("whole"), lesson["notes"], lesson["worksheet"], lesson["pair"]) if x]


def picture_id(lesson):
    """The lesson's picture folder, or None when it has no pictures yet."""
    number = (lesson.get("whole") or lesson.get("notes") or {}).get("id")
    return number if number and os.path.exists(os.path.join(PICTURES, number, "thumb.webp")) else None


def look_pages(lesson):
    """The pages pictured for this lesson: (file name, label). Empty when it has no pictures."""
    number = picture_id(lesson)
    names = ELEMENTARY_PAGES if lesson.get("whole") else LOOK_PAGES
    return [(k, v) for k, v in names.items() if number and os.path.exists(os.path.join(PICTURES, number, k + ".webp"))]


def look_link(lesson):
    """href and data attributes of a link that opens the lesson's real pages."""
    number, pages = picture_id(lesson), look_pages(lesson)
    which = f' data-pages="{" ".join(k for k, _ in pages)}"' if lesson.get("whole") else ""
    return f'href="/{PICTURES_URL}/{number}/{pages[0][0]}.webp" data-look="{number}" data-name="{esc(lesson["name"])}"{which}'


@functools.lru_cache(maxsize=None)
def figures():
    """How much is drawn in each lesson's best graph or diagram (0 for none)."""
    if not os.path.exists(FIGURES_FILE):
        return {}
    with open(FIGURES_FILE, encoding="utf-8") as f:
        return json.load(f)


def unit_cover(unit):
    """The lesson with the most pages pictured and the fullest graph or diagram, else the first pictured lesson."""
    pictured = [x for x in unit.get("shared") or unit["lessons"] if picture_id(x)]
    size = figures()
    return max(pictured, key=lambda x: (len(look_pages(x)), size.get(picture_id(x), 0)), default=None)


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
    return f'<a class="cur-shot" {look_link(lesson)}>{img}<span>{esc(label)}</span></a>'


def fan(lesson, more="", more_label=""):
    """Three real pages from one lesson, for the top of a page. The look is made for three: a fourth page
    lands beside the others and is cut off on a phone, so the Day 2 page is left out then."""
    number = picture_id(lesson) if lesson else None
    if not number:
        return ""
    pages = dict(look_pages(lesson))
    if sum(k in pages for k in FAN) > 3:
        pages.pop("day2", None)
    imgs = "".join(f'<img src="/{PICTURES_URL}/{number}/{key}.webp" alt="{pages[key]} for {esc(lesson["name"])}" '
                   f'width="800" height="1149" decoding="async">' for key in FAN if key in pages)
    extra = f' data-more="{esc(more)}" data-more-label="{esc(more_label)}"' if more else ""
    return (f'<a class="cur-fan" {look_link(lesson)}{extra}>{imgs}'
            f'<span class="cur-fan-label">Look inside: {esc(lesson["name"])}</span></a>')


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
    if unit["lessons"] and unit["lessons"][0].get("whole"):  # K to 5: every lesson of the unit, free ones too, and its check
        return plural(len(unit["lessons"]), "lesson") + " and the unit check."
    title = unit["bundle"]["title"]
    count = re.search(r"(\d+) Lessons", title)
    if not count:
        return "The whole unit in one bundle."
    text = plural(int(count.group(1)), "lesson") + (" and the unit test." if "Unit Test" in title else ".")
    if int(count.group(1)) < len(unit["lessons"]):
        text += " The free lesson is separate."
    return text


def year_contents(fy, n, elementary=False):
    """What the full year's own TPT title promises. The K to 5 listings say it in their descriptions."""
    if elementary:
        return f"All {n} lessons, the unit checks and the pacing guide."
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


def free_lessons(unit):
    """Names of the lessons a teacher can try for free: every part of the lesson costs nothing on TPT."""
    names = []
    for l in unit.get("ref_lessons", unit["lessons"]):
        parts = [l["whole"]] if l.get("whole") else [l[k] for k in ("notes", "worksheet") if l.get(k)]
        if parts and all(x.get("price") == 0 for x in parts):
            names.append(l["name"])
    return names


def one_by_one(course):
    """What the pieces of a K to 5 full year cost when bought one at a time."""
    return sum(x.get("price") or 0 for u in course["units"] for x in [u["test"], *(l["whole"] for l in u["lessons"])] if x)


def lesson_contents(course):
    """What is in every lesson of a K to 5 course."""
    if is_ela(course):
        return ("teacher pages with what to say, an anchor chart, guided notes, matching PowerPoint slides, practice, a card activity, "
                "an exit check, and answer keys")
    if is_history(course):
        return ("teacher pages with what to say, an anchor chart, guided notes, matching PowerPoint slides, practice, a Day 2 activity, "
                "an exit check, and answer keys")
    if is_science(course):
        notes = "picture pages to read aloud" if course["key"] == "sciencek" else "guided notes"
        return (f"teacher pages with what to say and every answer, {notes}, matching PowerPoint slides, practice, "
                "a hands-on or real data part, an exit check, and answer keys")
    return (f"teacher pages with what to say and every answer, practice pages, "
            f"{LESSON_ENDS.get(course['key'], 'a game, craft or activity')}, and answer keys")


def is_ela(course):
    return course["key"].startswith("ela")


def is_science(course):
    return course["key"].startswith("science")


def is_history(course):
    """Social studies: US History for 5th and 8th grade, the Ancient World for 6th (2026-12-27)."""
    return course["key"].startswith("hist")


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
    elif course.get("elementary"):
        lead = (f"{plural(n, 'lesson')} in {plural(nu, 'unit')}. Each lesson has {lesson_contents(course)}. "
                f"Every unit ends with a unit check.")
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
             else f"{course['name']} Curriculum: {n} Lessons" + (", Unit Checks" if course.get("elementary") else
                                                                 ", Unit Tests" if tests_claimed(course) else ""))
    out = [head(title, desc, course_path(course), ld)]
    offers = []
    place = "course-" + course["slug"]
    if fy:
        lp = fy.get("list_price")
        save = f" ${lp:,.0f} if bought one by one." if lp and fy.get("price") and lp > fy["price"] else ""
        if course.get("elementary"):
            save = f" ${one_by_one(course):,.2f} if bought one by one."
        offers.append(offer(buy_button(fy, "Full year on TPT", place, "cur-btn cur-btn-gold"),
                            year_contents(fy, n, course.get("elementary")) + save))
    if guide:
        free = " Free." if guide.get("price") == 0 else ""
        plan = "month by month" if course.get("elementary") else "unit by unit and day by day"
        offers.append(offer(buy_button(guide, "Pacing guide on TPT", place), f"The year at a glance, {plan}.{free}"))
    cover_unit, cover = course_cover(course)
    if cover and sum(k in dict(look_pages(cover)) for k in FAN) < 3:  # too few pages for the fan: a fuller lesson of that unit
        cover = unit_cover(cover_unit)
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
        gift = free_lessons(u)
        if gift:
            meta += f" · Free {'lesson' if len(gift) == 1 else 'lessons'}: {'; '.join(gift)}"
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
    young = course.get("elementary")
    desc = (f"{course['name']} Unit {unit['num']}: {unit['name']}. {plural(n, 'lesson')}, each with Guided Notes and a "
            f"Worksheet with answer key" + (", plus a unit review and test." if has_test else "."))
    if young:
        ends = "picture pages, slides and a hands-on part" if course["key"] == "sciencek" else \
            "guided notes, slides and a hands-on or real data part" if is_science(course) else \
            "an anchor chart, guided notes, slides and a card activity" if is_ela(course) else \
            "an anchor chart, guided notes, slides and a Day 2 activity" if is_history(course) else \
            f"practice and {LESSON_ENDS.get(course['key'], 'a game, craft or activity')}"
        desc = (f"{course['name']} Unit {unit['num']}: {unit['name']}. {plural(n, 'lesson')}, each with teacher pages, {ends}"
                + (", plus a unit check." if unit.get("test") else "."))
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
    if young:
        days = "" if course["key"] == "kindergarten" else " Each lesson takes two school days."
        if course["key"] == "hist5":
            days = " Each lesson takes three class periods, or two with the writing as homework."
        lead = f"{plural(n, 'lesson')}. Each lesson has {lesson_contents(course)}.{days} Buy one lesson, or the whole unit."
    offers = []
    if unit.get("bundle"):
        offers.append(offer(buy_button(unit["bundle"], "Unit bundle on TPT", place, "cur-btn cur-btn-gold"),
                            bundle_contents(unit)))
    if unit.get("test"):
        offers.append(offer(buy_button(unit["test"], "Unit check", place), "Checks the whole unit, with a teacher page and an answer key.")
                      if young else
                      offer(buy_button(unit["test"], "Review and test", place), "A review and a test, both with answer keys."))
    for b in unit.get("bundles", []):
        offers.append(offer(buy_button(b, "Bundle on TPT", place), b["title"]))
    out.append(page_top(f'<a href="/shop.html">All courses</a> / <a href="/{course_path(course)}">{esc(course["name"])}</a> / '
                        f'{esc(crumb)}', h1, lead, offers, fan(unit_cover(unit))))
    files = "Each lesson is a print-ready PDF and an editable Word file. " if young else "Answers are included with both parts, as PDF and Word files. "
    if is_science(course):
        files = "Each lesson is a print-ready PDF, the same pages as an editable Word file, and a PowerPoint file. "
    if is_ela(course) or is_history(course):
        files = "Each lesson is a print-ready PDF, the same pages as an editable Word file, and a PowerPoint file. "
    out.append(f'<h2 class="cur-h2">Lessons</h2><p class="cur-note">{files}'
               'Each price opens Teachers Pay Teachers (TPT), where you buy and download.</p><ol class="cur-lessons">')
    for l in unit["lessons"]:
        number = picture_id(l)
        same = f' data-buy="{number}"' if number else ""  # the viewer copies these buttons
        out.append(f'<li class="cur-lesson{" has-picture" if number else ""}">{shot(l)}'
                   f'<h3><span class="cur-lesson-num">{esc(l["num"])}</span>{esc(l["name"])}</h3>'
                   f'<div class="cur-lesson-buy"{same}>'
                   f'{buy_button(l.get("whole"), "Get this lesson", place, "cur-btn cur-btn-gold")}'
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
    if short and (is_ela(c) or is_history(c)):
        what = f"{plural(n, 'lesson')} with slides and anchor charts"
    elif short and is_science(c):
        what = f"{plural(n, 'lesson')} with slides and hands-on parts"
    else:
        what = plural(n, "lesson") if short or is_topic_group(c) else f"{plural(n, 'lesson')}, {plural(len(c['units']), 'unit')}"
    price = f"<p>Full year {esc(price_text(fy))}</p>" if fy else "<p>Single lessons and bundles</p>"
    go = "" if short else '<span class="cur-course-go">See every lesson <span aria-hidden="true">&rarr;</span></span>'
    wide = " is-wide" if is_science(c) or is_ela(c) or is_history(c) or not fy else ""  # science has a row of its own
    return (f'<a class="cur-course{wide}" href="/{course_path(c)}">{pic}<div class="cur-course-text"><h{level}>{esc(c["name"])}</h{level}>'
            f'<p>{esc(what)}</p>{"" if short else price}{go}</div></a>')


def band_of(course):
    if is_ela(course):
        return "ela"
    if is_history(course):
        return "social"
    if is_science(course):
        return "science"
    return "elementary" if course.get("elementary") else GRADE_BAND.get(course["key"], "high")


def write_course_cards(cat):
    cards = []
    for band, anchor, title in BANDS:
        group = [c for c in cat["courses"] if band_of(c) == band]
        if group:
            small = " is-small" if band == "elementary" else ""
            cards.append(f'<h3 class="cur-band" id="{anchor}">{title}</h3><div class="cur-courses{small}">'
                         + "".join(course_card(c, 4) for c in group) + "</div>\n")
    fill("shop.html", "COURSES", "\n" + "".join(cards))
    full = [c for c in cat["courses"] if c.get("full_year")]
    science = [c for c in full if is_science(c)]
    ela = [c for c in full if is_ela(c)]
    social = [c for c in full if is_history(c)]
    young = [c for c in full if c.get("elementary") and c not in science and c not in ela and c not in social]
    older = [c for c in full if not c.get("elementary")]
    home = [f'<div class="cur-courses{" is-small" if group is young else ""}">'
            + "".join(course_card(c, 4, short=True) for c in group) + "</div>\n" for group in (young, older, science, ela, social) if group]
    fill("index.html", "COURSES", "\n" + "".join(home))
    words = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve",
             "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen", "Twenty"]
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
            if lesson.get("whole"):
                row["s"] = " ".join(k for k, _ in look_pages(lesson))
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
                for x in lesson_parts(l):
                    add(x, c["name"], u["num"], l)
        for x in c["extras"]:
            add(x, c["name"])
    names = {"prealgebra": "Pre-Algebra", "hs_extra": "High School", "other": "Other", "k2": "K to 2nd Grade",
             "grade1": "1st Grade Math", "grade2": "2nd Grade", "grade3": "3rd Grade", "grade4": "4th Grade",
             "grade5": "5th Grade", "elementary": "1st to 5th Grade", "kindergarten": "Kindergarten Math", "sciencek": "Kindergarten Science", "science1": "1st Grade Science",
             "science2": "2nd Grade Science", "science3": "3rd Grade Science", "science4": "4th Grade Science", "science5": "5th Grade Science",
             "sciencemsl": "Middle School Life Science", "sciencemse": "Middle School Earth and Space Science",
             "sciencemsp": "Middle School Physical Science", "sciencehsb": "High School Biology",
             "sciencehsc": "High School Chemistry", "sciencehsp": "High School Physics",
             "sciencehse": "High School Earth and Space Science",
             **{f"ela{n}": f"{w} Grade Grammar and Vocabulary" for n, w in ((1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (5, "5th"), (6, "6th"), (7, "7th"), (8, "8th"))},
             "elak": "Kindergarten Grammar and Vocabulary",
             "social_k2": "K to 2nd Grade Social Studies", "social_35": "3rd to 5th Grade Social Studies",
             "social_68": "6th to 8th Grade Social Studies",
             "hist5": "5th Grade US History", "hist6": "6th Grade Ancient World", "hist8": "8th Grade US History"}
    elem = {f"grade{n}": [f"{w} grade"] for n, w in ((1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (5, "5th"))}
    elem.update({k: v for k, v in COURSE_GRADES.items() if k.startswith(("science", "ela"))})
    elem["elementary"] = ["1st grade", "2nd grade", "3rd grade", "4th grade", "5th grade"]
    elem.update({"social_k2": ["Kindergarten", "1st grade", "2nd grade"], "social_35": ["3rd grade", "4th grade", "5th grade"],
                 "social_68": ["6th grade", "7th grade", "8th grade"],
                 "hist5": ["5th grade"], "hist6": ["6th grade"], "hist8": ["8th grade"]})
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
    cat = load_catalog()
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
