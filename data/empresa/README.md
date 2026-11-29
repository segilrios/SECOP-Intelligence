Colocar aquí el CSV real (`empresa.csv`). No se entregó al preparar este paquete. El único ejemplo sintético está en tests/fixtures/empresa_fixture.csv; su estructura NO presupone las columnas reales. Ajustar mapeo T04. Mantener archivo en sólo lectura y fuera de Git.

`empresa_dummy.csv` contiene datos ficticios de prueba. Para usarlo establezca `COMPANY_FILE=empresa_dummy.csv` en `.env`. El modo normal espera `empresa.csv`; el mapeo y las unidades del archivo real deben verificarse antes de utilizarlo. El ejemplo nunca reemplaza el archivo real.

El esquema soportado actualmente utiliza UTF-8, comas y cabeceras `tipo,id,descripcion,unidad,cantidad,costo_unitario_cop,fecha,monto_cop`. `tipo` admite `inventario`, `real`, `proyectado` y `saldo_inicial`; las fechas usan `AAAA-MM-DD` y los importes se expresan en COP. `inventario` necesita identificador, descripción, unidad, cantidad, costo unitario y fecha. Los movimientos de caja necesitan identificador, descripción, fecha y monto con signo. Hay como máximo un saldo inicial. No se infiere el saldo cuando falta.

`config/company_mapping.example.json` documenta el mapeo de ejemplo. El parser actual utiliza ese esquema y no carga todavía un mapeo configurable. Si el CSV real usa otros nombres, delimitador o convenciones, adaptarlo requiere inspeccionar su formato y modificar el parser y las pruebas; el original se conserva.
