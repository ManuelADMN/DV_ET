import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type MouseEvent, type ReactNode } from "react"
import { createRoot } from "react-dom/client"
import { Activity, ArrowDownToLine, ArrowRight, BarChart3, ChevronDown, CircleCheck, Film,
  Globe2, Layers3, LayoutDashboard, ListChecks, Menu, ScanLine, ShieldAlert, SlidersHorizontal, Star, Wallet } from "lucide-react"
import { Card } from "@/components/ui/card"
import { ComparisonChart, CountryChart, CoverageChart, integer } from "./charts"
import { caseTitles, decisions, evidenceTopics } from "./decisions"
import type { Cell, Filter, Snapshot, View } from "./types"
import "./styles.css"

const filters = { origin: ["origen", "Origen"], format: ["formato", "Formato"], year: ["anio", "Año"], country: ["pais", "País"] } as const
const views = [
  { id: "dictamen", title: "Resumen", icon: LayoutDashboard },
  { id: "evidencia", title: "Evidencia", icon: ScanLine },
  { id: "escenarios", title: "Escenarios", icon: SlidersHorizontal },
] as const
const metricIcons = [Film, Activity, Wallet, Globe2, Star]
type Changes = Record<string, string | number | null>
type Link = (changes: Changes) => string
type Navigate = (changes: Changes, focus?: string) => void
type Routes = { href: Link; navigate: Navigate }

function Route({ children, routes, changes, focus, className }: { children: ReactNode; routes: Routes; changes: Changes; focus?: string; className?: string }) {
  return <a className={className} href={routes.href(changes)} onClick={e => follow(e, routes, changes, focus)}>{children}</a>
}

function follow(e: MouseEvent<HTMLAnchorElement>, routes: Routes, changes: Changes, focus?: string) {
  if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
  e.preventDefault()
  routes.navigate(changes, focus)
}

function Table({ heads, rows, name }: { heads: string[]; rows: Cell[][]; name: string }) {
  return <div className="table-wrap" role="region" aria-label={name} tabIndex={0}>
    <table><thead><tr>{heads.map(head => <th key={head} scope="col">{head}</th>)}</tr></thead>
      <tbody>{rows.length ? rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell ?? "Sin datos"}</td>)}</tr>)
        : <tr><td colSpan={heads.length}>Sin filas en esta cohorte.</td></tr>}</tbody>
    </table>
  </div>
}

function useDisclosure() {
  const ref = useRef<HTMLDetailsElement>(null)

  function close() {
    if (!ref.current?.open) return
    ref.current.open = false
    ref.current.querySelector("summary")?.focus()
  }

  function onKeyDown(event: KeyboardEvent<HTMLDetailsElement>) {
    if (event.key !== "Escape" || !ref.current?.open) return
    event.stopPropagation()
    close()
  }

  useEffect(() => {
    function dismiss(event: PointerEvent) {
      const details = ref.current
      if (details?.open && !event.composedPath().includes(details)) details.open = false
    }
    document.addEventListener("pointerdown", dismiss)
    return () => document.removeEventListener("pointerdown", dismiss)
  }, [])

  return { ref, close, onKeyDown }
}

function Downloads({ data, href }: { data: Snapshot; href: Link }) {
  const { ref, close, onKeyDown } = useDisclosure()
  const types = [["catalogo", "Catálogo filtrado · CSV"], ["cobertura", "Cobertura por año · CSV"], ["ranking", "Top 5 del escenario · CSV"],
    ...(data.detail ? [["detalle", "Detalle del caso · CSV"]] : []), ["validacion", "Validación · JSON"], ["anomalias", "Anomalías · CSV"]]
  return <details className="downloads" ref={ref} onKeyDown={onKeyDown}>
    <summary className="nav-item" title="Descargar"><ArrowDownToLine size={18} aria-hidden="true" /><span className="nav-text">Descargar</span><ChevronDown className="nav-chevron" size={14} aria-hidden="true" /></summary>
    <div className="download-menu">{types.map(([id, name]) => <a href={href({ exportar: id })} download key={id} onClick={close}>{name}</a>)}</div>
  </details>
}

