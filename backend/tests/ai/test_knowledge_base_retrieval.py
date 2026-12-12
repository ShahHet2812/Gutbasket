import json
from pathlib import Path

import pytest

from app.core.config import REPO_ROOT
from app.services.ai.bm25 import BM25Index
from app.services.ai.knowledge_base import KnowledgeBaseError, load_knowledge_base
from app.services.ai.retriever import Retriever
from app.services.ai.text import stem, tokenize

KB = REPO_ROOT / "kb"

ORIGINAL_TEXT = {
    "kb-001": "Keep Daily Brew cold brew refrigerated at 2–6°C. Once opened, finish within 7 days. Store coffee beans in an airtight container away from sunlight; use within 4 weeks of opening.",
    "kb-002": "For cold brew at home, mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain.",
    "kb-003": "Daily Brew products are food, not medicine. For pregnancy, heart conditions, or medication questions, advise the customer to consult their doctor. Never give medical advice.",
    "kb-004": "Orders ship in 1–2 business days. Delivery takes 3–7 business days depending on pin code. For order status, ask for the order number and hand over to the support team.",
    "kb-005": "One 200 ml bottle of Daily Brew cold brew has about 150 mg caffeine. One cup of our instant coffee has about 60 mg.",
}  # fmt: skip


@pytest.fixture(scope="module")
def retriever() -> Retriever:
    return Retriever(load_knowledge_base(KB))


def test_kb_loads_with_required_fields() -> None:
    entries = load_knowledge_base(KB)
    assert all(e.id and e.topic and e.title and e.text and e.keywords for e in entries)
    assert len({e.id for e in entries}) == len(entries)


def test_original_entries_preserved_verbatim() -> None:
    entries = {e.id: e for e in load_knowledge_base(KB)}
    for kb_id, text in ORIGINAL_TEXT.items():
        assert entries[kb_id].text == text


def test_added_entries_within_brief_range() -> None:
    # The brief asks for the 5 originals plus 10–15 of our own.
    entries = load_knowledge_base(KB)
    added = [e for e in entries if e.id not in ORIGINAL_TEXT]
    assert set(ORIGINAL_TEXT) <= {e.id for e in entries}
    assert 10 <= len(added) <= 15


def test_retired_entries_are_not_in_the_active_corpus() -> None:
    # baseline.py globs every file in kb/, so extra fixtures must live elsewhere.
    retired = REPO_ROOT / "backend" / "tests" / "fixtures" / "kb_retired"
    active_ids = {e.id for e in load_knowledge_base(KB)}
    assert all(json.loads(p.read_text())["id"] not in active_ids for p in retired.glob("*.json"))
    files = sorted(KB.iterdir())
    assert len(files) == 20
    assert all(json.loads(p.read_text())["id"] == p.stem for p in files)


def test_kb_covers_required_topics() -> None:
    topics = {e.topic for e in load_knowledge_base(KB)}
    # brief: brewing, storage, caffeine, products, offers and orders
    for topic in ("brewing", "storage", "caffeine", "products", "discounts", "orders",
                  "returns", "refunds", "shipping", "delivery", "payment", "cancellations",
                  "ingredients", "shelf-life", "support"):  # fmt: skip
        assert topic in topics


def test_kb_facts_agree_with_the_order_data() -> None:
    from scripts.generate_data import FREE_SHIPPING_THRESHOLD, PRODUCTS, SHIPPING_FEE

    entries = {e.id: e.text for e in load_knowledge_base(KB)}
    for price in PRODUCTS.values():
        assert f"₹{price}" in entries["kb-012"]
    assert f"₹{FREE_SHIPPING_THRESHOLD}" in entries["kb-008"]
    assert f"₹{SHIPPING_FEE}" in entries["kb-008"]
    assert "FIRSTBREW" in entries["kb-011"] and "10%" in entries["kb-011"]
    assert "cannot be combined" in entries["kb-011"]


def test_kb_entries_have_no_blank_or_duplicate_text() -> None:
    entries = load_knowledge_base(KB)
    assert len({e.text for e in entries}) == len(entries)
    assert all(e.text.strip() == e.text and len(e.text) > 40 for e in entries)
    assert all(all(k.strip() for k in e.keywords) for e in entries)


def test_kb_rejects_missing_fields(tmp_path: Path) -> None:
    (tmp_path / "kb-1.json").write_text(json.dumps({"id": "kb-1", "topic": "x"}))
    with pytest.raises(KnowledgeBaseError, match="missing fields"):
        load_knowledge_base(tmp_path)


