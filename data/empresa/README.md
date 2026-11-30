El archivo `empresa.csv` activo procede del libro sintético del contratista. Los archivos de datos permanecen fuera de Git. El fixture pequeño de `tests/fixtures/empresa_fixture.csv` se usa para pruebas aisladas.

`empresa_dummy.csv` contiene datos ficticios de prueba. Para usarlo establezca `COMPANY_FILE=empresa_dummy.csv` en `.env`. El modo normal espera `empresa.csv`; el mapeo y las unidades del archivo real deben verificarse antes de utilizarlo. El ejemplo nunca reemplaza el archivo real.

El esquema soportado actualmente utiliza UTF-8, comas y cabeceras `tipo,id,descripcion,unidad,cantidad,costo_unitario_cop,fecha,monto_cop`. `tipo` admite `inventario`, `real`, `proyectado` y `saldo_inicial`; las fechas usan `AAAA-MM-DD` y los importes se expresan en COP. `inventario` necesita identificador, descripción, unidad, cantidad, costo unitario y fecha. Los movimientos de caja necesitan identificador, descripción, fecha y monto con signo. Hay como máximo un saldo inicial. No se infiere el saldo cuando falta.

`config/company_mapping.example.json` documenta el mapeo de ejemplo. Para otro formato UTF-8, copiarlo a `config/company_mapping.json` y ajustar delimitador, nombres de columnas y tipos de fila. El servicio lee ese archivo al procesar `empresa.csv` y registra el hash del mapeo junto al hash del CSV. Se admiten fechas `AAAA-MM-DD` e importes decimales en COP. Si las convenciones requieren otra interpretación, adaptar el parser y las pruebas. El original se conserva.

Las cantidades y costos unitarios admiten hasta cuatro decimales y valores absolutos inferiores a 10^16. Los movimientos de caja admiten hasta dos decimales y valores absolutos inferiores a 10^18, de acuerdo con las columnas PostgreSQL previstas. Los valores fuera de rango o que requieran redondeo se rechazan y el archivo original se conserva.

## Libro sintético del contratista

`empresa.csv` puede generarse desde `BD_Contratista_SECOP_Masiva.xlsx` con `.venv/bin/python scripts/convertir_empresa_xlsx.py BD_Contratista_SECOP_Masiva.xlsx data/empresa/empresa.csv --sintetico`. El conversor se niega a sustituir un archivo existente. Guarda todos los registros de las ocho hojas en filas `informacion` con JSON y el hash SHA-256 del libro original. El parser publica las secciones en `companyData` y las persiste en `secop.company_record` con la misma versión empresarial. La opción `--sintetico` etiqueta el origen como sintético y debe usarse únicamente para datos ficticios.

Para la lista operativa de inventario usada por el radar se incluyen únicamente los recursos cuyo `disponibilidad_estado` es `Disponible`. Todos los recursos, incluidos los reservados, agotados y por cotizar, permanecen en la sección `inventario` original. La fuente no indica fecha de corte del inventario y el campo `asOf` es nulo. Los cortes financieros se conservan en su sección original, sin convertir la liquidez informada en saldo inicial ni los cortes en movimientos de caja. El saldo de caja permanece desconocido hasta disponer de un saldo y movimientos apropiados.

El monitoreo de n8n observa el CSV generado, no el libro XLSX. Para una actualización, generar primero otro CSV en una ruta nueva, validar su contenido, darle acceso de lectura al UID 65534 y sustituir `empresa.csv` de forma atómica. El parser calcula el hash del CSV y n8n registra una nueva versión. El asistente solo consulta un resumen limitado de una versión sintética cuyo hash coincida con `ASSISTANT_SYNTHETIC_COMPANY_SHA256`; tras validar una nueva versión, actualizar ese valor y recrear processing para autorizarla.

Para preparar un caso ficticio de vigilancia sin modificar el origen, ejecutar desde la raíz:

```bash
.venv/bin/python -m scripts.ampliar_empresa_sintetica data/empresa/empresa.csv data/empresa/empresa_vigilancia_demo.csv
```

El script exige un origen identificado como sintético, no sobrescribe archivos y añade un corte financiero, capacidad y experiencia ficticios. Guarda el hash del CSV de origen. La salida es un archivo separado: para activarla hay que seguir el procedimiento de sustitución y autorización descrito arriba. Sus registros no acreditan licencias, habilitación, requisitos del pliego ni capacidad de una empresa real; la elegibilidad sigue por verificar.

Con el CSV ampliado activo en la instancia local, el dashboard permite solicitar **Generar propuesta de demostración sintética** para un ID SECOP. La definición actualizada de n8n está activa. La demostración usa la oportunidad consultada y datos ficticios identificados; no acredita elegibilidad ni habilita presentación. Si faltan registros o no coincide la huella, se bloquea.
