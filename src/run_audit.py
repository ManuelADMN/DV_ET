"""Reconstruye la publicación desde los ZIP y registra los controles observados."""

import json
import os
import sys
import tempfile
from collections import Counter
from decimal import Decimal, localcontext
from pathlib import Path

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.model import (Catalog, FICTION, FLOW, MOVIE, ORIGINAL, SERIES, SHORT, SOURCES,
                       THRESHOLDS, USA, YEARS, Scope, csv_bytes, digest, finance, number,
                       rank, ratio, read_sources, title_record)
from src import sql_reference

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'g05-reconstruida-1.0.0'
MONEY = ('presupuesto_usd_fuente', 'recaudacion_usd_fuente')
CHANGES = {'anio_estreno': (4, None), 'votos_numero_fuente': (4, 1000),
           'popularidad_indice_fuente': (4, 100)}
EXPECTED_RANKS = {
    0: ['MOV_1164488', 'MOV_1317572', 'MOV_1149913', 'MOV_501007', 'MOV_938086'],
    10: ['MOV_484133', 'MOV_1130276', 'MOV_1134055', FLOW, 'MOV_492815'],
    50: ['MOV_484133', 'MOV_1130276', 'MOV_1134055', 'MOV_730647', 'MOV_753230'],
}
FIN_FIELDS = ('movies', 'budget_n', 'revenue_n', 'both_n', 'budget_sum')
ANOMALY_FIELDS = ('contenido_id', 'titulo', 'control', 'campo', 'esperado', 'observado', 'alcance', 'correccion')
PARITY_SCOPES = {
    'original': Scope(), 'filtrado': Scope(ORIGINAL, MOVIE, 2024, 'Chile'),
    'vacio': Scope(ORIGINAL, MOVIE, 2035, 'Chile'), 'total': Scope(''),
    'ficcion': Scope(FICTION), 'series': Scope(ORIGINAL, SERIES),
    'eeuu': Scope(ORIGINAL, '', None, USA), 'peliculas': Scope(ORIGINAL, MOVIE),
    'mixto_chile': Scope('', '', None, 'Chile'),
}


class Checks:
    def __init__(self):
        self.rows = []

    def equal(self, check, observed, expected, scope, correction='Revisar la regla y volver a publicar desde los ZIP.'):
        self.rows.append({'id': check, 'expected': expected, 'observed': observed, 'scope': scope,
                          'correction': correction, 'passed': observed == expected})

    @property
    def passed(self):
        return all(row['passed'] for row in self.rows)


def check_grains(tables, checks):
    grains = {
        'catalog': ('contenido_id',), 'countries': ('contenido_id', 'pais_produccion'),
        'genres': ('contenido_id', 'genero'), 'languages': ('contenido_id',),
        'country_dim': ('pais_produccion',), 'language_dim': ('idioma_codigo',),
        'series_cost': ('contenido_id',), 'extract': ('contenido_id',), 'claims': ('indicador_id',),
    }
    ids = {r['contenido_id'] for r in tables['catalog']}
    for table, grain in grains.items():
        keys = [tuple(r[key] for key in grain) for r in tables[table]]
        checks.equal(f'grano.{table}.duplicados', len(keys) - len(set(keys)), 0, table)
        checks.equal(f'grano.{table}.vacios', sum(not all(key) for key in keys), 0, table)
        if grain[0] == 'contenido_id' and table != 'catalog':
            checks.equal(f'grano.{table}.huerfanos', sum(key[0] not in ids for key in keys), 0, table)
    for bridge, dim, field in [('countries', 'country_dim', 'pais_produccion'),
                               ('languages', 'language_dim', 'idioma_codigo')]:
        labels = {r[field] for r in tables[dim]}
        checks.equal(f'dimension.{bridge}', sum(r[field] not in labels for r in tables[bridge]), 0, bridge)
    checks.equal('grano.idioma_completo', len(ids - {r['contenido_id'] for r in tables['languages']}), 0, 'catálogo')
    series_ids = {r['contenido_id'] for r in tables['catalog'] if r['tipo_origen'] == SERIES}
    costs_ids = {r['contenido_id'] for r in tables['series_cost']}
    checks.equal('grano.costos_series', len(series_ids ^ costs_ids), 0, 'costos sintéticos de series')


