"""Person names of short everyday English texts: messages, letters, forms, notices (0.4.5 round 3, lane "pii").

The English rules of ``locale._Rules`` find a person through a first name of the lexicon, a title or a role word. In
a message or a form a name is often written with no title and with a first name that no list holds ("Dear Zarvenka,",
"Collector: Kaverion Thistlewood"). The place of the words then tells that they are a name. Each rule below reads
such a place; the words must look like a name: capitalised, no English word of the Shield lists or of the public
dictionary (``en_cross_guard.dictionary_word``), unless they are a first name or a surname of the lexicon; never a
title, a role, a legal form, a company word, a month or a place alone.

1. Greetings: "Dear X", "Hello X", "Hi X", "Hey X", "Good morning X", "Thank you X", with a title or not, the name
   ending at a comma, a stop, a line end or the end of the text.
2. Sign-offs: "Regards,", "Best regards,", "Sincerely,", "Yours faithfully,", "Thanks,", "Cheers," then the name on
   the next line (alone, or before a comma and a role), or on the same line at its end ("Thanks, X").
3. Field labels of forms and headers: "Name:", "Full name:", "First name:", "Surname:", "Patient:", "Applicant:",
   "Collector:", "Signed by:", "From:", "To:"... then the name up to the end of the field.
4. A name after a verb of authorship with "by": "led by X", "authored by X", "signed by X", "prepared by X".
5. A speaker or a writer: "X: '...'" at the start of a line, "X wrote:", "X said", "X replied".
6. Self-introductions: "My name is X", "I, X, agree...", "I'm X", "call me X".
7. A capitalised word written as a part of an e-mail address of the same text ("Contact zarvenka.q@... or
   Zarvenka"), and a full name right before a bracket with a contact word ("X Y (email: ...)").

Every span is a PERSON candidate of the rules (``source="rule"``), never over protected text or a code. English texts
only: the masker calls :func:`short_text_names` when the text is English.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Iterator, Optional

from . import locale as lc
from .normalize import fold_word

__all__ = ["short_text_names", "name_like", "id_label_words"]

_SP = "[   ]"
_L = "A-Za-zÀ-ɏ"
# one name word: a capital, at least one lower-case letter, inner apostrophes and hyphens ("O'Neil", "Asante-Mensah")
_WORD = r"[A-ZÀ-Þ][" + _L + r"]*[a-zß-ɏ][" + _L + r"]*(?:(?:-|['’](?![sS](?![" + _L + r"])))[" + _L + r"]+)*"
_POSS_RE = re.compile(r"['’][sS](?![" + _L + r"])")
_WORD_RE = re.compile(_WORD)
_PARTICLES = frozenset({"de", "da", "di", "del", "della", "der", "den", "van", "von", "la", "le", "du", "dos", "das",
                        "bin", "ibn", "bint", "al", "el", "ap", "ab", "y", "e", "ten", "ter", "te", "mac", "mc"})
_PART_RE = re.compile(r"(?:" + "|".join(sorted(_PARTICLES, key=len, reverse=True)) + r")(?=" + _SP + r")")
_GAP_RE = re.compile(_SP + r"{1,2}")
_TITLE_RE = re.compile(
    r"(?:Mr|Mrs|Ms|Mx|Miss|Mister|Master|Mstr|Madam|Madame|Mme|Mlle|Dr|Doctor|Prof|Professor|Sir|Dame|Lord|Lady|"
    r"Rev|Reverend|Hon|Honourable|Honorable|Mayoress|Mayor|Cllr|Councillor|Judge|Justice|Capt|Captain|Shri|Smt)"
    r"\.?" + _SP + r"+")
# words that never start or make a name in these places (also when the lists do not hold them)
_NOT_NAME = frozenset({
    "sir", "sirs", "madam", "madams", "all", "everyone", "everybody", "team", "teams", "colleague", "colleagues",
    "friend", "friends", "folks", "guys", "there", "both", "partner", "partners", "member", "members", "client",
    "clients", "customer", "customers", "user", "users", "valued", "applicant", "applicants", "candidate",
    "candidates", "parent", "parents", "student", "students", "resident", "residents", "neighbour", "neighbours",
    "neighbor", "neighbors", "sir/madam", "hiring", "manager", "managers", "support", "admin", "administrator",
    "reader", "readers", "subscriber", "subscribers", "guest", "guests", "attendee", "attendees", "participant",
    "participants", "patient", "patients", "doctor", "nurse", "officer", "director", "committee", "board",
    "council", "department", "office", "hr", "it", "ceo", "cfo", "cto", "coo", "chair", "chairman", "chairperson",
    "president", "secretary", "treasurer", "editor", "editors", "author", "authors", "organiser", "organizer",
    "organisers", "organizers", "host", "hosts", "you", "me", "us", "them", "him", "her", "god", "lord", "world",
    "everyone's", "again", "here", "now", "today", "tomorrow", "yesterday", "soon", "anyway", "also", "though",
    "unknown", "anonymous", "none", "n/a", "na", "tbd", "tba", "name", "names", "surname", "signature", "signed",
    "date", "email", "phone", "address", "number", "id", "ref", "subject", "re", "fw", "fwd", "note", "notes",
})


# makes and models of vehicles and the best-known consumer and technology brands: capitalised words that are no
# English word and no name ("Toyota Hilux"), read by the name-pair rule only
_BRANDS = frozenset({
    "toyota", "hilux", "corolla", "camry", "prius", "yaris", "rav4", "honda", "civic", "accord", "nissan", "qashqai",
    "hyundai", "kia", "mazda", "subaru", "suzuki", "mitsubishi", "lexus", "volkswagen", "vw", "passat", "tiguan",
    "audi", "bmw", "mercedes", "benz", "porsche", "volvo", "skoda", "octavia", "renault", "peugeot", "citroen",
    "fiat", "ferrari", "lamborghini", "maserati", "bugatti", "bentley", "aston", "martin", "jaguar", "tesla",
    "chevrolet", "chevy", "silverado", "cadillac", "buick", "gmc", "chrysler", "dodge", "jeep", "wrangler", "opel",
    "vauxhall", "corsa", "astra", "alfa", "romeo", "isuzu", "daihatsu", "infiniti", "acura", "genesis", "polestar",
    "rivian", "harley", "davidson", "yamaha", "kawasaki", "ducati", "triumph", "apple", "iphone", "ipad", "macbook",
    "google", "android", "pixel", "microsoft", "windows", "xbox", "samsung", "galaxy", "sony", "playstation",
    "nintendo", "huawei", "xiaomi", "lenovo", "asus", "acer", "dell", "nokia", "motorola", "oneplus", "oppo", "vivo",
    "amazon", "kindle", "alexa", "netflix", "spotify", "youtube", "facebook", "instagram", "whatsapp", "tiktok",
    "linkedin", "twitter", "zoom", "slack", "dropbox", "salesforce", "oracle", "cisco", "intel", "nvidia", "ibm",
    "adobe", "uber", "airbnb", "paypal", "visa", "mastercard", "nike", "adidas", "puma", "reebok", "ikea", "lego",
    "starbucks", "pepsi", "coca", "cola", "nestle", "unilever", "fargo", "barclays", "santander", "natwest",
    "citibank", "citigroup", "goldman", "sachs", "jpmorgan", "monzo", "revolut", "halifax", "nationwide",
    "rabobank", "deutsche", "paribas", "generale", "suisse", "mercatoria",
})
# words of the names of public bodies, courts and official journals in the languages of Europe ("Comune di ...",
# "Belgisch Staatsblad", "Dyrektor Izby Administracji Skarbowej"): never a word of a person's name
_PUBLIC_BODY = frozenset("""
    comune regione provincia ministero agenzia tribunale consiglio autorità garante ufficio prefettura
    questura entrate dogane gazzetta ufficiale ayuntamiento ministerio juzgado audiencia agencia consejería junta
    generalitat diputación tesorería hacienda tributaria boletín oficial ministère préfecture préfet direction
    douanes impôts moniteur officiel caisse commune mairie région département bundesamt bundesministerium
    finanzamt hauptzollamt zollamt landgericht amtsgericht oberlandesgericht bundesgerichtshof bundesfinanzhof
    bundesverwaltungsgericht verwaltungsgericht finanzgericht sozialgericht arbeitsgericht bundesarbeitsgericht
    bundessozialgericht bundesverfassungsgericht bundeskartellamt bundesanstalt bundesagentur landkreis gemeinde
    freistaat bezirksregierung bundesrepublik bundesgesetzblatt amtsblatt staatssecretaris ministerie gemeente
    rechtbank gerechtshof belastingdienst inspecteur staatsblad staatscourant belgisch vlaamse gewest provincie
    waterschap autoriteit autoridade tributária aduaneira ministério câmara municipal supremo administrativo
    fazenda diário república instituto segurança dyrektor dyrektora izba izby izbie administracji skarbowej
    skarbowa skarbowy skarbowego urząd urzędu celno celny celnej prezes prezesa naczelny wojewódzki
    wojewódzkiego administracyjny najwyższy rzecznik krajowa krajowej ministerstwo finansów gmina gminy powiat
    ministerstvo úřad finanční ředitelství soud nejvyšší krajský městský správa nemzeti adó vámhivatal hivatal
    bíróság kúria fővárosi törvényszék igazgatóság agenția națională administrare fiscală direcția generală
    tribunalul curtea ministerul primăria skatteverket förvaltningsrätten kammarrätten högsta tullverket kommun
    verohallinto korkein hallinto-oikeus kaupunki ministeriö skatteministeriet højesteret landsret
    kommune juzgado primera instancia première instance prima istanza erste instanz prokurator prokuratura
    rejonowy okręgowy okregowy wojewoda mahkemesi mahkeme askeri idare verwaltungssenat schiedskommission
    staatliche staatlich landesgericht bezirksgericht gerichtshof kommission
