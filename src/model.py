"""Modelo compartido por el dashboard, el cálculo de auditoría y el notebook."""

import csv
import io
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from zipfile import ZipFile

ORIGINAL = 'archivo_original_no_verificado'
FICTION = 'proyecto_cortometraje_ficticio_sintetico'
USA = 'United States of America'
FLOW = 'MOV_1280407'
MOVIE = 'Movie'
SERIES = 'TV Show'
SHORT = 'Fictional Project'
YEARS = range(2010, 2026)
THRESHOLDS = (0, 10, 50)
SOURCES = {
    'BASE_COMUN.zip': 'f1105084400cf8cb57b4f2bb981c87ec25a3f9049aaeca1ef2397f71be0584c4',
    'G05_AUDITORIA_KPI.zip': '6613acea85ffdd7a8fc32e8aa7474e0af08b09fd1438fd7f2af289bdeeb207e3',
}
TABLES = {
    'catalog': 'catalogo_audiovisual_2_0', 'countries': 'contenido_pais',
    'genres': 'contenido_genero', 'languages': 'contenido_idioma',
    'country_dim': 'dim_paises', 'language_dim': 'dim_idiomas',
    'series_cost': 'costos_series_estimados_SIM', 'dictionary': 'DICCIONARIO_CAMPOS',
    'extract': 'extracto_kpis_auditoria', 'claims': 'afirmaciones_dashboard_heredado',
}


def digest(payload):
    return sha256(payload).hexdigest()


def read_sources(payloads):
    tables = {}
    for key, name in TABLES.items():
        folder = 'G05_AUDITORIA_KPI' if key in ('extract', 'claims') else 'BASE_COMUN'
        with ZipFile(io.BytesIO(payloads[folder + '.zip'])) as archive:
            with archive.open(f'{folder}/{name}.csv') as raw:
                reader = csv.DictReader(io.TextIOWrapper(raw, encoding='utf-8-sig', newline=''))
                rows = list(reader)
                if not rows or len(set(reader.fieldnames)) != len(reader.fieldnames):
                    raise ValueError(f'Encabezado o tabla inválidos: {name}')
                if any(None in row or None in row.values() for row in rows):
                    raise ValueError(f'Filas con longitud inválida: {name}')
                tables[key] = rows
    return tables


def number(value):
    return Decimal(value) if value else None


def integer(value):
    parsed = number(value)
    if parsed is None:
        return None
    if not parsed.is_finite() or parsed != parsed.to_integral_value():
        raise ValueError(f'Se esperaba un entero: {value}')
    return int(parsed)


@dataclass(frozen=True)
class Title:
    id: str
    name: str
    origin: str
    kind: str
    year: int
    budget: int | None
    revenue: int | None
    rating: Decimal | None
    votes: int | None

    @classmethod
    def from_row(cls, r):
        return cls(r['contenido_id'], r['titulo'], r['origen_registro'], r['tipo_origen'],
                   int(r['anio_estreno']), integer(r['presupuesto_usd_fuente']),
                   integer(r['recaudacion_usd_fuente']), number(r['voto_promedio_fuente']),
                   integer(r['votos_numero_fuente']))


@dataclass(frozen=True)
class Scope:
    origin: str = ORIGINAL
    kind: str = ''
    year: int | None = None
    country: str = ''


class Catalog:
    def __init__(self, tables):
        self.tables = tables
        self.titles = {title.id: title for title in map(Title.from_row, tables['catalog'])}
        self.countries = defaultdict(set)
        self.country_ids = defaultdict(set)
        self.genres = defaultdict(set)
        for row in tables['countries']:
            self.countries[row['contenido_id']].add(row['pais_produccion'])
            self.country_ids[row['pais_produccion']].add(row['contenido_id'])
        for row in tables['genres']:
            self.genres[row['contenido_id']].add(row['genero'])

    def filter(self, scope):
        members = self.country_ids.get(scope.country, set())
        return [t for t in self.titles.values()
                if (not scope.origin or t.origin == scope.origin)
                and (not scope.kind or t.kind == scope.kind)
                and (scope.year is None or t.year == scope.year)
                and (not scope.country or t.id in members)]

    def presence(self, titles):
        return Counter(country for title in titles for country in self.countries.get(title.id, ()))

    def extract_movies(self):
        return [self.titles[row['contenido_id']] for row in self.tables['extract']
                if self.titles[row['contenido_id']].kind == MOVIE]

    def country_genre_rows(self, titles, country):
        return [(t.id, t.name, country, genre) for t in titles
                if country in self.countries.get(t.id, ())
                for genre in sorted(self.genres.get(t.id, ()) or [''])]


def finance(titles):
    movies = [t for t in titles if t.kind == MOVIE]
    budgets = [t.budget for t in movies if t.budget is not None and t.budget > 0]
    return {'movies': len(movies), 'budget_n': len(budgets),
            'revenue_n': sum(t.revenue is not None and t.revenue > 0 for t in movies),
            'both_n': sum(t.budget is not None and t.budget > 0 and
                          t.revenue is not None and t.revenue > 0 for t in movies),
            'budget_sum': sum(budgets)}


def ratio(numerator, denominator):
    return Fraction(numerator, denominator) if denominator else None


def rank(titles, minimum):
    return sorted((t for t in titles if t.kind == MOVIE and t.rating is not None
                   and t.votes is not None and t.votes >= minimum),
                  key=lambda t: (-t.rating, -t.votes, t.id))


def title_record(t):
    return {'contenido_id': t.id, 'titulo': t.name, 'origen_registro': t.origin,
            'tipo_origen': t.kind, 'anio_estreno': t.year,
            'presupuesto_usd_fuente': t.budget, 'recaudacion_usd_fuente': t.revenue,
            'voto_promedio_fuente': str(t.rating) if t.rating is not None else None,
            'votos_numero_fuente': t.votes}


def csv_bytes(headers, rows):
    stream = io.StringIO(newline='')
    writer = csv.writer(stream)
    writer.writerow(headers)
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8-sig')