def check_domains(catalog, checks):
    titles = list(catalog.titles.values())
    checks.equal('dominio.anios', sum(t.year not in YEARS for t in titles), 0, 'catálogo')
    checks.equal('dominio.tipo_origen', sum((t.kind, t.origin) not in
                 {(MOVIE, ORIGINAL), (SERIES, ORIGINAL), (SHORT, FICTION)} for t in titles), 0, 'catálogo')
    for field in ('budget', 'revenue'):
        checks.equal(f'dominio.{field}', sum((value := getattr(t, field)) is not None and
                     (value <= 0 or t.kind != MOVIE) for t in titles), 0, 'catálogo')
    checks.equal('dominio.votos_nota', sum(
        (t.origin == ORIGINAL and (t.votes is None or t.votes < 0 or (t.votes == 0) != (t.rating is None)))
        or (t.origin == FICTION and (t.votes is not None or t.rating is not None))
        or (t.rating is not None and (not t.rating.is_finite() or not 0 <= t.rating <= 10))
        for t in titles), 0, 'catálogo')
    checks.equal('dominio.temporadas', sum(bool(r['temporadas_reales']) for r in catalog.tables['catalog']
                 if r['tipo_origen'] == SERIES), 0, 'series de origen')
    for field, state in zip(MONEY, ('estado_presupuesto', 'estado_recaudacion')):
        checks.equal(f'dominio.{state}', sum(bool(r[field]) != (r[state] == 'reportado_en_archivo_original_no_verificado')
                     for r in catalog.tables['catalog']), 0, 'catálogo')


def audit_extract(tables, checks):
    base = {r['contenido_id']: r for r in tables['catalog']}
    extract = tables['extract']
    pops = [Decimal(r['popularidad_indice_fuente']) for r in base.values() if r['origen_registro'] == ORIGINAL]
    low, high = min(pops), max(pops)
    counts, bad_factors, anomalies = Counter(), Counter(), []

    def record(row, control, field, expected, observed, scope, correction):
        counts[control] += 1
        anomalies.append((row['contenido_id'], row['titulo'], control, field, expected, observed, scope, correction))

    for row in extract:
        source = base[row['contenido_id']]
        for field in set(row).intersection(source):
            if row[field] == source[field]:
                continue
            record(row, field, field, source[field], row[field], 'extracto comparado por ID', 'Usar valor del catálogo docente.')
            if field in CHANGES:
                factor = CHANGES[field][1]
                if factor is None:
                    bad_factors[field] += row[field] != '2035'
                else:
                    bad_factors[field] += abs(Decimal(row[field]) - Decimal(source[field]) * factor) > Decimal('1e-9')
        for field, copy_field in zip(MONEY, ('presupuesto_usd_copia_auditar', 'taquilla_usd_copia_auditar')):
            copied = number(row[copy_field])
            expected = number(source[field])
            if copied != expected:
                code = copy_field if expected is None and copied == 0 else 'importe_no_explicado'
                record(row, code, copy_field, expected, copied, 'extracto, todos los tipos', 'Conservar faltante o importe de origen.')
        inherited = Decimal(row['popularidad_minmax_mal_calculada'])
        if not 0 <= inherited <= 1:
            with localcontext() as ctx:
                ctx.prec = 34
                corrected = (Decimal(source['popularidad_indice_fuente']) - low) / (high - low)
            record(row, 'minmax_fuera', 'popularidad_minmax_mal_calculada', str(corrected), inherited,
                   'extracto, escala de los originales', 'Recalcular con extremos de origen; la cifra sigue siendo un índice.')
    for field, (count, _) in CHANGES.items():
        checks.equal(f'extracto.{field}', counts[field], count, '1.000 IDs G05', 'Recuperar el campo fuente por ID.')
        checks.equal(f'extracto.{field}.patron', bad_factors[field], 0, 'registros alterados del extracto')
    checks.equal('extracto.otros_campos', {k: v for k, v in counts.items() if k not in CHANGES and k not in
                 ('presupuesto_usd_copia_auditar', 'taquilla_usd_copia_auditar', 'minmax_fuera')}, {}, '1.000 IDs G05')
    checks.equal('extracto.ceros_presupuesto', counts['presupuesto_usd_copia_auditar'], 829, '1.000 IDs G05')
    checks.equal('extracto.ceros_taquilla', counts['taquilla_usd_copia_auditar'], 808, '1.000 IDs G05')
    checks.equal('extracto.minmax_fuera', counts['minmax_fuera'], 553, '1.000 IDs G05')
    checks.equal('extracto.minmax_extremos', [str(low), str(high)], ['2.323', '6421.923'], '31.991 registros de origen')
    checks.equal('extracto.minmax_identidad', [str((low-low)/(high-low)), str((high-low)/(high-low))],
                 ['0', '1'], 'extremos de origen')
    return dict(counts), sorted(anomalies, key=lambda row: (row[2], row[0]))