""".split())
# legal Latin of English legal writing (the list of bench/tools/build_en_first_names_broad.py, LEGAL_LATIN)
_LATIN = frozenset("""
    ab actus ad alia amicus animus anno bene bona capax causa caveat certiorari cetera conveniens contra corpus
    culpa curiae curiam dat decisis delegatus delicti dicta die doli dolus domini durante ejusdem emptor erga esse
    expressio facie facto ferenda fide fit forum functus generis gestionis gratis habeas habet hoc ibid imperii
    incapax infra initio injuria inter interveniens ipso ius jure jus lata lege lex lis litem loci locus major
    materiae mens meruit minima mutandis mutatis nemo nisi nocendi non noscitur novus nunc officio omnes pacta
    parte pendens per personae possidendi prima pro proferentem quantum qua quo quod rata ratio ratione rea res
    servanda sic sine situs sociis standi stare sui sunt supra temporis testandi tunc ultra unius versus vide vires
    vis viz volenti absentia mercatoria
""".split())
# letters after a name (degrees, fellowships, honours, offices): never a word of the name
_POSTNOMINALS = frozenset({
    "phd", "dphil", "mba", "bsc", "msc", "llb", "llm", "lld", "ba", "ma", "bcl", "frcpath", "mrcp", "frcp", "frcs",
    "mrcs", "frcog", "mrcog", "frcpsych", "mrcpsych", "frcgp", "mrcgp", "fca", "aca", "acca", "fcca", "cima", "cfa",
    "mrics", "frics", "ceng", "ieng", "fimeche", "fice", "miet", "fiet", "cbe", "obe", "mbe", "kbe", "dbe", "kc", "qc",
    "jp", "mp", "msp", "frsa", "fsa", "frs", "freng", "fmedsci", "frcvs", "mrcvs", "bds", "mbbs", "mbchb", "md",
})
# words that start the name of a place ("San Jose", "Los Angeles", "New Minas", "Port Hope", "Fort Erie")
_PLACE_FIRST = frozenset({"san", "santa", "santo", "sao", "los", "las", "el", "la", "le", "new", "port", "fort",
                          "saint", "st", "ste", "sainte", "lake", "mount", "mt", "cape", "camp", "point", "north",
                          "south", "east", "west", "upper", "lower", "great", "little", "old", "royal", "grand",
                          "bad", "den", "des", "del", "di", "da", "rio", "porto", "puerto", "costa", "ciudad",
                          "ayios", "agios", "aghios", "ayia", "agia", "aghia", "sankt", "sint", "sveti", "sveta"})
# cities of two or three words that read as a name pair ("Ho Chi Minh", "Kuala Lumpur")
_CITIES = frozenset({"ho chi minh", "kuala lumpur", "tel aviv", "buenos aires", "hong kong", "abu dhabi",
                     "addis ababa", "dar es salaam", "phnom penh", "sri lanka", "costa rica", "baton rouge",
                     "des moines", "santa fe", "la paz", "rio de janeiro", "sao paulo", "salt lake", "palo alto",
                     "boca raton", "milton keynes", "stoke on trent", "newcastle upon tyne"})
# the local parts of the shared e-mail addresses of a team or a role ("field.ops@", "price-desk@", "hr@")
_ROLE_LOCALS = frozenset({
    "info", "contact", "contacts", "hello", "hi", "support", "help", "helpdesk", "desk", "service", "services",
    "sales", "admin", "administrator", "office", "team", "teams", "ops", "operations", "hr", "jobs", "careers",
    "billing", "accounts", "accounting", "finance", "invoices", "payments", "legal", "compliance", "privacy",
    "security", "noreply", "no", "reply", "donotreply", "newsletter", "news", "media", "press", "marketing",
    "events", "bookings", "booking", "reservations", "orders", "order", "shop", "store", "returns", "feedback",
    "enquiries", "inquiries", "general", "mail", "post", "webmaster", "postmaster", "it", "tech", "dev", "devops",
    "engineering", "data", "analytics", "research", "partners", "partnerships", "vendor", "vendors", "suppliers",
    "procurement", "purchasing", "logistics", "shipping", "dispatch", "field", "pricing", "price", "escalation",
    "escalations", "alerts", "notifications", "updates", "pilot", "quick", "intake", "reception", "frontdesk",
})


# ranks and offices that stand before a name (en_people_r2 ranks): never the first word of a name pair
_RANK_WORDS = frozenset({"deputy", "trooper", "inspector", "chief", "superintendent", "constable", "commander",
                         "sheriff", "undersheriff", "marshal", "investigator", "special", "police", "detective",
                         "sergeant", "officer", "agent", "warden", "ranger", "governor", "senator", "mayor"})
# words that end the name of a building or a place ("Greywell Tower", "Rhosyn Cottage", "Clifford Castle")
_PLACE_END = frozenset(lc._PLACE_END_EN | {
    "tower", "towers", "cottage", "cottages", "house", "lodge", "hall", "court", "mill", "mills", "barn", "grange",
    "villa", "villas", "mansion", "mansions", "building", "buildings", "centre", "center", "plaza", "park",
    "estate", "estates", "close", "lane", "street", "drive", "way", "place", "row", "mews", "walk", "rise", "hill",
    "view", "green", "wood", "woods", "field", "fields", "point", "bay", "creek", "river", "lake", "mount",
    "mountain", "ridge", "glen", "dale", "port", "haven", "end", "cross", "marsh", "heath", "grove", "orchard",
    "works", "yard", "wharf", "dock", "docks", "arcade", "gallery", "museum", "theatre", "theater", "arena",
    "stadium", "church", "temple", "mosque", "hotel", "inn", "tavern", "pub", "bistro", "cafe", "restaurant",
    "clinic", "surgery", "pharmacy", "library", "academy", "institute", "foundation", "trust", "fund", "group",
})
# a word made of an English prefix and an English word ("Subprocessor", "Coauthor", "Prepayment")
_PREFIX_RE = re.compile(r"(?:sub|co|re|pre|non|inter|multi|over|under|self|super|anti|counter|cross|post|semi|"
                        r"trans|ultra|un|dis|micro|macro|mega|mini|auto|bio|eco|tele|e)(?P<rest>[a-z]{5,})")


@lru_cache(maxsize=4096)
def _plain(word: str) -> bool:
    """``word`` is also an English word ("Rose", "Pet", "Hill"): a name pair needs one word that is no word at all."""
    low = fold_word(word).lower()
    return low in _b().vocab or _dict_word(low) or low in _b().common_words or low in _MODERN or low in _LATIN


# English words of today that the public dictionary (1934) does not hold
_MODERN = frozenset({
    "email", "emails", "website", "websites", "online", "offline", "smartphone", "checklist", "checklists",
    "workflow", "workflows", "dashboard", "dashboards", "podcast", "podcasts", "webinar", "webinars", "startup",
    "startups", "blockchain", "app", "apps", "login", "logins", "username", "password", "passwords", "wifi",
    "internet", "software", "hardware", "laptop", "laptops", "selfie", "vlog", "blog", "blogs", "blogger",
    "hashtag", "chatbot", "cyber", "cybersecurity", "ecommerce", "fintech", "healthtech", "edtech", "proptech",
    "biotech", "nanotech", "skincare", "haircare", "eldercare", "childcare", "homecare", "wellness", "mindfulness",
    "upskilling", "reskilling", "onboarding", "offboarding", "teambuilding", "brainstorm", "brainstorming",
    "toolkit", "toolkits", "roadmap", "roadmaps", "playbook", "playbooks", "lifecycle", "lifestyle", "workspace",
    "workplace", "workshop", "workshops", "worksheet", "worksheets", "timeline", "timelines", "deadline",
    "deadlines", "feedback", "helpline", "hotline", "newsletter", "newsletters", "webpage", "homepage", "inbox",
    "outbox", "spreadsheet", "spreadsheets", "database", "databases", "dataset", "datasets", "analytics",
    "metadata", "smartwatch", "touchscreen", "keyboard", "headset", "headphones", "earbuds", "livestream",
    "streaming", "download", "downloads", "upload", "uploads", "update", "updates", "upgrade", "upgrades",
    "eco", "vegan", "keto", "detox", "carpool", "rideshare", "coworking", "telehealth", "telemedicine",
    "microgreens", "upcycling", "zumba", "pilates", "yoga", "crossfit", "hackathon", "meetup", "meetups",
    "esports", "gamification", "microlearning", "nanodegree", "bootcamp", "bootcamps", "escalation",
    "escalations", "disambiguation", "logline", "loglines", "standup", "standups", "carryover", "redline",
    "redlines", "submarket", "submarkets", "workstream", "workstreams", "rollout", "rollouts", "signoff", "kickoff",
    "handoff", "handover", "takeaway", "takeaways", "recap", "recaps", "followup", "debrief", "backlog", "backlogs",
    "deliverable", "deliverables", "stakeholder", "stakeholders", "blocker", "blockers", "action", "agenda", "update",
    "summary", "outcome", "outcomes", "decision", "decisions", "status", "owner", "note", "notes", "reminder",
    "demo", "demos", "playlist", "playlists", "tagline", "taglines", "gantt", "revops", "devops", "finops",
    "salesops", "bizops", "revpar", "skus", "midwest", "veeva", "vendorconnect", "sandbox", "sandboxes",
})


_PUBLIC_BODY_FOLDED = frozenset(fold_word(w).lower() for w in _PUBLIC_BODY)


@lru_cache(maxsize=8192)
def _public_body_word(word: str) -> bool:
    return fold_word(word).lower() in _PUBLIC_BODY_FOLDED


@lru_cache(maxsize=4096)
def _coined(word: str) -> bool:
    """``word`` is a brand of the list or an English word with a prefix: no name for the name-pair rule."""
    low = fold_word(word).lower()
    if low in _BRANDS or low in _MODERN or low in _LATIN or low in _POSTNOMINALS or low in _PUBLIC_BODY_FOLDED:
        return True
    m = _PREFIX_RE.fullmatch(low)
    return m is not None and low not in _b().all_first_names and _dict_word(m.group("rest"))


@lru_cache(maxsize=1)
def _b() -> lc.Bundle:
    return lc.bundle("en")


@lru_cache(maxsize=1)
def _never() -> frozenset:
    b = _b()
    return frozenset(b.stopwords | b.months_days | b.greetings | b.titles | b.legal_terms | b.roles | b.org_suffixes
                     | b.org_generic | frozenset(b.legal_forms) | b.org_triggers | b.acronyms | _NOT_NAME
                     | _POSTNOMINALS)


@lru_cache(maxsize=8192)
def name_like(word: str) -> bool:
    """``word`` (as written) can be a word of a person's name in a name place."""
    if not _WORD_RE.fullmatch(word):
        return False
    low = fold_word(word).lower()
    if low.endswith("'s") or low.endswith("’s"):
        low = low[:-2]
    b = _b()
    if low in _never():
        return False
    if low in b.all_first_names or low in b.surname_role or low in b.common_words:
        return True
    if low in b.vocab or low in b.places:
        return False
    parts = [p for p in re.split(r"['’\-]", low) if p]
    for p in parts if len(parts) > 1 else [low]:
        if len(p) >= 2 and p not in b.all_first_names and p not in b.surname_role and _dict_word(p):
            return False
    return True


