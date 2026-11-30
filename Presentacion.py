"""Generate a truthful, editable-source draft of the academic presentation."""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas


SLIDES = [
    ("SECOP Intelligence", "Inteligencia comercial con evidencia", [
        "Ayuda a analizar oportunidades públicas y a preparar material interno revisable.",
        "El usuario ingresa el ID del proceso desde el dashboard; n8n coordina la consulta y el paquete.",
        "El sistema no publica ni presenta ofertas."]),
    ("Caso verificado", "CO1.REQ.4431013 · Vigilancia privada", [
        "Presupuesto informado: 76.488.939 COP · UNSPSC V1.92121504 · tipo Decreto 092 de 2017.",
        "SECOP informa estado Borrador; publicación, fase y fecha de recepción no están informadas.",
        "El enlace disponible es el login genérico. El expediente queda bloqueado para presentación."]),
    ("Recorrido de usuario", "ID → fuente oficial → evaluación → expediente", [
        "n8n consulta el ID exacto con campos limitados y comprueba estado/plazo.",
        "Processing compara finanzas, capacidad y experiencia; luego consulta estadísticas SECOP por código y tipo.",
        "Streamlit muestra brechas y permite descargar PDF, DOCX, XLSX y ZIP interno."]),
    ("Orquestación", "Flujo concentrado en n8n", [
        "SECOP oportunidades, radar y borradores v2 está activo en n8n con 49 nodos.",
        "El webhook real por ID respondió HTTP 200; la versión previa quedó inactiva y conservada.",
        "El dashboard muestra la evaluación y permite descargar PDF, DOCX, XLSX y ZIP internos."]),
    ("Datos de empresa", "Finanzas · operación · experiencia", [
        "En el corte 2026-11 se leen 9 filas financieras y 50 registros operativos vigentes.",
        "Las 85 personas sumadas entre filas son capacidad declarada, no cupos libres.",
        "Los datos son sintéticos; no hay rol de vigilancia física ni experiencia UNSPSC exacta."]),
    ("Comparables", "36 meses · consultas agregadas", [
        "Para V1.92121504: 2.916 procesos únicos etiquetados; 512 reportan adjudicación del proceso.",
        "Hay 957 contratos de la categoría y 89 del tipo del caso; se conserva mediana y rango, no filas crudas.",
        "No hay ofertas individuales vinculadas a la empresa: la probabilidad de ganar permanece null."]),
    ("Expediente", "Trazabilidad y revisión", [
        "PDF y DOCX resumen la oportunidad, datos empresariales, comparables, requisitos y faltantes.",
        "XLSX separa Resumen, Finanzas, Capacidad, Experiencia, Comparables y Pendientes.",
        "El ZIP incluye evidencia y manifiesto SHA-256; submissionAllowed=false."]),
    ("Límites", "Qué falta para postular", [
        "El proceso sigue en Borrador y no hay pliegos/adendas cargados.",
        "Se requiere importar documentos oficiales, reemplazar los datos ficticios y verificar licencias/certificados.",
        "No se infiere habilitación, caja disponible ni probabilidad empresarial de adjudicación."]),
    ("Calidad", "Pruebas y recuperación", [
        "113 pruebas pasaron; el webhook live generó PDF, DOCX, XLSX y ZIP con hashes verificados.",
        "Restauración aislada de PostgreSQL pasó en 20 tablas; HTTPS verifica con la CA Caddy.",
        "La CA falta en Firefox/NSS del usuario; el histórico se consulta en ventanas acotadas."]),
    ("Siguientes pasos", "Cerrar el MVP demostrable", [
        "Importar la CA al perfil Firefox/NSS del usuario y repetir la prueba TLS en el navegador.",
        "Reemplazar los datos sintéticos y verificar pliegos/requisitos oficiales antes de ofertar.",
        "Completar ensayo de presentación de 10 minutos con el expediente interno descargable."]),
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
