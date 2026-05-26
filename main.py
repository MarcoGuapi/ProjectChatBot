from dotenv import load_dotenv
import os
import json
import uuid
from datetime import datetime
import google.generativeai as genai
import streamlit as st
from utils import (
    load_sessions,
    save_sessions,
    handle_user_message,
    build_gemini_prompt,
    SYSTEM_INSTRUCTION,
    ALLOWED_EXAMPLE_QUESTIONS,
    default_session_metadata,
    ensure_session_metadata,
    SCHEDULING_CIUDAD,
    SCHEDULING_CENTRO,
    SCHEDULING_ESPECIALIDAD,
    SCHEDULING_DONE,
    FLOW_AWAITING_CEDULA,
)
from calendar_ui import render_availability_calendar

load_dotenv()

google_api_key = os.getenv("google_api_key")
genai.configure(api_key=google_api_key)

st.set_page_config(
    page_title="MediTurno AI",
    page_icon="HM",
    layout="wide"
)

if "sessions" not in st.session_state:
    st.session_state.sessions = load_sessions()

if not st.session_state.sessions:
    initial_id = str(uuid.uuid4())
    st.session_state.sessions[initial_id] = {
        "title": "Nuevo Chat",
        "messages": [],
        "created_at": datetime.now().isoformat(),
        **default_session_metadata(),
    }
    save_sessions(st.session_state.sessions)
    st.session_state.current_session_id = initial_id

if "current_session_id" not in st.session_state:
    st.session_state.current_session_id = list(st.session_state.sessions.keys())[0]

def create_new_session():
    new_id = str(uuid.uuid4())
    st.session_state.sessions[new_id] = {
        "title": "Nuevo Chat",
        "messages": [],
        "created_at": datetime.now().isoformat(),
        **default_session_metadata(),
    }
    st.session_state.current_session_id = new_id
    save_sessions(st.session_state.sessions)
    st.rerun()

def delete_session(session_id):
    if session_id in st.session_state.sessions:
        del st.session_state.sessions[session_id]
        save_sessions(st.session_state.sessions)
        
        if st.session_state.current_session_id == session_id:
            if st.session_state.sessions:
                st.session_state.current_session_id = list(st.session_state.sessions.keys())[0]
            else:
                create_new_session()
        st.rerun()

def get_gemini_chat(messages):
    model = genai.GenerativeModel(
        "gemini-3.5-flash",
        system_instruction=SYSTEM_INSTRUCTION,
    )
    history = []
    for msg in messages:
        role = "user" if msg["role"] == "user" else "model"
        history.append({
            "role": role,
            "parts": [msg["content"]]
        })
    return model.start_chat(history=history)

def main():
    st.title("MediTurno")

    with st.sidebar:
        st.image("images/mediturno_header.png")
        st.title("MediTurno")
        st.header("Historial de Chats")
        
        if st.button("➕ Nuevo Chat", use_container_width=True):
            create_new_session()
            
        st.write("---")
        
        sessions = st.session_state.sessions
        current_sid = st.session_state.current_session_id
        
        for sid, sdata in list(sessions.items()):
            col1, col2 = st.columns([4, 1])
            is_active = (sid == current_sid)
            title = sdata.get("title", "Nuevo Chat")
            
            btn_label = f"✨ {title}" if is_active else f"💬 {title}"
            
            with col1:
                if st.button(btn_label, key=f"sel_{sid}", use_container_width=True):
                    st.session_state.current_session_id = sid
                    st.rerun()
            with col2:
                if st.button("🗑️", key=f"del_{sid}", help="Delete conversation"):
                    delete_session(sid)
                    
        st.write("---")

        
        if st.button("Eliminar chats", use_container_width=True):
            st.session_state.sessions = {}
            create_new_session()
            
        st.markdown("**MediTurno** te guía paso a paso para agendar tu cita médica con datos reales de centros, especialidades y horarios.")
        st.caption("Cédulas de prueba: 0604610907 · 1712345678 · 0923456789")

    current_session = st.session_state.sessions[st.session_state.current_session_id]
    ensure_session_metadata(current_session)
    messages = current_session["messages"]

    if not messages:
        st.info(
            "👋 **¡Hola! Soy MediTurno**, tu asistente para agendar citas médicas.\n\n"
            "Te acompaño en 4 pasos sencillos:\n"
            "1️⃣ Ciudad → 2️⃣ Centro médico → 3️⃣ Especialidad → 4️⃣ Horario\n\n"
            "Puedes escribir algo como:\n\n"
            + "\n".join(f"- _{q}_" for q in ALLOWED_EXAMPLE_QUESTIONS[:5])
        )

    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("calendar_slots"):
                render_availability_calendar(msg["calendar_slots"])

    flow_state = current_session["flow_state"]
    scheduling_placeholders = {
        SCHEDULING_CIUDAD: "¿En qué ciudad? (ej: Riobamba, Quito...)",
        SCHEDULING_CENTRO: "¿Qué centro médico prefieres?",
        SCHEDULING_ESPECIALIDAD: "¿Qué especialidad necesitas?",
        SCHEDULING_DONE: "Elige el número del horario (ej: 1)",
    }
    chat_placeholder = scheduling_placeholders.get(flow_state)
    if not chat_placeholder:
        chat_placeholder = (
            "Tu cédula de 10 dígitos..."
            if flow_state == FLOW_AWAITING_CEDULA
            else "Escribe aquí tu mensaje..."
        )

    if prompt := st.chat_input(chat_placeholder):
        if current_session["title"] == "New Conversation":
            title = prompt.strip()
            if len(title) > 25:
                title = title[:22] + "..."
            current_session["title"] = title

        messages.append({"role": "user", "content": prompt})
        save_sessions(st.session_state.sessions)

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            result = handle_user_message(prompt, current_session)

            if result["type"] == "text":
                st.markdown(result["content"])
                messages.append({"role": "assistant", "content": result["content"]})
                save_sessions(st.session_state.sessions)
            elif result["type"] == "availability":
                st.markdown(result["content"])
                render_availability_calendar(result["slots"])
                messages.append({
                    "role": "assistant",
                    "content": result["content"],
                    "calendar_slots": result["slots"],
                })
                save_sessions(st.session_state.sessions)
            else:
                gemini_prompt = build_gemini_prompt(result["question"], result["user"])
                with st.spinner("Un momento, estoy consultando..."):
                    try:
                        chat = get_gemini_chat(messages[:-1])
                        response = chat.send_message(gemini_prompt, stream=True)
                        response_text = ""
                        placeholder = st.empty()
                        for chunk in response:
                            if chunk.text:
                                response_text += chunk.text
                                placeholder.markdown(response_text + "▌")
                        placeholder.markdown(response_text)
                        messages.append({"role": "assistant", "content": response_text})
                        save_sessions(st.session_state.sessions)
                    except Exception as e:
                        st.error(
                            "No pude conectar con el asistente en este momento. "
                            f"Intenta de nuevo o escribe **quiero agendar una cita**.\n\n"
                            f"_Detalle: {str(e)}_"
                        )

        st.rerun()

if __name__ == "__main__":
    main()