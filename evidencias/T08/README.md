# T08 — Recorrido local parcialmente verificado

Fecha: 2026-11-30. Con Compose, PostgreSQL, n8n y Streamlit activos, una prueba AppTest consultó 20 procesos reales de SECOP, seleccionó `CO1.REQ.9634508`, preparó un borrador parcial, autenticó al aprobador y preparó una versión revisable. El botón de confirmación quedó bloqueado sin marcar la casilla. No se registró una confirmación comercial real; la acción y el borrador creados solo para la prueba se retiraron por sus identificadores.

En una prueba separada con un proceso sintético, el dashboard confirmó el registro y recibió un recibo. El agente OpenRouter consultó el resumen sintético empresarial y el radar y devolvió evidencia estructurada a Streamlit. La suite completa y el validador del paquete se ejecutan desde la raíz; consultar el resultado de la entrega.

Una prueba posterior seleccionó `CO1.REQ.11388782`, que aún no estaba en la base local. El workflow verificó la sesión, consultó SECOP por ID, guardó el lote con filtros verificables y preparó el borrador parcial. La casilla de confirmación quedó sin marcar y no hubo registro comercial real. En Chrome headless se abrió HTTPS local, se consultó el radar y se preparó un borrador hasta mostrar el formulario de ingreso. Se omitió la verificación del certificado para esa prueba.

Tras reanudar los servicios se repitió la prueba con `CO1.REQ.1284921`: el proceso se sincronizó y el borrador quedó disponible para revisión sin confirmarlo. En paralelo, un proceso sintético se confirmó y recuperó desde una nueva sesión en la pestaña Registros. El cierre de sesión invalidó el token anterior. Las filas sintéticas de la prueba se retiraron por sus identificadores.

Pendientes: instalación de la CA confiable, recuperación ante caída real, actualización de la matriz de aceptación, confirmación en navegador y requisitos avanzados fuera del recorrido mínimo.
