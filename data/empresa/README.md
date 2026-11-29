Colocar aquí el CSV real (`empresa.csv`). No se entregó al preparar este paquete. El único ejemplo sintético está en tests/fixtures/empresa_fixture.csv; su estructura NO presupone las columnas reales. Ajustar mapeo T04. Mantener archivo en sólo lectura y fuera de Git.

`empresa_dummy.csv` contiene datos ficticios de prueba. Para usarlo establezca `COMPANY_FILE=empresa_dummy.csv` en `.env`. El modo normal espera `empresa.csv`; el mapeo y las unidades del archivo real deben verificarse antes de utilizarlo. El ejemplo nunca reemplaza el archivo real.