function Filters({ data, navigate }: { data: Snapshot; navigate: Navigate }) {
  const { ref, close, onKeyDown } = useDisclosure()
  const filterNames = Object.keys(filters) as Filter[]
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
    navigate({ ...values, pagina: null })
    close()
  }

  return <div className="filter-shell">
    <details className="filter-control" ref={ref} onKeyDown={onKeyDown} onToggle={e => {
      if (!e.currentTarget.open) e.currentTarget.querySelector("form")?.reset()
    }}>
      <summary className="button filter-trigger"><SlidersHorizontal size={16} aria-hidden="true" /> Filtros <ChevronDown size={14} aria-hidden="true" /></summary>
      <form className="filter-form" aria-label="Filtros de cohorte" onSubmit={submit}>
        <div className="filter-fields">
          {filterNames.map(key => <label key={key}><span id={`label-${key}`}>{filters[key][1]}</span>
            <select key={data.query[key]} name={filters[key][0]} aria-labelledby={`label-${key}`} defaultValue={data.options[key].some(([id]) => id === data.query[key]) ? data.query[key] : ""}>
              {data.options[key].map(([id, label]) => <option key={id} value={id}>{label}</option>)}
            </select>
          </label>)}
        </div>
        <div className="filter-actions">
          <button type="button" className="text-button" onClick={() => {
            navigate({ origen: null, formato: null, anio: null, pais: null, pagina: null })
            close()
          }}>Restablecer</button>
          <button type="submit" className="button primary">Aplicar filtros</button>
        </div>
      </form>
    </details>
    <p className="scope-note" id="active-scope">Selección <span>{data.query.filters.join(" · ")}</span></p>
  </div>
}

function Panel({ title, note, action, children, id }: { title: string; note?: string; action?: ReactNode; children: ReactNode; id?: string }) {
  return <Card className="panel" id={id}><div className="panel-head"><div><h2>{title}</h2>{note && <p>{note}</p>}</div>{action}</div>{children}</Card>
}

function Budget({ data }: { data: Snapshot }) {
  const c = data.contrast
  return <Panel id="aud03-contraste" title="Presupuesto promedio según tratamiento de faltantes" note={`Muestra auditada fija · ${c.reported}/${c.total} películas con presupuesto (${c.share}) · M USD`}>
    <div className="contrast-values">{c.rows.map((row, i) => <div key={row.label} data-alternate={i === 0}><strong>{row.display}</strong><span>{row.label} · {row.base}</span></div>)}</div>
    <ComparisonChart rows={c.rows} unit="M USD" alternateIndex={0} />
    <p className="panel-note">Tratar montos desconocidos como cero reduce el promedio, aunque el total de dinero informado sea el mismo.</p>
  </Panel>
}

function ClaimTable({ data, routes }: { data: Snapshot; routes: Routes }) {
  return <details className="detail-shell" id="claim-matrix">
    <summary>Las 12 afirmaciones auditadas</summary>
    <div className="detail-content">
    <div className="table-wrap" role="region" aria-label="Matriz de afirmaciones" tabIndex={0}><table>
      <thead><tr><th scope="col">Caso</th><th scope="col">Afirmación heredada</th><th scope="col">Dictamen</th><th scope="col">Evidencia</th><th scope="col">Uso recomendado</th></tr></thead>
      <tbody>{data.claims.map(c => <tr key={c.id}><th scope="row"><Route routes={routes} changes={{ vista: "evidencia", caso: c.id, pagina: null }} focus="page-title">{c.id}</Route></th>
        <td>{c.legacy}</td><td><span className="status">{c.status}</span></td><td>{c.result}<small>{c.rule}</small></td><td>{c.action}</td></tr>)}</tbody>
    </table></div></div>
  </details>
}

