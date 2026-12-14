"""Funding, conferences and training (no LLM here; text and dates are written/extracted by summarise.py).
Sources: config/funding.yaml, conferences.yaml, training.yaml (curated watchlists, extended by the monthly sweep) + the UKRI funding RSS feed.
Each watched page is fetched weekly; the deadline-relevant text is hashed. A NEW entry or a CHANGED page becomes an item for Claude
(extracts deadline / dates / status + writes the card); the extracted facts are kept in state/opportunities.json.
Cards (no spam): new entry, page updated, or 8/4/2 weeks before a deadline. Everything with a known deadline feeds the deadline strip.
With Claude off (llm.enabled false) the card text is the curated `notes`; with `deadlines: false` in settings.yaml there are no
countdown cards, strip or deadline badges, so a card appears only when an entry is new or its page changed (or a new UKRI call)."""
import datetime as dt, hashlib, html, os, re, xml.etree.ElementTree as ET
from .common import STATE, CONFIG, get, load_json, write_json, load_yaml, item_id, clean, log, parse_date

KIND_FILES = {"funding": "funding.yaml", "conference": "conferences.yaml", "training": "training.yaml"}
STATE_FILE = os.path.join(STATE, "opportunities.json")
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 PsychoPal/1.0"
KEY_RE = re.compile(r"deadline|closing date|closes|close on|apply by|applications? (open|close|due)|submission|abstracts?|registration|"
                    r"call (opens|closes)|open for applications|dates?|\b20\d\d\b", re.I)
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"

def load_watchlist():
    out = []
    for kind, fn in KIND_FILES.items():
        path = os.path.join(CONFIG, fn)
        if not os.path.exists(path):
            continue
        for e in (load_yaml(fn).get("items") or []):
            if e.get("disabled"):
                continue
            e = dict(e)
            e["kind"] = kind
            e["key"] = f"{kind}:{e['id']}"
            out.append(e)
    return out

# ---------------- eligibility ----------------
def eligibility(e, profile, today):
    """(show?, note). Hides schemes that are clearly closed to Claudio; otherwise a short note when facts are missing."""
    el = e.get("eligibility") or {}
    if not el:
        return True, ""
    phd = parse_date(profile.get("phd_awarded"))
    mx = el.get("max_years_post_phd")
    if mx:
        if phd:
            yrs = (today - phd).days / 365.25
            if yrs > mx + 0.25:
                return False, ""
        else:
            note = f"≤{mx} yrs post-PhD"
            return True, note
    if el.get("requires_moving_country") and profile.get("open_to_moving_abroad") is False:
        return False, ""
    if el.get("requires_moving_country"):
        return True, "requires moving country"
    return True, ""

# ---------------- page fetch + change detection ----------------
def page_text(url):
    h = get(url, expect="text", timeout=25, retries=1, headers={"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml"})
    h = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer|header|form|iframe)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?is)<!--.*?-->", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</(p|li|h\d|tr|div)>", "\n", h)
    t = html.unescape(re.sub(r"<[^>]+>", " ", h))
    lines = [re.sub(r"[ \t\r\f\v]+", " ", l).strip() for l in t.split("\n")]
    return "\n".join(l for l in lines if len(l) > 2)

def relevant(text, limit=1600):
    """Lines most likely to carry dates/deadlines (keeps tokens and hash noise low)."""
    lines = text.split("\n")
    keep, n = [], 0
    for i, l in enumerate(lines):
        if KEY_RE.search(l) or re.search(rf"\b\d{{1,2}}(st|nd|rd|th)? ({MONTHS})|({MONTHS})[a-z]* \d{{1,2}}\b", l, re.I):
            chunk = " ".join(lines[max(0, i - 1): i + 2])
            if chunk not in keep:
                keep.append(chunk); n += len(chunk)
        if n > limit:
            break
    head = " ".join(lines[:6])[:300]
    return (head + "\n" + "\n".join(keep))[: limit + 300]

def digest(s):
    s = re.sub(r"\s+", " ", s.lower())
    s = re.sub(r"(cookie|accept all|privacy|©|copyright)[^.]{0,80}", "", s)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]

