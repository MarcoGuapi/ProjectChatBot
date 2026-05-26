"""
Herramientas simuladas de agendamiento (function calling local).
Leen datos de data/ sin consumir servicios externos.
"""
import json
import os
import unicodedata
from functools import lru_cache

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")


def _normalize(text: str) -> str:
    if not text:
        return ""
    text = text.lower().strip()
    text = "".join(
        c for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )
    return text


@lru_cache(maxsize=1)
def _load_hospitals():
    with open(os.path.join(DATA_DIR, "hospitals.json"), encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def _load_specialities():
    with open(os.path.join(DATA_DIR, "specialities.json"), encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def _load_medics():
    with open(os.path.join(DATA_DIR, "medics.json"), encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def _load_appointments():
    with open(os.path.join(DATA_DIR, "appointment.json"), encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def _load_patient_appointments():
    path = os.path.join(DATA_DIR, "patient_appointments.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _speciality_map():
    return {s["id"]: s["nombre"] for s in _load_specialities()}


def listar_ciudades() -> dict:
    """Devuelve ciudades con centros médicos disponibles."""
    ciudades = sorted({h["ciudad"] for h in _load_hospitals()})
    return {"ciudades": ciudades, "total": len(ciudades)}


def listar_centros_medicos(ciudad: str) -> dict:
    """Lista centros médicos en una ciudad."""
    norm_ciudad = _normalize(ciudad)
    centros = [
        {
            "id": h["id"],
            "nombre": h["nombre"],
            "ciudad": h["ciudad"],
            "direccion": h["direccion"],
            "telefono": h["telefono"],
        }
        for h in _load_hospitals()
        if _normalize(h["ciudad"]) == norm_ciudad
    ]
    return {
        "ciudad": ciudad,
        "centros_medicos": centros,
        "total": len(centros),
        "encontrado": len(centros) > 0,
    }


def listar_especialidades(centro_medico_id: int) -> dict:
    """Lista especialidades ofrecidas en un centro médico."""
    hospital = next(
        (h for h in _load_hospitals() if h["id"] == centro_medico_id),
        None,
    )
    if not hospital:
        return {
            "centro_medico_id": centro_medico_id,
            "especialidades": [],
            "total": 0,
            "encontrado": False,
            "error": "Centro médico no encontrado",
        }

    spec_map = _speciality_map()
    especialidades = [
        {"id": sid, "nombre": spec_map[sid]}
        for sid in hospital.get("especialidades_ids", [])
        if sid in spec_map
    ]
    return {
        "centro_medico_id": centro_medico_id,
        "centro_medico": hospital["nombre"],
        "ciudad": hospital["ciudad"],
        "especialidades": especialidades,
        "total": len(especialidades),
        "encontrado": len(especialidades) > 0,
    }


def buscar_disponibilidad(centro_medico_id: int, especialidad_id: int) -> dict:
    """Busca horarios disponibles para una especialidad en un centro médico."""
    hospital = next(
        (h for h in _load_hospitals() if h["id"] == centro_medico_id),
        None,
    )
    spec_map = _speciality_map()
    especialidad = spec_map.get(especialidad_id)

    if not hospital:
        return {
            "encontrado": False,
            "error": "Centro médico no encontrado",
            "disponibilidad": [],
        }

    if especialidad_id not in hospital.get("especialidades_ids", []):
        return {
            "encontrado": False,
            "error": "Especialidad no disponible en este centro",
            "centro_medico": hospital["nombre"],
            "especialidad": especialidad,
            "disponibilidad": [],
        }

    medics = [
        m
        for m in _load_medics()
        if m["centro_medico_id"] == centro_medico_id
        and m["especialidad_id"] == especialidad_id
    ]
    medic_ids = {m["id"] for m in medics}
    medic_names = {m["id"]: m["nombre"] for m in medics}

    slots = []
    for apt in _load_appointments():
        if apt.get("doctor_id") not in medic_ids:
            continue
        if not apt.get("disponible", False):
            continue
        slots.append({
            "cita_id": apt["id"],
            "doctor": medic_names[apt["doctor_id"]],
            "doctor_id": apt["doctor_id"],
            "fecha": apt["fecha"],
            "hora": apt["hora"],
        })

    slots.sort(key=lambda s: (s["fecha"], s["hora"]))

    return {
        "encontrado": len(slots) > 0,
        "ciudad": hospital["ciudad"],
        "centro_medico": hospital["nombre"],
        "centro_medico_id": centro_medico_id,
        "especialidad": especialidad,
        "especialidad_id": especialidad_id,
        "total": len(slots),
        "disponibilidad": slots,
    }


def listar_citas_paciente(cedula: str) -> dict:
    """Lista el historial de citas médicas de un paciente por cédula."""
    citas = [
        c for c in _load_patient_appointments()
        if str(c.get("cedula")) == str(cedula)
    ]
    citas.sort(key=lambda c: (c.get("fecha", ""), c.get("hora", "")), reverse=True)
    return {
        "cedula": cedula,
        "citas": citas,
        "total": len(citas),
        "encontrado": len(citas) > 0,
    }


TOOL_FUNCTIONS = {
    "listar_ciudades": lambda args: listar_ciudades(),
    "listar_centros_medicos": lambda args: listar_centros_medicos(args["ciudad"]),
    "listar_especialidades": lambda args: listar_especialidades(
        int(args["centro_medico_id"])
    ),
    "buscar_disponibilidad": lambda args: buscar_disponibilidad(
        int(args["centro_medico_id"]),
        int(args["especialidad_id"]),
    ),
    "listar_citas_paciente": lambda args: listar_citas_paciente(args["cedula"]),
}

TOOL_DECLARATIONS = [
    {
        "name": "listar_ciudades",
        "description": "Obtiene las ciudades donde hay centros médicos para agendar citas.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "listar_centros_medicos",
        "description": "Lista los centros médicos disponibles en una ciudad.",
        "parameters": {
            "type": "object",
            "properties": {
                "ciudad": {
                    "type": "string",
                    "description": "Nombre de la ciudad (ej: Quito, Guayaquil, Riobamba)",
                }
            },
            "required": ["ciudad"],
        },
    },
    {
        "name": "listar_especialidades",
        "description": "Lista las especialidades médicas ofrecidas en un centro médico.",
        "parameters": {
            "type": "object",
            "properties": {
                "centro_medico_id": {
                    "type": "integer",
                    "description": "ID del centro médico seleccionado",
                }
            },
            "required": ["centro_medico_id"],
        },
    },
    {
        "name": "buscar_disponibilidad",
        "description": (
            "Busca horarios de citas disponibles para una especialidad "
            "en un centro médico. Requiere ciudad, centro y especialidad ya definidos."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "centro_medico_id": {
                    "type": "integer",
                    "description": "ID del centro médico",
                },
                "especialidad_id": {
                    "type": "integer",
                    "description": "ID de la especialidad médica",
                },
            },
            "required": ["centro_medico_id", "especialidad_id"],
        },
    },
    {
        "name": "listar_citas_paciente",
        "description": (
            "Obtiene el historial de citas médicas previas de un paciente "
            "identificado por su número de cédula."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "cedula": {
                    "type": "string",
                    "description": "Número de cédula del paciente (10 dígitos)",
                }
            },
            "required": ["cedula"],
        },
    },
]


def execute_tool(name: str, args: dict) -> dict:
    """Ejecuta una herramienta simulada y devuelve el resultado JSON."""
    if name not in TOOL_FUNCTIONS:
        return {"error": f"Herramienta desconocida: {name}"}
    return TOOL_FUNCTIONS[name](args or {})


def match_selection(user_input: str, options: list, key_name: str = "nombre") -> dict | None:
    """Intenta emparejar la respuesta del usuario con una opción de la lista."""
    normalized_input = _normalize(user_input)
    if not normalized_input:
        return None

    for opt in options:
        name = opt.get(key_name, "")
        norm_name = _normalize(name)
        if norm_name == normalized_input:
            return opt
        if norm_name in normalized_input or normalized_input in norm_name:
            return opt
        # Coincidencia por palabra clave (ej: "cardio" → Cardiología)
        words = [w for w in norm_name.split() if len(w) > 3]
        if any(w in normalized_input for w in words):
            return opt

    if normalized_input.isdigit():
        idx = int(normalized_input) - 1
        if 0 <= idx < len(options):
            return options[idx]

    for opt in options:
        if normalized_input == str(opt.get("id", "")):
            return opt

    return None


def find_city_in_text(text: str) -> str | None:
    """Detecta una ciudad mencionada en el mensaje del usuario."""
    norm_text = _normalize(text)
    for ciudad in sorted({h["ciudad"] for h in _load_hospitals()}, key=len, reverse=True):
        if _normalize(ciudad) in norm_text:
            return ciudad
    return None


def find_specialty_in_text(text: str) -> dict | None:
    """Detecta una especialidad mencionada en el mensaje."""
    norm_text = _normalize(text)
    for spec in _load_specialities():
        norm_name = _normalize(spec["nombre"])
        root = norm_name[:5] if len(norm_name) >= 5 else norm_name
        if norm_name in norm_text or root in norm_text:
            return {"id": spec["id"], "nombre": spec["nombre"]}
    aliases = {
        "cardio": "Cardiología",
        "dermato": "Dermatología",
        "pediatr": "Pediatría",
        "trauma": "Traumatología",
        "neuro": "Neurología",
    }
    for key, nombre in aliases.items():
        if key in norm_text:
            spec = next((s for s in _load_specialities() if s["nombre"] == nombre), None)
            if spec:
                return {"id": spec["id"], "nombre": spec["nombre"]}
    return None


def find_hospital_in_text(text: str, ciudad: str | None = None) -> dict | None:
    """Detecta un centro médico mencionado en el mensaje."""
    norm_text = _normalize(text)
    hospitals = _load_hospitals()
    if ciudad:
        hospitals = [h for h in hospitals if _normalize(h["ciudad"]) == _normalize(ciudad)]
    for h in sorted(hospitals, key=lambda x: len(x["nombre"]), reverse=True):
        if _normalize(h["nombre"]) in norm_text:
            return {
                "id": h["id"],
                "nombre": h["nombre"],
                "ciudad": h["ciudad"],
            }
    return None


def match_appointment_slot(user_input: str, slots: list) -> dict | None:
    """Empareja selección de horario por número, id de cita, fecha u hora."""
    if not slots:
        return None
    norm = _normalize(user_input)

    if norm.isdigit():
        n = int(norm)
        if 1 <= n <= len(slots):
            return slots[n - 1]
        for s in slots:
            if s.get("cita_id") == n:
                return s

    for s in slots:
        fecha = _normalize(s.get("fecha", ""))
        hora = _normalize(s.get("hora", ""))
        if fecha in norm and hora in norm:
            return s
        if fecha in norm or hora in norm:
            return s

    return None