function Overview({ data, routes }: { data: Snapshot; routes: Routes }) {
  const p = data.presence
  const country = data.query.country ? data.query.filters[3] : p.rows[0]?.label
  const cards = [
    { title: "Títulos únicos", link: "Ver detalle del catálogo", target: "caso-auditado" },
    { title: "Cobertura de presupuesto", link: "Ver cobertura por dato", target: "cobertura-financiera" },
    { title: "Presupuesto medio", link: "Ver detalle del presupuesto", target: "cobertura-financiera" },
    { title: country ? `Títulos en ${country}` : "Títulos por país", link: "Ver títulos por país", target: "titulos-por-pais" },
    { title: "Nota más alta", link: "Ver películas mejor valoradas", target: "peliculas-valoradas" },
  ]
  return <div className="body-grid">
    <section id="indicadores" aria-label="Indicadores del catálogo">
      <div className="metric-grid">{data.metrics.map((metric, i) => {
        const Icon = metricIcons[i]
        const { title, link, target } = cards[i]
        const arrow = <><span className="sr-only">{link}</span><ArrowRight size={14} aria-hidden="true" /></>
        return <Card key={metric.id} className="metric" data-kpi={metric.id}>
          <div className="metric-label"><Icon size={16} aria-hidden="true" /><h3>{title}</h3></div>
          <div className="metric-value" title={metric.detail}>{metric.value}</div>
          <span className="sr-only">{metric.detail}</span>
          {i === 0 ? <Route className="metric-link" routes={routes} changes={{ vista: "evidencia", caso: "AUD01", pagina: null }} focus={target}>{arrow}</Route>
            : <a className="metric-link" href={`#${target}`} onClick={e => follow(e, routes, {}, target)}>{arrow}</a>}
        </Card>
      })}</div>
    </section>
    <div className="two-up">
      <Panel title="Presupuesto informado por año" note="% de películas con presupuesto informado"
        action={<a className="icon-button" href={routes.href({ exportar: "cobertura" })} download><span className="sr-only">Descargar cobertura por año</span><ArrowDownToLine size={16} /></a>}>
        <CoverageChart rows={data.trend} />
        <details className="inline-details"><summary>Ver valores por año</summary>
          <Table heads={["Año", "Con presupuesto", "Películas", "Cobertura"]} rows={data.trend.map(r => [r.year, integer.format(r.count), integer.format(r.total), r.label])} name="Cobertura por año" />
        </details>
      </Panel>
      <Panel id="titulos-por-pais" title="Títulos por país" note="Hasta cinco países por número de títulos asociados">
        <CountryChart rows={p.rows} highlighted={country} />
        <details className="inline-details"><summary>Ver países y recuentos</summary>
          <p className="panel-note">{integer.format(p.known)}/{integer.format(p.total)} títulos tienen país informado. Las coproducciones aportan a cada país asociado.</p>
          <Table heads={["País", "Títulos únicos"]} rows={p.rows.map(r => [r.label, r.display])} name="Países y títulos asociados" />
        </details>
      </Panel>
    </div>
    <div className="two-up">
      <Panel id="cobertura-financiera" title="Datos financieros reportados" note="Presupuesto y taquilla de las películas seleccionadas"
        action={<Route className="icon-button" routes={routes} changes={{ vista: "evidencia", caso: "AUD03", pagina: null }} focus="caso-auditado"><span className="sr-only">Ver evidencia de presupuesto</span><ArrowRight size={16} /></Route>}>
        <div className="coverage-list">{data.coverage.map(item => <div key={item.label}><span>{item.label}<small>{integer.format(item.count)}/{integer.format(item.total)} películas</small></span><strong>{item.value}</strong></div>)}</div>
      </Panel>
      <Panel id="peliculas-valoradas" title="Películas mejor valoradas" note={`${data.query.threshold ? `Mínimo ${data.query.threshold} votos` : "Sin mínimo de votos"} · ${integer.format(data.ranking.eligible)} elegibles`}
        action={<Route className="icon-button" routes={routes} changes={{ vista: "escenarios", pagina: null }} focus="page-title"><span className="sr-only">Comparar umbrales de votos</span><ArrowRight size={16} /></Route>}>
        <Table heads={["Título", "Nota/10", "Votos"]} rows={data.ranking.rows.map(([, title, score, votes]) => [title, score, integer.format(votes)])} name="Películas mejor valoradas" />
      </Panel>
    </div>
    <details className="inline-details"><summary>Definiciones de los indicadores</summary>
      <Table heads={["Indicador", "Regla", "Denominador", "Procedencia"]}
        rows={data.metrics.map(m => [m.label, m.formula, m.base, m.source])} name="Ficha de indicadores" />
    </details>
  </div>
}

