"""Publication checks for the January launch copy. No network or private name list."""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

from test_docs import FORBIDDEN, _github_anchors

ROOT = Path(__file__).resolve().parents[1]
KITS = ROOT / "docs" / "launch-jan-2027"
BENCHMARK = KITS / "BENCHMARK_LAUNCH_KIT.md"
PRODUCT_HUNT = KITS / "PRODUCT_HUNT_KIT.md"
LISTINGS = KITS / "G2_ALTERNATIVETO_LISTING.md"
PRICING = "Free open source, Pro €29/mo or €249/yr HT, 3-month Pilot Pack €490 HT up to 10 seats"


@pytest.fixture(params=[BENCHMARK, PRODUCT_HUNT, LISTINGS], ids=lambda path: path.name)
def kit(request):
    path = request.param
    assert path.is_file(), f"Missing launch kit: {path.name}"
    return path, path.read_text(encoding="utf-8")


def test_launch_copy_and_scope(kit):
    path, text = kit
    assert not re.search(r"[\u2013\u2014]", text), path
    for pattern, reason in FORBIDDEN:
        assert not pattern.search(text), f"{path.name}: {reason}"
    assert not re.search(r"\banonym\w*|\bShield\s+beats\b|\bTonic\b", text, re.I)
    assert not re.search(r"\bAzure\b|\bCabinet\s+SaaS\b|\bmcp\.so\b", text, re.I)
    assert "local, reversible pseudonymisation" in " ".join(text.lower().split())


def test_figures_appear_in_public_sources(kit):
    path, text = kit
    sources = (
        "README.md", "README.fr.md", "evaluation/laptop/RESULTS_PUBLIC.md",
        "evaluation/datasets/reproduce.sh", "evaluation/holdout-en/README.md",
    )
    public = "\n".join((ROOT / src).read_text(encoding="utf-8") for src in sources)
    # The schedule and commercial terms are supplied by the launch brief.
    if path == LISTINGS:
        assert PRICING in text
        text = text.replace(PRICING, "")
    text = text.replace("January 26, 2027", "").replace(KITS.name, "")
    figures = re.compile(r"\d+(?:[.,]\d+)*")
    unknown = set(figures.findall(text)) - set(figures.findall(public))
    assert not unknown, f"{path.name}: unsourced figures {unknown}"


# Review new proper nouns against public sources instead of storing private
# names in a denylist. Include labels used in headings, prompts and tables.
PUBLIC_WORDS = set("""
    AI APIs AWS AlternativeTo Amazon Apache Bash Bedrock Capterra ChatGPT Claude Desk
    EN English F1 FR Fast French G2 Git GitHub HEAD HN HT INSTALL January Linux MCP
    Mac Max Microsoft OCR PII Pack Pilot Presidio Pro Product Python RAGbase README
    REF Rapide SECURITY Scrubadub Shield WSL Windows BY CC Hunt
    Add Artificial Awesome Check Copy Detection Developer Direct Divide Facts Feature Field
    Follow Highlight Image Intelligence Launch Licence Local On Open Pre Precision Pricing Privacy Protect
    Pseudonymise Publisher Read Recall Release Save Show Slide Source Summary
    Tagline Tax The Tools Un Website Your
""".split())
STORY = re.compile(
    r"\b(?:clients?|customers?|cabinets?|firms?|lawyers?|attorneys?|avocat\w*|partners?|"
    r"employees?|staff|collaborateurs?|associés?|headcount|case stud(?:y|ies)|testimonials?|"
    r"témoignages?|practice areas?|droit (?:du|des|de)|barreau|LLP|SELARL|SCP|"
    r"based in|basée?s? à|headquartered in)\b",
    re.I,
)


def _unexpected_names(text):
    # Allow ordinary sentence starters, including in headings and checklists.
    start = r"(?:^|[.!?|]\s+|\n\s*\n|\n- (?:\[ \] )?)[#*\[\s]*[A-Z][a-z]+\b(?=\s+[`\w])"
    body = re.sub(start, " ", text)
    return set(re.findall(r"\b[A-ZÀ-Þ][^\W_]+\b", body)) - PUBLIC_WORDS


def test_no_client_names_headcounts_or_stories(kit):
    path, text = kit
    assert not STORY.search(" ".join(text.split())), path
    assert not _unexpected_names(text), f"{path.name}: review unexpected names or places"


def test_story_and_name_filters():
    for role in ("lawyer", "attorneys", "avocats"):
        assert STORY.search(f"several-{role}")
    assert _unexpected_names("Used by ExampleCo in Exampletown.") == {"ExampleCo", "Exampletown"}
    assert _unexpected_names("Exampletown-based practice") == {"Exampletown"}


def test_local_links(kit):
    path, text = kit
    links = re.findall(r"\]\(<?([^\s)>]+)", text)
    links += re.findall(r"^\s*\[[^\]]+\]:\s*<?([^\s>]+)", text, re.M)
    assert links, f"{path.name}: expected supporting links"
    for link in links:
        url = urlsplit(link)
        # Public copy must also work when pasted outside this directory.
        github = re.match(r"^/ragbase/ragbase-shield/(?:blob|tree)/main/(.+)", url.path)
        if url.hostname == "github.com" and github:
            target = ROOT / unquote(github[1])
        elif url.scheme or url.netloc:
            continue
        else:
            target = path.parent / unquote(url.path) if url.path else path
        target = target.resolve()
        assert target.is_relative_to(ROOT) and target.exists(), f"{path.name}: broken link {link}"
        if url.fragment:
            assert unquote(url.fragment) in _github_anchors(target.read_text(encoding="utf-8")), link


def test_bilingual_benchmark_copy():
    text = BENCHMARK.read_text(encoding="utf-8")
    for heading in ("GitHub Release", "Technical blog", "Show HN"):
        section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
        assert "### FR" in section and "### EN" in section
    assert "pseudonymisation locale et réversible" in text.lower()


def test_product_hunt_fields():
    text = PRODUCT_HUNT.read_text(encoding="utf-8")
    for heading, limit in (("Tagline", 60), ("Short description", 260)):
        field = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0].strip()
        assert 0 < len(field) <= limit, heading
    assert re.findall(r"^\| (\d+) \|", text, re.M) == list("12345")
