"""0.4.5 round 2, merge point f: the cross-folder rule of "robust" and the lower-case name rule of "people" hold
together (two folders and more).

- robust: a one-word value of ANOTHER folder that is an ordinary English word, written in lower case in formal
  English prose, is never replaced or minted in this folder ("The marsh flooded ...").
- people: a lower-case part of a name that the same document already masks is masked with the code of that name
  ("Fergus Marsh rang / marsh wants the deed back" in a chat-like message).

Every name here is invented."""
from __future__ import annotations

from pathlib import Path

import pytest

from ragbase_shield import service


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.delenv("RAGBASE_SHIELD_MULTI_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_DOSSIER", raising=False)
    monkeypatch.delenv("RAGBASE_SHIELD_LANGUAGE", raising=False)
    monkeypatch.setenv("RAGBASE_SHIELD_LOCALE", "en")
    service.reset()
    yield
    service.reset()


def _dossier(tmp_path: Path, name: str, people=()) -> str:
    folder = tmp_path / name
    folder.mkdir()
    (folder / "note.txt").write_text("File note.\n", encoding="utf-8")
    code = service.add_dossier(folder)["code"]
    for p in people:
        service.register(code, "PERSON", p)
    return code


def _values(code: str) -> set[str]:
    return {e["value"].lower() for e in service.entities(code)}


@pytest.fixture
def folders(tmp_path):
    other = _dossier(tmp_path, "other", people=["Marsh", "Quarrington"])
    third = _dossier(tmp_path, "third", people=["Wynstan Varga"])
    return other, third


PROSE = "The marsh flooded the lower field again this spring, so the survey of the land was delayed."
CHAT = "hey\nFergus Marsh rang\nmarsh wants the deed back\nthx"


def test_f_a_common_word_of_another_folder_stays_and_is_not_minted(folders):
    _, third = folders
    svc = service.default()
    assert svc.guard_output(PROSE, third) == PROSE
    assert service.mask_text(PROSE, third)["masked"] == PROSE
    assert "marsh" not in _values(third)


def test_f_the_lower_case_part_of_a_name_masked_in_the_same_message_takes_its_code(folders):
    _, third = folders
    r = service.mask_text(CHAT, third, include_values=True)
    masked = r["masked"]
    assert "Marsh" not in masked and "marsh" not in masked, masked
    codes = {w for w in masked.split() if w.startswith("PERSON_")}
    assert len(codes) == 1, masked  # the full name and its lower-case part share one code
    assert [f["value"] for f in r["found"]] == ["Fergus Marsh"]
    assert "marsh" not in _values(third)  # the word of the other folder is not minted as a person of its own
    # the last canary leaves the masked message as it is, and the message restores
    svc = service.default()
    assert svc.guard_output(masked, third) == masked
    assert "Fergus Marsh" in service.restore_text(masked, third)


def test_f_both_rules_one_after_the_other_in_two_folders(folders, tmp_path):
    _, third = folders
    fourth = _dossier(tmp_path, "fourth", people=["Ysolde Okonedo"])
    service.mask_text(CHAT, third)  # "Fergus Marsh" is now a person of the third folder
    # in a fourth folder the ordinary word stays readable in prose: neither the one-word value of the first folder
    # nor the surname part of the third folder's person is replaced or minted there
    assert service.mask_text(PROSE, fourth)["masked"] == PROSE
    assert service.default().guard_output(PROSE, fourth) == PROSE
    assert "marsh" not in _values(fourth)
    # in the third folder itself the surname part of its own two-word person keeps the 0.4.4 rule (replaced): the
    # robust rule covers whole one-word values only (decided behaviour change 4)
    assert "marsh" not in service.mask_text(PROSE, third)["masked"]