function Evidence({ data, routes }: { data: Snapshot; routes: Routes }) {
  const claim = data.claims.find(c => c.id === data.query.case)
  const d = data.detail
  if (!claim) return null

  const fixed = claim.id === "AUD03" || claim.id === "AUD06"
  const scope = claim.id === "AUD03" ? `${data.contrast.total} películas de la muestra auditada · cohorte fija`
    : claim.id === "AUD06" ? "Cruce país–género para Estados Unidos · cohorte fija de origen" : "Catálogo · filtros activos"
  return <div className="evidence-layout">
    <nav className="topic-index" aria-label="Temas de evidencia">
      {evidenceTopics.map(group => <div key={group.label} className="topic-group">
        <h2>{group.label}</h2>
        <ul>{group.cases.map(id => {
          const changes = { vista: "evidencia", caso: id, pagina: null }
          return <li key={id}><a href={routes.href(changes)} aria-current={id === claim.id ? "page" : undefined}
            onClick={e => follow(e, routes, changes, "caso-auditado")}>
            <span>{caseTitles[id]}</span><ArrowRight size={13} aria-hidden="true" />
          </a></li>
        })}</ul>
      </div>)}
    </nav>
    <div className="body-grid evidence-case">
    <section className="decision-banner case-banner" id="caso-auditado" aria-labelledby="case-title">
      <div>
        <div className="case-context"><span>{caseTitles[claim.id]}</span><span className="status">{claim.status}</span></div>
        <h2 id="case-title">{decisions[claim.id]}</h2>
        <p>{claim.action}</p>
      </div>
      <Route className="text-link" routes={routes} changes={{ vista: "dictamen", pagina: null }} focus="page-title">Volver al resumen</Route>
    </section>
    <Panel title="Qué sustenta la decisión" note="Hallazgo en la publicación de referencia">
      <p className="case-result">{claim.result}</p>
      <details className="inline-details" key={claim.id}><summary>Ver la afirmación anterior</summary>
        <p className="panel-note legacy-text">{claim.legacy}</p>
        {claim.legacyValue && <p className="panel-note">Valor declarado · {claim.id === "AUD06" ? integer.format(Number(claim.legacyValue)) : claim.legacyValue}</p>}
      </details>
    </Panel>
    {data.query.case === "AUD03" && <Budget data={data} />}
    {data.query.case === "AUD06" && <Panel id="aud06-contraste" title="Una unión puede repetir el mismo título" note="Estados Unidos · cohorte fija del catálogo de origen">
      <div className="contrast-values cross-values"><div><strong>{integer.format(data.cross.unique)}</strong><span>Títulos únicos asociados a EE. UU.</span></div>
        <div data-alternate="true"><strong>{integer.format(data.cross.rows)}</strong><span>Filas del doble cruce país–género</span></div></div>
      <ComparisonChart unit="Recuento" alternateIndex={1} rows={[
        { label: "Títulos únicos", value: data.cross.unique, display: integer.format(data.cross.unique) },
        { label: "Filas del cruce", value: data.cross.rows, display: integer.format(data.cross.rows) },
      ]} />
      <p className="panel-note">Cada género asociado puede multiplicar las filas de un título. K4 cuenta IDs distintos dentro de cada país.</p>
    </Panel>}
    {claim.id === "AUD07" && <Route className="button secondary action-start" routes={routes} changes={{ vista: "escenarios", pagina: null }} focus="page-title">Comparar políticas de votos <ArrowRight size={16} /></Route>}
    {d && <details className="detail-shell" id="filas" key={claim.id}>
      <summary>{fixed ? "Fuente, regla y registros" : "Fuente, regla y catálogo de referencia"}</summary>
      <div className="detail-content">
        <p className="technical-rule"><strong>{claim.id} · Fuente y regla</strong><span>{claim.rule}</span></p>
        {claim.id === "AUD03" && <div className="proof">
          <strong>Misma suma de US${integer.format(data.contrast.sum)}</strong>
          <span>S/{data.contrast.total} = (S/{data.contrast.reported}) × ({data.contrast.reported}/{data.contrast.total})</span>
        </div>}
        <p className="panel-note detail-scope">{scope}. {fixed ? "Registros utilizados en el contraste." : "Filas del catálogo para consultar títulos de esta selección."}</p>
        <Table heads={d.headers} rows={d.rows} name="Detalle por contenido_id" />
        <nav className="pagination" aria-label="Páginas de detalle">
          {d.page > 1 && <Route routes={routes} changes={{ pagina: d.page - 1 }} focus="filas">Anterior</Route>}
          <span>{d.from}–{d.to} de {integer.format(d.total)} · Página {d.page}/{d.pages}</span>
          {d.page < d.pages && <Route routes={routes} changes={{ pagina: d.page + 1 }} focus="filas">Siguiente</Route>}
        </nav>
        <div className="panel-actions"><a className="button secondary" href={routes.href({ exportar: "pagina" })} download>CSV de esta página</a>
          <a className="button secondary" href={routes.href({ exportar: "detalle" })} download>CSV de todo el detalle</a></div>
      </div>
    </details>}
    <ClaimTable data={data} routes={routes} />
    </div>
  </div>
}

