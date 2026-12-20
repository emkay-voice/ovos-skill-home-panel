"""Every language: the intents find what they should, and every text is there with the same {fields}."""
import json
import re
import string

import pytest
from padacioso import IntentContainer
from padacioso.bracket_expansion import expand_parentheses

from conftest import LANGS, ROOT, load

SKILL_ID = "ovos-skill-home-panel.emkay-voice"
INTENTS = ["show", "show_room"]
#: what each skill.json example is said to
EXAMPLES = ["show", "show_room", "show"]
#: a room for {room}, in each language
ROOM = {"ca-ES": "cuina", "da-DK": "køkkenet", "de-DE": "küche", "en-US": "kitchen", "es-ES": "cocina",
        "eu-ES": "sukaldea", "fr-FR": "cuisine", "gl-ES": "cociña", "it-IT": "cucina", "nb-NO": "kjøkkenet",
        "nl-NL": "keuken", "pt-BR": "cozinha", "pt-PT": "cozinha", "sv-SE": "köket"}


def lines(lang, name):
    path = ROOT / "locale" / lang / f"{name}.intent"
    return [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def container(lang):
    c = IntentContainer()
    for name in INTENTS:
        c.add_intent(name, lines(lang, name))
    return c


def said(text):
    return re.sub(r"[?.!¿¡]", "", text.lower())


def fields(text):
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


def flat(d, prefix=""):
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flat(v, f"{prefix}{k}."))
        else:
            out[f"{prefix}{k}"] = v
    return out


def test_every_emkay_language():
    assert LANGS == ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO",
                     "nl-NL", "pt-BR", "pt-PT", "sv-SE"]


@pytest.mark.parametrize("lang", LANGS)
def test_same_files_everywhere(lang):
    assert {p.name for p in (ROOT / "locale" / lang).iterdir()} == {p.name for p in (ROOT / "locale" / "en-US").iterdir()}


@pytest.mark.parametrize("lang", LANGS)
def test_every_phrase_finds_its_own_intent(lang):
    c = container(lang)
    for name in INTENTS:
        for template in lines(lang, name):
            for utt in expand_parentheses(template):
                text = utt.replace("{room}", ROOM[lang])
                got = c.calc_intent(text)
                assert got["name"] == name, f"{lang}: {text!r} went to {got['name']}, not {name}"
                if name == "show_room":
                    assert ROOM[lang] in (got["entities"].get("room") or ""), f"{lang}: {text!r} lost the room"


@pytest.mark.parametrize("lang", LANGS)
def test_skill_json(lang):
    data = load(ROOT / "locale" / lang / "skill.json")
    assert data["skill_id"] == SKILL_ID and data["author"] == "emkay-voice" and data["license"] == "Apache-2.0"
    assert data["icon"].endswith("/main/icon.png") and "emkay" in data["tags"]
    assert data["name"] and data["description"]
    c = container(lang)
    assert len(data["examples"]) == len(EXAMPLES)
    for example, name in zip(data["examples"], EXAMPLES):
        assert c.calc_intent(said(example))["name"] == name, f"{lang}: example {example!r}"


@pytest.mark.parametrize("lang", LANGS)
def test_golden_utterances(lang):
    c = container(lang)
    rows = [json.loads(ln) for ln in (ROOT / "test" / "end2end" / f"golden_utterances_{lang}.jsonl")
            .read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert rows
    for row in rows:
        assert row["lang"] == lang and row["skill_id"] == SKILL_ID
        assert c.calc_intent(row["utterance"])["name"] + ".intent" == row["intent_label"], row


@pytest.mark.parametrize("lang", LANGS)
def test_words_like_english(lang):
    english, mine = flat(load(ROOT / "locale" / "en-US" / "homepanel.json")), flat(load(ROOT / "locale" / lang / "homepanel.json"))
    assert set(mine) == set(english), lang
    for key, text in english.items():
        assert mine[key], f"{lang}: {key} is empty"
        assert fields(mine[key]) == fields(text), f"{lang}: {key}"
    assert mine["decimal"] in (".", ",")


@pytest.mark.parametrize("lang", LANGS)
def test_the_control_panel_page_in_every_language(lang):
    page = (ROOT / "controlpanel.json").read_text(encoding="utf-8")
    used = set(re.findall(r'"(homepanel\.[a-z_.]+)"', page))
    mine = load(ROOT / "locale" / lang / "controlpanel.json")
    assert used <= set(mine), f"{lang}: missing {sorted(used - set(mine))}"
    assert set(mine) == set(load(ROOT / "locale" / "en-US" / "controlpanel.json"))
    # the error the skill answers with is a label too
    assert "homepanel.err.no_home" in mine