@lru_cache(maxsize=8192)
def _surname_slot(word: str) -> bool:
    """``word`` can close a name after a name word in a strong name place, also when it is an English word
    ("Venere Rill,"): capitalised, no title, role, company, legal or function word, no place."""
    if not _WORD_RE.fullmatch(word):
        return False
    low = fold_word(word).lower()
    return low not in _never() and low not in _b().places and len(low) >= 2


def _dict_word(low: str) -> bool:
    try:
        from . import en_cross_guard as cg
    except ImportError:  # pragma: no cover
        return False
    if len(low) < 4:
        return low in _SHORT_WORDS or (low.isalpha() and cg._in_blob(low))  # "Sex", "Age", "Pet"
    return cg.dictionary_word(low)


# English words of two and three letters (the public dictionary file of the engine starts at four letters)
_SHORT_WORDS = frozenset("""
age ago aid aim air all and any app apt arc are arm art ask ate awe axe bad bag ban bar bat bay bed bee beg bet bid
big bin bit bow box boy bud bug bun bus but buy bye cab can cap car cat cow cry cub cup cut dad day den dew did die
dig dim dip doc doe dog dot dry due dug dye ear eat egg ego end era eye fan far fat fax fee few fig fin fit fix fly
foe fog for fox fry fun fur gap gas gel gem get gig gin god got gum gun gut guy gym had ham has hat hay hen her hey
hid him hip his hit hog hop hot how hub hug hum hut ice icy ill ink inn ion its jab jam jar jaw jet job jog jug key
kid kin kit lab lad lag lap law lay led leg let lid lie lip lit log lot low mad man map mat may men met mid mix mob
mom mop mud mug mum nap net new nil nod nor not now nun nut oak oar odd off oil old one opt orb ore our out owe owl
own pad pal pan par paw pay pea pen per pet pie pig pin pit ply pod pop pot pro pub pun pup put rag ram ran rap rat
raw red rib rid rig rim rip rod rot row rub rug rum run rut sad sat saw say sea see set sew sex she shy sin sip sir
sit six ski sky sly sob sod son soy spa spy sub sum sun tab tag tan tap tar tax tea ten the tie tin tip toe ton too
top toy try tub tug two use van vat vet via vow war was wax way web wed wet who why wig win wit woe won wow yes yet
you zip zoo dob ref tel fwd url faq pdf gps atm ceo cfo cto vip diy etc aka asap rsvp ops org alt hub dev qa
kpi roi sla poc mvp crm erp api sdk ux ui hr pm vp svp evp cx bd gtm b2b b2c saas
am an as at be by do go he hi if in is it me my no of oh ok on or ox so to up us we
""".split())


