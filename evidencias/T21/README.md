# T21 — QA, restauración y confianza HTTPS (parcial)

Fecha: 2026-11-30.

## Pruebas

- Suite completa: `.venv/bin/python -m pytest -q` — **119 passed**, una advertencia de deprecación de `starlette`.
- Compilación: `.venv/bin/python -m py_compile app/app.py processing/*.py` — pasó.
- Validador del paquete: `python3 scripts/validar_paquete.py` — pasó.
- JSON n8n: 25 archivos parseados correctamente; nueve son definiciones vigentes y dieciséis son referencias archivadas.
- Escaneo local de patrones de secretos sobre fuentes versionables — 0 coincidencias. `gitleaks` no está instalado; no se instaló ninguna dependencia.
- Integración activa: `SECOP oportunidades, radar y borradores v4` (58 nodos, ID `P102bXLHPuOmvwkt`) respondió 200 para `CO1.REQ.4431013`; la generación narrativa quedó bloqueada y devolvió cinco secciones vacías con `modelInvoked=false`. No se consumieron tokens en esa rama. Dashboard y UI n8n respondieron HTTP 200; no hubo inspección visual del dashboard. Detalle en T19/T20.
- El agente `chat-control` respondió HTTP 200 con Gemini 3.7; `secop.evidence` registró una consulta de herramienta `empresa` con fuente sintética a las 11:50 UTC. Es una interacción única, no una validación multivuelta.

## Restauración PostgreSQL

Se hizo un `pg_dump` custom de la base `secop` a `/tmp/secop_restore_smoke_20261130.dump`, modo `0600`, 149.621 bytes, SHA-256 `131bb5bf997a9ad8100d7f336160219474b3423225af9a94bd9b35dce54672dc`. Se restauró con `pg_restore --exit-on-error` en un Postgres 16.9 desechable, aislado en tmpfs y sin puertos publicados. Los conteos de filas de las 20 tablas del esquema `secop` coincidieron. El contenedor temporal se eliminó; el volumen productivo no se modificó.

La copia temporal contiene los datos locales de la base; no se incluyó en Git ni se copió a otro equipo. El backup fue creado para esta verificación.

## Restauración de n8n

Se detuvo brevemente el contenedor n8n para tomar una instantánea estable de la base, sin modificar las filas productivas. El dump PostgreSQL custom se conserva localmente en `data/backups/n8n/n8n-2026-11-30.dump`, permisos `0600`, 4.833.411 bytes, SHA-256 `7ce8915e39b51aebf27fe5336718bbb8517e11f2e1cd51ba82d12755b48c1bf8`. Está excluido de Git. Se restauró con `pg_restore --exit-on-error --no-owner` en un contenedor PostgreSQL 16.9 aislado, con `tmpfs` y sin puertos publicados. La copia restaurada y la base en pausa coincidieron en 39 tablas, 21 workflows, 2 filas de credenciales cifradas, 321 ejecuciones y 321 filas de datos de ejecución. El contenedor de prueba se eliminó y n8n se reinició; su UI respondió HTTP 200.

La restauración confirma que el dump trae workflows, referencias/cifrado de credenciales y ejecuciones. No se levantó una instancia n8n aislada contra el dump para probar descifrado de credenciales con `N8N_ENCRYPTION_KEY`; por tanto, no se afirma una restauración integral de aplicación. La recuperación de credenciales requiere conservar el `.env` local con la misma clave de cifrado; ese archivo no se copia ni se versiona.

La auditoría encontró 9 workflows activos y 12 inactivos con ejecuciones asociadas. Posteriormente se eliminaron los 12 inactivos y su historial asociado de la instancia. Antes se guardó `data/backups/n8n/n8n-before-cleanup.dump`, modo `0600`, excluido de Git; este respaldo fue listado, pero no restaurado integralmente. Tras la limpieza se verificaron 9 workflows activos y 265 ejecuciones. La deduplicación exige proceso vigente y usa clave/versionado con conflicto ignorado; sincronización y alertas corre cada 6 horas. El trigger de sincronización empresarial se corrigió en la base activa a `minutesInterval=5`, alineado con el JSON versionado; n8n se reinició y registró el workflow activo. Aún falta verificar un ciclo autónomo cronometrado.

