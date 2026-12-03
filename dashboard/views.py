"""Vistas HTML accesibles para el dictamen, la evidencia y la sensibilidad."""

from collections import Counter
from decimal import Decimal
from html import escape

from src.model import FICTION, FLOW, ORIGINAL, USA, YEARS, Scope, ratio

from .claims import findings
from .data import (EMPTY, FORMATS, ORIGINS, RANK_COLUMNS, Query, country_label, fmt, millions,
                   paginate, percent)

VIEWS = {'dictamen': 'Dictamen', 'evidencia': 'Evidencia', 'escenarios': 'Escenarios'}
LIMITS = ('Los metadatos de origen carecen de verificación externa. Retirar las lecturas de popularidad como espectadores, '
          'idioma como doblaje disponible, fecha de origen como alta en Netflix y costos de serie como finanzas reales. '
          'El país de producción tampoco acredita derechos, rodaje ni distribución. El catálogo usa cuotas de selección.')


def esc(value):
    return escape(str(value), quote=True)


def link(url, text, style='', *, download=False):
    attachment = ' download' if download else ''
    return f'<a class="{style}" href="{esc(url)}"{attachment}>{esc(text)}</a>'


def hidden(**params):
    return ''.join(f'<input type="hidden" name="{key}" value="{esc(value)}">' for key, value in params.items())


def select(name, label, options, value):
    def option(key, text):
        selected = ' selected' if key == value else ''
        return f'<option value="{esc(key)}"{selected}>{esc(text)}</option>'
    return (f'<label for="{name}">{esc(label)}</label><select id="{name}" name="{name}">' +
            ''.join(option(key, text) for key, text in options) + '</select>')


def page(title, content, nav='', filters='', version=''):
    return f'''<!doctype html><html lang="es-CL"><head><meta charset="utf-8">
      <meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light">
      <title>{esc(title)} · Auditoría G05</title><link rel="stylesheet" href="/style.css"></head><body>
      <a class="skip" href="#principal">Saltar al contenido</a>
      <header class="mast"><div class="wrap mast-inner"><div class="wordmark">Audiovisual <span>2.0</span></div>
      <div class="course">ADY1104 <span> / </span> Caso G05</div></div></header>
      {nav}{filters}<main class="wrap" id="principal" tabindex="-1">{content}</main>
      <footer class="wrap"><strong>Auditoría de indicadores</strong><span>{esc(version)}</span></footer></body></html>'''


def blocked():
    return page('Publicación bloqueada', '''<section class="hero"><h1>Publicación bloqueada</h1>
    <p role="alert">Falta una publicación válida o alguna huella no coincide. Restaura los ZIP originales y vuelve a calcular la publicación desde la raíz del repositorio.</p>
    <pre><code>python src/run_audit.py</code></pre><p>Revisa evidence/validation.json antes de volver a abrir el dashboard.</p></section>''')


def navigation(q):
    items = []
    for key, value in VIEWS.items():
        selected = ' aria-current="page"' if key == q.view else ''
        items.append(f'<a{selected} href="{esc(q.url(vista=key, pagina=1))}">{value}</a>')
    return '<nav class="nav" aria-label="Vistas"><div class="wrap nav-inner">' + ''.join(items) + '</div></nav>'


def filters(model):
    q, scope = model.query, model.query.scope
    countries = [('', 'Todos los países')] + sorted(((p, country_label(p)) for p in model.catalog.country_ids),
                                                   key=lambda item: item[1].casefold())
    fields = [select('origen', 'Origen', ORIGINS.items(), scope.origin),
              select('formato', 'Formato', FORMATS.items(), scope.kind),
              select('anio', 'Año', [('', 'Todos los años'), *((y, str(y)) for y in reversed(YEARS))], scope.year or ''),
              select('pais', 'País de producción', countries, scope.country)]
    inputs = ''.join(f'<div class="field">{field}</div>' for field in fields)
    active = ' · '.join(q.active_filters())
    baseline = Query(view=q.view, case=q.case).url()
    return f'''<section class="filterbar" aria-label="Filtros de catálogo"><div class="wrap">
      <form action="/" method="get" class="filters">{hidden(vista=q.view, caso=q.case, votos=q.threshold)}
      {inputs}<button type="submit">Aplicar filtros</button>{link(baseline, 'Restablecer', 'reset')}</form>
      <p class="active" id="filtros-activos"><strong>Filtros activos</strong> {esc(active)}</p>
      </div></section>'''