def _run(text: str, p: int, max_words: int = 4, title: bool = True, loose: bool = False
         ) -> Optional[tuple[int, int, int]]:
    """A name run starting at ``p``: an optional title, then 1 to ``max_words`` name words (lower-case particles
    allowed between two of them). ``loose``: after a name word, the last word may also be an English word that can
    be a surname (:func:`_surname_slot`). Returns (start of the name, end of the name, number of name words) or
    None."""
    if title:
        t = _TITLE_RE.match(text, p)
        if t:
            p = t.end()
    s = p
    e = None
    n = 0
    while n < max_words:
        m = _WORD_RE.match(text, p)
        if not m:
            break
        if not name_like(m.group()):
            if loose and n and _surname_slot(m.group()):
                n += 1
                e = m.end()
            break
        n += 1
        e = m.end()
        if _POSS_RE.match(text, e):
            break  # "Quillfeather's report": the possessive ends the name
        g = _GAP_RE.match(text, e)
        if not g:
            break
        q = g.end()
        pm = _PART_RE.match(text, q)
        if pm:
            g2 = _GAP_RE.match(text, pm.end())
            if g2 and _WORD_RE.match(text, g2.end()):
                q = g2.end()
        p = q
    if not n:
        return None
    return s, e, n


_END_RE = re.compile(r"[   ]*(?:$|[,!:;.?)\]\n\r|•<\"”'’]|[   ][–—\-][   ]|[   ]\()")
_ORG_AFTER_RE = re.compile(
    r"[   ,]*(?:&|and[   ]+(?:Co|Sons|Partners|Associates)\b|(?:Inc|Ltd|LLC|LLP|PLC|plc|Corp|Co|GmbH|AG|SA|"
    r"Group|Holdings|Limited|Company|Corporation|Foundation|Trust|Institute|University|College|School|Hospital|"
    r"Clinic|Centre|Center|Bank|Council|Association|Society|Club|Team|Agency|Services|Solutions|Systems|"
    r"Partners|Associates|Studio|Studios|Labs?|Media|Press|Publishing)\b)")


