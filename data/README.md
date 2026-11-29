# Directorios persistentes
`raw/secop` lotes API, `incoming` fuentes externas, `empresa/empresa.csv` único CSV real, `processed` opcional, `rejected` cuarentena, `outputs` exportaciones, `logs` auditoría. El monitor excluye outputs/logs y archivos .part. No copiar fixture como si fuera fuente empresarial real. El agente no escribe CSV. Configurar mounts y permisos. Ver diseno/DATOS_INGESTA.md.