def hero(title, intro, section=''):
    return (f'<section class="hero"><p class="eyebrow">{esc(section)}</p><h1>{esc(title)}</h1>'
            f'<p class="lede">{esc(intro)}</p></section>')


def table(headers, rows, caption, numeric=(), ident=''):
    def header(i, name):
        cls = ' class="num"' if i in numeric else ''
        return f'<th scope="col"{cls}>{esc(name)}</th>'

    def cell(i, value):
        cls = ' class="num"' if i in numeric else ''
        return f'<td{cls}>{esc(EMPTY if value is None else value)}</td>'

    head = ''.join(header(i, h) for i, h in enumerate(headers))
    body = ''.join('<tr>' + ''.join(cell(i, v) for i, v in enumerate(row)) + '</tr>' for row in rows)
    if not body:
        body = f'<tr><td colspan="{len(headers)}">Sin filas en esta cohorte.</td></tr>'
    return (f'<div class="table-wrap" tabindex="0" role="region" aria-label="{esc(caption)}">'
            f'<table id="{esc(ident)}"><caption>{esc(caption)}</caption><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


def details(title, content):
    return f'<details><summary>{esc(title)}</summary><div class="detail-body">{content}</div></details>'


def bar(label, base, value, proportion, alternate=False):
    modifier = ' bar-muted' if alternate else ''
    return f'''<div class="bar-row"><div class="bar-label"><div><strong>{esc(label)}</strong>
      <span>{esc(base)}</span></div><strong class="bar-value">{esc(value)}</strong></div>
      <div class="bar-track" aria-hidden="true"><span class="bar-fill{modifier}" style="width:{float(proportion)*100:.5f}%"></span></div></div>'''


def extract_figure(release, compact=False):
    f = release['finance']
    s, n, total = (f[k] for k in ('budget_sum', 'budget_n', 'movies'))
    left = bar('Faltantes como cero', f'{fmt(total)} películas del extracto', millions(s, total), ratio(s, total*30_000_000), True)
    right = bar('Solo montos reportados', f'{fmt(n)} películas con dato', millions(s, n), ratio(s, n*30_000_000))
    exact = '' if compact else f'''<div class="case-proof"><strong>Misma suma · US${fmt(s)}</strong>
      <span>S/{total} = (S/{n}) × ({n}/{total})</span></div>'''
    return f'''<figure class="figure" id="aud03-contraste"><figcaption><p class="eyebrow">AUD03 · Extracto G05 fijo</p>
      <h2>Presupuesto promedio</h2><p class="muted">{fmt(total)} películas · Cobertura {n}/{total} ({percent(n, total)})</p></figcaption>
      <div class="bars">{left}{right}<div class="axis" aria-label="Escala de cero a treinta millones de dólares">
      <span>0</span><span>10</span><span>20</span><span>30 M USD</span></div></div>{exact}</figure>'''


def metric(label, value, support, id_):
    return f'''<div class="metric" id="{esc(id_)}"><dt>{esc(label)}</dt><dd><strong>{esc(value)}</strong>
          <span>{esc(support)}</span></dd></div>'''


def kpis(model):
    q, fin = model.query, model.fin
    n, b = fin['movies'], fin['budget_n']
    country = model.catalog.presence(model.titles)
    selected = q.scope.country or (sorted(country, key=lambda p: (-country[p], p))[0] if country else '')
    known = sum(bool(model.catalog.countries.get(t.id)) for t in model.titles)
    eligible, top, _ = model.ranking()
    best = top[0] if top else None
    origins = Counter(t.origin for t in model.titles)
    table_rows = [
        ('K1', 'Recuento distinto por contenido_id', 'Títulos en la cohorte seleccionada', 'Catálogo y filtro por ID'),
        ('K2', 'Con presupuesto, taquilla o ambos / N', 'N películas de la cohorte', 'Importes de origen > 0'),
        ('K3', 'Suma positiva / películas con monto', 'Películas con presupuesto informado', 'USD de origen, solo reportados'),
        ('K4', 'IDs distintos dentro de cada país', 'Cohorte seleccionada y cobertura disponible', 'Puente título–país'),
        ('K5', 'Top 5 por nota ↓, votos ↓, ID ↑', 'Películas elegibles con nota y umbral', 'Metadatos de origen y política propuesta'),
    ]
    coverage = (f'{fmt(b)}/{fmt(n)} presupuesto · {fmt(fin["revenue_n"])}/{fmt(n)} taquilla · {fmt(fin["both_n"])}/{fmt(n)} ambos')
    if n:
        coverage += f' ({percent(fin["revenue_n"], n, 2)} taquilla · {percent(fin["both_n"], n, 2)} ambos)'
    count = len(model.titles)
    support = f'{fmt(origins[ORIGINAL])} de origen · {fmt(origins[FICTION])} ficticios'
    country_value = f'{fmt(country[selected])} · {country_label(selected)}' if selected else EMPTY
    rank_value = f'{best[1]} · {fmt(best[2], 2)}/10' if best else EMPTY
    metrics = [metric('K1 · Títulos únicos', fmt(count), support, 'kpi-titulos'),
               metric('K2 · Cobertura financiera', percent(b, n, 2), coverage, 'kpi-cobertura'),
               metric('K3 · Presupuesto promedio reportado', millions(fin['budget_sum'], b),
                      f'USD por reportada · {fmt(b)}/{fmt(n)} películas ({percent(b, n)})', 'kpi-promedio'),
               metric('K4 · Presencia por país', country_value,
                      f'IDs con país {fmt(known)}/{fmt(count)} ({percent(known, count)}). Asociaciones {fmt(sum(country.values()))}.', 'kpi-pais'),
               metric('K5 · Valoración con respaldo', rank_value,
                      (f'{fmt(best[3])} votos · ' if best else '') + f'{fmt(eligible)}/{fmt(n)} elegibles con mínimo {q.threshold} votos', 'kpi-valoracion')]
    return f'''<section class="section" id="indicadores"><div class="section-title"><h2>Cinco indicadores propuestos</h2></div>
      <dl class="metrics">{''.join(metrics)}</dl><p class="source">Procedencia · catálogo del ZIP base y puente de países. Indicadores derivados. Los proyectos ficticios se identifican por separado.</p>
      {details('Fórmulas, unidades y denominadores', table(('KPI', 'Regla de cálculo', 'Denominador o universo', 'Procedencia'), table_rows, 'Ficha de indicadores'))}</section>'''


def claim_table(model):
    q = model.query
    facts = findings(model.release)
    rows = []
    for claim in model.catalog.tables['claims']:
        case = claim['indicador_id']
        status, corrected, action, scope = facts[case]
        url = q.url(vista='evidencia', caso=case, pagina=1) + '#caso-auditado'
        rows.append(f'''<tr><th scope="row">{link(url, case)}</th><td>{esc(claim['afirmacion_heredada'])}</td>
            <td><strong class="status {esc(status.split()[0].lower())}">{esc(status)}</strong></td>
            <td>{esc(corrected)}<small>{esc(scope)}</small></td><td>{esc(action)}</td></tr>''')
    return f'''<section class="section"><h2>Las 12 afirmaciones auditadas</h2>
      <p class="muted">Dictamen de la auditoría completa. Cada afirmación lleva al contraste y su regla.</p>
      <div class="table-wrap" tabindex="0" role="region" aria-label="Matriz de afirmaciones"><table class="claims">
      <caption>Matriz de afirmaciones</caption><thead><tr><th scope="col">Caso</th><th scope="col">Afirmación heredada</th>
      <th scope="col">Estado</th><th scope="col">Evidencia y alcance</th><th scope="col">Uso recomendado</th></tr></thead>
      <tbody>{''.join(rows)}</tbody></table></div></section>'''


def dictamen(model):
    q = model.query
    evidence = link(q.url(vista='evidencia', caso='AUD03', pagina=1) + '#caso-auditado', 'Abrir evidencia AUD03', 'button primary')
    scenarios = link(q.url(vista='escenarios', pagina=1), 'Comparar umbrales', 'button')
    return f'''{hero('Auditoría del dashboard heredado', 'Qué indicadores puede autorizar el comité de riesgos para uso interno.', 'Dictamen')}
      <div class="decision-grid"><section class="decision"><p class="eyebrow">Recomendación al comité</p>
      <h2>Republicar cinco KPI bajo condiciones de uso</h2>
      <p>Exigir denominadores visibles, conteo por ID y respaldo de votos. Proponer 50 votos para la preselección editorial.</p>
      <p class="muted">{esc(LIMITS)}</p><div class="actions">{evidence}{scenarios}</div></section>
      {extract_figure(model.release, compact=True)}</div>
      {kpis(model)}{claim_table(model)}'''


def cross_figure(release):
    s = release['scope']
    a, b = s['usa_titles'], s['usa_cross_rows']
    left = bar('IDs distintos vinculados a EE. UU.', 'Títulos de origen · puente de países', fmt(a), ratio(a, 30_000))
    right = bar('Cruce ilustrativo país–género', 'Filas para EE. UU. · una por género asociado', fmt(b), ratio(b, 30_000), True)
    return f'''<figure class="figure" id="aud06-contraste"><figcaption><p class="eyebrow">AUD06 · Estados Unidos · Origen</p>
      <h2>Una unión puede repetir el mismo título</h2><p class="muted">Cohorte fija del contraste · catálogo de origen sin otros filtros</p></figcaption>
      <div class="bars">{left}{right}<div class="axis" aria-hidden="true"><span>0</span><span>10.000</span><span>20.000</span><span>30.000</span></div></div>
      <div class="case-proof"><strong>Un ID puede tener varios géneros y varios países.</strong>
      <span>Para K4, contar cada ID una vez dentro del país.</span></div></figure>'''


def annual(model):
    values = model.yearly()
    if not values:
        graph = '<p>Sin datos. La cohorte activa tiene 0 películas.</p>'
    else:
        bars = ''.join(bar(year, f'{fmt(n)}/{fmt(total)} películas', percent(n, total), ratio(n, total))
                       for year, n, total in values)
        graph = f'<div class="annual-bars">{bars}</div>'
    return f'''<section class="section" id="cobertura-anual"><h2>Cobertura de presupuesto por año</h2>
      <p class="muted">Películas con presupuesto informado sobre el total de películas de cada año · filtros activos · escala 0–100%.</p>{graph}</section>'''


def countries(model):
    counts = model.catalog.presence(model.titles)
    total = len(model.titles)
    known = sum(bool(model.catalog.countries.get(t.id)) for t in model.titles)
    rows = [(country_label(country), fmt(count)) for country, count in sorted(counts.items(), key=lambda p: (-p[1], p[0]))]
    return details('Presencia por país en la cohorte activa', f'''<p>{fmt(known)}/{fmt(total)} IDs tienen país informado.
      La suma de {fmt(sum(counts.values()))} asociaciones incluye un par por título y país. Una coproducción aporta a todos sus países.</p>''' +
      table(('País de producción', 'Títulos únicos asociados'), rows, 'Asociaciones por país · filtros activos', (1,)))


def row_detail(model):
    q = model.query
    headers, rows, source = model.case_detail()
    visible, current, pages, start = paginate(rows, q.page)
    money = [i for i, name in enumerate(headers) if 'USD' in name]
    visible = [tuple(fmt(v) if i in money else v for i, v in enumerate(row)) for row in visible]
    prev = link(q.url(pagina=current-1) + '#filas', 'Anterior') if current > 1 else ''
    next_ = link(q.url(pagina=current+1) + '#filas', 'Siguiente') if current < pages else ''
    download = link(q.url(exportar='pagina'), 'CSV de esta página', 'button', download=True)
    full = link(q.url(exportar='detalle'), 'CSV de todo este detalle', 'button', download=True)
    title = {'AUD03': 'Películas del extracto G05 · cohorte fija', 'AUD06': 'Filas del cruce para EE. UU. · cohorte fija'}.get(q.case, 'Títulos del catálogo · filtros activos')
    wrap_open = ' open' if q.page > 1 else ''
    return f'''<details id="filas"{wrap_open}><summary>Detalle por contenido_id</summary><div class="detail-body">
      <p class="source">Alcance · {esc(title)}. El archivo conserva los valores USD de origen y los faltantes vacíos.</p>
      {table(headers, visible, title, tuple(money), 'tabla-detalle')}
      <nav class="pagination" aria-label="Páginas de detalle">{prev}<span>Mostradas {start+1 if rows else 0}–{start+len(visible)} de {fmt(len(rows))} · Página {current}/{pages}</span>{next_}</nav>
      <div class="actions">{download}{full}</div></div></details>'''


def evidence(model):
    q, release = model.query, model.release
    claims = {r['indicador_id']: r for r in model.catalog.tables['claims']}
    record = claims[q.case]
    status, result, action, rule = findings(release)[q.case]
    options = [(c, c + ' · ' + r['afirmacion_heredada']) for c, r in claims.items()]
    pick = select('caso', 'Afirmación auditada', options, q.case)
    scope = q.scope
    form = hidden(vista='evidencia', origen=scope.origin, formato=scope.kind, anio=scope.year or '', pais=scope.country, votos=q.threshold)
    chart, proof = '', ''
    if q.case == 'AUD03':
        f = release['finance']
        s, n, total = (f[k] for k in ('budget_sum', 'budget_n', 'movies'))
        chart = extract_figure(release)
        proof = (f'<p>La identidad se verifica con fracciones exactas. {fmt(s)}/{total} USD = '
                 f'({fmt(s)}/{n} USD) × ({n}/{total}). Ambos lados son {fmt(ratio(s, total), 8)} USD por película.</p>'
                 '<p>La media reportada describe a las películas con monto positivo. Su cobertura varía por año. Fuente de los importes corregidos: catálogo de BASE_COMUN.zip unido al extracto por contenido_id.</p>')
    elif q.case == 'AUD06':
        chart = cross_figure(release)
        s = release['scope']
        proof = (f'<p>El doble LEFT JOIN suma max(1, países del ID) × max(1, géneros del ID). '
                 f'En origen da {fmt(s["origin_full_cross_rows"])} filas y conserva {fmt(s["original_titles"])} IDs únicos. '
                 f'Entre {fmt(s["original_country_known"])} IDs con país hay {fmt(s["original_multi_country"])} con más de uno.</p>'
                 '<p>Para filtrar, buscar pertenencia en contenido_pais por ID. Para contar dentro de un país, usar COUNT(DISTINCT contenido_id).</p>')
    elif q.case == 'AUD07':
        chart = '<div class="actions">' + link(Query(view='escenarios').url(), 'Abrir escenarios · películas de origen', 'button primary') + '</div>'
    validation = link(q.url(exportar='validacion'), 'Descargar registro de controles', 'button', download=True)
    anomalies = link(q.url(exportar='anomalias'), 'Descargar anomalías por ID', 'button', download=True)
    return f'''{hero('Evidencia de auditoría', 'Reconstruye la afirmación heredada y examina su alcance.', 'Evidencia')}
      <section id="caso-auditado" tabindex="-1" aria-label="Contraste de la afirmación">
      <form class="case-select" action="/#caso-auditado" method="get">{form}<div>{pick}</div><button id="abrir-caso" type="submit">Abrir caso</button></form>
      <div class="case-grid"><section class="case-text"><p class="eyebrow">{esc(q.case)} · {esc(status)}</p><h2>{esc(record['afirmacion_heredada'])}</h2>
      <dl><dt>Valor declarado y método heredado</dt><dd>{esc(fmt(Decimal(record['valor_dashboard_heredado'])))} · {esc(record['unidad'])} · {esc(record['metodo_declarado'])}</dd>
      <dt>Resultado de la auditoría</dt><dd>{esc(result)}</dd><dt>Decisión propuesta</dt><dd>{esc(action)}</dd></dl></section>{chart}</div>
      {details('Regla, fuente y denominador', f'<p>{esc(rule)}</p>{proof}<p class="source">Informe A, pp. 3–7 · release.json y validation.json</p><div class="actions">{validation}{anomalies}</div>' + link('#abrir-caso', 'Volver al selector de afirmación'))}
      {row_detail(model)}</section>{annual(model)}{countries(model)}<div class="actions">{link(q.url(exportar='catalogo'), 'CSV del catálogo con filtros activos', 'button', download=True)}</div>'''


def scenarios(model):
    q = model.query
    options = [(0, 'Sin mínimo'), (10, '10 votos'), (50, '50 votos')]
    tabs = ''.join(f'<a class="button{" chosen" if key == q.threshold else ""}"'
                   f'{" aria-current=\"true\"" if key == q.threshold else ""} href="{esc(q.url(votos=key, pagina=1))}">{label}</a>'
                   for key, label in options)
    count, rows, departures = model.ranking()
    displayed = [(p, name, fmt(note, 2), fmt(votes), change, ident) for p, name, note, votes, change, ident in rows]
    policy = {0: 'Lógica heredada de ordenamiento', 10: 'Exploración con menor respaldo mínimo', 50: 'Política propuesta de preselección editorial'}[q.threshold]
    reference_flow = next((p for p, _, _, _, _, ident in rows if ident == FLOW), None)
    dropped = next((t for t in departures if t.id == FLOW), None)
    if reference_flow:
        flow_message = f'Flow ocupa el puesto {reference_flow}.'
    elif dropped:
        flow_message = f'Flow sale del top 5. Su nota es {fmt(dropped.rating, 1)}/10 y tiene {fmt(dropped.votes)} votos.'
    else:
        flow_message = 'Flow queda fuera del top 5 de la cohorte activa.'
    return f'''{hero('Valoración con respaldo de votos', 'Cambia el umbral y conserva la cohorte para evaluar la política editorial.', 'Escenarios')}
      <section class="figure ranking" id="ranking"><div class="rank-top"><div><p class="eyebrow">AUD07 · Escenario de política editorial</p>
      <h2>Top 5 de películas</h2><p class="muted">{esc(' · '.join(q.active_filters()))} · {fmt(model.fin['movies'])} películas</p></div>
      <nav class="threshold" aria-label="Umbral mínimo de votos">{tabs}</nav></div>
      <p class="rank-callout"><strong>{esc(flow_message)}</strong><span>Umbral {q.threshold} votos · {fmt(count)}/{fmt(model.fin['movies'])} elegibles · {esc(policy)}</span></p>
      {table(RANK_COLUMNS, displayed, 'Ranking de películas · filtros activos', (0, 2, 3), 'tabla-ranking')}
      <p class="source">Procedencia · notas y votos de origen sin verificación externa. Puestos derivados. Comparación frente al top 5 de 10 votos.</p></section>
      <div class="actions">{link(q.url(exportar='ranking'), 'Descargar ranking CSV', 'button', download=True)}
      {link(q.url(votos=10), 'Restablecer umbral')}{link(Query(view='escenarios').url(), 'Volver a la cohorte basal')}</div>
      {details('Regla de elegibilidad y desempate', '<p>Partir de las películas de los filtros activos y exigir nota informada y votos ≥ umbral. Orden por nota descendente, votos descendentes e ID ascendente. El escenario sin mínimo también excluye las notas ausentes.</p><p>El umbral cambia la preselección y puede relegar obras de menor exposición. La política carece de garantía de representatividad.</p>')}
      <p class="next">{link(q.url(vista='dictamen', pagina=1), 'Volver al dictamen del comité')}</p>'''


def render(model):
    selected = model.query.view
    content = {'dictamen': dictamen, 'evidencia': evidence, 'escenarios': scenarios}[selected](model)
    return page(VIEWS[selected], content, navigation(model.query), filters(model), model.release['version'])
