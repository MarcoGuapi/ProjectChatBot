import os
import json
import re
import streamlit as st
from appointment_tools import (
    execute_tool,
    match_selection,
    match_appointment_slot,
    find_city_in_text,
    find_specialty_in_text,
    find_hospital_in_text,
    listar_ciudades,
)

SESSIONS_FILE = "chat_sessions.json"
USERS_FILE = os.path.join(os.path.dirname(__file__), "data", "users.json")

FLOW_NEW = "new"
FLOW_AWAITING_CEDULA = "awaiting_cedula"
FLOW_VERIFIED = "verified"

SCHEDULING_CIUDAD = "scheduling_ciudad"
SCHEDULING_CENTRO = "scheduling_centro"
SCHEDULING_ESPECIALIDAD = "scheduling_especialidad"
SCHEDULING_DONE = "scheduling_done"

GREETING_MESSAGE = (
    "¡Hola! 👋 Soy **MediTurno**, tu asistente para agendar citas médicas.\n\n"
    "Con unos pocos datos te ayudo a encontrar el **mejor horario disponible** "
    "en nuestros centros médicos."
)

ASK_CEDULA_MESSAGE = (
    "Para comenzar, necesito identificarte. "
    "¿Podrías escribir tu **número de cédula**? (10 dígitos)"
)

CEDULA_NOT_FOUND_MESSAGE = (
    "No encontré esa cédula en el sistema. 😔\n\n"
    "Verifica que sean **10 dígitos** e inténtalo de nuevo."
)

CEDULA_REQUIRED_MESSAGE = (
    "Necesito tu **cédula de 10 dígitos** para continuar. "
    "Ejemplo: `1712345678`"
)

ALLOWED_EXAMPLE_QUESTIONS = [
    "Quiero agendar una cita",
    "Quiero saber mis citas médicas previas",
    "Hola, necesito una consulta",
    "¿Qué ciudades tienen disponibles?",
    "Busco cita de cardiología en Riobamba",
    "Agendar dermatología en Quito",
]

MY_APPOINTMENTS_PATTERNS = [
    r"\b(mis|mi)\s+citas?\b",
    r"\bcitas?\s+(previas|anteriores|pasadas|agendadas|m[eé]dicas)\b",
    r"\bhistorial\s+de\s+citas?\b",
    r"\bquiero\s+saber\s+(mis\s+)?citas?\b",
    r"\bver\s+(mis\s+)?citas?\b",
    r"\bconsultar\s+(mis\s+)?citas?\b",
    r"\bcitas?\s+que\s+tengo\b",
    r"\bultimas?\s+citas?\b",
]

THANKS_PATTERNS = [r"\bgracias\b", r"\bmuchas\s+gracias\b", r"\bperfecto\b", r"\bgenial\b", r"\bexcelente\b"]
GREETING_PATTERNS = [r"\bhola\b", r"\bbuen[oa]s\b", r"\bhey\b", r"\bsaludos\b"]

APPOINTMENT_KEYWORD_PATTERNS = [
    r"\bcita[s]?\b",
    r"\bagendar\b",
    r"\bagenda\b",
    r"\bconsulta[s]?\b",
    r"\bdoctor(es)?\b",
    r"\bm[eé]dico[s]?\b",
    r"\bespecialidad\b",
    r"\bcardiolog",
    r"\bdermatolog",
    r"\bpediatr",
    r"\btraumatolog",
    r"\bneurolog",
    r"\bdisponib",
    r"\bhorario[s]?\b",
    r"\bcentro[s]?\s+m[eé]dico",
    r"\bhospital(es)?\b",
    r"\bcl[ií]nica\b",
    r"\bciudad(es)?\b",
    r"\bquito\b",
    r"\bguayaquil\b",
    r"\bcuenca\b",
    r"\briobamba\b",
    r"\bma[nñ]ana\b",
    r"\bhoy\b",
    r"\b(lunes|martes|mi[eé]rcoles|jueves|viernes)\b",
    r"\bturno[s]?\b",
    r"\bprevias?\b",
    r"\banteriores?\b",
    r"\bhistorial\b",
]

SCHEDULING_KEYWORD_PATTERNS = [
    r"\bagendar\b",
    r"\bagenda\b",
    r"\bnueva\s+cita\b",
    r"\bquiero\s+una\s+cita\b",
    r"\breservar\b",
    r"\bprogramar\b",
]

CORRECT_CIUDAD_PATTERNS = [
    r"\b(cambiar|corregir|modificar|otra|nueva)\s+(la\s+)?ciudad\b",
    r"\bciudad\s+(incorrecta|equivocad|mal)\b",
    r"\bno\s+es\s+esa\s+ciudad\b",
    r"\bvolver\s+a\s+(la\s+)?ciudad\b",
    r"\belegir\s+otra\s+ciudad\b",
]

