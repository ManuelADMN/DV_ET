"""Carga verificada y modelos compartidos por la vista y sus CSV."""

import json
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from urllib.parse import urlencode

from src.model import (Catalog, FICTION, MOVIE, ORIGINAL, SERIES, SHORT, SOURCES, THRESHOLDS,
                       USA, YEARS, Scope, digest, finance, rank, ratio, read_sources)
from src.run_audit import VERSION, json_bytes

ORIGINS = {ORIGINAL: 'Metadatos de origen', FICTION: 'Proyectos ficticios', '': 'Todos los orígenes'}
FORMATS = {'': 'Todos los formatos', MOVIE: 'Película', SERIES: 'Serie', SHORT: 'Cortometraje ficticio'}
PAGE_SIZE = 12
EMPTY = 'Sin datos'
RANK_COLUMNS = ('Puesto', 'Título', 'Nota/10', 'Votos', 'Cambio frente a 10 votos', 'contenido_id')
TITLE_COLUMNS = ('contenido_id', 'Título', 'Origen', 'Formato', 'Año', 'Presupuesto USD', 'Taquilla USD')
EXTRACT_COLUMNS = ('contenido_id', 'Título', 'Presupuesto copia USD', 'Presupuesto de origen USD', 'Estado de presupuesto')
CROSS_COLUMNS = ('contenido_id', 'Título', 'País de producción', 'Género', 'Géneros cruzados del ID')


@lru_cache(maxsize=1)
def _catalog(sources):
    return Catalog(read_sources(dict(sources)))


def read_publication(root):
    evidence = root / 'evidence'
    release = json.loads((evidence / 'release.json').read_bytes())
    validation = (evidence / 'validation.json').read_bytes()
    anomalies = (evidence / 'anomalies.csv').read_bytes()
    checks = json.loads(validation)
    core = {key: value for key, value in release.items()
            if key not in ('version', 'sources', 'validation_sha256', 'anomalies_sha256')}
    if (release['version'] != VERSION or checks['version'] != VERSION or checks['passed'] is not True
        or checks['total'] != checks['passed_count'] or checks['total'] != len(checks['checks'])
        or not checks['checks'] or not all(r['passed'] is True for r in checks['checks'])
        or release['sources'] != SOURCES or checks['sources'] != SOURCES
        or release['validation_sha256'] != digest(validation) or release['anomalies_sha256'] != digest(anomalies)
        or checks['results_sha256'] != digest(json_bytes(core))):
        raise ValueError('La versión, los resultados o sus huellas no coinciden.')
    payloads = tuple((name, (root / 'data' / name).read_bytes()) for name in SOURCES)
    if any(digest(payload) != SOURCES[name] for name, payload in payloads):
        raise ValueError('Las huellas de los ZIP no coinciden.')
    return _catalog(payloads), release, validation, anomalies


def fmt(value, places=0):
    if value is None:
        return EMPTY
    if hasattr(value, 'numerator') and hasattr(value, 'denominator'):
        value = Decimal(value.numerator) / Decimal(value.denominator)
    value = Decimal(value).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    return f'{value:,.{places}f}'.translate(str.maketrans(',.', '.,'))


def percent(n, total, places=1):
    fraction = ratio(n, total)
    return f'{fmt(fraction * 100, places)}%' if fraction is not None else EMPTY


def millions(n, count):
    amount = ratio(n, count * 1_000_000)
    return f'US${fmt(amount, 2)} M' if amount is not None else EMPTY


def country_label(country):
    return 'Estados Unidos' if country == USA else country


@dataclass(frozen=True)
class Query:
    view: str = 'dictamen'
    scope: Scope = Scope()
    case: str = 'AUD03'
    threshold: int = 10
    page: int = 1

    @classmethod
    def parse(cls, params, catalog):
        def value(key, default=''):
            return params.get(key, [default])[-1]

        def choice(item, options, default):
            return item if item in options else default

        def numeric(item, default):
            return int(item) if item.isascii() and item.isdecimal() and len(item) <= 6 else default

        view = choice(value('vista'), ('dictamen', 'evidencia', 'escenarios'), 'dictamen')
        origin = choice(value('origen', ORIGINAL), ORIGINS, ORIGINAL)
        form = choice(value('formato'), FORMATS, '')
        country = choice(value('pais'), catalog.country_ids, '')
        year = numeric(value('anio'), None)
        case = choice(value('caso'), (f'AUD{i:02d}' for i in range(1, 13)), 'AUD03')
        threshold = choice(numeric(value('votos'), 10), THRESHOLDS, 10)
        page = max(1, numeric(value('pagina'), 1))
        return cls(view, Scope(origin, form, year, country), case, threshold, page)

    def url(self, **changes):
        values = {'vista': self.view, 'origen': self.scope.origin, 'formato': self.scope.kind,
                  'anio': self.scope.year or '', 'pais': self.scope.country, 'caso': self.case,
                  'votos': self.threshold, 'pagina': self.page}
        values.update(changes)
        return '/?' + urlencode(values)

    def active_filters(self):
        scope = self.scope
        year = scope.year
        year_label = 'Todos los años' if year is None else str(year)
        if year is not None and year not in YEARS:
            year_label += ' (fuera del intervalo)'
        return [ORIGINS[scope.origin], FORMATS[scope.kind], year_label, country_label(scope.country) or 'Todos los países']


