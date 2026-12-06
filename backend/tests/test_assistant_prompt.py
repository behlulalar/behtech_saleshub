"""Asistan talimatı: kullanıcıya teknik alan adı gösterilmemeli, cevap doğal Türkçe olmalı."""

from ai.capabilities.chat_tools import SYSTEM_TOOLS


def test_prompt_forbids_raw_field_names_and_asks_for_natural_turkish():
    for needle in ("sales_amount", "lead_id", "ASLA yazma", "₺12.500", "doğal, akıcı Türkçe"):
        assert needle.lower() in SYSTEM_TOOLS.lower()


def test_prompt_keeps_the_factuality_rules():
    assert "Gerçeklik (FACTUALITY)" in SYSTEM_TOOLS and "Uydurma" in SYSTEM_TOOLS


def test_prompt_warns_that_a_limited_list_is_not_a_total():
    assert "toplam gibi sunma" in SYSTEM_TOOLS


def test_prompt_forbids_markdown_marks_in_chat_answers():
    assert "Markdown KULLANMA" in SYSTEM_TOOLS and "düz metin" in SYSTEM_TOOLS