CORRECT_CENTRO_PATTERNS = [
    r"\b(cambiar|corregir|modificar|otro|nuevo)\s+(el\s+)?(centro|hospital|cl[ií]nica)\b",
    r"\b(centro|hospital)\s+(incorrecto|equivocad|mal)\b",
    r"\bno\s+es\s+(ese|este)\s+(centro|hospital)\b",
    r"\bvolver\s+a\s+(el\s+)?(centro|hospital)\b",
    r"\belegir\s+otro\s+(centro|hospital)\b",
]

CORRECT_ESPECIALIDAD_PATTERNS = [
    r"\b(cambiar|corregir|modificar|otra|nueva)\s+(la\s+)?especialidad\b",
    r"\bespecialidad\s+(incorrecta|equivocad|mal)\b",
    r"\bno\s+es\s+esa\s+especialidad\b",
    r"\bvolver\s+a\s+(la\s+)?especialidad\b",
    r"\belegir\s+otra\s+especialidad\b",
]

BACK_PATTERNS = [
    r"\b(atras|atr[aá]s|volver|regresar|anterior)\b",
    r"\bpaso\s+anterior\b",
]

RESTART_PATTERNS = [
    r"\b(reiniciar|empezar\s+de\s+nuevo|desde\s+cero|cancelar\s+cita)\b",
    r"\bnueva\s+cita\b",
]

HELP_PATTERNS = [
    r"\bayuda\b",
    r"\bqu[eé]\s+necesit",
    r"\bqu[eé]\s+datos",
    r"\bresumen\b",
    r"\bmi\s+progreso\b",
    r"\bc[oó]mo\s+funciona\b",
]

OUT_OF_SCOPE_MESSAGE = (
    "Entiendo tu consulta, pero por ahora solo puedo ayudarte con **citas médicas**. 🏥\n\n"
    "Si quieres, podemos agendar una consulta. Prueba escribiendo:\n\n"
    + "\n".join(f"- _{q}_" for q in ALLOWED_EXAMPLE_QUESTIONS[:4])
)

SYSTEM_INSTRUCTION = """Eres MediTurno, un asistente amable para agendar citas médicas en Ecuador.
Responde en español, con tono cercano y profesional. Usa las herramientas para datos reales.
Flujo: ciudad → centro médico → especialidad → disponibilidad."""


def is_allowed_query(text: str) -> bool:
    normalized = text.lower().strip()
    if not normalized:
        return False
    return any(
        re.search(pattern, normalized, re.IGNORECASE)
        for pattern in APPOINTMENT_KEYWORD_PATTERNS
    )


def wants_my_appointments(text: str) -> bool:
    return _matches_any(text, MY_APPOINTMENTS_PATTERNS)


def wants_scheduling(text: str) -> bool:
    if wants_my_appointments(text):
        return False
    normalized = text.lower().strip()
    if any(
        re.search(pattern, normalized, re.IGNORECASE)
        for pattern in SCHEDULING_KEYWORD_PATTERNS
    ):
        return True
    if find_city_in_text(text) and (
        find_specialty_in_text(text) or "cita" in normalized or "consulta" in normalized
    ):
        return True
    return False


def is_greeting(text: str) -> bool:
    return _matches_any(text, GREETING_PATTERNS)


def is_thanks(text: str) -> bool:
    return _matches_any(text, THANKS_PATTERNS)


def user_display_name(session: dict) -> str:
    user = session.get("verified_user")
    return user.get("nombre", "").split()[0] if user else ""


def _matches_any(text: str, patterns: list) -> bool:
    normalized = text.lower().strip()
    return any(re.search(p, normalized, re.IGNORECASE) for p in patterns)


def wants_help(text: str) -> bool:
    return _matches_any(text, HELP_PATTERNS)


def wants_restart(text: str) -> bool:
    return _matches_any(text, RESTART_PATTERNS)


def wants_back(text: str) -> bool:
    return _matches_any(text, BACK_PATTERNS)


def detect_correction_target(text: str) -> str | None:
    """Detecta si el usuario quiere corregir ciudad, centro o especialidad."""
    if _matches_any(text, CORRECT_CIUDAD_PATTERNS):
        return SCHEDULING_CIUDAD
    if _matches_any(text, CORRECT_CENTRO_PATTERNS):
        return SCHEDULING_CENTRO
    if _matches_any(text, CORRECT_ESPECIALIDAD_PATTERNS):
        return SCHEDULING_ESPECIALIDAD
    return None


