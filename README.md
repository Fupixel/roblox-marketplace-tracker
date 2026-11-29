# Fupixel Marketplace Tracker 1.1.0

GitHub Actions consulta el catálogo V2 oficial con la taxonomía original, cada cinco minutos (sujeto a retrasos). El secreto existente DISCORD_WEBHOOK_URL se conserva; nunca se añade al código.

## Uso
En Actions > Roblox Marketplace Tracker > Run workflow:
- test_only: prueba de conexión.
- test_article: envía un artículo real de state.json, claramente marcado como prueba. No modifica el estado. No marques ambos.
- Ambos desmarcados: consulta normal.

## Cobertura
Empieza con una página (30 resultados), aumenta una página por 12 consultas exitosas hasta cinco (150), con 5 segundos entre páginas. Cada sexta consulta intenta incluir fuera de venta; su cobertura y filtros dependen de Roblox. HTTP 429 detiene el escaneo, reduce cobertura y guarda una pausa de al menos 30 minutos. Los artículos ausentes no se consideran agotados. Los artículos históricos encontrados durante la ampliación se incorporan sin avisos; los nuevos con fecha de creación desde el 29 de noviembre de 2026 generan avisos. Esto no garantiza detectar artículos antiguos recién puestos a la venta si nunca fueron registrados.

state.json conserva los artículos ya conocidos; tracker_control.json conserva el ritmo y la pausa. No se necesita PC encendido. Nombres y descripciones dependen de la localización que devuelva Roblox. Los descuentos Plus se separan del precio base cuando la API los informa. Imágenes sujetas a disponibilidad del servicio de miniaturas. Si Discord recibe un mensaje pero falla el guardado en Git, puede repetirse. No se realizan compras.
