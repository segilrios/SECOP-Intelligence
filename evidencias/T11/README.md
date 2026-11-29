# T11 — Estado parcial

Las pruebas calculan mediana y percentiles lineales para un conjunto sintético de cuatro importes positivos (10, 20, 30, 40), con mediana 25 y percentil 25 igual a 17,5. Filtran por modalidad, categoría, alcance y fechas, excluyen ceros y preservan IDs de contrato.

No hay aún conexión de este cálculo a cohortes reales de PostgreSQL ni validación de la relación proceso–contrato. El radar incorpora TF-IDF léxico con un vocabulario manual pequeño y pruebas de sinónimos sintéticos. La afinidad es orientativa, no es un modelo semántico entrenado ni una probabilidad.