def _ends_clean(text: str, e: int) -> bool:
    return _END_RE.match(text, e) is not None and _ORG_AFTER_RE.match(text, e) is None


_GREET_RE = re.compile(
    r"(?:(?<=^)|(?<=[\n\r.!?;:\"“(\[|•–—>])|(?<=[\n\r.!?;:\"“(\[|•–—>][   ]))"
    r"[   \t]*(?P<g>Dear|Dearest|Hello|Hi|Hiya|Hey|Greetings|Good[   ](?:morning|afternoon|evening|day)|"
    r"Welcome|Congratulations|Congrats|Thanks|Thank[   ]you|Many[   ]thanks)"
    r"(?:,)?[   ]+(?=[A-Z])")
_DEAR_ANY_RE = re.compile(r"(?<![\w])Dear[   ]+(?=[A-Z])")
_SIGNOFF_RE = re.compile(
    r"(?i)(?<![\w])(?P<s>(?:(?:best|kind|kindest|warm|warmest|with[   ](?:kind|warm|best)|many|warm[   ]and)"
    r"[   ])?(?:regards|wishes)|sincerely|yours[   ](?:sincerely|faithfully|truly|respectfully|cordially)|"
    r"respectfully|cordially|cheers|thanks|thank[   ]you|many[   ]thanks|best|warmly|love|take[   ]care|"
    r"with[   ]gratitude|gratefully|all[   ]the[   ]best|until[   ]next[   ]time|signed)"
    r"(?:[   ]*[,!.])?(?P<nl>[   \t]*(?:\r?\n[   \t]*)+|[   ]+)(?=[A-Z])")
_LABELS = (
    r"(?:full|first|given|middle|last|family|maiden|legal|preferred|nick|user)?[   ]?name|surname|forename|"
    r"(?:patient|customer|client|applicant|employee|student|participant|attendee|guest|member|holder|passenger|"
    r"traveller|traveler|tenant|landlord|owner|buyer|seller|driver|caller|visitor|volunteer|candidate|nominee|"
    r"contact|beneficiary|recipient|sender|account[   ]holder|card[   ]?holder|policy[   ]holder|"
    r"emergency[   ]contact|next[   ]of[   ]kin|guardian|parent|spouse|partner)(?:[   ]name)?|"
    r"collector|author|speaker|presenter|host|organi[sz]er|coordinator|supervisor|teacher|instructor|trainer|"
    r"tutor|mentor|coach|interviewer|interviewee|witness|signatory|signed(?:[   ]by)?|signature|"
    r"(?:prepared|submitted|approved|reviewed|requested|reported|completed|recorded|written|issued|checked|"
    r"verified|authori[sz]ed|attended|conducted|led)[   ]by|issued[   ]to|attn|attention|from|to|cc|"
    r"doctor|physician|nurse|therapist|consultant|counsel(?:l?or)?|referee|assessor|examiner|inspector|"
    r"agent|representative|rep|manager|lead|chair|moderator|reviewer|approver|requester|assignee|reporter")
_FIELD_RE = re.compile(
    r"(?i)(?:(?<=^)|(?<=[\n\r|•;,(\[\t])|(?<=[\n\r|•;,(\[\t][   ])|(?<=[   ][–—\-][   ])|"
    r"(?<=[.!?][   ]))[   ]*(?P<lab>" + _LABELS + r")[   ]*(?:\([^)\n]{1,20}\)[   ]*)?[:=][   ]*"
    r"(?=[A-Z])")
_COLON_RE = re.compile(r"[:=]")


# the last word of every label of ``_LABELS`` (speed: a colon is read only after one of them)
_LABEL_LAST = frozenset("""
name surname forename patient customer client applicant employee student participant attendee guest member holder
passenger traveller traveler tenant landlord owner buyer seller driver caller visitor volunteer candidate nominee
contact beneficiary recipient sender kin guardian parent spouse partner collector author speaker presenter host
organiser organizer coordinator supervisor teacher instructor trainer tutor mentor coach interviewer interviewee
witness signatory signed signature by to attn attention from cc doctor physician nurse therapist consultant counsel
counsellor counselor referee assessor examiner inspector agent representative rep manager lead chair moderator
reviewer approver requester assignee reporter issued
""".split())
_WORD_BEFORE_COLON_RE = re.compile(r"([A-Za-z]+)[   ]*(?:\([^)\n]{1,20}\)[   ]*)?\Z")


def _field_matches(text: str):
    """The matches of ``_FIELD_RE``, tried only at the 60 characters before each colon that follows a label word
    (speed)."""
    last = -1
    for c in _COLON_RE.finditer(text):
        w = _WORD_BEFORE_COLON_RE.search(text, max(0, c.start() - 32), c.start())
        if w is None or w.group(1).lower() not in _LABEL_LAST:
            continue
        lo = max(last, c.start() - 60, 0)
        m = _FIELD_RE.search(text, lo, min(len(text), c.end() + 40))
        while m is not None and m.end() <= c.start():
            m = _FIELD_RE.search(text, m.end(), min(len(text), c.end() + 40))
        if m is not None and m.start() <= c.start() < m.end():
            last = m.end()
            yield m


