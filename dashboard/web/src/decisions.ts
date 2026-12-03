export const indicators = [
  { condition: "Publicar por título único y distinguir los proyectos ficticios.", link: "Ver qué se cuenta", case: "AUD01" },
  { condition: "Mostrar cuántas películas reportan cada dato financiero.", link: "Ver cobertura por dato", case: "AUD04" },
  { condition: "Mostrar la media de montos informados con su cobertura.", link: "Revisar el promedio", case: "AUD03" },
  { condition: "Contar cada título una vez dentro de cada país.", link: "Cómo contar por país", case: "AUD06" },
  { condition: "Mostrar nota y votos. Probar 50 para preselección.", link: "Comparar umbrales", case: "AUD07" },
] as const

export const evidenceTopics = [
  { label: "Catálogo y alcance", cases: ["AUD01", "AUD06", "AUD08"] },
  { label: "Presupuesto y taquilla", cases: ["AUD03", "AUD04", "AUD12"] },
  { label: "Valoraciones y audiencia", cases: ["AUD07", "AUD10", "AUD05"] },
  { label: "Programación y disponibilidad", cases: ["AUD02", "AUD09", "AUD11"] },
] as const

export const caseTitles: Record<string, string> = {
  AUD01: "Títulos del catálogo", AUD02: "Temporadas de series", AUD03: "Presupuesto promedio",
  AUD04: "Cobertura de taquilla", AUD05: "Espectadores y popularidad", AUD06: "Presencia por país",
  AUD07: "Valoración y votos", AUD08: "Composición en 2025", AUD09: "Disponibilidad en plataforma",
  AUD10: "Notas ausentes y ceros", AUD11: "Idioma y doblaje", AUD12: "Retorno financiero de series",
}

export const decisions: Record<string, string> = {
  AUD01: "Publicar el tamaño del catálogo por título único",
  AUD02: "Retirar el recuento de temporadas reales",
  AUD03: "Publicar el promedio con su cobertura",
  AUD04: "Publicar la cobertura de taquilla",
  AUD05: "Retirar el indicador de espectadores",
  AUD06: "Publicar títulos únicos por país",
  AUD07: "Vincular la nota a su respaldo de votos",
  AUD08: "Describir el catálogo seleccionado",
  AUD09: "Retirar la lectura de disponibilidad",
  AUD10: "Conservar las notas desconocidas",
  AUD11: "Retirar la lectura de doblaje disponible",
  AUD12: "Retirar el indicador de retorno de series",
}