def clear_scheduling_from(scheduling: dict, from_step: str):
    """Limpia campos desde el paso indicado hacia adelante."""
    if from_step == SCHEDULING_CIUDAD:
        scheduling["ciudad"] = None
        scheduling["centro_medico_id"] = None
        scheduling["centro_medico_nombre"] = None
        scheduling["especialidad_id"] = None
        scheduling["especialidad_nombre"] = None
    elif from_step == SCHEDULING_CENTRO:
        scheduling["centro_medico_id"] = None
        scheduling["centro_medico_nombre"] = None
        scheduling["especialidad_id"] = None
        scheduling["especialidad_nombre"] = None
    elif from_step == SCHEDULING_ESPECIALIDAD:
        scheduling["especialidad_id"] = None
        scheduling["especialidad_nombre"] = None


def scheduling_progress_summary(scheduling: dict, state: str = "") -> str:
    def line(label, value):
        icon = "✅" if value else "⬜"
        text = value if value else "_pendiente_"
        return f"{icon} **{label}:** {text}"

    disp_done = state == SCHEDULING_DONE and scheduling.get("especialidad_id")
    return "\n".join([
        line("Ciudad", scheduling.get("ciudad")),
        line("Centro médico", scheduling.get("centro_medico_nombre")),
        line("Especialidad", scheduling.get("especialidad_nombre")),
        line("Disponibilidad", "consultada" if disp_done else None),
    ])


def scheduling_help_footer(state: str, scheduling: dict) -> str:
    hints = ["💡 _Si algo no coincide, dime:_"]

    if state != SCHEDULING_CIUDAD and scheduling.get("ciudad"):
        hints.append('- _"cambiar ciudad"_')
    if state not in (SCHEDULING_CIUDAD, SCHEDULING_CENTRO) and scheduling.get("centro_medico_nombre"):
        hints.append('- _"cambiar centro"_')
    if state in (SCHEDULING_ESPECIALIDAD, SCHEDULING_DONE) and scheduling.get("especialidad_nombre"):
        hints.append('- _"cambiar especialidad"_')
    if state != SCHEDULING_CIUDAD:
        hints.append('- _"atrás"_ para el paso anterior')
    hints.append('- _"ayuda"_ si tienes dudas')

    return "\n\n" + " · ".join(hints[1:]) if len(hints) > 1 else ""


def current_step_label(state: str) -> str:
    labels = {
        SCHEDULING_CIUDAD: "Paso 1 de 4 · ¿En qué ciudad?",
        SCHEDULING_CENTRO: "Paso 2 de 4 · ¿Qué centro médico?",
        SCHEDULING_ESPECIALIDAD: "Paso 3 de 4 · ¿Qué especialidad?",
        SCHEDULING_DONE: "Paso 4 de 4 · Elige tu horario",
    }
    return labels.get(state, "Agendamiento de cita")


def default_session_metadata():
    return {
        "flow_state": FLOW_NEW,
        "greeted": False,
        "pending_question": None,
        "verified_user": None,
        "scheduling": {
            "ciudad": None,
            "centro_medico_id": None,
            "centro_medico_nombre": None,
            "especialidad_id": None,
            "especialidad_nombre": None,
            "last_options": [],
            "last_slots": [],
            "cita_confirmada": None,
        },
    }


def ensure_session_metadata(session):
    defaults = default_session_metadata()
    for key, value in defaults.items():
        if key == "scheduling":
            session.setdefault(key, {})
            for sk, sv in value.items():
                session[key].setdefault(sk, sv)
        else:
            session.setdefault(key, value)


def load_users():
    if not os.path.exists(USERS_FILE):
        return []
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        st.error(f"Error loading users: {e}")
        return []


def extract_cedula(text: str):
    match = re.search(r"\b\d{10}\b", text.strip())
    return match.group(0) if match else None


def find_user_by_cedula(cedula: str):
    for user in load_users():
        if user.get("cedula") == cedula:
            return user
    return None


def build_gemini_prompt(question: str, user: dict) -> str:
    scheduling = user.get("_scheduling_context", "")
    ctx = f"Paciente: {user['nombre']} (ciudad registrada: {user['ciudad']})"
    if scheduling:
        ctx += f"\nContexto de agendamiento: {scheduling}"
    return f"{ctx}\n\nPregunta: {question}"


def _wrap_step_message(
    body: str,
    state: str,
    scheduling: dict,
    intro: str = "",
) -> str:
    progress = scheduling_progress_summary(scheduling, state)
    step = current_step_label(state)
    header = f"**{step}**\n\n📋 **Resumen de tu cita:**\n{progress}\n\n"
    if intro:
        header += f"{intro}\n\n"
    return header + body + scheduling_help_footer(state, scheduling)


def format_ciudades_prompt(result: dict, scheduling: dict, intro: str = "") -> str:
    ciudades = result.get("ciudades", [])
    lines = [f"{i}. **{c}**" for i, c in enumerate(ciudades, 1)]
    body = (
        "¿En qué **ciudad** te gustaría tu cita?\n\n"
        + "\n".join(lines)
        + "\n\n✏️ Responde con el nombre o el número de la opción."
    )
    return _wrap_step_message(body, SCHEDULING_CIUDAD, scheduling, intro)


