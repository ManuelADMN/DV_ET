"""Dictamen editorial trazado al informe A, pp. 3–5 y 7."""

from .data import fmt, percent


def findings(release):
    s, e, m = (release[k] for k in ('scope', 'finance', 'metadata'))
    f = release['filters']['original']
    return {
        'AUD01': ('Corregir', f"{fmt(s['catalog_titles'])} IDs, {fmt(s['original_titles'])} de origen y {fmt(s['fiction_titles'])} ficticios.",
                  'Publicar IDs distintos con desglose de procedencia.', 'Catálogo completo · COUNT DISTINCT contenido_id'),
        'AUD02': ('Retirar', f"{fmt(s['original_series'])} series con temporadas reales sin informar.",
                  'Retirar temporadas reales. El costo de primera temporada usa proxies.', 'Catálogo, temporadas_reales · costos_series_estimados_SIM'),
        'AUD03': ('Corregir', f"En el catálogo de origen, {fmt(f['budget_n'])} de {fmt(f['movies'])} películas informan presupuesto ({percent(f['budget_n'], f['movies'], 2)}). En la muestra auditada, {e['budget_n']} de {e['movies']} ({percent(e['budget_n'], e['movies'])}).",
                  'Mostrar cobertura y media de montos reportados.', 'Películas de origen y extracto G05 · presupuesto_usd_fuente > 0'),
        'AUD04': ('Corregir', f"{fmt(f['revenue_n'])}/{fmt(f['movies'])} películas con taquilla. La copia convierte {fmt(release['anomaly_counts']['taquilla_usd_copia_auditar'])} faltantes en cero entre todos los tipos.",
                  'Conservar los faltantes como desconocidos.', 'Catálogo y extracto G05 · recaudacion_usd_fuente y taquilla_usd_copia_auditar'),
        'AUD05': ('Retirar lectura', f"Índice medio {m['series_pop_display'].replace('.', ',')} en series y {m['movie_pop_display'].replace('.', ',')} en películas. Razón descriptiva {m['pop_ratio_display'].replace('.', ',')}×.",
                  'Retirar la equivalencia con espectadores. Describir el índice en su propia escala.', 'Registros de origen · popularidad_indice_fuente'),
        'AUD06': ('Corregir', f"{fmt(s['usa_titles'])} IDs en EE. UU. y {fmt(s['usa_cross_rows'])} filas al sumar géneros del cruce ilustrativo.",
                  'Contar cada ID una vez por país y señalar coproducciones.', 'Origen, EE. UU. · contenido_pais y contenido_genero por ID'),
        'AUD07': ('Matizar', f"{release['perfect'][0]} películas con nota 10 tienen {release['perfect'][1]}–{release['perfect'][2]} votos. El top 5 cambia al subir el umbral.",
                  'Mostrar nota y votos. Usar 50 como política propuesta de preselección y 10 para explorar.', 'Películas de origen · voto_promedio_fuente y votos_numero_fuente'),
        'AUD08': ('Matizar', f"En 2025 la muestra registra {fmt(m['movies_2025'])} películas y {fmt(m['series_2025'])} series.",
                  'Reportar solo el catálogo del estudio, seleccionado con cuotas.', 'Catálogo de origen · anio_estreno 2025 y tipo_origen'),
        'AUD09': ('Retirar lectura', f"{fmt(m['origin_dates'])} títulos de origen tienen fecha fuente. La semántica de alta de plataforma carece de acreditación.",
                  'Etiquetar como fecha de origen. Retirar la disponibilidad inferida.', 'Catálogo de origen, fecha_campo_origen · diccionario de campos'),
        'AUD10': ('Corregir', f"{fmt(release['zeros'][0])} registros de origen tienen cero votos y nota ausente. {fmt(release['zeros'][1])} tienen nota reportada igual a cero.",
                  'Preservar ausencias y distinguir los ceros reportados.', 'Catálogo de origen · nota ausente si votos = 0'),
        'AUD11': ('Retirar', f"El puente registra idioma original para {fmt(s['language_rows'])} IDs. Hay {fmt(m['language_pending'])} registros de origen con homologación pendiente.",
                  'Retirar el indicador de doblaje disponible.', 'contenido_idioma y dim_idiomas · idioma original por ID'),
        'AUD12': ('Retirar', f"{fmt(s['original_series'])} series sin presupuesto o taquilla real. El modelo estima el costo de primera temporada.",
                  'Retirar retorno de series y excluir proxies de la cobertura financiera.', 'Catálogo y costos_series_estimados_SIM · simulación basada en episodios y duración proxy'),
    }