function Scenarios({ data, routes }: { data: Snapshot; routes: Routes }) {
  const { threshold } = data.query
  const rank = data.ranking
  const reference = rank.comparison.find(option => option.threshold === 10)
  const difference = rank.eligible - (reference?.eligible ?? rank.eligible)
  const flow = rank.rows.find(r => r[5] === "MOV_1280407")
  const flowText = flow ? `Flow queda en el puesto ${flow[0]} con ${integer.format(flow[3])} votos.`
    : rank.departed.includes("Flow") ? `Flow sale del top 5 con el umbral de ${threshold} votos.` : null
  const policies: Record<number, string> = { 0: "Referencia del tablero anterior", 10: "Exploración", 50: "Preselección propuesta" }
  const effect = !data.scope.movies ? "Esta cohorte no tiene películas."
    : threshold === 10 ? "Punto de comparación para medir el efecto de cambiar el mínimo de votos."
      : difference === 0 ? "El número de películas elegibles coincide con el umbral de 10 votos en esta cohorte."
        : `${integer.format(Math.abs(difference))} películas elegibles ${difference < 0 ? "menos" : "más"} que con el mínimo de 10 votos.`

  return <div className="body-grid">
    <Panel title="Comparar políticas de votos" note={`Cada política se aplica a las mismas ${integer.format(data.scope.movies)} películas de la cohorte activa.`}
      action={<Route className="text-link" routes={routes} changes={{ vista: "evidencia", caso: "AUD07", pagina: null }} focus="caso-auditado">Ver evidencia sobre votos <ArrowRight size={15} /></Route>}>
      <div className="policy-grid" role="group" aria-label="Escenario de mínimo de votos">
        {rank.comparison.map(({ threshold: minimum, eligible }) => {
          const label = minimum === 0 ? "Sin mínimo" : `${minimum} votos`
          return <button className="policy-option" type="button" key={minimum} aria-pressed={threshold === minimum} aria-label={label}
            aria-describedby={`policy-note-${minimum}`} onClick={() => routes.navigate({ votos: minimum, pagina: null })}>
            <strong>{label}</strong><span id={`policy-note-${minimum}`}>
              {policies[minimum]}<small>{integer.format(eligible)} películas elegibles</small>
            </span>
          </button>
        })}
      </div>
      <div className="policy-impact"><p aria-live="polite">{effect}</p>
        <button type="button" className="text-button" onClick={() => routes.navigate({ votos: null, pagina: null })}>Restablecer umbral</button>
      </div>
    </Panel>
    <Panel id="ranking" title="Qué títulos prioriza esta política" note={`Top 5 · ${integer.format(rank.eligible)}/${integer.format(data.scope.movies)} películas elegibles · ${threshold === 0 ? "sin mínimo de votos" : `mínimo ${threshold} votos`}`}
      action={<a className="button secondary" href={routes.href({ exportar: "ranking" })} download><ArrowDownToLine size={16} /> CSV del ranking</a>}>
      {flowText && <p className="insight" aria-live="polite">{flowText}</p>}
      <div className="table-wrap ranking-table" role="region" aria-label="Ranking del escenario" tabIndex={0}>
        <table><thead><tr>{rank.headers.slice(0, 5).map(head => <th key={head} scope="col">{head}</th>)}</tr></thead>
          <tbody>{rank.rows.length ? rank.rows.map(([position, title, score, votes, change, id]) => <tr key={id} data-title-id={id}>
            <td>{position}</td><th scope="row"><details className="title-detail"><summary>{title}</summary>
              <dl><dt>Registro de origen</dt><dd>{id}</dd><dt>Nota reportada</dt><dd>{score}/10</dd><dt>Votos reportados</dt><dd>{integer.format(votes)}</dd></dl>
            </details></th><td>{score}</td><td>{integer.format(votes)}</td><td>{change}</td>
          </tr>) : <tr><td colSpan={5}>No hay películas elegibles con esta política.</td></tr>}</tbody>
        </table>
      </div>
      {rank.departed.length > 0 && <p className="panel-note departures">Salen del top 5 respecto de 10 votos: {rank.departed.join(", ")}.</p>}
      <details className="inline-details"><summary>Fuente y regla de orden</summary><p className="panel-note">Notas y votos reportados en el catálogo de origen. Orden por nota descendente, votos descendentes e ID ascendente.</p></details>
    </Panel>
  </div>
}