def format_centros_prompt(result: dict, scheduling: dict, intro: str = "") -> str:
    centros = result.get("centros_medicos", [])
    if not centros:
        body = (
            f"Por el momento no tenemos centros en **{result.get('ciudad', '')}**.\n\n"
            "¿Te parece si probamos con **otra ciudad**? Solo dime cuál prefieres."
        )
        return _wrap_step_message(body, SCHEDULING_CENTRO, scheduling, intro)

    lines = [
        f"{i}. **{c['nombre']}**\n   📍 {c['direccion']} · ☎️ {c['telefono']}"
        for i, c in enumerate(centros, 1)
    ]
    body = (
        f"Estos son los centros disponibles en **{result.get('ciudad')}**:\n\n"
        + "\n\n".join(lines)
        + "\n\n✏️ ¿Cuál prefieres? Escribe el nombre o el número."
    )
    return _wrap_step_message(body, SCHEDULING_CENTRO, scheduling, intro)


def format_especialidades_prompt(result: dict, scheduling: dict, intro: str = "") -> str:
    specs = result.get("especialidades", [])
    lines = [f"{i}. **{s['nombre']}**" for i, s in enumerate(specs, 1)]
    body = (
        f"¿Qué **especialidad** necesitas en **{result.get('centro_medico')}**?\n\n"
        + "\n".join(lines)
        + "\n\n✏️ Escribe el nombre o el número de la especialidad."
    )
    return _wrap_step_message(body, SCHEDULING_ESPECIALIDAD, scheduling, intro)


def format_disponibilidad_response(result: dict, scheduling: dict, intro: str = "") -> dict:
    """Prepara respuesta de disponibilidad con calendario (tipo availability)."""
    slots = result.get("disponibilidad", [])
    scheduling["last_slots"] = slots
    header = (
        f"🏥 **{result.get('centro_medico')}** · {result.get('ciudad')}\n"
        f"🩺 **{result.get('especialidad')}**\n\n"
    )
    if not slots:
        body = (
            header
            + "Lo siento, no hay horarios libres por ahora. 😔\n\n"
            "Podemos probar con **otra especialidad** u **otro centro**. ¿Qué prefieres?"
        )
        return {
            "type": "text",
            "content": _wrap_step_message(body, SCHEDULING_DONE, scheduling, intro),
        }

    body = (
        header
        + f"¡Buenas noticias! Hay **{result.get('total')}** horario(s) disponible(s). "
        "Revisa el **calendario** abajo (días en verde) y elige tu cita.\n\n"
        "✏️ Escribe el **número** del horario (ej: `1`) o la **fecha y hora**."
    )
    return {
        "type": "availability",
        "content": _wrap_step_message(body, SCHEDULING_DONE, scheduling, intro),
        "slots": slots,
    }


def format_confirmation(scheduling: dict, slot: dict, user_name: str) -> str:
    return (
        f"¡Listo, **{user_name}**! ✅ Tu cita quedó registrada:\n\n"
        f"🏥 **{scheduling['centro_medico_nombre']}** ({scheduling['ciudad']})\n"
        f"🩺 **{scheduling['especialidad_nombre']}**\n"
        f"👨‍⚕️ **{slot['doctor']}**\n"
        f"📅 **{slot['fecha']}** a las **{slot['hora']}**\n"
        f"🔖 Referencia: cita **#{slot['cita_id']}**\n\n"
        "Te recomendamos llegar **15 minutos antes**. "
        "Si necesitas otra cita, escribe **agendar otra cita**."
    )


def format_help_message(session: dict) -> str:
    scheduling = session["scheduling"]
    state = session["flow_state"]
    pending = {
        SCHEDULING_CIUDAD: "la **ciudad** donde quieres atenderte",
        SCHEDULING_CENTRO: "el **centro médico** de tu preferencia",
        SCHEDULING_ESPECIALIDAD: "la **especialidad** que necesitas",
        SCHEDULING_DONE: "el **horario** que más te convenga",
    }
    current = pending.get(state, "los datos de tu cita")
    name = user_display_name(session)
    saludo = f"¡Claro{', ' + name if name else ''}! " if name else "¡Claro! "
    return (
        saludo
        + "Te explico cómo vamos:\n\n"
        f"📋 **Tu avance:**\n{scheduling_progress_summary(scheduling, state)}\n\n"
        f"📍 **Ahora necesito:** {current}\n\n"
        "El proceso es sencillo:\n"
        "1️⃣ Ciudad → 2️⃣ Centro médico → 3️⃣ Especialidad → 4️⃣ Horario\n\n"
        "Puedes corregir cualquier paso cuando quieras. 😊"
        + scheduling_help_footer(state, scheduling)
    )


