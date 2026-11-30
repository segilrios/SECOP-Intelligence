# T09 — Comparables históricos acotados (estado parcial)

Fecha de verificación: 2026-11-30. Alcance vigente: consultas agregadas por oportunidad seleccionada durante los últimos 36 meses. La descarga masiva de procesos o contratos se descartó por instrucción posterior del usuario; no hay job histórico masivo activo ni se guardan filas crudas de comparables.

## Fuente y consulta

- Procesos SECOP II: [p6dx-8zbt](https://www.datos.gov.co/resource/p6dx-8zbt.json)
- Contratos SECOP II: [jbjy-vk9h](https://www.datos.gov.co/resource/jbjy-vk9h.json)
- Los agregados usan `codigo_principal_de_categoria`, `tipo_de_contrato`, `adjudicado`, `id_del_proceso`, fechas y valores contractuales. La extensión consulta `proveedor_adjudicado` para agrupar nombres públicos; nunca solicita `documento_proveedor` ni descarga filas crudas.
- Se impone un intervalo mínimo de cuatro segundos entre solicitudes, se atiende `Retry-After` y se almacena una respuesta agregada por 24 horas.

## Evidencia real

La consulta del proceso `CO1.REQ.4431013` encontró un registro con categoría `V1.92121504`, tipo `Decreto 092 de 2017`, presupuesto de 76.488.939 COP y estado oficial `Borrador`. La fuente no informó fase, publicación ni fecha de recepción; la URL asociada apunta al login genérico. El registro consultado no incluye enlaces a pliegos; esto no prueba que no haya documentos publicados en otra sección de SECOP. El paquete no autoriza presentación.

La consulta real desde n8n del 2026-11-30 respondió HTTP 200 al webhook `POST /webhook/v1/borrador-orquestado`. El resultado de comparables fue `ok`: el corte solo por categoría tenía 2.916 procesos etiquetados; 957 contratos de la categoría y 89 del tipo `Decreto 092 de 2017`. La predicción empresarial sigue siendo `null`.

Sobre la ventana 2023-11-30–2026-11-30 y la categoría exacta:

- 2.916 procesos únicos: 2.404 con `adjudicado=No` y 512 con `adjudicado=Sí`.
- 957 contratos firmados en el conjunto de contratos con esa categoría; 89 coinciden además con el tipo `Decreto 092 de 2017`.
- En el grupo de 89, la fuente devolvió mediana de 5.882.040 COP y un rango de 711.750 a 2.129.972.198 COP. La dispersión impide usar una media como estrategia de precio.
- Estas estadísticas describen procesos/contratos. No estiman probabilidad de ganar para la empresa.

### Adjudicatarios previos y serie mensual — consulta live

Consulta anónima acotada ejecutada el 2026-11-30 con filtro `V1.92121504` y `Decreto 092 de 2017` aplicado tanto a procesos como a contratos, en la ventana 2023-11-30–2026-11-30 (fin exclusivo). Fuente [jbjy-vk9h](https://www.datos.gov.co/resource/jbjy-vk9h.json). El filtro contractual también aplicado a procesos devolvió 670 etiquetas (667 `No`, 3 `Sí`), con warning vacío; así se alinea la cohorte. SoQL agrupó `proveedor_adjudicado` por cantidad/mediana/total y `date_trunc_ym(fecha_de_firma)` por conteo/mediana/total. Se devolvieron diez nombres y 31 meses con actividad (89 contratos en total); no se solicitó `documento_proveedor`, no se guardaron filas crudas, y el caché temporal usado para la verificación se eliminó.

| Adjudicatario (campo público) | Contratos | Mediana COP | Total COP |
|---|---:|---:|---:|
| DETECCION SEGURIDAD PRIVADA LIMITADA | 10 | 86.126.567 | 902.641.208 |
| GERARDO ALBERTO GUANCHA CUARAN | 9 | 1.423.500 | 18.647.000 |
| YORELIS TABORDA GONGORA | 6 | 4.125.000 | 24.750.000 |
| ORLANDO MANUEL HERNANDEZ JARAMILLO | 6 | 5.025.000 | 28.350.000 |
| JAVIER MENDOZA BAYONA | 6 | 4.725.000 | 26.250.000 |
| JESUS BETSS PINO | 5 | 3.900.000 | 20.400.000 |
| SEGURIDAD Y VIGILANCIA ÉXITO DE COLOMBIA LTDA. | 5 | 242.514.958 | 1.060.904.842 |
| ENRIQUE CARABALLO BAENA | 5 | 4.350.000 | 26.940.000 |
| RENTA Y CAMPO CORREDORES S.A. | 4 | 429.371.349,5 | 2.848.363.923 |
| correagro | 3 | 1.595.554.815 | 3.744.449.589 |

La serie mensual omite meses con cero contratos, como corresponde a `GROUP BY`; cada fila muestra cantidad, mediana y valor total. Los conteos mensuales suman 89.

| Mes de firma | Contratos | Mediana COP | Total COP |
|---|---:|---:|---:|
| 2023-12 | 3 | 37.009.567 | 252.979.533 |
| 2024-01 | 3 | 260.429.640 | 591.147.171,5 |
| 2024-02 | 1 | 1.300.000 | 1.300.000 |
| 2024-03 | 8 | 3.900.000 | 2.044.270.050 |
| 2024-04 | 1 | 1.143.280.825 | 1.143.280.825 |
| 2024-05 | 5 | 3.900.000 | 53.425.992 |
| 2024-06 | 2 | 47.275.024,5 | 94.550.049 |
| 2024-07 | 2 | 157.107.291 | 314.214.582 |
| 2024-08 | 1 | 59.435.407 | 59.435.407 |
| 2024-09 | 6 | 3.900.000 | 27.300.000 |
| 2024-10 | 1 | 118.852.055 | 118.852.055 |
| 2024-11 | 1 | 2.600.000 | 2.600.000 |
| 2024-12 | 3 | 4.950.000 | 24.181.635 |
| 2025-01 | 4 | 2.975.000 | 11.590.000 |
| 2025-02 | 2 | 1.167.625 | 2.335.250 |
| 2025-03 | 6 | 4.350.000 | 273.012.783 |
| 2025-04 | 4 | 193.982.916 | 1.230.462.753 |
| 2025-05 | 2 | 5.175.000 | 10.350.000 |
| 2025-06 | 4 | 4.725.000 | 414.987.652 |
| 2025-07 | 2 | 68.163.855 | 136.327.710 |
| 2025-08 | 2 | 1.237.144.794,5 | 2.474.289.589 |
| 2025-10 | 7 | 5.100.000 | 163.414.578 |
| 2025-12 | 1 | 18.922.576 | 18.922.576 |
| 2026-01 | 5 | 214.749.246 | 1.738.404.537 |
| 2026-02 | 1 | 1.595.554.815 | 1.595.554.815 |
| 2026-03 | 2 | 276.102.929 | 552.205.858 |
| 2026-04 | 2 | 1.092.199.331 | 2.184.398.662 |
| 2026-05 | 2 | 47.422.812 | 94.845.624 |
| 2026-06 | 1 | 54.426.464 | 54.426.464 |
| 2026-07 | 4 | 206.408.863,5 | 1.115.879.629 |
| 2026-09 | 1 | 113.753.242 | 113.753.242 |

## Implementación y prueba

`processing/comparables.py` hace cuatro consultas SoQL agregadas (procesos, tipos, top 10 y serie mensual), valida filtros, guarda solo el agregado por un máximo de 24 horas y mantiene `probability=null`. `processing/proposal_packet.py` adjunta el resumen al expediente sin guardar respuestas crudas. Dashboard, PDF/DOCX/XLSX/ZIP y contexto LLM muestran la fuente y el período; los nombres son descriptivos, no recomendaciones ni predicciones.

Comando de prueba: `.venv/bin/python -m pytest -q tests/test_comparables.py tests/test_workflows.py`

Resultado observado: **pasó** en pruebas offline con respuestas agregadas fixture; luego se repitió desde el workflow activo. La consulta fue anónima y solo produjo resúmenes agregados en caché; no generó archivos históricos.

## Pendiente y límite

No se ha descargado el histórico completo ni se ha construido una serie para validación temporal. Los conjuntos públicos no aportan ofertas individuales ni resultados por participante ligados a esta empresa; la probabilidad de adjudicación empresarial permanece `null`. La utilidad de los comparables para el costo real requiere validar conceptos, tipo de contrato y pliegos.