# ---------------- UKRI feed ----------------
UKRI_FEED = "https://www.ukri.org/opportunity/feed/"
UKRI_KEEP = re.compile(r"\b(MRC|Medical Research Council)\b|fellowship|early[- ]career|new investigator|career development|mental health|"
                       r"neuro|psychiatr|psycholog|brain|pharmacolog|imaging|biomedical", re.I)
UKRI_DROP = re.compile(r"\b(studentship|doctoral|PhD students?|CDT|centre for doctoral|innovation loans?|business|SME|procurement|"
                       r"Innovate UK|STFC|EPSRC only|AHRC|NERC|agri|crop|livestock|net zero|quantum|space)\b", re.I)

def ukri(start, end, seen, force=()):
    """New UKRI calls (published in the week, or the week before) for a postdoc in MRC / mental-health / neuroscience research.
    force: patterns of watched schemes (call_match); a call matching one is kept whatever its wording."""
    xml = get(UKRI_FEED, expect="text", timeout=30, retries=2)
    root = ET.fromstring(xml.encode("utf-8"))
    out = []
    for it in root.iter("item"):
        title = clean(it.findtext("title")); link = (it.findtext("link") or "").strip()
        desc = clean(html.unescape(it.findtext("description") or ""))
        pub = it.findtext("pubDate") or ""
        try:
            d = dt.datetime.strptime(pub[:16], "%a, %d %b %Y").date()
        except ValueError:
            d = None
        if not link or (d and not (start - dt.timedelta(days=7) <= d <= end)):
            continue
        text = f"{title} {desc}"
        if not any(rx.search(title) for rx in force) and (not UKRI_KEEP.search(text) or UKRI_DROP.search(text)):
            continue
        cid = item_id("funding", link)
        if cid in seen:
            continue
        out.append({"id": cid, "kind": "funding", "title": title, "url": link, "funder": "UKRI", "date": str(d or ""),
                    "description": desc, "reason": "NEW CALL · UKRI", "_call": True})
    return out

# ---------------- NIHR funding-opportunities list ----------------
# Server-rendered list, newest opening date first, 10 per page: programme tag, title, teaser, opening/closing date, status.
NIHR_LIST = "https://www.nihr.ac.uk/researchers/funding-opportunities"
NIHR_KEEP = re.compile(r"postdoctoral|post-doctoral|development and skills|\bDSE\b|fellowship|career development|efficacy and mechanism|"
                       r"\bEME\b|mental (health|illness)|psychiatr|depress|anxiety|psychos[ie]s|schizophren|bipolar|addiction|substance|"
                       r"alcohol|drug (use|misuse)|gambling|neuro|brain|psycholog|psychedelic|suicid|self-harm|eating disorder|trauma|ptsd", re.I)
NIHR_DROP = re.compile(r"predoctoral|pre-doctoral|\bdoctoral (award|fellowship)|internship|\bPhD\b|global health|clinical lectureship|"
                       r"local authority|dental|midwi|nursing", re.I)

def _tag_text(s):
    return clean(html.unescape(re.sub(r"<[^>]+>", " ", s or "")))

def nihr_parse(h):
    """Rows of the NIHR list page: dicts with url, programme, title, teaser, opens, closes (YYYY-MM-DD) and status."""
    out = []
    for row in re.split(r'<div class="views-row">', h)[1:]:
        m = re.search(r'href="(/funding/[^"]+)"', row)
        t = re.search(r"<h3>(.*?)</h3>", row, re.S)
        if not m or not t:
            continue
        g = lambda rx: (re.search(rx, row, re.S) or [None, ""])[1]
        out.append({"url": "https://www.nihr.ac.uk" + m.group(1), "title": _tag_text(t.group(1)),
                    "programme": _tag_text(g(r'<p class="tag[^"]*"[^>]*>(.*?)</p>')),
                    "teaser": _tag_text(g(r'field--name-field-teaser-copy[^>]*>(.*?)</div>')),
                    "opens": g(r'Opening date:</span>.*?<time datetime="(\d{4}-\d{2}-\d{2})'),
                    "closes": g(r'Closing date:</span>.*?<time datetime="(\d{4}-\d{2}-\d{2})'),
                    "status": g(r'class="status status--([a-z-]+)"').replace("-", " ")})
    return out

