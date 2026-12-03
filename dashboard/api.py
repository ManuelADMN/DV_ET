"""Datos verificados para el tablero Streamview Indicator."""

import json
from collections import Counter

from src.model import FICTION, ORIGINAL, THRESHOLDS, YEARS, ratio

from .claims import findings
from .data import (EMPTY, FORMATS, ORIGINS, RANK_COLUMNS, country_label, fmt, millions,
                   paginate, percent)


def coverage_rows(model):
    for year, reported, total in model.yearly():
        yield year, reported, total, percent(reported, total), float(ratio(reported * 100, total))


def coverage_export(model):
    filters = ' / '.join(model.query.active_filters())
    return ('Año', 'Películas con presupuesto', 'Películas', 'Cobertura', 'Filtros'), (
        (year, reported, total, label, filters) for year, reported, total, label, _ in coverage_rows(model))


def snapshot(model, validation):
    query, scope, fin = model.query, model.query.scope, model.fin
    n, budget = fin['movies'], fin['budget_n']
    titles = len(model.titles)
    origins = Counter(t.origin for t in model.titles)
    presence = model.catalog.presence(model.titles)
    countries = sorted(presence, key=lambda c: (-presence[c], c))
    selected = scope.country or next(iter(countries), '')
    known = sum(bool(model.catalog.countries.get(t.id)) for t in model.titles)
    eligible, ranking, departed = model.ranking()
    best = ranking[0] if ranking else None
    metrics = [
        ('K1', 'Títulos únicos', fmt(titles), f'{fmt(origins[ORIGINAL])} de origen · {fmt(origins[FICTION])} ficticios',
         'Conteo distinto de contenido_id', 'Títulos de la cohorte', 'Catálogo y filtro por ID'),
        ('K2', 'Cobertura financiera', percent(budget, n, 2), f'{fmt(budget)}/{fmt(n)} películas con presupuesto',
         'Con presupuesto, taquilla o ambos / N', f'{fmt(n)} películas', 'Importes de origen > 0'),
        ('K3', 'Presupuesto promedio reportado', millions(fin['budget_sum'], budget),
         f'USD por película reportada · {fmt(budget)}/{fmt(n)}',
         'Suma de presupuestos positivos / películas con monto', f'{fmt(budget)} con presupuesto', 'USD de origen reportados'),
        ('K4', 'Presencia por país', fmt(presence[selected]) if selected else EMPTY,
         f'{country_label(selected)} · títulos asociados' if selected else 'Títulos distintos por país',
         'IDs distintos dentro de cada país', f'{fmt(known)}/{fmt(titles)} IDs tienen país', 'Puente título–país'),
        ('K5', 'Valoración con respaldo', f'{fmt(best[2], 2)}/10' if best else EMPTY,
         f'{best[1]} · {fmt(best[3])} votos' if best else f'Mínimo {query.threshold} votos',
         'Top 5 por nota ↓, votos ↓, ID ↑', f'{fmt(eligible)}/{fmt(n)} películas elegibles', 'Notas y votos de origen, umbral propuesto'),
    ]
    release = model.release
    facts = findings(release)
    claims = [{'id': case, 'legacy': row['afirmacion_heredada'], 'legacyValue': row['valor_dashboard_heredado'],
               **dict(zip(('status', 'result', 'action', 'rule'), facts[case]))}
              for row in model.catalog.tables['claims'] if (case := row['indicador_id'])]
    extract = release['finance']
    total, reported, amount = (extract[k] for k in ('movies', 'budget_n', 'budget_sum'))
    detail = None
    if query.view == 'evidencia':
        heads, rows, source = model.case_detail()
        shown, page, pages, start = paginate(rows, query.page)
        detail = {'headers': heads, 'rows': [
            [fmt(value) if 'USD' in head else value for head, value in zip(heads, row)] for row in shown],
            'scope': source, 'page': page, 'pages': pages, 'from': start + 1 if rows else 0,
            'to': start + len(shown), 'total': len(rows)}
    checks = json.loads(validation)
    return {
        'publication': {'version': release['version'], 'passed': checks['passed_count'], 'total': checks['total']},
        'query': {'view': query.view, 'origin': scope.origin, 'format': scope.kind,
                  'year': '' if scope.year is None else str(scope.year), 'country': scope.country,
                  'case': query.case, 'threshold': query.threshold, 'filters': query.active_filters(),
                  'thresholds': THRESHOLDS},
        'options': {'origin': list(ORIGINS.items()), 'format': list(FORMATS.items()),
                    'year': [['', 'Todos los años'], *[[str(y), str(y)] for y in YEARS]],
                    'country': [['', 'Todos los países'], *sorted(
                        ([c, country_label(c)] for c in model.catalog.country_ids if c), key=lambda item: item[1])]},
        'metrics': [dict(zip(('id', 'label', 'value', 'detail', 'formula', 'base', 'source'), m)) for m in metrics],
        'scope': {'movies': n, 'titles': titles, 'origin': origins[ORIGINAL], 'fiction': origins[FICTION]},
        'coverage': [{'label': label, 'count': fin[key], 'total': n, 'value': percent(fin[key], n, 2)}
                     for label, key in (('Presupuesto', 'budget_n'), ('Taquilla', 'revenue_n'), ('Ambos datos', 'both_n'))],
        'trend': [{'year': str(year), 'count': count, 'total': total_, 'label': label, 'value': value}
                  for year, count, total_, label, value in coverage_rows(model)],
        'presence': {'known': known, 'total': titles, 'associations': sum(presence.values()),
                     'rows': [{'label': country_label(c), 'value': presence[c], 'display': fmt(presence[c])} for c in countries]},
        'contrast': {'total': total, 'reported': reported, 'sum': amount, 'share': percent(reported, total),
                     'rows': [{'label': label, 'base': base, 'value': float(ratio(amount, base * 1_000_000)),
                               'display': millions(amount, base)} for label, base in (
                                   ('Faltantes como cero', total), ('Solo reportados', reported))]},
        'cross': {'unique': release['scope']['usa_titles'], 'rows': release['scope']['usa_cross_rows']},
        'ranking': {'headers': RANK_COLUMNS, 'eligible': eligible,
                    'rows': [[p, name, fmt(score, 2), votes, change, id_] for p, name, score, votes, change, id_ in ranking],
                    'departed': [t.name for t in departed],
                    'comparison': [{'threshold': minimum, 'eligible': len(model.ranked(minimum))}
                                   for minimum in THRESHOLDS] if query.view == 'escenarios' else []},
        'claims': claims,
        'detail': detail,
    }
