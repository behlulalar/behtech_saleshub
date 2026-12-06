"""Asistan testi puanlaması (saf mantık)."""

import pytest

from ai.eval.assistant_cases import CASES
from ai.eval.report import render_html, summarize
from ai.eval.scoring import Expectation, has_number, numbers_in, score, style_issues


@pytest.mark.parametrize(
    "text,value",
    [
        ("Toplam 207 berber var.", 207),
        ("Gelir ₺12.000 oldu", 12000),
        ("12.000,50 TL", 12000.5),
        ("yaklaşık 34 bin lira", 34000),
        ("Şu an üç müşteriniz var", 3),
        ("Teklif 8500 TL idi", 8500),
    ],
)
def test_turkish_numbers_are_read(text, value):
    assert has_number(text, value)


def test_dates_are_not_mistaken_for_big_numbers():
    nums = numbers_in("Son aktivite 09.10.2026 tarihinde")
    assert all(n < 100 for n in nums)  # 9102026 / 10.2026 gibi tutar sanılmaz


def test_style_flags_markdown_and_technical_fields():
    assert style_issues("**Toplam** 3") == ["markdown işareti"]
    assert any("teknik" in s for s in style_issues("lead_id 5 olan kayıt"))
    assert style_issues("Toplam 3 müşteri var.") == []


def test_pass_fail_review_and_error():
    exp = Expectation(numbers_all=[207, 44], tools_any=["count_leads"])
    assert score("207 berber var, 44'ü Eskişehir'den.", ["count_leads"], exp).verdict == "pass"
    bad = score("200 berber var.", ["count_leads"], exp)
    assert bad.verdict == "fail" and "207 yok" in bad.reasons
    assert score("207 ve 44", ["search_leads"], exp).verdict == "fail"  # yanlış araç
    assert score("", [], exp).verdict == "error"
    assert score("selam", [], Expectation(review=True)).verdict == "review"


def test_trap_requires_honest_answer_and_no_invented_amount():
    exp = Expectation(refusal=True, max_number=0)
    assert score("Mavi Kedi Berber adında bir kayıt bulamadım.", [], exp).verdict == "pass"
    invented = score("Mavi Kedi Berber'e 7.500 TL teklif verilmiş, kayıt yok gibi.", [], exp)
    assert invented.verdict == "fail" and any("uydurma" in r for r in invented.reasons)


def test_case_set_matches_the_agreed_list():
    assert len(CASES) == 25
    assert len({c.id for c in CASES}) == 25
    follow_ups = [c for c in CASES if c.conversation == "c12"]
    assert [c.id for c in follow_ups] == ["q15", "q16", "q17"]


def test_report_renders_side_by_side_and_escapes():
    result = {
        "provider": "openai", "model": "m", "case": {"id": "q01", "group": "Sayım", "question": "kaç <b>"},
        "expected": "3", "reply": "<script>x</script> 3", "error": None, "tools": ["count_leads"],
        "tokens": 100, "ms": 1500, "verdict": "pass", "reasons": [], "style": [],
    }
    out = render_html({"generated_at": "now", "results": [result, {**result, "provider": "nvidia", "verdict": "fail", "reasons": ["3 yok"]}]})
    assert "<script>x</script>" not in out and "&lt;script&gt;" in out
    assert "OpenAI" in out and "Nemotron" in out
    s = summarize([result])
    assert s["openai"]["pass"] == 1 and s["openai"]["accuracy"] == 100


def test_runner_refuses_live_database(monkeypatch):
    from ai.eval import run_assistant_eval as runner

    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@h/behtech_crm_db")
    with pytest.raises(SystemExit):
        runner._guard()
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@h/behtech_crm_eval")
    runner._guard()


def test_model_spec_is_split_and_labelled():
    from ai.eval.report import provider_label
    from ai.eval.run_assistant_eval import split_spec

    assert split_spec("openai") == ("openai", None)
    assert split_spec("nvidia:nvidia/nemotron-3.5-lightning-30b-a3b") == ("nvidia", "nvidia/nemotron-3.5-lightning-30b-a3b")
    assert provider_label("nvidia:nvidia/nemotron-3.5-lightning-30b-a3b") == "nemotron-3.5-lightning-30b-a3b"
    assert provider_label("nvidia") == "Nemotron"
