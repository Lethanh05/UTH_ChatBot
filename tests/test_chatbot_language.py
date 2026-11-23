from server.routes.conversations import ConversationBody
from server.routes.messages import MessageBody
from server.services import chatbot, portal_client


def test_language_fields_keep_vietnamese_defaults_for_existing_clients():
    assert MessageBody(text="hello").language == "vi"
    assert ConversationBody().language == "vi"


def test_english_profile_schedule_and_general_answer(monkeypatch):
    student = {
        "mssv": "test-student",
        "display_name": "Test Student",
        "faculty": "Information Technology",
        "portal_verified": 1,
        "decryptedPassword": "test-password",
    }

    profile = chatbot.generate_bot_response("Who am I?", student, "en")
    assert "You are Test Student" in profile["text"]

    calls = []

    def empty_schedule(request, date, scope):
        calls.append((request.username, date, scope))
        return {"date": "22/10/2026", "schedule": []}

    monkeypatch.setattr(portal_client, "get_schedule", empty_schedule)
    schedule = chatbot.generate_bot_response("My schedule this week", student, "en")
    assert "no classes" in schedule["text"]
    assert calls[0][0] == "test-student" and calls[0][2] == "week"

    prompts = []

    def answer_in_english(prompt):
        prompts.append(prompt)
        return "UTH student services can help with academic questions."

    monkeypatch.setattr(chatbot, "generate_with_gemini_fallback", answer_in_english)
    answer = chatbot.generate_bot_response("Tell me about student services", student, "en")
    assert answer["text"].startswith("UTH student services")
    assert "Reply in English" in prompts[0]
    assert "Student question: Tell me about student services" in prompts[0]