class Dashboard:
    def __init__(self, catalog, release, query):
        self.catalog = catalog
        self.release = release
        self.query = query
        self.titles = catalog.filter(query.scope)
        self.fin = finance(self.titles)
        self._ranked = {}

    def extract_detail(self):
        sample = {r['contenido_id']: r for r in self.catalog.tables['extract']}
        return sorted((t.id, t.name, int(Decimal(sample[t.id]['presupuesto_usd_copia_auditar'])), t.budget,
                       'Reportado' if t.budget is not None else 'Faltante') for t in self.catalog.extract_movies())

    def cross_detail(self):
        rows = self.catalog.country_genre_rows(self.catalog.filter(Scope()), USA)
        factors = Counter(r[0] for r in rows)
        return sorted((*r, factors[r[0]]) for r in rows)

    def title_detail(self):
        return sorted((t.id, t.name, ORIGINS[t.origin], FORMATS[t.kind], t.year, t.budget, t.revenue)
                      for t in self.titles)

    def case_detail(self):
        if self.query.case == 'AUD03':
            return EXTRACT_COLUMNS, self.extract_detail(), 'extracto-g05-peliculas-cohorte-fija'
        if self.query.case == 'AUD06':
            return CROSS_COLUMNS, self.cross_detail(), 'eeuu-cruce-pais-genero-origen-cohorte-fija'
        return TITLE_COLUMNS, self.title_detail(), 'catalogo-filtros-activos'

    def yearly(self):
        grouped = {year: [] for year in YEARS if self.query.scope.year in (None, year)}
        for title in self.titles:
            if title.kind == MOVIE:
                grouped[title.year].append(title)
        return [(year, details['budget_n'], details['movies'])
                for year, titles in grouped.items() if (details := finance(titles))['movies']]

    def ranked(self, minimum):
        if minimum not in self._ranked:
            self._ranked[minimum] = rank(self.titles, minimum)
        return self._ranked[minimum]

    def ranking(self):
        minimum = self.query.threshold
        current = self.ranked(minimum)
        reference = self.ranked(10)
        positions = {t.id: i for i, t in enumerate(reference[:5], 1)}
        top = []
        for i, title in enumerate(current[:5], 1):
            before = positions.get(title.id)
            change = 'Sin cambio' if before == i else (f'{before} → {i}' if before else 'Entra al top 5')
            top.append((i, title.name, title.rating, title.votes, change, title.id))
        return len(current), top, [t for t in reference[:5] if t.id not in {r[-1] for r in top}]


def paginate(rows, page):
    pages = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(page, pages)
    start = (page - 1) * PAGE_SIZE
    return rows[start:start + PAGE_SIZE], page, pages, start


def csv_safe(value):
    if isinstance(value, str) and value.lstrip(' \t\r\n').startswith(('=', '+', '-', '@')):
        return "'" + value
    return value


def export_data(model, export):
    if export == 'ranking':
        _, rows, _ = model.ranking()
        scope = ' / '.join(model.query.active_filters())
        return RANK_COLUMNS + ('Umbral de votos', 'Filtros', 'Procedencia'), [
            (*row, model.query.threshold, scope, 'Votos y notas de origen; ranking derivado') for row in rows], 'ranking'
    if export == 'catalogo':
        headers, rows, scope = TITLE_COLUMNS, model.title_detail(), 'catalogo-filtros-activos'
    else:
        headers, rows, scope = model.case_detail()
        if export == 'pagina':
            rows, _, _, _ = paginate(rows, model.query.page)
    filters = ' / '.join(model.query.active_filters()) if scope == 'catalogo-filtros-activos' else scope
    return headers + ('Alcance de exportación',), [(*row, filters) for row in rows], scope