def format_invalid_selection(
    field_name: str,
    state: str,
    scheduling: dict,
    step_content: str,
) -> str:
    intro = (
        f"Hmm, no encontré esa **{field_name}** en la lista. 🤔\n\n"
        "No te preocupes, aquí están las opciones otra vez. "
        'Si te equivocaste antes, puedes decir **"cambiar ciudad"** o **"atrás"**.\n\n'
    )
    return _wrap_step_message(step_content, state, scheduling, intro)


def go_to_step(session: dict, target: str, intro: str = "") -> dict:
    scheduling = session["scheduling"]
    clear_scheduling_from(scheduling, target)
    session["flow_state"] = target

    if target == SCHEDULING_CIUDAD:
        result = execute_tool("listar_ciudades", {})
        scheduling["last_options"] = [
            {"id": c, "nombre": c} for c in result.get("ciudades", [])
        ]
        content = format_ciudades_prompt(result, scheduling, intro)
    elif target == SCHEDULING_CENTRO:
        result = execute_tool("listar_centros_medicos", {"ciudad": scheduling["ciudad"]})
        scheduling["last_options"] = result.get("centros_medicos", [])
        content = format_centros_prompt(result, scheduling, intro)
    elif target == SCHEDULING_ESPECIALIDAD:
        result = execute_tool(
            "listar_especialidades",
            {"centro_medico_id": scheduling["centro_medico_id"]},
        )
        scheduling["last_options"] = result.get("especialidades", [])
        content = format_especialidades_prompt(result, scheduling, intro)
    else:
        result = execute_tool(
            "buscar_disponibilidad",
            {
                "centro_medico_id": scheduling["centro_medico_id"],
                "especialidad_id": scheduling["especialidad_id"],
            },
        )
        return format_disponibilidad_response(result, scheduling, intro)

    return {"type": "text", "content": content}


def go_back_one_step(session: dict) -> dict:
    state = session["flow_state"]
    intro = "Sin problema, retrocedemos un paso. 👍\n\n"

    if state == SCHEDULING_CENTRO:
        return go_to_step(session, SCHEDULING_CIUDAD, intro)
    if state == SCHEDULING_ESPECIALIDAD:
        return go_to_step(session, SCHEDULING_CENTRO, intro)
    if state == SCHEDULING_DONE:
        return go_to_step(session, SCHEDULING_ESPECIALIDAD, intro)

    return go_to_step(session, SCHEDULING_CIUDAD, "Estamos en el primer paso.\n\n")


def retry_current_step(session: dict) -> dict:
    state = session["flow_state"]
    scheduling = session["scheduling"]

    if state == SCHEDULING_CIUDAD:
        result = execute_tool("listar_ciudades", {})
        scheduling["last_options"] = [
            {"id": c, "nombre": c} for c in result.get("ciudades", [])
        ]
        lines = [f"{i}. **{c}**" for i, c in enumerate(result.get("ciudades", []), 1)]
        step_body = "Ciudades disponibles:\n\n" + "\n".join(lines)
        return {"type": "text", "content": format_invalid_selection("ciudad", state, scheduling, step_body)}

    if state == SCHEDULING_CENTRO:
        result = execute_tool("listar_centros_medicos", {"ciudad": scheduling["ciudad"]})
        scheduling["last_options"] = result.get("centros_medicos", [])
        lines = [f"{i}. **{c['nombre']}**" for i, c in enumerate(result.get("centros_medicos", []), 1)]
        step_body = "Centros disponibles:\n\n" + "\n".join(lines)
        return {"type": "text", "content": format_invalid_selection("centro médico", state, scheduling, step_body)}

    if state == SCHEDULING_ESPECIALIDAD:
        result = execute_tool(
            "listar_especialidades",
            {"centro_medico_id": scheduling["centro_medico_id"]},
        )
        scheduling["last_options"] = result.get("especialidades", [])
        lines = [f"{i}. **{s['nombre']}**" for i, s in enumerate(result.get("especialidades", []), 1)]
        step_body = "Especialidades disponibles:\n\n" + "\n".join(lines)
        return {"type": "text", "content": format_invalid_selection("especialidad", state, scheduling, step_body)}

    return go_to_step(session, SCHEDULING_DONE, "")


def start_scheduling_flow(session: dict, intro: str = "") -> dict:
    scheduling = session["scheduling"]
    clear_scheduling_from(scheduling, SCHEDULING_CIUDAD)
    scheduling["last_slots"] = []
    scheduling["cita_confirmada"] = None

    name = user_display_name(session)
    user = session.get("verified_user")
    if not intro:
        saludo = f"¡Perfecto, {name}! " if name else "¡Perfecto! "
        intro = (
            saludo
            + "Vamos a encontrar la mejor cita para ti. "
            "Solo necesito **4 cosas**: ciudad, centro, especialidad y horario.\n\n"
        )
        if user and user.get("ciudad"):
            ciudades = listar_ciudades().get("ciudades", [])
            if user["ciudad"] in ciudades:
                intro += (
                    f"💡 Veo que tu ciudad registrada es **{user['ciudad']}**. "
                    f"Puedes elegirla o escribir otra.\n\n"
                )
    return go_to_step(session, SCHEDULING_CIUDAD, intro)