function App() {
  const [collapsed, setCollapsed] = useState(true)
  const [search, setSearch] = useState(window.location.search)
  const [loaded, setLoaded] = useState<{ search: string; data: Snapshot }>()
  const [failure, setFailure] = useState<{ search: string; message: string }>()
  const [focusTarget, setFocusTarget] = useState(() => window.location.hash.slice(1))
  const loading = loaded?.search !== search && failure?.search !== search
  const error = failure?.search === search ? failure.message : undefined
  const data = error ? undefined : loaded?.data

  useEffect(() => {
    const restore = () => { setFocusTarget("page-title"); setSearch(window.location.search) }
    window.addEventListener("popstate", restore)
    return () => window.removeEventListener("popstate", restore)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    async function refresh() {
      try {
        const response = await fetch(`/api/dashboard${search}`, { signal: controller.signal, cache: "no-store" })
        const result = await response.json()
        if (!response.ok) throw new Error(result.error)
        setFailure(undefined)
        setLoaded({ search, data: result })
      } catch (e) {
        if (!controller.signal.aborted) setFailure({ search, message: e instanceof Error ? e.message : "No se pudo consultar la publicación." })
      }
    }
    void refresh()
    return () => controller.abort()
  }, [search])

  const view: View = data?.query.view ?? "dictamen"
  useEffect(() => {
    if (loading || !focusTarget) return
    const target = document.getElementById(focusTarget)
    const actionable = target instanceof HTMLDetailsElement ? target.querySelector("summary") : target
    if (actionable) {
      if (!(actionable instanceof HTMLElement && actionable.tabIndex >= 0)) actionable.setAttribute("tabindex", "-1")
      actionable.focus()
    }
    setFocusTarget("")
  }, [loading, focusTarget, view])

  const href: Link = changes => {
    const params = new URLSearchParams(changes.exportar && loaded ? loaded.search : search)
    for (const [key, value] of Object.entries(changes)) {
      if (value === null) params.delete(key)
      else params.set(key, String(value))
    }
    return params.size ? `/?${params}` : "/"
  }
  const navigate: Navigate = (changes, focus) => {
    const next = href(changes)
    if (focus) setFocusTarget(focus)
    if (next !== window.location.pathname + search) {
      window.history.pushState(null, "", next)
      setSearch(window.location.search)
    }
  }
  const routes = { navigate, href }
  const headings = { dictamen: "Streamview Indicator", evidencia: "Evidencia para decidir", escenarios: "Umbral de preselección" }
  const subtitles = { dictamen: "", evidencia: "Elige un tema para revisar la recomendación y el hallazgo que la respalda.", escenarios: "Revisa cuántas películas quedan elegibles y cómo cambia el top 5." }

  return <div className="application">
    <a className="skip" href="#main">Saltar al contenido</a>
    <header className="topbar">
      <div className="top-brand">
        <button type="button" className="sidebar-toggle" aria-controls="workspace-sidebar" aria-expanded={!collapsed}
          aria-label={collapsed ? "Expandir barra lateral" : "Plegar barra lateral"} title={collapsed ? "Expandir barra lateral" : "Plegar barra lateral"}
          onClick={() => setCollapsed(value => !value)}><Menu size={20} aria-hidden="true" /></button>
        <a className="brand" href={href({ vista: null, pagina: null })}
          onClick={e => follow(e, routes, { vista: null, pagina: null }, "page-title")}>
          <BarChart3 size={20} strokeWidth={2.2} aria-hidden="true" /> Streamview Indicator
        </a>
      </div>
      <span className="project-code">Catálogo audiovisual</span>
    </header>
    <div className="workspace" data-collapsed={collapsed}>
      <aside className="sidebar" id="workspace-sidebar">
        <nav aria-label="Vistas de Streamview">{views.map(({ id, title, icon: Icon }) => {
          const changes = { vista: id === "dictamen" ? null : id, pagina: null }
          return <a className="nav-item" key={id} href={href(changes)} title={title} aria-current={view === id ? "page" : undefined}
            onClick={e => follow(e, routes, changes, "page-title")}><Icon size={18} aria-hidden="true" /><span className="nav-text">{title}</span></a>
        })}</nav>
        {data && <>
          <Downloads data={data} href={href} />
          <div className="side-source" title={`${data.publication.passed}/${data.publication.total} controles aprobados`}>
            <CircleCheck size={17} aria-hidden="true" /><div className="nav-text"><strong>Publicación validada</strong><span>{data.publication.passed}/{data.publication.total} controles</span></div>
          </div>
        </>}
      </aside>
      <main id="main" tabIndex={-1} aria-busy={loading}>
        <div className="main-top"><div><div className="breadcrumb"><Layers3 size={14} /> Audiovisual 2.0 <span>/</span> {views.find(v => v.id === view)?.title}</div>
          <h1 id="page-title" tabIndex={-1}>{headings[view]}</h1>{subtitles[view] && <p>{subtitles[view]}</p>}</div>
          {data && <Filters data={data} navigate={navigate} />}
        </div>
        <div className="sr-only" role="status">{loading ? "Actualizando indicadores" : data ? `Cohorte activa con ${integer.format(data.scope.titles)} títulos` : ""}</div>
        {error && <div className="error" role="alert"><ShieldAlert size={22} /><div><strong>No se pudo abrir la publicación</strong><p>{error}</p></div></div>}
        {!data && loading && <p className="loading">Cargando indicadores…</p>}
        {data && <>
          {view === "dictamen" && <Overview data={data} routes={routes} />}
          {view === "evidencia" && <Evidence data={data} routes={routes} />}
          {view === "escenarios" && <Scenarios data={data} routes={routes} />}
          <footer><ListChecks size={15} /><span>Metadatos de origen sin verificación externa. El catálogo identifica los proyectos ficticios y los costos simulados.</span>
            <a href={href({ exportar: "validacion" })} download>Registro de validación</a></footer>
        </>}
      </main>
    </div>
  </div>
}

createRoot(document.getElementById("root")!).render(<App />)
