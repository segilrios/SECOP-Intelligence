# Arquitectura y flujo integral

```mermaid
flowchart TD
  subgraph AUTO[Automatización n8n]
    S[Schedule Trigger: primera carga y sync] --> HTTP[HTTP Request SECOP + paginación]
    HTTP --> RAW[(data/raw/secop: originales)]
    SCAN[Schedule Trigger 5 min] --> READ[Read Files from Disk + hash]
    RAW --> READ
    IN[(data/incoming)] --> READ
    CSV[(data/empresa/empresa.csv)] --> READ
    READ --> VALID[Extract / Code: validar y normalizar]
    VALID -->|inválido| ERR[Rechazados y logs]
    VALID -->|válido| DB[(PostgreSQL)]
    DB --> STAT[SQL + Python: patrones y comparables]
    STAT --> TRAIN[ML: entrenamiento y validación temporal]
    TRAIN --> MODEL[(Registro modelo o fallback)]
    STAT --> KNOW[(Indicadores versionados)]
    DB --> RADAR[Clasificación UNSPSC + NLP OpenRouter]
    RADAR --> REL{Relevante y potencialmente vigente}
    REL -->|sí| DOC[Pliegos/adendas: extractor app]
    REL -->|no| DONE[Conservar histórico]
  end
  subgraph CHAT[Conversación y herramientas n8n]
    USER[Usuario navegador HTTPS] <--> UI[Streamlit: inicio y chat]
    UI <-->|HTTP interno sessionId chatInput| WH[Webhook v1/chat]
    WH <--> AG[AI Agent]
    OR[OpenRouter Chat Model temp 0] <--> AG
    MEM[(Postgres Chat Memory)] <--> AG
    AG <--> TOOLS[Tools: buscar, histórico, empresa, requisitos, escenarios]
    TOOLS <--> DB
    TOOLS <--> KNOW
    TOOLS <--> MODEL
    TOOLS --> DOC
    DOC --> FEAS[Verificación requisitos + inventario y caja]
    DB --> FEAS
    FEAS --> OK{Datos suficientes y sin incompatibilidad crítica}
    OK -->|no| GAP[Borrador parcial y brechas]
    OK -->|sí| COST[Motor determinista costos y caja]
    COST --> EST[Estimación ML validada o score]
    EST --> OPT[Comparar estrategias y restricciones]
    OPT --> FORM[OpenRouter: propuesta estructurada]
    FORM --> CHECK[Validación de cifras, fuentes y versión]
    CHECK --> DRAFT[(Borradores automáticos)]
    GAP --> DRAFT
    DRAFT --> ALERT[(Alertas deduplicadas)]
    ALERT --> UI
    DRAFT --> UI
    AG --> EVID[output + evidencia cruda + resultado]
    EVID --> UI
    UI --> CONF{Formulario explícito}
    CONF -->|no| NO[Sin POST comercial]
    CONF -->|sí| W2[Webhook confirmar + IF + transacción]
    W2 -->|válido| APPROVED[(Propuesta registrada)]
    W2 -->|rechazado| UI
    APPROVED --> EXPORT[Streamlit: PDF DOCX XLSX ZIP]
    EXPORT --> HUMAN[Revisión y presentación humana]
  end
```

Las flechas representan dependencias lógicas; no todas son conexiones físicas entre nodos. La base se escribe sólo por n8n; el extractor compartido no persiste. El agente puede resolver consultas simples sin ejecutar todo el flujo. La rama autónoma utiliza los mismos subworkflows de evaluación y formulación, sin compartir memoria de usuario. Las alertas y borradores son estado automático del sistema, no registros comerciales aprobados.

## Estados
Proceso: POTENCIALMENTE_VIGENTE / CERRADO / DESCONOCIDO (vigencia oficial verificada aparte). Evaluación: VIABLE_PRELIMINAR / NO_VIABLE / POR_VERIFICAR. Borrador: PARCIAL / LISTO_REVISION / DESACTUALIZADO / APROBADO (aprobación interna, no habilitación). Acción pendiente: PENDING / CONSUMED / EXPIRED / INVALIDATED. Job: QUEUED / RUNNING / SUCCEEDED / FAILED / RETRYING. Alerta: NEW / READ / RESOLVED. Cada resultado con versión, fecha y evidencia. Adenda, vencimiento y cambio de CSV invalidan borrador si afectan su contenido.