def handle_scheduling_navigation(prompt: str, session: dict) -> dict | None:
    """Maneja ayuda, reinicio, atrás y correcciones. Retorna None si no aplica."""
    if wants_help(prompt):
        return {"type": "text", "content": format_help_message(session)}

    if wants_restart(prompt):
        return start_scheduling_flow(session, "Empecemos de nuevo, sin problema. 😊\n\n")

    if wants_back(prompt):
        return go_back_one_step(session)

    correction = detect_correction_target(prompt)
    if correction:
        intros = {
            SCHEDULING_CIUDAD: "Claro, elijamos otra **ciudad**:\n\n",
            SCHEDULING_CENTRO: "De acuerdo, probemos con otro **centro médico**:\n\n",
            SCHEDULING_ESPECIALIDAD: "Perfecto, veamos otra **especialidad**:\n\n",
        }
        scheduling = session["scheduling"]
        if correction == SCHEDULING_CENTRO and not scheduling.get("ciudad"):
            return go_to_step(session, SCHEDULING_CIUDAD, "Primero necesito la **ciudad**:\n\n")
        if correction == SCHEDULING_ESPECIALIDAD and not scheduling.get("centro_medico_id"):
            if not scheduling.get("ciudad"):
                return go_to_step(session, SCHEDULING_CIUDAD, "Primero necesito la **ciudad**:\n\n")
            return go_to_step(session, SCHEDULING_CENTRO, "Primero elige el **centro médico**:\n\n")
        return go_to_step(session, correction, intros[correction])

    return None


def _advance_after_city(session: dict, ciudad: str) -> dict:
    scheduling = session["scheduling"]
    scheduling["ciudad"] = ciudad
    clear_scheduling_from(scheduling, SCHEDULING_CENTRO)
    result = execute_tool("listar_centros_medicos", {"ciudad": ciudad})
    scheduling["last_options"] = result.get("centros_medicos", [])
    session["flow_state"] = SCHEDULING_CENTRO

    intro = f"¡Excelente elección! **{ciudad}** quedó registrada. 🌆\n\n"
    return {"type": "text", "content": format_centros_prompt(result, scheduling, intro)}


def _advance_after_centro(session: dict, selected: dict) -> dict:
    scheduling = session["scheduling"]
    scheduling["centro_medico_id"] = selected["id"]
    scheduling["centro_medico_nombre"] = selected["nombre"]
    clear_scheduling_from(scheduling, SCHEDULING_ESPECIALIDAD)
    result = execute_tool("listar_especialidades", {"centro_medico_id": selected["id"]})
    scheduling["last_options"] = result.get("especialidades", [])
    session["flow_state"] = SCHEDULING_ESPECIALIDAD
    intro = f"**{selected['nombre']}** — ¡muy bien! 👍\n\n"
    return {"type": "text", "content": format_especialidades_prompt(result, scheduling, intro)}


def _advance_after_especialidad(session: dict, selected: dict) -> dict:
    scheduling = session["scheduling"]
    scheduling["especialidad_id"] = selected["id"]
    scheduling["especialidad_nombre"] = selected["nombre"]
    result = execute_tool(
        "buscar_disponibilidad",
        {
            "centro_medico_id": scheduling["centro_medico_id"],
            "especialidad_id": selected["id"],
        },
    )
    session["flow_state"] = SCHEDULING_DONE
    intro = f"**{selected['nombre']}** — déjame buscar horarios libres... 🔍\n\n"
    return format_disponibilidad_response(result, scheduling, intro)


