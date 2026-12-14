"""Offline tests for the Dec 2026 fixes: synced empty marks no longer hide UKRI calls, same-week rebuilds keep their opportunity
cards, the "Major funders" box, NIHR call list, Claude re-reads pages it never read, non-journal items rank lower, metabolic psychiatry,
new rounds linked to their scheme, per-search caps that grow with the period."""
import datetime as dt, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from psychopal import scoring, opportunities, run_weekly, summarise, sources

@pytest.fixture(scope="module")
def cfg():
    return scoring.load_config()

@pytest.fixture(scope="module")
def prof():
    return scoring.Profile(["x"])

def rec(title, abstract="", venue="", pubtypes=(), source="pubmed"):
    return {"title": title, "abstract": abstract, "venue": venue, "groups": set(), "source": source, "authors": [],
            "pubtypes": list(pubtypes), "date": "2026-12-04", "sources": [source]}

# ---- phone marks: sync.js keeps an empty mark list as a "ni\t" leaf ----
def test_empty_synced_mark_is_not_a_dislike(tmp_path, monkeypatch):
    monkeypatch.setattr(run_weekly, "STATE", str(tmp_path))
    leaves = {"ni\t": {"v": "{}", "t": 1}, "more\t": {"v": "{}", "t": 1}, "dislike\tpa-1": {"v": "1", "t": 1},
              "like\tpa-2": {"v": "1", "t": 1}}
    (tmp_path / "user_state.json").write_text(json.dumps({"stores": {"pp-marks": leaves}}), encoding="utf-8")
    us = run_weekly.read_user_state()
    assert us["disliked"] == {"pa-1"} and us["liked"] == {"pa-2"}

