# T06 — Estado parcial

La función `secop.confirm_proposal` valida sesión, acción, caducidad, versión, hash recalculado e idempotencia, dentro de una transacción PostgreSQL. Su ejecución se restringe al rol `secop_approver` sin login y no existe endpoint de aprobación habilitado.

Con pglast 7.25 se analizaron sintácticamente las 24 sentencias del esquema, la migración de confirmación y el cuerpo PL/pgSQL. Este análisis no ejecuta la base de datos. Quedan pendientes identidad autenticada, integración con UI, semántica real de vigencia/adendas, y pruebas con PostgreSQL de concurrencia, permisos, fallos y replay.

## Prueba transaccional aislada — 2026-11-29

Se ejecutó `confirm_proposal` con `secop_approver` sobre registros sintéticos en una transacción PostgreSQL revertida. La primera confirmación y el replay devolvieron éxito, había exactamente un registro durante la prueba y una sesión distinta fue rechazada. La función aún no tiene un webhook de producción con identidad autenticada ni pruebas de concurrencia.

Se preparó `confirmacion_orquestada.json` inactivo con parámetros SQL ligados y un guardia que devuelve identidad no disponible. La ruta todavía no está conectada al dashboard y no puede confirmar mientras no se implemente la autenticación real.

## Aprobación local integrada — 2026-11-30

Se habilitó un aprobador local con contraseña PBKDF2, limitación de intentos y sesión de una hora. La contraseña se transmite solo al workflow de aprobación, que no almacena datos de ejecución. El dashboard exige una casilla explícita y registra un borrador parcial para seguimiento, sin afirmar habilitación ni presentación de oferta.

Se probó con un proceso sintético aislado el recorrido Streamlit → n8n → processing → PostgreSQL. Sin casilla no se ejecutó POST de confirmación. Con casilla se registró exactamente una confirmación y se obtuvo un recibo. Se rechazaron sesión ajena, sesión vencida, acción vencida, ausencia de confirmación, cambio de la fuente y nueva adenda. Cuatro confirmaciones concurrentes y un replay devolvieron un único recibo. Los registros de prueba se retiraron por sus identificadores únicos.

El cambio de CSV o de su mapeo entre preparación y confirmación también se probó: la operación se revirtió y la acción permaneció pendiente. Para un proceso no sincronizado o con una consulta anterior a 30 segundos, n8n consulta SECOP por ID e importa el registro antes de presentar la revisión. Las credenciales, tokens y respuestas de este workflow no se guardan en ejecuciones de n8n.

## Consulta posterior y cierre de sesión — 2026-11-30

La pestaña Registros consulta los recibos y borradores ya confirmados por el aprobador local. Una prueba aislada confirmó un borrador sintético, lo recuperó después de volver a autenticarse con otra sesión y verificó que el token anterior fue rechazado tras cerrar sesión. Las filas creadas exclusivamente para la prueba se retiraron por sus identificadores. El acceso corresponde a una cuenta local única y no ofrece separación entre varios aprobadores.

Se probó aparte una oportunidad real hasta borrador revisable sin confirmar. La autenticación es de un único aprobador local, no un sistema multiusuario. Falta validar la vigencia oficial y completar las brechas antes de una decisión comercial de fondo.