def filter_snapshot(catalog, titles):
    return {'titles': len(titles), **finance(titles), 'origins': dict(Counter(t.origin for t in titles)),
            'country_known': sum(bool(catalog.countries.get(t.id)) for t in titles),
            'country_associations': sum(catalog.presence(titles).values())}


def validate(tables, checks):
    check_grains(tables, checks)
    if not checks.passed:
        return {}, []
    catalog = Catalog(tables)
    check_domains(catalog, checks)
    if not checks.passed:
        return {}, []
    counts, anomalies = audit_extract(tables, checks)
    original = catalog.filter(Scope())
    originals_by_type = Counter(t.kind for t in original)
    total = len(catalog.titles)
    filters = {name: filter_snapshot(catalog, catalog.filter(scope)) for name, scope in PARITY_SCOPES.items()}
    extract = finance(catalog.extract_movies())
    yearlies = {str(year): finance(catalog.filter(Scope(ORIGINAL, MOVIE, year))) for year in YEARS}
    cross = catalog.country_genre_rows(original, USA)
    cross_counts = [len({row[0] for row in cross}), len(cross)]
    full_cross = sum(max(1, len(catalog.countries.get(t.id, ()))) * max(1, len(catalog.genres.get(t.id, ())))
                     for t in original)
    coproductions = sum(len(catalog.countries.get(t.id, ())) > 1 for t in original)
    rankings = {str(t): rank(original, t) for t in THRESHOLDS}
    evidence = {
        'catalog_titles': total, 'original_titles': len(original), 'fiction_titles': total - len(original),
        'original_movies': originals_by_type[MOVIE], 'original_series': originals_by_type[SERIES],
        'extract_titles': len(tables['extract']), 'country_pairs': len(tables['countries']),
        'genre_pairs': len(tables['genres']), 'language_rows': len(tables['languages']),
        'usa_titles': cross_counts[0], 'usa_cross_rows': cross_counts[1],
        'original_country_known': filters['original']['country_known'], 'original_multi_country': coproductions,
        'origin_full_cross_rows': full_cross,
    }
    expected = {
        'catalog_titles': 32471, 'original_titles': 31991, 'fiction_titles': 480,
        'original_movies': 16000, 'original_series': 15991, 'extract_titles': 1000,
        'country_pairs': 38198, 'genre_pairs': 66269, 'language_rows': 32471,
        'usa_titles': 10955, 'usa_cross_rows': 25729,
        'original_country_known': 29730, 'original_multi_country': 5364, 'origin_full_cross_rows': 86046,
    }
    for key, value in expected.items():
        checks.equal(f'alcance.{key}', evidence[key], value, 'versión docente e informe A, p. 3')
    checks.equal('alcance.afirmaciones', sorted(r['indicador_id'] for r in tables['claims']),
                 [f'AUD{i:02d}' for i in range(1, 13)], 'afirmaciones heredadas')
    checks.equal('finance.extracto', [extract[k] for k in ('movies', 'budget_n', 'budget_sum')],
                 [512, 171, 4729155354], 'extracto, películas')
    s, n, total_movies = (extract[k] for k in ('budget_sum', 'budget_n', 'movies'))
    checks.equal('finance.identidad_exacta', n > 0 and total_movies > 0 and
                 ratio(s, total_movies) == ratio(s, n) * ratio(n, total_movies), True, 'extracto, películas')
    origin_finance = filters['original']
    checks.equal('finance.base_coberturas', [origin_finance[k] for k in FIN_FIELDS[:-1]],
                 [16000, 4847, 5645, 3540], 'películas de origen')
    any_n = origin_finance['budget_n'] + origin_finance['revenue_n'] - origin_finance['both_n']
    checks.equal('finance.inclusion_exclusion', [any_n, origin_finance['movies'] - any_n],
                 [6952, 9048], 'películas de origen')
    for year, expected_budget in [('2011', 413), ('2025', 135)]:
        checks.equal(f'finance.cobertura_{year}', [yearlies[year]['budget_n'], yearlies[year]['movies']],
                     [expected_budget, 1000], 'películas de origen por año')
    checks.equal('filters.filtrado', [filters['filtrado'][k] for k in ('titles', 'movies', 'budget_n')],
                 [3, 3, 0], 'películas de origen, Chile, 2024')
    checks.equal('filters.vacio', [filters['vacio']['titles'], ratio(0, 0)], [0, None], 'inyección de año 2035')
    perfect = [t for t in original if t.kind == MOVIE and t.rating == 10]
    zeros_missing = sum(t.votes == 0 and t.rating is None for t in original)
    zeros_reported = sum(t.rating == 0 for t in original)
    checks.equal('votes.nota_10', [len(perfect), min(t.votes for t in perfect), max(t.votes for t in perfect)],
                 [35, 1, 3], 'películas de origen')
    checks.equal('votes.ceros_y_ausencia', [zeros_missing, zeros_reported], [4560, 17], 'registros de origen')
    for threshold, ids in EXPECTED_RANKS.items():
        checks.equal(f'ranking.{threshold}.ids', [t.id for t in rankings[str(threshold)][:5]], ids, 'películas de origen')
    with sql_reference.database(tables) as db:
        for name, scope in PARITY_SCOPES.items():
            compare_scope(db, name, scope, catalog, checks)
        for year in YEARS:
            scope = Scope(ORIGINAL, MOVIE, year)
            _, sql_fin, _ = sql_reference.slice_results(db, scope)
            checks.equal(f'paridad.anual.{year}', list(sql_fin), list(yearlies[str(year)].values()), 'películas de origen por año')
        sql_extract, sql_cross, sql_full_cross = sql_reference.case_results(db)
        checks.equal('paridad.extracto', list(sql_extract), list(extract.values()), 'películas del extracto')
        checks.equal('paridad.cruce_eeuu', list(sql_cross), cross_counts, 'puente país + género, EE. UU.')
        checks.equal('paridad.cruce_total', list(sql_full_cross), [len(original), full_cross], 'doble LEFT JOIN, origen')
    metadata = audit_metadata(tables, original)
    checks.equal('alcance.metadatos', list(metadata.values()), [1000, 991, 31991, 1080, '20.38', '64.88', '3.18'],
                 'informe A, pp. 3–4')
    return {'scope': evidence, 'filters': filters, 'finance': extract, 'yearly': yearlies,
            'rankings': {t: [title_record(r) for r in rows[:5]] for t, rows in rankings.items()},
            'ranking_eligible': {t: len(rows) for t, rows in rankings.items()},
            'anomaly_counts': counts, 'metadata': metadata,
            'perfect': [len(perfect), min(t.votes for t in perfect), max(t.votes for t in perfect)],
            'zeros': [zeros_missing, zeros_reported]}, anomalies