def nihr(start, end, seen, pages=2, force=()):
    """New NIHR calls (opened in the week, or the week before) that suit a postdoc in mental-health / neuroscience research.
    force: as in ukri()."""
    out = []
    for p in range(pages):
        h = get(NIHR_LIST, params={"page": p} if p else None, expect="text", timeout=30, retries=1,
                headers={"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml"})
        rows = nihr_parse(h)
        for r in rows:
            d = parse_date(r["opens"]) if r["opens"] else None
            text = f"{r['programme']} {r['title']} {r['teaser']}"
            if (d and not (start - dt.timedelta(days=7) <= d <= end)) or r["status"] == "closed":
                continue
            if not any(rx.search(r["title"]) for rx in force) and (not NIHR_KEEP.search(text) or NIHR_DROP.search(text)):
                continue
            cid = item_id("funding", r["url"])
            if cid in seen or any(x["id"] == cid for x in out):
                continue
            desc = (f"{r['programme']}. {r['teaser']} Opening date: {r['opens'] or 'not given'}. Closing date: "
                    f"{r['closes'] or 'not given'}. Status: {r['status'] or 'not given'}.")
            out.append({"id": cid, "kind": "funding", "title": r["title"], "url": r["url"], "funder": "NIHR", "date": r["opens"],
                        "description": desc, "reason": "NEW CALL · NIHR", "_call": True,
                        "_opens": r["opens"], "_closes": r["closes"], "_status": r["status"]})
        if not rows or all((parse_date(r["opens"]) or end) < start - dt.timedelta(days=7) for r in rows if r["opens"]):
            break           # sorted by opening date: nothing newer on the next page
    return out

# ---------------- scheme status, read from the page itself (no Claude) ----------------
STATUS_RES = [(re.compile(r"opportunity status:\s*(open|closed|upcoming)", re.I), None),       # UKRI opportunity pages
              (re.compile(r"\bstatus:\s*(open|closed|upcoming|opening soon)", re.I), None),     # NIHR pages (newest round first)
              (re.compile(r"\bapply any ?time\b|applications are accepted (all )?year[- ]round|no closing date|"
                          r"rolling (basis|call|deadline)", re.I), "rolling")]                  # Wellcome: rolling schemes

def page_status(text, url=""):
    """open | rolling | upcoming | closed from an explicit label on a single scheme's page, else "" (search and list pages, whose
    first result may be another scheme, are skipped)."""
    if "?" in (url or ""):
        return ""
    for rx, fixed in STATUS_RES:
        m = rx.search(text or "")
        if m:
            s = fixed or m.group(1).lower()
            return "upcoming" if s == "opening soon" else s
    return ""

def scheme_links(watch):
    """[(entry key, feed, compiled call_match)] for watched schemes with call_feed + call_match (funding.yaml)."""
    out = []
    for e in watch:
        if e.get("call_feed") and e.get("call_match"):
            try:
                out.append((e["key"], e["call_feed"], re.compile(e["call_match"], re.I)))
            except re.error as ex:
                log(f"opportunities: bad call_match for {e['id']}: {ex}")
    return out

# ---------------- main ----------------
def ai_read(rec, cache):
    """True once Claude has read some version of this entry's page (the first run, with Claude off, only marked pages as seen)."""
    return bool(rec.get("ai_read") or (cache.get(rec.get("card_id") or "") or {}).get("ai"))

