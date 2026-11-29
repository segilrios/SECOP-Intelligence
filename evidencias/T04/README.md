# T04 — Estado parcial

Fecha: 2026-11-29. Se creó `data/empresa/empresa_dummy.csv` con el fixture sintético, protegido por `.gitignore`. Los tests comprueban lectura, hash sin modificación, datos inválidos, separación de movimientos proyectados y saldo real calculado de 900000 COP.

La API interna se inició localmente con un token de prueba. Respondió 200 con dos artículos y saldo real de 900000 COP, 200 con escenario proyectado de 1400000 COP y 401 sin token. El archivo real no se ha recibido. Cuando llegue se validarán sus columnas, unidades y convenciones contra el esquema soportado. La persistencia transaccional de versiones y el workflow de sincronización se han implementado pero no se han probado en PostgreSQL ni en n8n, por ausencia de un daemon Docker accesible y credenciales de ingesta configuradas. La cuarentena conserva una copia y reporte con hash de un archivo rechazado sin modificar el original y se probó con fixtures. La programación y los permisos de la carpeta de cuarentena siguen sin probarse en contenedores.

El mapeo opcional de columnas y tipos se probó con un fixture de delimitador alternativo. Se calcula un hash del mapeo y hay una migración para asociarlo con el hash del archivo; esta migración y la persistencia siguen pendientes de prueba con PostgreSQL.
