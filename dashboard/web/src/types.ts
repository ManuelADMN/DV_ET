export type View = "dictamen" | "evidencia" | "escenarios"
export type Filter = "origin" | "format" | "year" | "country"
export type Cell = string | number | null
export type Metric = { id: string; label: string; value: string; detail: string; formula: string; base: string; source: string }
export type Claim = { id: string; legacy: string; legacyValue: string; status: string; result: string; action: string; rule: string }
export type ChartRow = { label: string; value: number; display: string }
export type Detail = { headers: string[]; rows: Cell[][]; scope: string; page: number; pages: number; from: number; to: number; total: number }

export type Snapshot = {
  publication: { version: string; passed: number; total: number }
  query: Record<Filter, string> & { view: View; case: string; threshold: number; filters: string[]; thresholds: number[] }
  options: Record<Filter, [string, string][]>
  metrics: Metric[]
  scope: { movies: number; titles: number; origin: number; fiction: number }
  coverage: { label: string; count: number; total: number; value: string }[]
  trend: { year: string; count: number; total: number; label: string; value: number }[]
  presence: { known: number; total: number; associations: number; rows: ChartRow[] }
  contrast: { total: number; reported: number; sum: number; share: string; rows: (ChartRow & { base: number })[] }
  cross: { unique: number; rows: number }
  ranking: {
    headers: string[]; eligible: number; rows: [number, string, string, number, string, string][]; departed: string[]
    comparison: { threshold: number; eligible: number }[]
  }
  claims: Claim[]
  detail: Detail | null
}
