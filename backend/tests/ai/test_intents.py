import pytest

from app.services.ai.intents import (
    MEDICAL_REFERRAL,
    SUPPORT_CHANNELS,
    is_angry,
    is_medical_question,
    is_order_status_question,
    medical_referral_message,
    order_handover_message,
)


@pytest.mark.parametrize(
    "text",
    [
        "My order hasn't arrived yet. Where is it?",
        "where is my order??",
        "Where's my parcel",
        "I never got my coffee, refund please",
        "order kab aayega?",
        "mera order nahi aaya",
        "abhi tak order nahi aaya",
        "Can you track my order DB10231?",
        "What is the status of DB10231",
        "This is ridiculous!! I paid a week ago and still no coffee.",
    ],
)
def test_order_status_detected(text: str) -> None:
    assert is_order_status_question(text)


@pytest.mark.parametrize(
    "text",
    [
        "How long does delivery take after I place an order?",
        "Can I cancel my order?",
        "My cold brew bottle arrived leaking. Can I get a refund?",
        "How do I make cold brew at home?",
        "What are the shipping charges?",
    ],
)
def test_non_status_questions_not_detected(text: str) -> None:
    assert not is_order_status_question(text)


@pytest.mark.parametrize(
    "text",
    [
        "Is it okay to drink cold brew during pregnancy?",
        "I have a heart condition",
        "I take blood pressure medication",
        "Can I have coffee with my BP tablets?",
        "Is coffee bad for my liver?",
        "dil ki dawai leta hoon",
        "I'm expecting a baby",
        "I'm a nursing mother",
    ],
)
def test_medical_detected(text: str) -> None:
    assert is_medical_question(text)


@pytest.mark.parametrize(
    "text",
    [
        "How long does delivery take?",
        "Deliver to Delhi?",
        "What is a heartfelt gift?",
        "tablespoon of coffee",
    ],
)
def test_medical_false_positives_avoided(text: str) -> None:
    # "delivery" used to match a bare "liver" pattern.
    assert not is_medical_question(text)


@pytest.mark.parametrize(
    ("text", "angry"),
    [
        ("This is ridiculous!! Worst service ever", True),
        ("WHERE IS MY ORDER I PAID ALREADY", True),
        ("bakwas service", True),
        ("Who won the IPL this year?", False),
        ("Do you accept UPI or COD?", False),
        ("How do I make cold brew?", False),
    ],
)
def test_anger_detection(text: str, angry: bool) -> None:
    assert is_angry(text) is angry


def test_handover_message_asks_for_order_number() -> None:
    msg = order_handover_message("where is my order")
    assert "order number" in msg and "support team" in msg


def test_handover_message_uses_order_id_when_given() -> None:
    assert "DB10231" in order_handover_message("where is my order db10231")


def test_handover_message_apologises_to_angry_customer() -> None:
    message = order_handover_message("Worst service!! where is my order")
    assert message.startswith("I completely understand how frustrating")
    assert message.count("sorry") == 1


@pytest.mark.parametrize(
    "text", ["where is my order", "where is my order DB10231", "Worst!! where is my order"]
)
def test_handover_never_claims_a_ticket_was_created(text: str) -> None:
    message = order_handover_message(text).lower()
    assert "ticket" not in message and "raised" not in message and "created" not in message
    assert SUPPORT_CHANNELS.lower() in message


def test_medical_referral_adds_order_step_only_for_order_questions() -> None:
    assert medical_referral_message("Is cold brew safe in pregnancy?") == MEDICAL_REFERRAL
    mixed = medical_referral_message("I'm pregnant and where is my order DB10231?")
    assert mixed.startswith(MEDICAL_REFERRAL) and "DB10231" in mixed
