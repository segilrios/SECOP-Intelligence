# T18 — Estado parcial

Los tests con oportunidades sintéticas comprueban que una afinidad superior al umbral produce una alerta y un borrador parcial, que sus identificadores son estables para la misma versión y cambian al modificarse el registro fuente. La vigencia y la habilitación se mantienen por verificar. El radar muestra estas coincidencias tras una consulta del usuario.

Se preparó una función interna que verifica la versión empresarial y el proceso antes de insertar borrador y alerta en una transacción PostgreSQL, e invalida borradores automáticos anteriores. No existe una ejecución programada conectada a esta función y la transacción, los permisos, el reintento y la concurrencia no se han probado en PostgreSQL real. No se ha implementado envío de notificaciones externas.