def collect(start, end, settings, week, shown_ids, disliked):
    """Returns (items_for_llm_and_cards, ctx). Call finalise(items, ctx) after summarise()."""
    from .summarise import load_cache
    today = dt.date.today()
    st = load_json(STATE_FILE, default={"entries": {}, "first_run_done": False})
    profile = load_yaml("profile.yaml") if os.path.exists(os.path.join(CONFIG, "profile.yaml")) else {}
    items, stats = [], {"watched": 0, "fetched": 0, "fetch_failed": [], "changed": 0, "new": 0, "hidden_ineligible": 0}
    cache = load_cache() if settings.get("_llm_on") else {}
    watch = load_watchlist()
    # pages only marked as seen while Claude was off: Claude reads a few each week (major funders first, then other funding,
    # conferences, courses), so they get their status and dates without a flood of cards in one week
    unread = [e for e in watch if settings.get("_llm_on") and not e.get("no_fetch") and e.get("url")
              and (st["entries"].get(e["key"]) or {}).get("extracted") and not ai_read(st["entries"][e["key"]], cache)
              and eligibility(e, profile, today)[0]]
    unread.sort(key=lambda e: (not e.get("major"), list(KIND_FILES).index(e["kind"])))
    catch_up = {e["key"] for e in unread[: settings.get("unread_pages_per_week", 3)]}
    stats["unread_left"] = max(0, len(unread) - len(catch_up))
    for e in watch:
        stats["watched"] += 1
        show, note = eligibility(e, profile, today)
        if not show:
            stats["hidden_ineligible"] += 1; continue
        rec = st["entries"].get(e["key"], {})
        if rec.get("card_id") in disliked:      # 👎 on this entry's card = stop showing it
            continue
        snippet, h, pstat = None, None, None
        if e.get("url") and not e.get("no_fetch"):     # no_fetch: the site blocks automated checks; dates come from the YAML
            try:
                full = page_text(e["url"])
                snippet, pstat = relevant(full), page_status(full, e["url"])
                h = digest(snippet)
                stats["fetched"] += 1
            except Exception as ex:
                stats["fetch_failed"].append(f"{e['id']}: {str(ex)[:80]}")
        # never successfully read yet (also retries after an LLM outage), or a page only marked as seen while Claude was off whose
        # turn it is this week (e.g. the major schemes, never shown since the first run)
        is_new = not rec.get("extracted") or e["key"] in catch_up
        changed = (not is_new) and h is not None and rec.get("hash") and h != rec.get("hash") and rec.get("hash_week") != week
        if is_new:
            stats["new"] += 1
        if changed:
            stats["changed"] += 1
        version = (h or rec.get("hash") or "nohash")
        base = {"kind": e["kind"], "entry": e["key"], "title": e["name"], "url": e.get("url", ""), "funder": e.get("funder") or e.get("organiser", ""),
                "organiser": e.get("organiser", ""), "location": e.get("location", ""), "eligibility_note": note,
                "notes": e.get("notes", ""), "deadline": e.get("deadline") or rec.get("deadline", ""),
                "event_dates": e.get("event_dates") or rec.get("event_dates", ""), "status": rec.get("status", ""),
                "major": bool(e.get("major")), "page_status": pstat if pstat is not None else rec.get("page_status", "")}
        if (is_new or changed) and snippet is not None:
            # this version of the page gets (re)read by Claude: dates + card text. Card id changes with the page version.
            base.update({"id": item_id(e["kind"], f"{e['key']}|{version}"), "description": (e.get("notes", "") + "\n" + snippet).strip(),
                         "page_text": snippet, "reason": "NEW ON YOUR RADAR" if is_new else "PAGE UPDATED", "_extract": True,
                         "_hash": h, "deadline": e.get("deadline") or regex_deadline(snippet, today),
                         "event_dates": e.get("event_dates", ""), "status": ""})
            items.append(base)
        else:
            base.update({"id": rec.get("card_id") or item_id(e["kind"], f"{e['key']}|{version}"), "description": e.get("notes", ""),
                         "_hash": h})
            items.append(base)
        if h is not None:
            rec_new = {**rec, "hash": h, "hash_week": week if (is_new or changed) else rec.get("hash_week", week), "seen": str(today),
                       "page_status": pstat or ""}
            st["entries"][e["key"]] = rec_new
    links = scheme_links(watch)
    for name, fn, cap in (("ukri", ukri, settings.get("ukri_max", 6)), ("nihr", nihr, settings.get("nihr_max", 4))):
        try:
            u = fn(start, end, shown_ids, force=[rx for _, feed, rx in links if feed == name])
            for c in u:
                c["scheme"] = next((k for k, feed, rx in links if feed == name and rx.search(c["title"])), None)
            u.sort(key=lambda c: not c.get("scheme"))      # a new round of a major scheme is never capped away
            items += u[:cap]
            stats[name] = len(u)
        except Exception as ex:
            stats[name + "_error"] = f"{type(ex).__name__}: {str(ex)[:120]}"
    items = [i for i in items if i["id"] not in disliked and not (i.get("entry") and i["entry"] in disliked)]
    log(f"opportunities: {stats['watched']} watched, {stats['fetched']} fetched, {stats['new']} new, {stats['changed']} changed, "
        f"{len(stats['fetch_failed'])} fetch failures, ukri {stats.get('ukri', stats.get('ukri_error'))}, "
        f"nihr {stats.get('nihr', stats.get('nihr_error'))}")
    return items, {"state": st, "stats": stats, "week": week, "today": today}