_FIELD_END_RE = re.compile(
    r"[   ]*(?:$|[\n\r|•;,(<\[]|[   ]?[–—][   ]|[.!?](?:[   ]|$)|[   ]-[   ]|"
    r"(?<=[   ])(?:[A-Z][a-z]+[   ]?){1,3}:)")
_BY_RE = re.compile(
    r"(?i)(?<![\w])(?:led|authored|written|signed|prepared|chaired|submitted|overseen|curated|drafted|presented|"
    r"hosted|organi[sz]ed|moderated|facilitated|coordinated|conducted|reviewed|approved|edited|compiled|issued|"
    r"endorsed|narrated|illustrated|photographed|interviewed|taught|delivered|verified|certified|witnessed|"
    r"attested|supervised|managed|founded|created|designed|developed|translated|recorded|reported|requested|"
    r"initiated|proposed|nominated|recommended|referred|introduced|invited|contacted|accompanied|assisted|"
    r"represented|sent|shared|posted|uploaded|filed|completed|filled|headed|run|guided|mentored|coached|"
    r"trained|treated|examined|seen|signed[   ]off|countersigned|co-?authored|co-?signed|spearheaded|"
    r"championed|inspired|commissioned|sponsored|funded|backed|hand[   ]?written|penned|composed|"
    r"performed|sung|played|directed|produced|starring)[   ]+by[   ]+(?:(?:myself|me|ourselves)"
    r"[   ]*,[   ]*)?(?=[A-Z])")
_BY_AT_RE = re.compile(r"(?i)(?<=[   ])by[   ]+(?=[A-Z(mo])")


def _by_matches(text: str):
    """The matches of ``_BY_RE``, tried only where " by " stands before a capital (speed: one C scan)."""
    for b in _BY_AT_RE.finditer(text):
        m = _BY_RE.search(text, max(0, b.start() - 40), b.end() + 30)
        while m is not None and m.end() <= b.start():
            m = _BY_RE.search(text, m.end(), b.end() + 30)
        if m is not None and m.start() <= b.start() < m.end():
            yield m


# the first letters of the words that start a sign-off and a greeting (as written) (speed: each
# pattern is tried only at the words that hold one, ``detectors._scan_at_stems``)
_SIGNOFF_STEMS = ("regards", "wishes", "sincerely", "yours", "respectfully", "cordially", "cheers", "thank", "best",
                  "warm", "love", "take", "with", "gratefully", "all", "until", "signed", "many", "kind")
_GREET_STEMS = ("Dear", "Hello", "Hi", "Hey", "Greetings", "Good", "Welcome", "Congrat", "Thank", "Many")


def _det():
    from . import detectors as det  # here: detectors imports modules that import this one

    return det


_SPEECH_NEAR_RE = re.compile(r"[^\n:]{0,70}?(?::|\b(?:wrote|writes|said|says|replied|replies|asked|asks|added|adds|"
                             r"exclaimed|whispered|shouted|joked|laughed|smiled|sighed|nodded|told|tells|emailed|"
                             r"texted|messaged)\b)")
_SPEAKER_RE = re.compile(r"(?m)^[   \t>*\-•]*(?=[A-Z])")
# a line of a dialogue or a chat log: a name of one or two words, then a colon and a message of three words or more
_DIALOGUE_LINE_RE = re.compile(r"(?m)^[ \t>*\-•]*[A-Z][\w'’\-]+(?:[ \t][A-Z][\w'’\-]+)?[ \t]*:[ \t]*\S+[ \t]+\S+[ \t]+\S+")
_SPEAKER_MID_RE = re.compile(r"(?<=['\"”’.!?])[   ]+(?=[A-Z])")
# a speaker after the date or the time stamp of a chat export ("11/02/2026 Kaverion Thistlewood (10:32 AM): ...",
# "2nd March 2026 Kaverion Thistlewood: '...'", "2026-03-02T10:32:00 Kaverion: '...'")
_SPEAKER_STAMP_RE = re.compile(
    r"(?:\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4}(?:[T \xa0\u202f]\d{1,2}:\d{2}(?::\d{2})?(?:[.,]\d+)?Z?)?|"
    r"\d{1,2}(?:st|nd|rd|th)?[ \xa0\u202f][A-Z][a-z]{2,8}[ \xa0\u202f]\d{4}|\d{1,2}:\d{2}(?::\d{2})?(?:[ \xa0\u202f]?[AaPp][Mm])?)"
    r"[ \xa0\u202f,\-–]+(?=[A-Z])")
_SPEECH_AFTER_RE = re.compile(
    r"(?P<br>[   ]*\([^)\n]{1,30}\))?(?P<at>[   ]*@[   ]*\d{1,2}:\d{2}(?::\d{2})?(?:[   ]?[AaPp][Mm])?)?[   ]*(?:(?P<colon>:)[   ]*(?=[\'\"“‘A-Za-z(\[])|(?<=[   ])(?P<verb>wrote|writes|said|says|"
    r"replied|replies|asked|asks|added|adds|exclaimed|whispered|shouted|joked|laughed|smiled|sighed|"
    r"nodded|told|tells|emailed|texted|messaged)\b(?P<vcolon>[   ]?:)?)")
_TIME_RE = re.compile(r"\d{1,2}:\d{2}")
_SELF_RE = re.compile(
    r"(?i)(?<![\w])(?:my[   ]+(?:full[   ]+)?name[   ]+is|name['’]s|i[   ]+am|i['’]m|call[   ]+me|"
    r"this[   ]+is|signed(?:[   ]*,)?|undersigned(?:[   ]*,)?)[   ]+(?=[A-Z])")
_I_COMMA_RE = re.compile(r"(?:(?<=^)|(?<=[\n\r.!?\"“])|(?<=[\n\r.!?\"“][   ]))[   ]*I,[   ]+(?=[A-Z])")
_EMAIL_RE = re.compile(r"(?<![\w.+\-])([\w.+\-]{2,64})@[\w\-]+(?:\.[\w\-]+)+")
_CONTACT_BRACKET_RE = re.compile(
    r"(?i)[(,][   ]*(?:e-?mail|phone|tel|mobile|cell|age|aged|dob|d\.o\.b\.|born|id|ssn|contact|"
    r"ext|employee|staff|badge|passport|licen[cs]e)\b")