Comparación de nueve workflows con el repositorio: mismos nodos y conexiones; se restauraron parámetros vacíos de nodos de respuesta en sincronización empresarial y aprobación, conservando credenciales. Solicitudes sin token a sincronización empresarial y acceso de aprobación respondieron HTTP 401 con JSON. La prueba en vivo de la demostración sintética para `CO1.REQ.4431013` respondió HTTP 200 con cinco secciones no vacías con fuentes, `modelInvoked=true`, `narrativeStatus=needs_human_review` y `submissionAllowed=false`.

Chrome headless verificó el título, las pestañas y el formulario visual de escenarios en `https://localhost:8443`; dashboard y `/_stcore/health` respondieron HTTP 200.

## CA local de Caddy

- Certificado público: `data/security/caddy-local-root.crt` (no se versiona).
- Sujeto/emisor: `CN=Caddy Local Authority - 2026 ECC Root`.
- SHA-256: `77:3B:A6:59:8D:07:F0:F0:E7:CC:0E:22:FE:BF:B1:34:AA:FD:05:8C:38:51:79:2B:6F:5B:CB:55:39:3B:A4:BE`.
- HTTPS se verificó con `curl --cacert data/security/caddy-local-root.crt https://localhost:8443/`: HTTP 200, TLS verify result 0.
- `certutil` no está en PATH. El almacén NSS del usuario existe en `~/.local/share/pki/nssdb`; no se instaló ningún paquete global ni se tocó el trust store del sistema.

Importación por terminal, cuando `certutil` esté disponible:

```bash
certutil -A \
  -d "sql:$HOME/.local/share/pki/nssdb" \
  -n "SECOP Intelligence Caddy Local Root 2026" \
  -t "C,," \
  -i data/security/caddy-local-root.crt
certutil -L -d "sql:$HOME/.local/share/pki/nssdb" \
  -n "SECOP Intelligence Caddy Local Root 2026"
```

También puede importarse de forma gráfica sin `certutil`:
- **Google Chrome:** abrir `chrome://certificate-manager/localcerts/usercerts` (o **Configuración → Privacidad y seguridad → Seguridad → Gestionar certificados → Autoridades → Importar**), seleccionar `data/security/caddy-local-root.crt`, marcar la confianza para identificar sitios web y reiniciar Chrome.
- **Mozilla Firefox:** abrir **Ajustes → Privacidad y seguridad → Certificados → Ver certificados → Autoridades → Importar**, seleccionar `data/security/caddy-local-root.crt`, marcar **Confiar en esta CA para identificar sitios web** y reiniciar Firefox ([Set up Certificate Authorities in Firefox](https://support.mozilla.org/en-US/kb/setting-certificate-authorities-firefox)).

Después de importar en cualquiera de los dos navegadores, abrir `https://localhost:8443`.

## Límite

La CA ya está extraída y el certificado valida TLS cuando se proporciona explícitamente; `certutil` no está instalado en el sistema y no se modificó el almacén global ni los perfiles del navegador automáticamente, por lo que queda pendiente la importación manual en Chrome o Firefox por parte del usuario. La restauración probó la base `secop`; no fue una restauración completa del volumen n8n ni de credenciales cifradas.

## Auditoría final de salud y sincronización — 2026-12-01

- **Auditoría de los 9 workflows activos en n8n**: comparación nodo a nodo entre PostgreSQL (`n8n.workflow_entity`) y `n8n/workflows/*.json`; se detectó y reparó el desfase residual de `vUB761mlvy31FoFk` (`confirmacion_orquestada.json`), logrando alineación completa (`0` diferencias en los 9 workflows activos) y reinicio limpio con HTTP `200`.
- **Contenedores y conectividad**: `postgres` (`healthy`), `processing`, `n8n`, `streamlit` y `proxy` arriba; `curl --cacert data/security/caddy-local-root.crt -sI https://localhost:8443` → `HTTP/2 200`; `curl -sI http://127.0.0.1:5679` → `HTTP/1.1 200 OK`.
- **Validaciones automatizadas y estructurales**:
  - `.venv/bin/python -m pytest -q` → **181 passed, 2 warnings**.
  - `python3 -m py_compile app/app.py processing/*.py` → pasó sin errores.
  - `python3 scripts/validar_paquete.py` → `OK: estructura, JSON, 32 criterios, 23 tareas, 6 prompts y skills`.
  - `docker compose config --quiet` → exit code `0`.
  - Integridad de fuentes locales verificada sin cambios de SHA-256 (`empresa.csv` `bca78bc85c91...`, `BD_Contratista_SECOP_Masiva.xlsx` `47061beaa85a...`).
