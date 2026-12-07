"""Invented-example unit tests for 0.4.6 round 4 Rapide short-text recall (Track 4)."""
from __future__ import annotations

from ragbase_shield.engine import Masker, MemoryStore


def _mask(text: str) -> str:
    return Masker(MemoryStore(locale="en"), locale="en", use_ner=False).mask(text).text


def test_t4_mixed_separator_and_nine_digit_phones():
    text = (
        "Please call our desk at 00-44.80 54 11 or +09.72 308 8891.\n"
        "You can also reach the vessel captain at (84) 1918.0490 or call 0190-255560184.\n"
    )
    out = _mask(text)
    for ph in ("00-44.80 54 11", "+09.72 308 8891", "(84) 1918.0490", "0190-255560184"):
        assert ph not in out, (ph, out)


def test_t4_structured_dl_and_random_caps_ids():
    text = (
        "Bring your KEST- 762251 H9 591 and DORV--171133-A9-927 and VENN-520034D9269.\n"
        "Attach the model and the required Q2M4X0KSTV and BYDJMWQZHR plus copy of their 90494341.\n"
        "Send your AB1234567 and QXMWKLVTRN for verification.\n"
        "Driver's License (for verification): 01411107\n"
    )
    out = _mask(text)
    for val in ("KEST- 762251 H9 591", "DORV--171133-A9-927", "VENN-520034D9269",
                "Q2M4X0KSTV", "BYDJMWQZHR", "90494341", "QXMWKLVTRN", "01411107"):
        assert val not in out, (val, out)


def test_t4_allcaps_company_not_split_by_random_caps_id():
    text = "Position: Managing Director, BRAMPTONKV TIMBER MERCHANTS LIMITED\n"
    out = _mask(text)
    assert "BRAMPTONKV" not in out
    assert "TIMBER MERCHANTS" not in out
    assert "IDENT_" not in out, out


def test_t4_addresses_postcodes_and_split_emails():
    text = (
        "Location: 371\u202fOld Quillfern Lane, ST11.\n"
        "Located at 24369 104 Highway, Brackenmoor, V3S 6Y8 and Dunbrook Road 224 to check.\n"
        "1228 Highway 532, Brackenmoor, K9Z and 200 Bristow Road (Suite 901), Arcadia, ZIP 37083-3930.\n"
        "443 Quillfern Road\nDunbrook Shankar Vihar - 464228\n"
        "Postal Code: __________  (e.g., K9Z) and Port Moody (K9Z) and Stoke-on-Trent (SK17).\n"
        "In the TQ13 area, postcode areas such as CM12, and Alresford (NG22).\n"
        "Please email us at zovara kel@example.com for details.\n"
    )
    out = _mask(text)
    for val in ("ST11", "24369 104 Highway", "Dunbrook Road 224", "1228", "Suite 901",
                "464228", "K9Z", "SK17", "TQ13", "CM12", "NG22", "zovara kel@example.com"):
        assert val not in out, (val, out)


def test_t4_short_text_person_cues_and_pass2():
    text = (
        "Hi **Zovara**, during the chat Talvorn asked, 'Ready?'\n"
        "Action items: Kestrelin will draft the note. Orvian texted the team.\n"
        "The security log shows that Zenavorn Dorvak accessed the system from IP 10.0.0.1.\n"
        "Marine biologist Orvian Stocker-Venn (email: abc@example.com) reported findings.\n"
        "December/36 Zovara Kelmond (10:07 PM): Got it!\n"
        "To: Comfort <2002P@example.com>\n"
        "Line one.\\nKind regards,\\nDiana-Cristina Meier-Venn\n"
        "Got it, Vrenn; reply here. – Goldbach"
    )
    out = _mask(text)
    for name in ("Zovara", "Talvorn", "Kestrelin", "Orvian", "Zenavorn", "Dorvak",
                 "Stocker-Venn", "Kelmond", "Comfort", "Diana-Cristina", "Meier-Venn",
                 "Vrenn", "Goldbach"):
        assert name not in out, (name, out)