def handle_scheduling_message(prompt: str, session: dict) -> dict:
    scheduling = session["scheduling"]
    state = session["flow_state"]

    if is_thanks(prompt):
        name = user_display_name(session)
        return {
            "type": "text",
            "content": (
                f"¡Con gusto{', ' + name if name else ''}! 😊 "
                "Sigo aquí si necesitas algo más con tu cita."
            ),
        }

    if wants_my_appointments(prompt):
        return respond_my_appointments(session)

    nav = handle_scheduling_navigation(prompt, session)
    if nav:
        return nav

    if state == SCHEDULING_CIUDAD:
        selected = match_selection(prompt, scheduling["last_options"])
        if not selected:
            hinted = find_city_in_text(prompt)
            if hinted:
                selected = {"nombre": hinted, "id": hinted}
            else:
                return retry_current_step(session)
        return _advance_after_city(session, selected["nombre"])

    if state == SCHEDULING_CENTRO:
        selected = match_selection(prompt, scheduling["last_options"])
        if not selected:
            hinted = find_hospital_in_text(prompt, scheduling.get("ciudad"))
            if hinted:
                selected = hinted
            else:
                return retry_current_step(session)
        return _advance_after_centro(session, selected)

    if state == SCHEDULING_ESPECIALIDAD:
        selected = match_selection(prompt, scheduling["last_options"])
        if not selected:
            hinted = find_specialty_in_text(prompt)
            if hinted and any(o["id"] == hinted["id"] for o in scheduling["last_options"]):
                selected = hinted
            else:
                return retry_current_step(session)
        return _advance_after_especialidad(session, selected)

    if state == SCHEDULING_DONE:
        if wants_scheduling(prompt):
            return start_scheduling_flow(session, "¡Agendemos otra cita! 🗓️\n\n")

        slot = match_appointment_slot(prompt, scheduling.get("last_slots", []))
        if slot:
            scheduling["cita_confirmada"] = slot
            name = user_display_name(session) or "paciente"
            return {
                "type": "text",
                "content": format_confirmation(scheduling, slot, name),
            }
        return {
            "type": "text",
            "content": (
                "No identifiqué ese horario. 🤔\n\n"
                "Por favor elige un **número** de la lista (1, 2, 3...) "
                "o escribe la **fecha y hora** exactas.\n\n"
                "También puedes decir **cambiar especialidad** o **reiniciar**."
            ),
        }

    return start_scheduling_flow(session)


def answer_informative_query(prompt: str, session: dict) -> dict | None:
    """Responde consultas informativas usando datos mock, sin Gemini."""
    norm = prompt.lower()
    user = session.get("verified_user", {})
    name = user.get("nombre", "").split()[0] if user else ""

    if re.search(r"\bciudades?\b", norm):
        result = execute_tool("listar_ciudades", {})
        ciudades = ", ".join(f"**{c}**" for c in result.get("ciudades", []))
        return {
            "type": "text",
            "content": (
                f"{f'¡Hola {name}! ' if name else ''}"
                f"Tenemos centros médicos en: {ciudades}.\n\n"
                "¿Te ayudo a **agendar una cita**? Solo dime y comenzamos. 😊"
            ),
        }

    ciudad = find_city_in_text(prompt)
    if ciudad and re.search(r"\b(centros?|hospitales?|cl[ií]nicas?)\b", norm):
        result = execute_tool("listar_centros_medicos", {"ciudad": ciudad})
        centros = result.get("centros_medicos", [])
        if not centros:
            return {
                "type": "text",
                "content": f"No hay centros registrados en **{ciudad}** por ahora.",
            }
        lines = "\n".join(f"- **{c['nombre']}**" for c in centros)
        return {
            "type": "text",
            "content": (
                f"En **{ciudad}** tenemos:\n{lines}\n\n"
                "¿Quieres agendar en alguno? Escribe **quiero agendar una cita**."
            ),
        }

    return None


def _estado_emoji(estado: str) -> str:
    return {"completada": "✅", "cancelada": "❌", "programada": "🗓️"}.get(estado, "📋")


def format_my_appointments_message(user: dict, session: dict | None = None) -> str:
    """Formatea el historial de citas del paciente de forma amigable."""
    cedula = user.get("cedula", "")
    nombre = user.get("nombre", "").split()[0]
    result = execute_tool("listar_citas_paciente", {"cedula": cedula})
    citas = list(result.get("citas", []))

    sched = (session or {}).get("scheduling", {})
    confirmada = sched.get("cita_confirmada")
    if confirmada and sched.get("centro_medico_nombre"):
        ya_esta = any(c.get("cita_id") == confirmada.get("cita_id") for c in citas)
        if not ya_esta:
            citas.insert(0, {
                "cita_id": confirmada.get("cita_id"),
                "fecha": confirmada.get("fecha"),
                "hora": confirmada.get("hora"),
                "estado": "programada",
                "doctor": confirmada.get("doctor"),
                "especialidad": sched.get("especialidad_nombre"),
                "centro_medico": sched.get("centro_medico_nombre"),
                "ciudad": sched.get("ciudad"),
            })

    if not citas:
        return (
            f"**{nombre}**, revisé tu historial y por ahora **no tienes citas registradas**. 📋\n\n"
            "¿Te gustaría **agendar una nueva**? Solo dime **quiero agendar una cita**."
        )

    lines = []
    for i, c in enumerate(citas, 1):
        estado = c.get("estado", "completada")
        lines.append(
            f"{i}. {_estado_emoji(estado)} **{c.get('fecha')}** {c.get('hora')}\n"
            f"   🩺 {c.get('especialidad')} · 👨‍⚕️ {c.get('doctor')}\n"
            f"   🏥 {c.get('centro_medico')} ({c.get('ciudad')}) · _{estado.capitalize()}_"
        )

    return (
        f"**{nombre}**, aquí está tu **historial de citas médicas** "
        f"({len(citas)} registro{'s' if len(citas) != 1 else ''}):\n\n"
        + "\n\n".join(lines)
        + "\n\n¿Deseas **agendar una nueva cita**? Escríbeme cuando quieras. 😊"
    )