def test_kb_rejects_empty_dir(tmp_path: Path) -> None:
    with pytest.raises(KnowledgeBaseError):
        load_knowledge_base(tmp_path)


def test_stemmer_matches_inflections() -> None:
    assert stem("opened") == stem("opening") == stem("open")
    assert stem("shipping") == stem("shipped") == stem("ship")
    assert stem("process") == "process"


def test_tokenizer_drops_stopwords_and_single_letters() -> None:
    assert tokenize("What's the weather?") == ["weather"]


def test_tokenizer_expands_hinglish() -> None:
    assert set(tokenize("kitne din chalega")) >= {stem("days"), stem("last")}


def test_bm25_ranks_matching_doc_first() -> None:
    index = BM25Index([["cold", "brew", "recip"], ["refund", "polic"], ["cold", "storag"]])
    scores = index.score(["refund"])
    assert scores[1] > 0 and scores[0] == 0 and scores[2] == 0


@pytest.mark.parametrize(
    ("question", "expected_top"),
    [
        ("How do I make cold brew at home?", "kb-002"),
        ("How much caffeine is in one bottle?", "kb-005"),
        ("How do I store coffee beans after opening?", "kb-001"),
        ("My bottle arrived leaking, can I return it?", "kb-006"),
        ("What payment methods do you accept?", "kb-010"),
        ("Is there a coupon code for first order?", "kb-011"),
        ("How to brew with a french press?", "kb-015"),
        ("Can I cancel my order before it ships?", "kb-009"),
    ],
)
def test_relevant_entry_ranks_first(retriever: Retriever, question: str, expected_top: str) -> None:
    result = retriever.retrieve(question)
    assert result.confident
    assert result.entries[0].entry.id == expected_top


def test_relevant_ranks_above_irrelevant(retriever: Retriever) -> None:
    ids = [se.entry.id for se in retriever.retrieve("refund for damaged bottle").entries]
    assert "kb-002" not in ids  # brewing recipe is irrelevant
    assert {"kb-006", "kb-007"} & set(ids)


@pytest.mark.parametrize(
    "question",
    ["How do I make cold brew at home?", "cold brew kitne din chalega fridge mein?",
     "What payment methods do you accept?", "Can I get a refund?"],
)  # fmt: skip
def test_only_two_or_three_entries_returned(retriever: Retriever, question: str) -> None:
    assert 1 <= len(retriever.retrieve(question).entries) <= 3


def test_hinglish_shelf_life_retrieves_storage(retriever: Retriever) -> None:
    ids = [
        se.entry.id for se in retriever.retrieve("cold brew kitne din chalega fridge mein?").entries
    ]
    assert "kb-001" in ids


def test_hinglish_brewing_retrieves_recipe(retriever: Retriever) -> None:
    result = retriever.retrieve("ghar pe cold brew kaise banaye?")
    assert result.entries[0].entry.id == "kb-002"


@pytest.mark.parametrize(
    "question",
    ["Who won the IPL this year?", "what's the weather in Mumbai",
     "Do you have a physical cafe in Ahmedabad?", "Is your packaging recyclable?"],
)  # fmt: skip
def test_off_topic_is_not_confident(retriever: Retriever, question: str) -> None:
    assert retriever.retrieve(question).confident is False


# Paraphrases that are deliberately NOT in eval/questions.txt, so routing is not tuned to it.
@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What ratio of coffee to water should I use for cold brew?", "kb-002"),
        ("how many days is an opened bottle good for", "kb-001"),
        ("beans kaise store karein?", "kb-001"),
        ("Is there any discount for new customers?", "kb-011"),
        ("Do you sell decaf?", "kb-012"),
        ("What is the delivery charge on small orders?", "kb-008"),
        ("Do you take cash on delivery?", "kb-010"),
        ("refund kitne din mein aayega?", "kb-007"),
    ],
)
def test_paraphrases_retrieve_the_right_entry(
    retriever: Retriever, question: str, expected: str
) -> None:
    result = retriever.retrieve(question)
    assert result.confident, question
    assert expected in [se.entry.id for se in result.entries], question


def test_forced_entry_is_included_first(retriever: Retriever) -> None:
    result = retriever.retrieve("how long does delivery take", force_ids=("kb-003",))
    assert result.entries[0].entry.id == "kb-003"
    assert len(result.entries) <= 3
