"""Generate a truthful, editable-source draft of the academic presentation."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


SLIDES = [
    ("Problema y usuarios", "Búsqueda y preparación de contratación pública", [
        "El analista comercial identifica oportunidades y prepara evidencia para un aprobador.",
        "La consulta de fuentes, requisitos y capacidad exige coordinar información dispersa.",
        "El alcance académico usa datos empresariales sintéticos identificados."]),
    ("Proceso actual", "Trabajo manual y costo por medir", [
        "Consultar SECOP, leer pliegos y reunir certificados requiere revisión humana repetida.",
        "El costo en tiempo o dinero no se ha medido: no se atribuye una cifra sin evidencia.",
        "La calidad de datos y el plazo afectan la decisión de presentar una propuesta."]),
    ("Propuesta", "Agente con fuentes y decisiones humanas", [
        "El asistente consulta herramientas; n8n coordina SECOP, empresa y preparación documental.",
        "El modelo resume y redacta; cálculos y confirmaciones usan componentes controlados.",
        "No certifica elegibilidad, no firma y no presenta ofertas automáticamente."]),
    ("Demostración", "Conversación, consulta, control y artefacto", [
        "Mostrar memoria por sesión, recuperación al recargar (?session=) y nueva sesión aislada.",
        "Consultar oportunidades recomendadas por UNSPSC, probar sin y con confirmación controlada.",
        "Presentar comparables y descargar el expediente; ensayo cronometrado integrado pendiente."]),
    ("Diseño en n8n", "Agente, memoria y herramientas", [
        "Workflow agente en producción local: OpenRouter temp 0, memoria e historial PostgreSQL.",
        "Cinco herramientas: empresa sintética, radar UNSPSC, oportunidades, guía y Registrar_confirmado.",
        "Registrar_confirmado solo ejecuta el registro interno tras formulario autenticado con casilla."]),
    ("Diseño SDD", "De criterios a implementación y evidencia", [
        "SPEC define historias y criterios; PLAN fija arquitectura y riesgos; TASKS registra estado.",
        "Evidencias T03, T05, T06, T19 y T21 documentan pruebas, capturas y límites de cada recorrido.",
        "Se eligieron consultas históricas agregadas acotadas y UI web accesible en modo Operate."]),
    ("Grounding y controles", "Fuentes, confirmación y errores", [
        "Datos de empresa sintéticos, SECOP y versiones de documentos muestran fuente y fecha.",
        "La confirmación usa sesión, versión, hash e idempotencia vía agente; el texto libre no confirma.",
        "Vigencia y pliegos faltantes bloquean la preparación para presentar una oferta real."]),
    ("Evaluación", "Criterios, pruebas y límites", [
        "La suite final registró 162 pruebas aprobadas y una advertencia de deprecación.",
        "Prueba live radar: 100 procesos filtrados por UNSPSC y 37 vigentes con afinidad explicable.",
        "Prueba live chat: memoria, recarga (VERDE-508 / []) y rechazo sin sesión aprobada."]),
    ("Limitaciones", "Trabajo futuro", [
        "La empresa es sintética; se requieren datos verificables, pliegos y revisión antes de ofertar.",
        "Sin resultados por participante no se estima probabilidad empresarial de adjudicación.",
        "Importar la CA local y verificar recuperación completa de credenciales de n8n."]),
    ("Equipo y enlaces", "Datos de entrega pendientes", [
        "Integrantes y responsabilidades: completar por el equipo antes de la entrega.",
        "Repositorio y demostración: completar enlaces verificados antes de presentar.",
        "Ensayar el recorrido completo en diez minutos y actualizar la evidencia registrada."]),
]


def draw_slide(pdf, index, title, subtitle, bullets):
    width, height = 960, 540
    pdf.setFillColor(colors.HexColor("#101d31"))
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#6ee7d5"))
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(52, 489, "SECOP INTELLIGENCE  ·  AVANCE VERIFICADO")
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 30)
    pdf.drawString(52, 433, title)
    pdf.setFillColor(colors.HexColor("#9bb0c9"))
    pdf.setFont("Helvetica", 17)
    pdf.drawString(53, 399, subtitle)
    y = 340
    for bullet in bullets:
        lines = simpleSplit(bullet, "Helvetica", 18, 794)
        pdf.setFillColor(colors.HexColor("#6ee7d5"))
        pdf.circle(60, y + 5, 3, fill=1, stroke=0)
        pdf.setFillColor(colors.HexColor("#e8eef6"))
        pdf.setFont("Helvetica", 18)
        for line in lines:
            pdf.drawString(77, y, line)
            y -= 25
        y -= 18
    pdf.setStrokeColor(colors.HexColor("#34465e"))
    pdf.line(52, 48, 908, 48)
    pdf.setFillColor(colors.HexColor("#9bb0c9"))
    pdf.setFont("Helvetica", 10)
    pdf.drawString(52, 28, "Corte 2026-11-30 · estados según evidencias")
    pdf.drawRightString(908, 28, f"{index} / {len(SLIDES)}")
    pdf.showPage()


def main():
    output = Path(__file__).with_suffix(".pdf")
    pdf = canvas.Canvas(str(output), pagesize=(960, 540))
    pdf.setTitle("SECOP Intelligence — MVP de preparación interna")
    for index, (title, subtitle, bullets) in enumerate(SLIDES, 1):
        draw_slide(pdf, index, title, subtitle, bullets)
    pdf.save()
    print(f"Presentación generada: {output}")


if __name__ == "__main__":
    main()
