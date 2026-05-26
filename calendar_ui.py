"""Vista de calendario para horarios de citas disponibles."""
from calendar import monthrange
from collections import defaultdict
from datetime import datetime

MESES = [
    "",
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
]

DIAS_SEMANA = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]


def group_slots_by_date(slots: list) -> dict[str, list]:
    by_date = defaultdict(list)
    for slot in slots:
        by_date[slot["fecha"]].append(slot)
    for fecha in by_date:
        by_date[fecha].sort(key=lambda s: s.get("hora", ""))
    return dict(by_date)


def _months_in_slots(slots: list) -> list[tuple[int, int]]:
    months = set()
    for slot in slots:
        d = datetime.strptime(slot["fecha"], "%Y-%m-%d")
        months.add((d.year, d.month))
    return sorted(months)


def build_month_calendar_html(year: int, month: int, by_date: dict) -> str:
    """Genera un calendario mensual en HTML con días disponibles resaltados."""
    first_weekday, days_in_month = monthrange(year, month)
    # monthrange: Monday=0
    cells = []

    for _ in range(first_weekday):
        cells.append('<td class="cal-empty"></td>')

    for day in range(1, days_in_month + 1):
        fecha = f"{year}-{month:02d}-{day:02d}"
        day_slots = by_date.get(fecha, [])
        if day_slots:
            horas = ", ".join(s["hora"] for s in day_slots[:3])
            extra = f"+{len(day_slots) - 3}" if len(day_slots) > 3 else ""
            title = f"{len(day_slots)} cita(s): {horas} {extra}".strip()
            cells.append(
                f'<td class="cal-available" title="{title}">'
                f'<span class="cal-day">{day}</span>'
                f'<span class="cal-badge">{len(day_slots)}</span>'
                f"</td>"
            )
        else:
            cells.append(f'<td class="cal-day-off"><span class="cal-day">{day}</span></td>')

    while len(cells) % 7 != 0:
        cells.append('<td class="cal-empty"></td>')

    rows = []
    for i in range(0, len(cells), 7):
        rows.append("<tr>" + "".join(cells[i : i + 7]) + "</tr>")

    headers = "".join(f"<th>{d}</th>" for d in DIAS_SEMANA)

    return f"""
    <table class="avail-calendar">
        <thead><tr>{headers}</tr></thead>
        <tbody>{"".join(rows)}</tbody>
    </table>
    """


CALENDAR_CSS = """
<style>
.avail-calendar-wrap { font-family: system-ui, sans-serif; margin: 0.5rem 0 1rem 0; }
.avail-calendar {
    width: 100%; border-collapse: collapse; font-size: 0.9rem;
    background: #fff; border-radius: 8px; overflow: hidden;
    box-shadow: 0 1px 3px rgba(0,0,0,0.08);
}
.avail-calendar th {
    background: #1e3a5f; color: #fff; padding: 8px 4px; font-weight: 600;
}
.avail-calendar td {
    border: 1px solid #e8ecf0; text-align: center; vertical-align: top;
    height: 52px; width: 14.28%; padding: 4px; position: relative;
}
.cal-empty { background: #f8f9fa; }
.cal-day-off { background: #fafbfc; color: #adb5bd; }
.cal-day-off .cal-day { opacity: 0.5; }
.cal-available {
    background: #e8f5e9 !important; cursor: default;
}
.cal-available .cal-day { font-weight: 700; color: #2e7d32; }
.cal-badge {
    display: block; font-size: 0.65rem; background: #43a047; color: white;
    border-radius: 10px; margin: 2px auto 0; padding: 1px 4px; max-width: 28px;
}
.cal-legend { display: flex; gap: 1rem; margin-top: 0.5rem; font-size: 0.8rem; color: #555; }
.cal-legend span { display: inline-flex; align-items: center; gap: 4px; }
.cal-legend .dot-avail {
    width: 12px; height: 12px; background: #e8f5e9; border: 2px solid #43a047;
    border-radius: 3px; display: inline-block;
}
.cal-legend .dot-off {
    width: 12px; height: 12px; background: #fafbfc; border: 1px solid #dee2e6;
    border-radius: 3px; display: inline-block;
}
</style>
"""


def render_availability_calendar(slots: list) -> None:
    """Renderiza calendario y detalle de horarios en Streamlit."""
    import streamlit as st

    if not slots:
        return

    by_date = group_slots_by_date(slots)
    st.markdown(CALENDAR_CSS, unsafe_allow_html=True)

    for year, month in _months_in_slots(slots):
        st.markdown(f"##### {MESES[month]} {year}")
        html = build_month_calendar_html(year, month, by_date)
        st.markdown(
            f'<div class="avail-calendar-wrap">{html}</div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="cal-legend">'
        '<span><i class="dot-avail"></i> Día con horarios disponibles</span>'
        '<span><i class="dot-off"></i> Sin disponibilidad</span>'
        "</div>",
        unsafe_allow_html=True,
    )

    st.markdown("**Horarios por día:**")
    slot_num = 0
    for fecha in sorted(by_date.keys()):
        day_slots = by_date[fecha]
        d = datetime.strptime(fecha, "%Y-%m-%d")
        fecha_fmt = d.strftime("%d/%m/%Y")
        with st.expander(
            f"📅 {fecha_fmt} · {len(day_slots)} horario(s)",
            expanded=len(by_date) <= 2,
        ):
            for s in day_slots:
                slot_num += 1
                st.markdown(
                    f"**{slot_num}.** 🕐 {s['hora']} — {s['doctor']} "
                    f"_(escribe `{slot_num}` para reservar)_"
                )
