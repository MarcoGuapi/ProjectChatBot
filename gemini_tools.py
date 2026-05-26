"""Integración de Gemini con function calling simulado (datos locales)."""
import json
import google.generativeai as genai
from appointment_tools import TOOL_DECLARATIONS, execute_tool
from utils import SYSTEM_INSTRUCTION


def _function_declarations():
    return [{"function_declarations": TOOL_DECLARATIONS}]


def get_tool_model():
    return genai.GenerativeModel(
        "gemini-2.0-flash",
        system_instruction=SYSTEM_INSTRUCTION,
        tools=_function_declarations(),
    )


def _extract_function_calls(response):
    calls = []
    if not response.candidates:
        return calls
    for part in response.candidates[0].content.parts:
        if hasattr(part, "function_call") and part.function_call:
            fc = part.function_call
            args = dict(fc.args) if fc.args else {}
            calls.append((fc.name, args))
    return calls


def _send_function_results(chat, calls_results):
    parts = []
    for name, args, result in calls_results:
        parts.append(
            genai.protos.Part(
                function_response=genai.protos.FunctionResponse(
                    name=name,
                    response={"result": result},
                )
            )
        )
    return chat.send_message(genai.protos.Content(parts=parts))


def run_chat_with_tools(messages: list, user_prompt: str, max_rounds: int = 5) -> str:
    """
    Ejecuta el chat con herramientas: Gemini puede invocar funciones locales
    que leen data/ (sin APIs externas de agendamiento).
    """
    model = get_tool_model()
    history = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "model"
        history.append({"role": role, "parts": [msg["content"]]})

    chat = model.start_chat(history=history)
    response = chat.send_message(user_prompt)

    for _ in range(max_rounds):
        calls = _extract_function_calls(response)
        if not calls:
            break

        results = []
        for name, args in calls:
            tool_result = execute_tool(name, args)
            results.append((name, args, tool_result))

        response = _send_function_results(chat, results)

    try:
        return response.text or "No pude generar una respuesta."
    except ValueError:
        return "No pude generar una respuesta. Intenta reformular tu pregunta."
