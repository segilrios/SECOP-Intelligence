# T02 — Contrato SECOP y chequeo oficial (parcial)

Fecha: 2026-11-30. Verificación anónima a los metadatos y recursos de datos.gov.co.

## Evidencia

- Dataset de procesos `p6dx-8zbt`: se confirmaron los campos `estado_del_procedimiento`, `fase`, `fecha_de_publicacion_del`, `fecha_de_ultima_publicaci`, `fecha_de_recepcion_de`, `codigo_principal_de_categoria`, `adjudicado`, `fecha_adjudicacion`, `valor_total_adjudicacion` y conteos de respuestas.
- Dataset de contratos `jbjy-vk9h`: se confirmaron `codigo_de_categoria_principal`, `tipo_de_contrato`, `fecha_de_firma` y `valor_del_contrato`.
- El campo de fecha de recepción alimenta `deadline_at` y la vigencia mostrada por el dashboard. Consultas y persistencia usan una lista fija de campos que excluye identificaciones, nombres y datos bancarios de proveedores.
- Consulta exacta por `id_del_proceso='CO1.REQ.4431013'`: existe; estado `Borrador`; categoría `V1.92121504`; tipo `Decreto 092 de 2017`; presupuesto `76488939`; sin fecha/fase publicadas en el registro; URL es el login genérico.

## Resultado

`processing.secop.process_by_id` ejecuta el chequeo puntual actual y `present_processes` devuelve `vigency=no_publicado`. Una oportunidad sin fecha/estado concluyente queda `indeterminada`; la afinidad no crea alerta para una oportunidad que no tenga `vigente` confirmado.

La fuente pública no entrega enlaces de pliegos para este registro. No se afirma que los requisitos oficiales estén completos.

## Pendiente

Probar la consulta exacta desde el workflow importado al n8n local y adjuntar documentos oficiales cuando estén disponibles.