MONTH_N = {m: i + 1 for i, m in enumerate(MONTHS.split("|"))}
DATE_RE = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({MONTHS})[a-z]*\.?,?\s+(20\d\d)\b|\b({MONTHS})[a-z]*\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(20\d\d)\b", re.I)
DEADLINE_CTX = re.compile(r"(deadline|closing date|closes|close on|apply by|submissions? (deadline|close)|abstracts? due)[^\n]{0,80}", re.I)

def regex_deadline(text, today):
    """Free fallback when Claude is unavailable: first future date that follows a deadline-like word."""
    for m in DEADLINE_CTX.finditer(text or ""):
        d = DATE_RE.search(m.group(0))
        if not d:
            continue
        try:
            if d.group(1):
                day, mon, yr = int(d.group(1)), MONTH_N[d.group(2)[:3].lower()], int(d.group(3))
            else:
                day, mon, yr = int(d.group(5)), MONTH_N[d.group(4)[:3].lower()], int(d.group(6))
            x = dt.date(yr, mon, day)
        except (ValueError, KeyError):
            continue
        if x >= today:
            return str(x)
    return ""

def weeks_between(a, b):
    """Whole weeks from ISO week a ('2026-W49') to b; a large number when a is missing or unreadable."""
    try:
        da, db = (dt.date.fromisocalendar(int(w[:4]), int(w.split("W")[1]), 1) for w in (a, b))
        return (db - da).days // 7
    except (TypeError, ValueError, IndexError):
        return 999

def _days(s, today):
    d = parse_date(s) if s and len(str(s)) >= 10 else None
    return (d - today).days if d else None

PANEL_STATUS = ("open", "rolling", "upcoming", "closed", "check")
LIVE_CALL_DAYS = 84     # a linked call with no known closing date counts as open for 12 weeks after it was found

def live_call(rec, today):
    """The scheme's current round from the UKRI / NIHR feed (stored by finalise), while it is still open, else None."""
    lc = rec.get("live_call") or {}
    if not lc.get("url"):
        return None
    closes, found = parse_date(lc.get("closes") or "") if lc.get("closes") else None, parse_date(lc.get("found") or "")
    if closes:
        return lc if closes >= today else None
    return lc if found and (today - found).days <= LIVE_CALL_DAYS else None

def _short(d):
    return f"{d.day} {d.strftime('%b %Y')}"