def _spans(text: str) -> Iterator[tuple[int, int, str]]:
    # 1. greetings
    for m in _det()._scan_at_stems(_GREET_RE, text, (), _GREET_STEMS):
        r = _run(text, m.end(), 3, loose=True)
        if r and _ends_clean(text, r[1]):
            yield r[0], r[1], "short_greeting"
    for m in _DEAR_ANY_RE.finditer(text):
        r = _run(text, m.end(), 3, loose=True)
        if r and _ends_clean(text, r[1]):
            yield r[0], r[1], "short_greeting"
    # 2. sign-offs: the name alone on the next line (or before ", role"), or at the end of the same line
    for m in _det()._scan_at_stems(_SIGNOFF_RE, text, _SIGNOFF_STEMS):
        p = m.end()
        r = _run(text, p, 5, loose=True)
        if not r:
            continue
        s, e, n = r
        same_line = "\n" not in m.group("nl")
        after = text[e:e + 3]
        if same_line:
            if not re.match(r"[   ]*(?:[.!]?[   ]*(?:\r?\n|$))", text[e:e + 4]):
                continue
            if m.group("s").lower() in ("best", "love", "signed") and n < 2 and \
                    fold_word(text[s:e]).lower() not in _b().all_first_names:
                continue
        elif not re.match(r"[   ]*(?:$|\r?\n|,|[   ][–—\-|][   ]|\|)", after):
            continue
        if _ORG_AFTER_RE.match(text, e):
            continue
        yield s, e, "short_signoff"
    # 3. field labels
    for m in _field_matches(text):
        lab = m.group("lab").lower()
        r = _run(text, m.end(), 5, loose=True)
        if not r:
            continue
        s, e, n = r
        if not _FIELD_END_RE.match(text, e) or _ORG_AFTER_RE.match(text, e):
            continue
        if lab in ("to", "from", "cc", "lead", "chair", "host", "agent", "rep", "manager") and n < 2 \
                and fold_word(text[s:e]).lower() not in _b().all_first_names:
            continue  # "To: Finance", "Lead: Kestrel": one unknown word after a header word may be a team
        yield s, e, "short_field"
    # 4. authorship with "by"
    for m in _by_matches(text):
        r = _run(text, m.end(), 3)
        if r and _ORG_AFTER_RE.match(text, r[1]) is None:
            s, e, n = r
            if n >= 2 or fold_word(text[s:e]).lower() in _b().all_first_names or _TITLE_RE.match(text, m.end()):
                yield s, e, "short_by"
    # 5. speakers and writers
    dialogue = None  # read once: the text has two dialogue lines or more
    for rx in (_SPEAKER_RE, _SPEAKER_MID_RE, _SPEAKER_STAMP_RE):
        for m in rx.finditer(text):
            if not _SPEECH_NEAR_RE.match(text, m.end()):
                continue  # speed: no colon and no verb of speech in the next words
            r = _run(text, m.end(), 3, title=True)
            if not r or _ORG_AFTER_RE.match(text, r[1]) is not None:
                continue
            sp = _SPEECH_AFTER_RE.match(text, r[1])
            if not sp:
                continue
            if sp.group("colon"):
                rest = text[sp.end():sp.end() + 80].split("\n", 1)[0]
                quoted = rest[:1] in "'\"“‘"
                timed = bool(sp.group("at")) or _TIME_RE.search(sp.group("br") or "") is not None
                if rx is _SPEAKER_STAMP_RE and not (quoted or timed):
                    continue  # after a date, a speaker needs a quote or a time in brackets
                if not quoted and not timed and (rx is _SPEAKER_MID_RE or len(rest.split()) < 3
                                   or not re.search(r"[   ][a-z]", rest)):
                    continue  # "Sex: F", "Zip: 99999": a form field, not a speaker
                if not quoted and r[2] < 2 and not sp.group("at"):
                    word = text[r[0]:r[1]]
                    if (_plain(word) or _coined(word)) and fold_word(word).lower() not in _b().all_first_names:
                        continue  # "Escalation: we ...": a heading word
                    if dialogue is None:
                        dialogue = len(_DIALOGUE_LINE_RE.findall(text)) >= 2
                    if fold_word(word).lower() not in _b().all_first_names and not dialogue:
                        continue  # one unknown word before a colon names a speaker in a dialogue of two lines or more
            elif rx is _SPEAKER_MID_RE or rx is _SPEAKER_STAMP_RE:
                continue
            elif r[2] < 2 and not sp.group("vcolon") and fold_word(text[r[0]:r[1]]).lower() not in _b().all_first_names:
                continue  # "Northvale said": one unknown word before a verb may be a company ("X wrote:" is a writer)
            yield r[0], r[1], "short_speaker"
    # 6. self-introductions
    for rx in (_SELF_RE, _I_COMMA_RE):
        for m in (rx.finditer(text) if rx is _SELF_RE or "I," in text else ()):
            r = _run(text, m.end(), 3)
            if not r:
                continue
            s, e, n = r
            if rx is _I_COMMA_RE and not text.startswith(",", e):
                continue
            if rx is _SELF_RE and not _ends_clean(text, e) and n < 2:
                continue
            yield s, e, "short_self"
    # 7. e-mail local parts, and a full name before a contact bracket
    locals_ = [m.group(1).lower() for m in _EMAIL_RE.finditer(text)] if "@" in text else []
    if locals_:
        locals_ = [loc for loc in locals_ if not any(p in _ROLE_LOCALS for p in re.split(r"[._\-+\d]+", loc))]
        # pieces of a local part of two pieces or more ("zarvenka.q", "z.quillfeather"); a one-piece local part
        # ("denver@", "zarvenkaq@") is read only as the joined form of two name words (below)
        pieces = {p for loc in locals_ for p in re.split(r"[._\-+\d]+", loc)
                  if len(p) >= 3 and len([q for q in re.split(r"[._\-+\d]+", loc) if q]) >= 2}
        joined = [re.sub(r"[._\-+\d]+", "", loc) for loc in locals_]
        hits: list[list[int]] = []
        for m in _WORD_RE.finditer(text):
            w = m.group()
            low = fold_word(w).lower()
            if len(low) < 3 or not name_like(w) or (_plain(w) and low not in _b().all_first_names):
                continue  # "Field" of "field.ops@...": an English word, not a name
            if low in pieces or any(len(low) >= 4 and len(j) >= len(low) + 3 and (j.startswith(low) or j.endswith(low))
                                    for j in joined):
                if hits and re.fullmatch(r"[   ]{1,2}", text[hits[-1][1]:m.start()]):
                    hits[-1][1] = m.end()  # "Zarvenka Quillfeather": one name, one code
                else:
                    hits.append([m.start(), m.end()])
        for hs, he in hits:
            yield hs, he, "short_email_name"
    for m in _CONTACT_BRACKET_RE.finditer(text):
        e = m.start()
        # walk back over two or three name words that end right before the bracket
        k = e
        words = []
        while len(words) < 3:
            j = k
            while j > 0 and text[j - 1] in "   ":
                j -= 1
            wm = re.search(_WORD + r"\Z", text[max(0, j - 40):j])
            if not wm:
                break
            ws = j - len(wm.group())
            if not name_like(wm.group()):
                break
            words.append((ws, j))
            k = ws
        if len(words) >= 2:
            yield words[-1][0], words[0][1], "short_contact_name"