def compare_scope(db, name, scope, catalog, checks):
    titles = catalog.filter(scope)
    ids, sql_fin, sql_countries = sql_reference.slice_results(db, scope)
    ids_hash = lambda values: digest('\n'.join(values).encode())
    py_result = [len(titles), ids_hash(sorted(t.id for t in titles)), list(finance(titles).values()),
                 dict(catalog.presence(titles))]
    checks.equal(f'paridad.filtros.{name}', [len(ids), ids_hash(ids), list(sql_fin), sql_countries],
                 py_result, 'IDs, agregados USD/denominadores, asociaciones por país')
    for minimum in THRESHOLDS:
        ranked = sql_reference.ranking(db, scope, minimum)
        python_ids = [t.id for t in rank(titles, minimum)]
        checks.equal(f'paridad.ranking.{name}.{minimum}', [len(ranked), ids_hash(ranked)],
                     [len(python_ids), ids_hash(python_ids)], 'IDs ordenados de toda la cohorte elegible')


def audit_metadata(tables, original):
    original_rows = [r for r in tables['catalog'] if r['origen_registro'] == ORIGINAL]
    original_ids = {t.id for t in original}
    pending = {r['idioma_codigo'] for r in tables['language_dim'] if r['homologacion_pendiente'] == '1'}
    def popularity(kind):
        points = [Decimal(r['popularidad_indice_fuente']) for r in original_rows if r['tipo_origen'] == kind]
        return sum(points) / len(points)
    movies, series = popularity(MOVIE), popularity(SERIES)
    return {'movies_2025': sum(t.kind == MOVIE and t.year == 2025 for t in original),
            'series_2025': sum(t.kind == SERIES and t.year == 2025 for t in original),
            'origin_dates': sum(bool(r['fecha_campo_origen']) for r in original_rows),
            'language_pending': sum(r['idioma_codigo'] in pending and r['contenido_id'] in original_ids
                                    for r in tables['languages']),
            'movie_pop_display': f'{movies:.2f}', 'series_pop_display': f'{series:.2f}',
            'pop_ratio_display': f'{series/movies:.2f}'}


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')