def major_panel(items, st, cache, today):
    """The "Major funders" box (major: true in funding.yaml): every such scheme each week, whether or not its page changed, with its
    status (the page's own label first, e.g. UKRI "Opportunity status: Closed" or Wellcome "Apply anytime"; else Claude's last
    reading, closed once its deadline has passed; else "check") and a one-line note (Claude's card text, else the curated note).
    A new round found in the UKRI / NIHR feed (live_call) overrides both: open, or opening soon, until it closes, linked to the call.
    Grouped by funder, in watchlist order."""
    rows, rank = [], {}
    for i, it in enumerate(items):
        if not it.get("major") or not it.get("entry"):
            continue
        rec = st["entries"].get(it["entry"], {})
        lc, url = live_call(rec, today), it.get("url", "")
        if lc:
            opens = parse_date(lc["opens"]) if lc.get("opens") else None
            closes = parse_date(lc["closes"]) if lc.get("closes") else None
            status = "upcoming" if (opens and opens > today) or lc.get("status") in ("upcoming", "opening soon") else "open"
            note, url = f"New call: {lc['title']}" + (f" (closes {_short(closes)})" if closes else "") + ".", lc["url"]
        else:
            status = it.get("page_status") or ""
            if not status:
                s, dl = rec.get("status") or "", parse_date(rec.get("deadline")) if rec.get("deadline") else None
                if s in ("open", "upcoming") and dl and dl < today:
                    s = "closed"
                status = s if s in ("open", "upcoming", "closed") else "check"
            c = cache.get(rec.get("card_id") or "") or {}
            note = (it.get("post") if it.get("ai") else "") or (c.get("post") if c.get("ai") else "") or it.get("notes", "")
        rank.setdefault(it.get("funder", ""), len(rank))
        rows.append((rank[it.get("funder", "")], i, {"id": it["id"], "name": it["title"], "funder": it.get("funder", ""),
                                                     "url": url, "status": status, "note": re.sub(r"\s+", " ", note).strip()[:300]}))
    return [r for _, _, r in sorted(rows, key=lambda x: (x[0], x[1]))]