def test_calls_without_an_entry_survive_an_empty_id_in_dislikes(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    monkeypatch.setattr(opportunities, "load_watchlist", lambda: [])
    call = {"id": "fu-call", "kind": "funding", "title": "MRC call", "url": "https://x", "_call": True}
    monkeypatch.setattr(opportunities, "ukri", lambda s, e, seen, **k: [dict(call)])
    monkeypatch.setattr(opportunities, "nihr", lambda s, e, seen, **k: [])
    items, ctx = opportunities.collect(dt.date(2026, 12, 7), dt.date(2026, 12, 13), {"_llm_on": False}, "2026-W50", set(), {""})
    assert [i["id"] for i in items] == ["fu-call"] and ctx["stats"]["ukri"] == 1

# ---- same-week rebuild ----
def test_rebuild_keeps_earlier_opportunity_cards():
    prev = [{"week": "2026-W49", "id": "co-1", "kind": "conference", "title": "OHBM", "snippet": "s"},
            {"week": "2026-W49", "id": "co-2", "kind": "conference", "title": "ECNP"},        # shown again this run (new page version)
            {"week": "2026-W49", "id": "fu-9", "kind": "funding", "title": "Hidden"},         # 👎 since
            {"week": "2026-W49", "id": "pa-1", "kind": "paper", "title": "A paper"},          # papers are rebuilt anyway
            {"week": "2026-W48", "id": "co-3", "kind": "conference", "title": "Other week"}]
    new = [{"id": "co-2b", "kind": "conference", "title": "ECNP"}]
    kept = run_weekly.keep_earlier_opportunities(prev, "2026-W49", new, {"fu-9"})
    assert [k["id"] for k in kept] == ["co-1"] and "week" not in kept[0]

# ---- NIHR list + scheme status from the page ----
NIHR_HTML = """<div class="view-content"><div class="views-row">
<a href="/funding/development-and-skills-enhancement-dse-award-cohort-12/2026550" class="link"></a>
<p class="tag tag--dse" id="t1">Development and Skills Enhancement Award</p><div id="c1"><h3>
    Development and Skills Enhancement (DSE) Award (Cohort 12)
  </h3></div><div class="clearfix field--name-field-teaser-copy field__item"><p>Our <a href="x">DSE Award</a> is a postdoctoral-level
funding opportunity.</p></div>
<li><span class="label fw-semibold">Opening date:</span><span class="value"><time datetime="2026-12-09T13:00:00Z">9 December</time></span></li>
<li><span class="label fw-semibold">Closing date:</span><span class="value"><time datetime="2027-03-03T13:00:00Z">3 March</time></span></li>
<li><span class="label">Status:</span><div class="status status--open">Open</div></li></div>
<div class="views-row"><a href="/funding/predoctoral-award-cohort-3/2026541"></a><p class="tag">Predoctoral Award</p><h3>Predoctoral Award (Cohort 3)</h3>
<div class="field--name-field-teaser-copy"><p>Masters level.</p></div>
<li><span class="label">Opening date:</span><span><time datetime="2026-12-03T13:00:00Z">3 December</time></span></li>
<div class="status status--open">Open</div></div></div>"""

def test_nihr_list_parsing_and_filter(monkeypatch):
    rows = opportunities.nihr_parse(NIHR_HTML)
    assert rows[0]["title"] == "Development and Skills Enhancement (DSE) Award (Cohort 12)"
    assert (rows[0]["opens"], rows[0]["closes"], rows[0]["status"]) == ("2026-12-09", "2027-03-03", "open")
    assert rows[0]["url"].startswith("https://www.nihr.ac.uk/funding/development-and-skills")
    monkeypatch.setattr(opportunities, "get", lambda *a, **k: NIHR_HTML)
    calls = opportunities.nihr(dt.date(2026, 12, 14), dt.date(2026, 12, 20), set(), pages=1)
    assert [c["title"] for c in calls] == ["Development and Skills Enhancement (DSE) Award (Cohort 12)"]   # predoctoral dropped
    assert calls[0]["_call"] and calls[0]["reason"] == "NEW CALL · NIHR" and "2027-03-03" in calls[0]["description"]
    assert opportunities.nihr(dt.date(2027, 1, 4), dt.date(2027, 1, 10), set(), pages=1) == []          # opened weeks ago

@pytest.mark.parametrize("text,url,status", [
    ("Funding opportunity\nOpportunity status:\nClosed\nFunders: MRC", "https://www.ukri.org/opportunity/x/", "closed"),
    ("Cohort 12\nStatus:\nOpen\nCohort 11\nStatus:\nClosed", "https://www.nihr.ac.uk/x", "open"),
    ("Frequency: Apply anytime - Applications are accepted year-round", "https://wellcome.org/x", "rolling"),
    ("Opportunity status:\nOpen", "https://www.ukri.org/opportunity/?keywords=future+leaders", ""),     # a search page
    ("The ERC Starting Grant supports early-career scientists.", "https://erc.europa.eu/x", ""),
])
def test_page_status(text, url, status):
    assert opportunities.page_status(text, url) == status

def test_major_panel_status_and_grouping():
    today = dt.date(2026, 12, 14)
    items = [{"entry": "funding:w1", "major": True, "id": "fu-w1", "title": "Wellcome ECA", "funder": "Wellcome", "url": "https://w",
              "page_status": "rolling", "notes": "Note W1"},
             {"entry": "funding:m", "major": True, "id": "fu-m", "title": "MRC fellowship", "funder": "MRC", "url": "https://m",
              "page_status": "", "notes": "Note M"},
             {"entry": "funding:w2", "major": True, "id": "fu-w2", "title": "Wellcome MH", "funder": "Wellcome", "url": "https://w2",
              "page_status": "", "notes": "Note W2"},
             {"entry": "funding:x", "major": False, "id": "fu-x", "title": "Minor", "funder": "X", "page_status": "open"}]
    st = {"entries": {"funding:m": {"status": "open", "deadline": "2026-09-15", "card_id": "fu-mc"}, "funding:w2": {"status": "unknown"}}}
    cache = {"fu-mc": {"ai": True, "post": "Claude's text."}}
    panel = opportunities.major_panel(items, st, cache, today)
    assert [(p["name"], p["status"]) for p in panel] == [("Wellcome ECA", "rolling"), ("Wellcome MH", "check"), ("MRC fellowship", "closed")]
    assert panel[2]["note"] == "Claude's text." and panel[0]["note"] == "Note W1"

def test_claude_rereads_pages_it_never_read(tmp_path, monkeypatch):
    """The first run (Claude off) marked every page as read; with Claude on, such pages are read once more (status, dates)."""
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    page = "Wellcome Early-Career Awards\nApply anytime\nDeadline: none"
    h = opportunities.digest(opportunities.relevant(page))
    (tmp_path / "opp.json").write_text(json.dumps({"first_run_done": True, "entries": {"funding:w": {
        "extracted": True, "hash": h, "hash_week": "2026-W45", "card_id": "fu-old"}}}), encoding="utf-8")
    monkeypatch.setattr(opportunities, "load_watchlist", lambda: [{"id": "w", "key": "funding:w", "kind": "funding", "name": "Wellcome ECA",
                                                                  "url": "https://wellcome.org/w", "funder": "Wellcome", "major": True}])
    monkeypatch.setattr(opportunities, "page_text", lambda url: page)
    monkeypatch.setattr(opportunities, "ukri", lambda s, e, seen, **k: [])
    monkeypatch.setattr(opportunities, "nihr", lambda s, e, seen, **k: [])
    monkeypatch.setattr(summarise, "load_cache", lambda: {})
    args = (dt.date(2026, 12, 14), dt.date(2026, 12, 20))
    items, _ = opportunities.collect(*args, {"_llm_on": True}, "2026-W51", set(), set())
    assert items[0].get("_extract") and items[0]["reason"] == "NEW ON YOUR RADAR" and items[0]["page_status"] == "rolling"
    items, _ = opportunities.collect(*args, {"_llm_on": False}, "2026-W51", set(), set())
    assert not items[0].get("_extract")
    # once Claude has read it (cached card text), the page is not re-read until it changes
    monkeypatch.setattr(summarise, "load_cache", lambda: {"fu-old": {"ai": True}})
    items, _ = opportunities.collect(*args, {"_llm_on": True}, "2026-W51", set(), set())
    assert not items[0].get("_extract")

def test_unread_pages_are_read_a_few_a_week_major_first(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    watch = [{"id": i, "key": f"{k}:{i}", "kind": k, "name": i, "url": f"https://x/{i}", "major": m}
             for i, k, m in (("conf", "conference", False), ("minor", "funding", False), ("erc", "funding", True),
                             ("course", "training", False), ("wellcome", "funding", True))]
    page = "Some page\nDeadline 1 March 2027"
    h = opportunities.digest(opportunities.relevant(page))
    entries = {e["key"]: {"extracted": True, "hash": h, "hash_week": "2026-W45", "card_id": f"old-{e['id']}"} for e in watch}
    (tmp_path / "opp.json").write_text(json.dumps({"first_run_done": True, "entries": entries}), encoding="utf-8")
    monkeypatch.setattr(opportunities, "load_watchlist", lambda: watch)
    monkeypatch.setattr(opportunities, "page_text", lambda url: page)
    monkeypatch.setattr(opportunities, "ukri", lambda s, e, seen, **k: [])
    monkeypatch.setattr(opportunities, "nihr", lambda s, e, seen, **k: [])
    monkeypatch.setattr(summarise, "load_cache", lambda: {})
    items, ctx = opportunities.collect(dt.date(2026, 12, 14), dt.date(2026, 12, 20), {"_llm_on": True, "unread_pages_per_week": 3},
                                       "2026-W51", set(), set())
    assert sorted(i["title"] for i in items if i.get("_extract")) == ["erc", "minor", "wellcome"] and ctx["stats"]["unread_left"] == 2

def test_new_calls_are_never_capped_away_by_watched_pages(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    monkeypatch.setattr(summarise, "load_cache", lambda: {})
    ctx = {"state": {"entries": {}, "first_run_done": True}, "today": dt.date(2026, 12, 14), "week": "2026-W51", "stats": {}}
    pages = [{"id": f"fu-p{i}", "kind": "funding", "entry": f"funding:p{i}", "title": f"P{i}", "_extract": True, "ai": True}
             for i in range(9)]
    call = {"id": "fu-call", "kind": "funding", "title": "NIHR DSE cohort 12", "_call": True}
    cards, _ = opportunities.finalise(pages + [call], ctx, {"deadlines": False, "_llm_on": True}, set())
    assert cards[0]["id"] == "fu-call" and len(cards) == 8

def test_page_updated_cards_need_new_facts_or_four_weeks(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    monkeypatch.setattr(summarise, "load_cache", lambda: {})
    st = {"entries": {"conference:maps": {"status": "unknown", "card_week": "2026-W49", "extracted": True}}, "first_run_done": True}
    upd = lambda **kw: {"id": "co-v", "kind": "conference", "entry": "conference:maps", "title": "MAPS", "_extract": True, "ai": True,
                        "reason": "PAGE UPDATED", "status": "unknown", **kw}
    run = lambda it, week: opportunities.finalise([it], {"state": st, "today": dt.date(2026, 12, 14), "week": week, "stats": {}},
                                                   {"deadlines": False, "_llm_on": True}, set())[0]
    assert run(upd(), "2026-W51") == []                                        # same facts, 2 weeks after the last card
    assert [c["id"] for c in run(upd(event_dates="12-15 Jun 2027"), "2026-W51")] == ["co-v"]      # new dates: shown
    assert st["entries"]["conference:maps"]["card_week"] == "2026-W51"
    assert [c["id"] for c in run(upd(event_dates="12-15 Jun 2027"), "2027-W03")] == ["co-v"]      # 4+ weeks later: shown
    assert opportunities.weeks_between("2026-W51", "2027-W03") == 5 and opportunities.weeks_between(None, "2026-W51") == 999

def test_finalise_records_ai_read_and_builds_panel(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    monkeypatch.setattr(summarise, "load_cache", lambda: {})
    st = {"entries": {}, "first_run_done": True}
    ctx = {"state": st, "today": dt.date(2026, 12, 14), "week": "2026-W51", "stats": {}}
    it = {"id": "fu-1", "kind": "funding", "entry": "funding:a", "title": "NIHR DSE", "funder": "NIHR", "url": "https://n", "major": True,
          "page_status": "open", "_extract": True, "ai": True, "status": "open", "post": "Postdoctoral award."}
    cards, _ = opportunities.finalise([it], ctx, {"deadlines": False, "_llm_on": True}, set())
    assert st["entries"]["funding:a"]["ai_read"] and [c["id"] for c in cards] == ["fu-1"]
    assert ctx["funders"] == [{"id": "fu-1", "name": "NIHR DSE", "funder": "NIHR", "url": "https://n", "status": "open",
                               "note": "Postdoctoral award."}]

# ---- ranking: non-journal items, metabolic psychiatry ----
PSI = "Psilocybin was given to 40 mice; prefrontal plasticity and behaviour were measured in a randomised design."

@pytest.mark.parametrize("venue,pubtypes,source,penalised", [
    ("Routledge eBooks", ["book-chapter"], "openalex", True),
    ("SIGGRAPH Asia XR", ["conference-paper"], "openalex", True),
    ("UC San Diego", ["dissertation"], "openalex", True),
    ("University of Surrey Open Research repository", ["article"], "openalex", True),
    ("Annual International Conference of the IEEE Engineering in Medicine and Biology Society", ["Journal Article"], "pubmed", True),
    ("Journal of psychopharmacology (Oxford, England)", ["Journal Article"], "pubmed", False),
    ("Journal of Psychopharmacology", ["article"], "openalex", False),
    ("bioRxiv (Cold Spring Harbor Laboratory)", ["preprint"], "openalex", False),
    ("Some journal", ["conference-paper", "Journal Article"], "pubmed", False),     # PubMed says journal article
])
def test_non_journal_items_rank_lower(cfg, prof, venue, pubtypes, source, penalised):
    s = scoring.score_record(cfg, rec("Psilocybin and prefrontal plasticity in mice", PSI, venue, pubtypes, source), prof)
    assert ("not_journal" in s["parts"]) == penalised

def test_editorials_rank_well_below_papers(cfg, prof):
    a = scoring.score_record(cfg, rec("Gut microbiome influences in mood disorders", "Depression and the gut microbiome; inflammation.",
                                      pubtypes=["editorial"]), prof)
    assert a["parts"]["low_type"] <= -4

@pytest.mark.parametrize("title,abstract,stream,group", [
    ("Semaglutide reduces alcohol consumption in alcohol use disorder", "Patients with alcohol use disorder received semaglutide.",
     "bio_psychiatry", "metabolic_psychiatry"),
    ("Ketogenic diet in bipolar disorder: a pilot study", "Ketosis and beta-hydroxybutyrate tracked mood in bipolar disorder.",
     "bio_psychiatry", "metabolic_psychiatry"),
    ("Mitochondrial respiration in the nucleus accumbens predicts susceptibility to chronic social defeat stress in mice",
     "Mice exposed to social defeat.", "bio_psychiatry", "metabolic_psychiatry"),
    ("Psilocybin transiently recalibrates medial prefrontal cortex mitochondrial biology and induces plasma GDF15 in mice",
     "Psilocybin induces lasting shifts in brain function that require energy; mitochondria in mice.", "psychedelics", "metabolic_psychiatry"),
])
def test_metabolic_psychiatry(cfg, prof, title, abstract, stream, group):
    s = scoring.score_record(cfg, rec(title, abstract), prof)
    assert s["stream"] == stream and group in s["groups"]

def test_metabolic_needs_a_psychiatric_or_drug_context(cfg, prof):
    s = scoring.score_record(cfg, rec("Oxidative stress and mitochondrial function in hepatocytes", "Liver cells; high-fat diet."), prof)
    assert "metabolic_psychiatry" not in s["groups"]

def test_metabolic_is_the_first_biological_psychiatry_sub_area(cfg):
    assert [g["name"] for g in cfg["groups"] if g["stream"] == "bio_psychiatry"][0] == "metabolic_psychiatry"

@pytest.mark.parametrize("venue,pubtypes,penalty", [
    ("SIGGRAPH Asia XR", ["conference-paper"], -4.0),                       # full conference paper: smaller penalty
    ("Annual International Conference of the IEEE Engineering in Medicine and Biology Society", ["Journal Article"], -4.0),
    ("Routledge eBooks", ["book-chapter"], -6.0),
    ("ECNP Congress 2026", [], -6.0),                                       # medical congresses: abstracts
    ("Abstract book of the 2026 Symposium", [], -6.0),
    ("Some Conference", ["conference-abstract"], -6.0),
])
def test_conference_papers_rank_less_low_than_theses_and_abstracts(cfg, prof, venue, pubtypes, penalty):
    s = scoring.score_record(cfg, rec("Psilocybin and prefrontal plasticity in mice", PSI, venue, pubtypes, "openalex"), prof)
    assert s["parts"]["not_journal"] == penalty

def test_martin_picard_is_followed_with_full_first_name(cfg):
    assert scoring.named_hits(cfg, ["Martin Picard"]) == ["Martin Picard"] and scoring.named_hits(cfg, ["Marie Picard"]) == []

# ---- new rounds linked to their major scheme (call_feed + call_match in funding.yaml) ----
FLF = {"id": "ukri-flf", "key": "funding:ukri-flf", "kind": "funding", "name": "UKRI Future Leaders Fellowships", "url": "https://u/flf",
       "funder": "UKRI", "major": True, "call_feed": "ukri", "call_match": "future leaders fellowships?"}

def test_funding_yaml_links_the_major_schemes(cfg):
    links = {k: (feed, rx) for k, feed, rx in opportunities.scheme_links(opportunities.load_watchlist())}
    assert set(links) >= {"funding:ukri-flf", "funding:mrc-cda", "funding:nihr-dse-award", "funding:nihr-postdoctoral-award", "funding:nihr-flf"}
    assert links["funding:nihr-dse-award"][1].search("Development and Skills Enhancement (DSE) Award (Cohort 12)")
    assert links["funding:ukri-flf"][1].search("Future Leaders Fellowships: round 12")
    assert not links["funding:nihr-flf"][1].search("NIHR Postdoctoral Award (Round 3)")

RSS = """<rss><channel><item><title>Future Leaders Fellowships: round 12</title>
<link>https://www.ukri.org/opportunity/future-leaders-fellowships-round-12/</link>
<description>Fellowships for researchers and innovators in universities and business.</description>
<pubDate>Mon, 15 Feb 2027 10:00:00 +0000</pubDate></item></channel></rss>"""

def test_a_new_round_of_a_watched_scheme_is_kept_whatever_its_wording(monkeypatch):
    monkeypatch.setattr(opportunities, "get", lambda *a, **k: RSS)
    args = (dt.date(2027, 2, 15), dt.date(2027, 2, 21), set())
    assert opportunities.ukri(*args) == []                                   # "business" drops it
    calls = opportunities.ukri(*args, force=[re.compile("future leaders fellowships?", re.I)])
    assert [c["title"] for c in calls] == ["Future Leaders Fellowships: round 12"] and calls[0]["_call"]

def test_collect_links_calls_to_schemes_and_keeps_them_under_the_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    monkeypatch.setattr(opportunities, "load_watchlist", lambda: [dict(FLF)])
    monkeypatch.setattr(opportunities, "page_text", lambda url: "Future Leaders Fellowships: round 11\nOpportunity status: Closed")
    got = {}
    def fake_ukri(s, e, seen, force=()):
        got["force"] = [rx.pattern for rx in force]
        return [{"id": "fu-other", "kind": "funding", "title": "MRC: partnership grant", "_call": True},
                {"id": "fu-r12", "kind": "funding", "title": "Future Leaders Fellowships: round 12", "_call": True}]
    monkeypatch.setattr(opportunities, "ukri", fake_ukri)
    monkeypatch.setattr(opportunities, "nihr", lambda s, e, seen, **k: [])
    items, _ = opportunities.collect(dt.date(2027, 2, 15), dt.date(2027, 2, 21), {"_llm_on": False, "ukri_max": 1}, "2027-W07",
                                     set(), set())
    assert got["force"] == ["future leaders fellowships?"]
    calls = [i for i in items if i.get("_call")]
    assert [(c["id"], c["scheme"]) for c in calls] == [("fu-r12", "funding:ukri-flf")]

def test_a_linked_call_replaces_the_scheme_card_and_opens_the_scheme_in_the_box(tmp_path, monkeypatch):
    monkeypatch.setattr(opportunities, "STATE_FILE", str(tmp_path / "opp.json"))
    monkeypatch.setattr(summarise, "load_cache", lambda: {})
    st = {"entries": {}, "first_run_done": True}
    ctx = {"state": st, "today": dt.date(2026, 12, 14), "week": "2026-W51", "stats": {}}
    scheme = {"id": "fu-dse", "kind": "funding", "entry": "funding:nihr-dse-award", "title": "NIHR DSE Award", "funder": "NIHR",
              "url": "https://nihr/dse", "major": True, "page_status": "", "_extract": True, "ai": True, "reason": "NEW ON YOUR RADAR",
              "status": "open", "post": "Postdoctoral award."}
    call = {"id": "fu-c12", "kind": "funding", "title": "DSE Award (Cohort 12)", "url": "https://nihr/c12", "funder": "NIHR",
            "_call": True, "scheme": "funding:nihr-dse-award", "_opens": "2026-12-09", "_closes": "2027-03-03", "_status": "open"}
    cards, _ = opportunities.finalise([scheme, call], ctx, {"deadlines": False, "_llm_on": True}, set())
    assert [c["id"] for c in cards] == ["fu-c12"] and ctx["stats"]["scheme_cards_merged"] == 1
    assert ctx["funders"] == [{"id": "fu-dse", "name": "NIHR DSE Award", "funder": "NIHR", "url": "https://nihr/c12", "status": "open",
                               "note": "New call: DSE Award (Cohort 12) (closes 3 Mar 2027)."}]
    # once the call has closed, the box goes back to the scheme's own page
    later = opportunities.major_panel([scheme], st, {}, dt.date(2027, 3, 10))
    assert later[0]["url"] == "https://nihr/dse" and later[0]["note"] == "Postdoctoral award."

def test_a_call_without_closing_date_counts_as_open_for_twelve_weeks():
    rec = {"live_call": {"url": "https://u/r12", "title": "FLF round 12", "found": "2026-12-14"}}
    assert opportunities.live_call(rec, dt.date(2027, 3, 1)) and opportunities.live_call(rec, dt.date(2027, 3, 15)) is None

# ---- per-search caps grow with the period (a 28-day catch-up must not lose the tail of the big searches) ----
def test_weeks_in():
    d = dt.date(2026, 11, 30)
    assert [sources.weeks_in(d, d + dt.timedelta(days=n)) for n in (6, 7, 27)] == [1, 2, 4]

def test_pubmed_cap_scales_with_the_period(cfg, monkeypatch):
    seen = []
    def fake_get(url, params=None, **k):
        seen.append(params["retmax"])
        return {"esearchresult": {"idlist": [], "count": "900"}}
    monkeypatch.setattr(sources, "get", fake_get)
    monkeypatch.setattr(sources.time, "sleep", lambda s: None)
    _, info = sources.pubmed(cfg, dt.date(2026, 11, 9), dt.date(2026, 12, 6), lambda m: None)
    assert set(seen) == {1600} and "psychedelic_any" in info["truncated"]

def test_europepmc_pages_scale_with_the_period(cfg, monkeypatch):
    pages = []
    monkeypatch.setattr(sources, "_epmc_search", lambda q, s, e, max_pages=3: pages.append(max_pages) or (0, [], 1, None))
    sources.europepmc(cfg, dt.date(2026, 11, 30), dt.date(2026, 12, 6), lambda m: None)
    sources.europepmc(cfg, dt.date(2026, 11, 9), dt.date(2026, 12, 6), lambda m: None)
    assert set(pages[: len(pages) // 2]) == {3} and set(pages[len(pages) // 2:]) == {12}