_RUN_RE = re.compile(r"(?<![\w'’\-])" + _WORD + r"(?:[   ]{1,2}(?:(?:" + "|".join(sorted(_PARTICLES, key=len, reverse=True))
                     + r")[   ]{1,2})?" + _WORD + r")+")  # never across a table column
_NUM_BEFORE_RE = re.compile(r"(?:^|[\n\r])[ \t]*\d{1,5}[A-Za-z]?,?[   ]+\Z|\b\d{1,5}[A-Za-z]?[   ]+\Z")
# the name of a public body in its own language, in brackets after the English name ("the Court (Askeri ...)",
# "the Governor (Wojewoda ...)"): a translation, not a person (parties and unions are companies of the data sets)
_BODY_BRACKET_RE = re.compile(
    r"(?:Court|Courts|Prosecutor|Prosecutors|Office|Committee|Commission|Panel|Governor|Board|Council|Ministry|"
    r"Minister|Agency|Tribunal|Authority|Authorities|Service|Services|Fund|Institute|Institution|Inspectorate|"
    r"Department|Directorate|Chamber|Assembly|Parliament|Senate|Administration|Registry|Register|Police|Prison|"
    r"Municipality|Prefecture|Region|Province|District|County|Journal|Gazette|Act|Code|Law)"
    r"[ \u00a0\u202f]*\([ \u00a0\u202f]*\Z")
_THE_BEFORE_RE = re.compile(r"(?i)\b(?:the|a|an|this|that|our|their|its|of[   ]the)[   ]+\Z")


def _pairs(text: str) -> Iterator[tuple[int, int, str]]:
    """8. Two to four name words in a row, each of them no English word ("Kaverion Thistlewood"): a full name, also
    with no cue. Not after an article ("the Quillfern Marsh"), not before a company word."""
    for m in _RUN_RE.finditer(text):
        words = list(_WORD_RE.finditer(text, m.start(), m.end()))
        if any(_public_body_word(w.group()) for w in words):
            continue  # "Juzgado de Primera Instancia": the name of a court or a public body
        k = 0
        while k < len(words):
            j = k
            while j < len(words) and name_like(words[j].group()) and not _coined(words[j].group()):
                j += 1
                if _POSS_RE.match(text, words[j - 1].end()):
                    break  # "Larchmont Vale's Head": the possessive ends the name
            if j - k >= 2 and any(not _plain(w.group()) for w in words[k:j]):
                last = min(j, k + 5) - 1
                s, e = words[k].start(), words[last].end()
                first_low = fold_word(words[k].group()).lower()
                last_low = fold_word(words[last].group()).lower()
                if not _THE_BEFORE_RE.search(text, max(0, s - 12), s) and _ORG_AFTER_RE.match(text, e) is None \
                        and not _BODY_BRACKET_RE.search(text, max(0, s - 24), s) \
                        and first_low not in _RANK_WORDS and last_low not in _PLACE_END \
                        and first_low not in _PLACE_FIRST and fold_word(text[s:e]).lower() not in _CITIES \
                        and not _NUM_BEFORE_RE.search(text, max(0, s - 10), s):
                    yield s, e, "short_pair"
            k = j + 1 if j == k else j


_ID_LABEL_WORDS = frozenset({
    "social", "security", "insurance", "national", "tax", "taxpayer", "identification", "identity", "health",
    "medical", "medicare", "personal", "public", "service", "citizen", "citizenship", "voter", "resident",
    "residence", "permit", "passport", "driver", "drivers", "driving", "licence", "license", "card", "number", "id",
    "credit", "debit", "bank", "account", "routing", "sort", "employer", "employee", "student", "member",
    "membership", "customer", "client", "patient", "policy", "unique", "reference", "registration", "government",
})
_ID_LABEL_AFTER_RE = re.compile(r"(?i)[ \u00a0\u202f]*(?:numbers?|nos?\b\.?|card|ids?\b|#|:|identifiers?|codes?)")


def id_label_words(text: str, s: int, e: int) -> bool:
    """``text[s:e]`` is made of the label words of an identifier and an identifier word follows it ("Social
    Insurance Number"): no name, no company (0.4.5 round 3, lane pii)."""
    words = re.findall(r"[^\W\d_]+(?:['’][^\W\d_]+)?", text[s:e])
    if not words or not all(w.lower().replace("’", "'").split("'")[0] in _ID_LABEL_WORDS for w in words):
        return False
    return _ID_LABEL_AFTER_RE.match(text, e) is not None


def short_text_names(text: str) -> list[tuple[int, int, str]]:
    """PERSON spans (start, end, rule) of the rules above, merged when they are the same span."""
    seen: dict[tuple[int, int], str] = {}
    for s, e, rule in (*_spans(text), *_pairs(text)):
        if e > s and (s, e) not in seen:
            seen[(s, e)] = rule
    return [(s, e, r) for (s, e), r in sorted(seen.items())]