def finalise(items, ctx, settings, shown_ids):
    """After summarise(): store extracted dates, decide which items become cards, build the deadline strip. Also puts the
    "Major funders" box in ctx["funders"]."""
    from .summarise import load_cache
    cache = load_cache()
    st, today, week = ctx["state"], ctx["today"], ctx["week"]
    first_run = not st.get("first_run_done")
    any_read = False
    # deadlines: false (settings.yaml) = no countdown cards, no "Upcoming deadlines" strip, no deadline badges
    use_deadlines = settings.get("deadlines", True)
    # without Claude the curated note is the card text, so a page counts as read once it has been shown (else it is "new" every week)
    llm_on = settings.get("_llm_on", True)
    cd = sorted(settings.get("countdown_weeks", [8, 4, 2]), reverse=True)
    cards, strip = [], []
    for it in items:
        key = it.get("entry")
        claude_deadline = it.get("deadline") or ""      # before deadlines: false blanks it (a linked call keeps its closing date)
        if key:
            rec = st["entries"].setdefault(key, {})
            # did Claude find different facts on the new page version? (else a "page updated" card is mostly page noise)
            facts_changed = bool(it.get("ai")) and any(it.get(k) and it.get(k) != rec.get(k) for k in ("deadline", "event_dates", "status"))
            if it.get("_extract"):
                for k in ("deadline", "event_dates", "status"):
                    if it.get(k):
                        rec[k] = it[k]
                rec["card_id"] = it["id"]
                if it.get("ai") or not llm_on:
                    rec["extracted"] = True
                    any_read = True
                if it.get("ai"):
                    rec["ai_read"] = True
            it["deadline"] = it.get("deadline") or rec.get("deadline", "")
            it["event_dates"] = it.get("event_dates") or rec.get("event_dates", "")
        if not use_deadlines:
            it["deadline"] = ""
        days = _days(it.get("deadline"), today)
        if days is not None and 0 <= days <= settings.get("deadline_strip_days", 90):
            strip.append({"id": it["id"], "name": it["title"], "kind": it["kind"], "deadline": it["deadline"][:10], "url": it.get("url", ""),
                          "label": "abstracts" if it["kind"] == "conference" else "deadline"})
        show = False
        if it.get("_call"):
            show = True
        elif it.get("_extract"):
            # first run: everything is "new", so only surface what is actionable soon (the rest waits for its countdown)
            show = (not first_run) or (days is not None and 0 <= days <= 120) or it.get("status") == "open"
        if not show and days is not None and days >= 0 and key:
            for w in cd:
                if abs(days - 7 * w) <= 3:
                    cdid = item_id(it["kind"], f"{key}|countdown|{w}|{it['deadline'][:10]}")
                    if cdid not in shown_ids:
                        prev = cache.get(rec.get("card_id") or "", {})   # reuse the text written for this entry's page version
                        it = {**it, "id": cdid, "reason": f"DEADLINE IN {w} WEEKS", "post": it.get("post") or prev.get("post") or it.get("notes", ""),
                              "why_you": it.get("why_you") or prev.get("why_you", ""), "ai_tags": it.get("ai_tags") or prev.get("tags", [])}
                        show = True
                    break
        if days is not None and days < 0 and not it.get("_call"):
            show = False      # already closed
        if it.get("_call") and it.get("relevant") == "no":     # Claude: he can't apply, or it's off-field (cached: stays hidden)
            show = False
            ost = ctx.setdefault("stats", {})
            ost["calls_hidden"] = ost.get("calls_hidden", 0) + 1
        if it.get("_extract") and it.get("status") == "closed":  # Claude read the page as closed
            show = False
        # pages with news tickers or rotating content change every week: a "page updated" card only when Claude found new facts
        # (status, deadline, dates), or at most once every page_update_min_weeks
        if (show and key and it.get("reason") == "PAGE UPDATED" and not facts_changed
                and weeks_between(rec.get("card_week"), week) < settings.get("page_update_min_weeks", 4)):
            show = False
            ost = ctx.setdefault("stats", {})
            ost["updates_quiet"] = ost.get("updates_quiet", 0) + 1
        if show:
            if key:
                rec["card_week"] = week
            cards.append(it)
            if it.get("_call") and it.get("scheme") and it.get("status") != "closed":
                # a new round of a watched major scheme: the "Major funders" box shows the scheme as open until this closes
                st["entries"].setdefault(it["scheme"], {})["live_call"] = {
                    "title": it["title"], "url": it.get("url", ""), "opens": it.get("_opens") or "",
                    "closes": it.get("_closes") or claude_deadline[:10], "status": it.get("_status") or it.get("status") or "",
                    "found": str(today)}
    # the call card replaces the scheme's own card that week (e.g. "DSE Award: Cohort 12" and the DSE Award page)
    linked = {c["scheme"] for c in cards if c.get("_call") and c.get("scheme")}
    if linked:
        n0, cards = len(cards), [c for c in cards if c.get("entry") not in linked]
        if len(cards) < n0:
            ost = ctx.setdefault("stats", {})
            ost["scheme_cards_merged"] = ost.get("scheme_cards_merged", 0) + n0 - len(cards)
    if any_read:
        st["first_run_done"] = True
    write_json(STATE_FILE, st)
    ctx["funders"] = major_panel(items, st, cache, today)
    order = {"funding": 0, "conference": 1, "training": 2}
    # new UKRI / NIHR calls first (the most actionable), so the per-kind cap below never drops them for a watched page
    cards.sort(key=lambda c: (order.get(c["kind"], 9), not c.get("_call"),
                              _days(c.get("deadline"), today) if _days(c.get("deadline"), today) is not None else 999))
    caps = {"funding": 8, "conference": 5, "training": 5}
    out, n = [], {}
    for c in cards:
        n[c["kind"]] = n.get(c["kind"], 0) + 1
        if n[c["kind"]] <= caps.get(c["kind"], 5):
            out.append(c)
    strip.sort(key=lambda d: d["deadline"])
    return out, strip

if __name__ == "__main__":
    # python -m psychopal.opportunities --check : verify every watchlist URL loads and show what would be hashed
    import sys
    if "--check" in sys.argv:
        for e in load_watchlist():
            if e.get("no_fetch"):
                print(f"SKIP {e['kind']:10} {e['id']:28} (no_fetch: dates entered by hand, deadline {e.get('deadline') or '-'})"); continue
            try:
                t = relevant(page_text(e["url"]))
                print(f"OK   {e['kind']:10} {e['id']:28} {len(t):5} chars  {t[:90]!r}")
            except Exception as ex:
                print(f"FAIL {e['kind']:10} {e['id']:28} {e['url']}  {str(ex)[:80]}")
