# Proyecto Final — Agente Inteligente para un Problema Real de Negocio

Fuente: enunciado suministrado por el usuario, transcrito en Markdown (sin cambiar requisitos).

## 1. Objetivo
Diseñar, construir y demostrar un sistema agéntico completo que resuelva un problema real de negocio mediante:
- Workflow en n8n: Con un agente que razona, usa memoria y llama herramientas.
- Interfaz en Streamlit: Construida con Spec-Driven Development (SDD).

No se trata de repetir los casos de las Clases 10 y 11. Se trata de aplicar sus conceptos: contrato HTTP estable, razonamiento y acción con grounding, memoria por sesión, cliente delgado, escritura con confirmación y evidencia por tarea.

## 2. Problema a resolver
Cada equipo elige un dominio real con usuarios y decisiones identificables. Ejemplos orientativos:
- Gestión de inventario, préstamos o mantenimiento.
- Mesa de ayuda con clasificación, priorización y agendamiento.
- Monitoreo operativo con ingesta de reportes y envío de alertas.
- Reservas, confirmaciones y recordatorios.
- Registro y validación de información proveniente de documentos.

Requisito clave: El problema debe justificar el uso de un modelo de lenguaje: al menos una tarea de lenguaje, como clasificación, extracción de información, resumen o respuesta con grounding, debe ser parte central de la solución.
Nota: No se acepta como proyecto final el mismo caso de clase con otro nombre.

## 3. Requisitos mínimos técnicos
### 3.1 Workflow en n8n
- Agente determinista: Modelo de lenguaje configurado con temperatura en cero para invocación de herramientas.
- Gestión de memoria: Asociada a un identificador de sesión estable que envía el cliente. La misma sesión mantiene la conversación; una sesión distinta inicia una nueva.
- Contrato de entrada/salida: Entrada con identificador de sesión y mensaje del usuario; salida con el campo de respuesta del agente.
- Capacidades reales (mínimo 3): Debe incluir una lectura con grounding y una escritura controlada. Por ejemplo:
  - Lectura desde una fuente de verdad: Hoja de cálculo, base de datos, archivo o servicio interno.
  - Escritura controlada: Registro, actualización, creación de eventos en calendario o envío de correos, siempre con confirmación previa.
  - Utilidades complementarias: Consulta a una API externa, generación de códigos, cálculos, formato de datos o procesamiento auxiliar.
- Entorno de producción: Workflow publicado con URL de producción. Las URLs de prueba solo se usan durante el desarrollo.
- Descripción restrictiva: Especificar en cada herramienta cuándo debe usarse, qué parámetros exige y qué tiene prohibido hacer.

### 3.2 Interfaz en Streamlit
- Arquitectura: Se ejecuta en el mismo entorno que n8n y lo invoca por la dirección interna del servicio. Las URL públicas solo se usan para abrir la interfaz en el navegador.
- Cliente delgado: La extracción, validación y generación de archivos se realizan en la aplicación. n8n se encarga del razonamiento y la persistencia.
- Componentes mínimos:
  - Conversación con historial.
  - Panel de evidencia del grounding con la respuesta cruda.
  - Formulario de escritura con confirmación explícita (sin la cual no se envía nada).
  - Manejo de estados vacío, cargando y error en español.
- Seguridad: Sin secretos en el repositorio. Las URL y credenciales solo se configuran por variables de entorno o por la barra lateral.

### 3.3 Aplicación de SDD
El repositorio debe contener, adaptados al problema elegido:
- SPEC.md: Objetivo, alcance, historias de usuario y criterios de aceptación medibles.
- PLAN.md: Arquitectura, decisiones con su justificación, contratos de las interfaces y riesgos.
- TASKS.md: Tareas ordenadas, cada una con su evidencia de cierre.
- AGENTS.md: Cómo ejecutar el proyecto y reglas de trabajo para agentes.
- skills/: Al menos dos fichas reutilizables con el conocimiento propio del proyecto.

## 4. Estructura del repositorio a entregar
```text
Proyecto-Final-NombreEquipo/
├── README.md
├── SPEC.md
├── PLAN.md
├── TASKS.md
├── AGENTS.md
├── Presentacion.pdf (y archivo fuente)
├── n8n/
│   └── workflow.json
├── app/
│   ├── app.py
│   ├── requirements.txt
│   └── .env.example
├── skills/
└── evidencias/
```

## 5. Presentación (Máximo 10 diapositivas)
1. Problema de negocio y usuarios afectados.
2. Proceso actual y costo del problema.
3. Propuesta: Qué hace el agente y qué no hace.
4. Demostración del flujo completo.
5. Diseño en n8n: Nodos, memoria, herramientas y razón de esa topología.
6. Diseño SDD: Del SPEC a las tareas, decisiones importantes y opciones descartadas.
7. Grounding y controles: Fuentes de verdad, confirmación de escritura y manejo de errores.
8. Evaluación: Criterios del SPEC y pruebas realizadas.
9. Limitaciones y trabajo futuro.
10. Reparto del equipo y enlaces al repositorio y a la demostración.

## 6. Demostración en vivo (Duración máxima: 10 minutos)
1. Conversación con memoria en la misma sesión y cambio de sesión para una conversación nueva.
2. Consulta real contra la fuente de datos del equipo.
3. Control de escritura: Intento de escritura sin confirmación (sin efecto en el sistema) y escritura con confirmación con persistencia verificable.
4. Integración diferenciadora: Uso de la función distintiva del proyecto.
5. Artefacto final: Obtención del resultado desde Streamlit (reporte, registro, correo, evento o código generado, según el caso).

## 7. Criterios de Evaluación
- 30% — Problema y propuesta: Relevancia, claridad del alcance y uso justificado del modelo de lenguaje.
- 30% — Sistema en funcionamiento: Contrato estable, grounding real, escritura segura y demostración completa.
- 20% — SDD e ingeniería: El SPEC dirige el código, trazabilidad entre tareas y evidencia, y repositorio ordenado.
- 20% — Presentación y defensa: Explicación de las decisiones en n8n y en SDD, y respuestas a las preguntas de diseño.
