"""Generate a truthful, editable-source draft of the academic presentation."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


SLIDES = [
    ("SECOP Intelligence", "Problema y usuarios", [
        "Un proveedor de electricidad y electrónica necesita identificar oportunidades y preparar propuestas con evidencia.",
        "Usuarios previstos: analista comercial y responsable de aprobación.",
        "La búsqueda y consolidación manual de información dificultan comparar procesos y recursos."]),
    ("Proceso actual", "Costo por medir", [
        "Consultar fuentes de contratación, revisar documentos, contrastar inventario y construir escenarios.",
        "El tiempo invertido y los errores deben medirse con el equipo. No se han estimado ahorros.",
        "Las fuentes pueden tener retrasos y la vigencia debe contrastarse con el proceso oficial."]),
    ("Propuesta", "Inteligencia comercial con revisión humana", [
        "Radar sobre SECOP II, comparación orientativa con inventario y evidencia trazable.",
        "Escenarios financieros y borradores parciales con datos faltantes visibles.",
        "La arquitectura contempla un agente de lenguaje y confirmación explícita. Su integración aún requiere pruebas."]),
    ("Recorrido previsto", "Demostración en preparación", [
        "Consultar procesos → revisar afinidad → examinar documentos → calcular escenarios → generar borrador.",
        "La implementación local utiliza un CSV ficticio hasta recibir el archivo empresarial.",
        "El recorrido completo con n8n, base de datos y aprobación todavía no se ha verificado."]),
    ("Diseño en n8n", "Orquestación y herramientas", [
        "Workflows preparados para consulta, muestras acotadas, ingesta y radar. Su activación real está pendiente.",
        "Existe un agente experimental con OpenRouter, temperatura cero, memoria temporal y herramientas limitadas.",
        "Se requiere validar credenciales, memoria persistente, nodos, ejecución de herramientas y aislamiento de sesiones."]),
    ("Diseño y trazabilidad", "De los criterios a la evidencia", [
        "SPEC define historias y criterios. PLAN describe arquitectura. TASKS ordena dependencias y pruebas.",
        "Streamlit actúa como cliente y procesa documentos. n8n orquesta y PostgreSQL está previsto para persistencia.",
        "Los cálculos deterministas permanecen separados de las respuestas del modelo de lenguaje."]),
    ("Fuentes y controles", "Evidencia antes de la decisión", [
        "Cada consulta muestra identificadores, fuente, fecha y resultado original disponible.",
        "Los CSV se validan, se identifican por hash y conservan el original. Los rechazados se copian a cuarentena.",
        "La aprobación transaccional está preparada como SQL restringido y requiere identidad y pruebas reales."]),
    ("Evaluación", "Lo comprobado hasta ahora", [
        "Pruebas locales con fixtures para CSV, caja, escenarios, radar, documentos, alertas y recuperación.",
        "Una muestra acotada real de SECOP se consultó y guardó con manifiesto y hash.",
        "Compose y el SQL se analizaron sintácticamente. PostgreSQL y n8n aún no se han probado en contenedores."]),
    ("Limitaciones", "Pendientes para la demostración", [
        "El daemon Docker no está accesible; faltan integración real, HTTPS verificado y ejecución de workflows.",
        "El chat con OpenRouter, las etiquetas para ML y el CSV empresarial real están pendientes.",
        "Las afinidades son orientativas. La probabilidad de adjudicación permanece sin calcular."]),
    ("Equipo y siguientes pasos", "Completar antes de la entrega", [
        "Integrantes, responsabilidades y enlaces definitivos: pendientes de información del equipo.",
        "Validar las integraciones, la confirmación y la persistencia. Ensayar una demostración de hasta diez minutos.",
        "Revisar los criterios de TASKS y actualizar esta presentación con resultados reales."]),
]


def draw_slide(pdf, index, title, subtitle, bullets):
    width, height = 960, 540
    pdf.setFillColor(colors.HexColor("#101d31"))
    pdf.rect(0, 0, width, height, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#6ee7d5"))
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(52, 489, "SECOP INTELLIGENCE  ·  BORRADOR")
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
    pdf.drawString(52, 28, "Avance parcial · revisar antes de la entrega académica")
    pdf.drawRightString(908, 28, f"{index} / {len(SLIDES)}")
    pdf.showPage()


def main():
    output = Path(__file__).with_suffix(".pdf")
    pdf = canvas.Canvas(str(output), pagesize=(960, 540))
    pdf.setTitle("SECOP Intelligence — presentación de avance")
    for index, (title, subtitle, bullets) in enumerate(SLIDES, 1):
        draw_slide(pdf, index, title, subtitle, bullets)
    pdf.save()
    print(f"Presentación generada: {output}")


if __name__ == "__main__":
    main()