def write_atomic(path, payload):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(payload)
        name = tmp.name
    try:
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def run(root):
    dest = root / 'evidence'
    dest.mkdir(exist_ok=True)
    release = dest / 'release.json'
    release.unlink(missing_ok=True)
    checks = Checks()
    hashes, anomalies, result = {}, [], {}
    try:
        payloads = {name: (root / 'data' / name).read_bytes() for name in SOURCES}
        hashes = {name: digest(payload) for name, payload in payloads.items()}
        for name, expected in SOURCES.items():
            checks.equal(f'fuente.{name}', hashes[name], expected, 'ZIP original', 'Restaurar el ZIP original byte a byte.')
        if checks.passed:
            tables = read_sources(payloads)
            checks.equal('fuente.tablas_estructuradas', len(tables), 10, 'encabezados y filas lógicas CSV')
            result, anomalies = validate(tables, checks)
    except Exception as exc:
        checks.equal('ejecucion', f'{type(exc).__name__}: {exc}', 'lectura y cálculo válidos', 'run_audit')
    validation = json_bytes({'version': VERSION, 'passed': checks.passed, 'checks': checks.rows,
                             'passed_count': sum(r['passed'] for r in checks.rows), 'total': len(checks.rows),
                             'sources': hashes, 'results_sha256': digest(json_bytes(result))})
    anomaly_output = csv_bytes(ANOMALY_FIELDS, anomalies)
    write_atomic(dest / 'validation.json', validation)
    write_atomic(dest / 'anomalies.csv', anomaly_output)
    if checks.passed:
        write_atomic(release, json_bytes({'version': VERSION, 'sources': hashes,
                     'validation_sha256': digest(validation), 'anomalies_sha256': digest(anomaly_output), **result}))
    print(f'{VERSION}: {sum(r["passed"] for r in checks.rows)}/{len(checks.rows)} controles aprobados. '
          f'{len(anomalies)} filas de anomalías. Publicación {"disponible" if checks.passed else "bloqueada"}.')
    return 0 if checks.passed else 1


if __name__ == '__main__':
    raise SystemExit(run(ROOT))