def respond_my_appointments(session: dict) -> dict:
    user = session.get("verified_user")
    if not user:
        return {"type": "text", "content": ASK_CEDULA_MESSAGE}
    return {
        "type": "text",
        "content": format_my_appointments_message(user, session),
    }


def welcome_verified_message(user: dict) -> str:
    nombre = user.get("nombre", "").split()[0]
    ciudad = user.get("ciudad", "")
    return (
        f"¡Hola **{nombre}**! 😊 Me alegra verte de nuevo.\n\n"
        f"Estoy listo para ayudarte a agendar tu cita médica"
        f"{f' en **{ciudad}**' if ciudad else ''}.\n\n"
        "Puedo ayudarte con:\n"
        "- **Agendar una cita** — escribe _quiero agendar una cita_\n"
        "- **Ver tus citas previas** — escribe _mis citas médicas previas_"
    )


def handle_user_message(prompt: str, session: dict):
    ensure_session_metadata(session)
    state = session["flow_state"]

    if is_thanks(prompt):
        return {
            "type": "text",
            "content": "¡De nada! Estoy aquí para lo que necesites. 🙌",
        }

    if state == FLOW_AWAITING_CEDULA:
        cedula = extract_cedula(prompt)
        if not cedula:
            if is_greeting(prompt):
                return {
                    "type": "text",
                    "content": f"{GREETING_MESSAGE}\n\n{ASK_CEDULA_MESSAGE}",
                }
            return {"type": "text", "content": CEDULA_REQUIRED_MESSAGE}

        user = find_user_by_cedula(cedula)
        if not user:
            return {"type": "text", "content": CEDULA_NOT_FOUND_MESSAGE}

        session["flow_state"] = FLOW_VERIFIED
        session["verified_user"] = user
        question = session.get("pending_question") or prompt
        session["pending_question"] = None

        if wants_my_appointments(question):
            return respond_my_appointments(session)

        if wants_scheduling(question):
            return start_scheduling_flow(session)

        return {"type": "text", "content": welcome_verified_message(user)}

    if state in (SCHEDULING_CIUDAD, SCHEDULING_CENTRO, SCHEDULING_ESPECIALIDAD, SCHEDULING_DONE):
        return handle_scheduling_message(prompt, session)

    if state == FLOW_VERIFIED:
        if is_greeting(prompt):
            return {"type": "text", "content": welcome_verified_message(session["verified_user"])}

        if wants_my_appointments(prompt):
            return respond_my_appointments(session)

        if wants_scheduling(prompt):
            return start_scheduling_flow(session)

        info = answer_informative_query(prompt, session)
        if info:
            return info

        if is_allowed_query(prompt):
            return {
                "type": "text",
                "content": (
                    f"Entiendo tu consulta, **{user_display_name(session) or 'paciente'}**. "
                    "Para darte horarios exactos, lo mejor es iniciar el agendamiento.\n\n"
                    "¿Comenzamos? Escribe **quiero agendar una cita**."
                ),
            }

        return {"type": "text", "content": OUT_OF_SCOPE_MESSAGE}

    if (
        is_greeting(prompt)
        or is_allowed_query(prompt)
        or wants_scheduling(prompt)
        or wants_my_appointments(prompt)
    ):
        session["flow_state"] = FLOW_AWAITING_CEDULA
        needs_pending = (
            wants_scheduling(prompt)
            or wants_my_appointments(prompt)
            or is_allowed_query(prompt)
        )
        session["pending_question"] = prompt if needs_pending else None
        session["greeted"] = True
        intro = GREETING_MESSAGE + "\n\n" + ASK_CEDULA_MESSAGE
        if wants_my_appointments(prompt):
            intro += (
                "\n\n📋 Cuando ingreses tu cédula, te mostraré tu **historial de citas**."
            )
        return {"type": "text", "content": intro}

    if not session["greeted"]:
        session["greeted"] = True
        return {"type": "text", "content": f"{GREETING_MESSAGE}\n\n{OUT_OF_SCOPE_MESSAGE}"}

    return {"type": "text", "content": OUT_OF_SCOPE_MESSAGE}


def load_sessions():
    if os.path.exists(SESSIONS_FILE):
        try:
            with open(SESSIONS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            st.error(f"Error loading history: {e}")
    return {}


def save_sessions(sessions):
    try:
        with open(SESSIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(sessions, f, ensure_ascii=False, indent=4)
    except Exception as e:
        st.error(f"Error saving history: {e}")
