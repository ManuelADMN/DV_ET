import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, LabelList, XAxis, YAxis } from "recharts"
import { ChartContainer, ChartTooltip, ChartTooltipContent } from "@/components/ui/chart"
import type { ChartRow, Snapshot } from "./types"

export const integer = new Intl.NumberFormat("es-CL", { useGrouping: "always" })
const config = { value: { label: "Valor", color: "var(--chart-blue)" } }

export function CoverageChart({ rows }: { rows: Snapshot["trend"] }) {
  if (!rows.length) return <div className="chart-empty">Sin datos. La cohorte activa tiene 0 películas.</div>

  return <ChartContainer config={config} className="chart trend-chart" initialDimension={{ width: 540, height: 230 }}>
    <AreaChart accessibilityLayer data={rows} margin={{ top: 12, right: 20, bottom: 5, left: 5 }}>
      <defs>
        <linearGradient id="budget-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3188dd" stopOpacity={0.23} />
          <stop offset="100%" stopColor="#3188dd" stopOpacity={0.04} />
        </linearGradient>
      </defs>
      <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
      <XAxis dataKey="year" tickLine={false} axisLine={false} tickMargin={9} minTickGap={25} interval="preserveStartEnd" />
      <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tickLine={false} axisLine={false} width={40} tickFormatter={v => `${v}%`} />
      <ChartTooltip content={<ChartTooltipContent hideIndicator formatter={(_value, _name, item) => {
        const row = item.payload as Snapshot["trend"][number]
        return <span><strong>{row.label}</strong> · {integer.format(row.count)}/{integer.format(row.total)} películas</span>
      }} />} />
      <Area dataKey="value" type="linear" stroke="var(--color-value)" strokeWidth={2.5} fill="url(#budget-fill)"
        dot={{ r: 3.4, strokeWidth: 2, fill: "#fff" }} activeDot={{ r: 5 }} isAnimationActive={false} />
    </AreaChart>
  </ChartContainer>
}

export function ComparisonChart({ rows, unit, alternateIndex }: { rows: ChartRow[]; unit: string; alternateIndex: number }) {
  return <ChartContainer config={config} className="chart comparison-chart" initialDimension={{ width: 330, height: 120 }}>
    <BarChart accessibilityLayer data={rows} margin={{ top: 4, right: 14, bottom: 3, left: 0 }}>
      <CartesianGrid vertical={false} stroke="var(--chart-grid)" strokeDasharray="3 4" />
      <YAxis tickLine={false} axisLine={false} width={unit === "M USD" ? 30 : 56} allowDecimals={false} tickCount={4}
        tickFormatter={v => integer.format(v)} domain={[0, "auto"]} />
      <XAxis dataKey="label" tickLine={false} axisLine={false} tickMargin={6} interval={0} />
      <ChartTooltip content={<ChartTooltipContent hideLabel hideIndicator formatter={(_v, _n, item) => {
        const row = item.payload as ChartRow
        return <span>{row.label} · <strong>{row.display}</strong></span>
      }} />} />
      <Bar dataKey="value" maxBarSize={60} radius={[4, 4, 0, 0]} isAnimationActive={false}>
        {rows.map((row, i) => <Cell key={row.label} fill={i === alternateIndex ? "var(--chart-orange)" : "var(--color-value)"}
          stroke={i === alternateIndex ? "var(--chart-orange-edge)" : undefined} />)}
      </Bar>
    </BarChart>
  </ChartContainer>
}

export function CountryChart({ rows, highlighted }: { rows: ChartRow[]; highlighted?: string }) {
  if (!rows.length) return <div className="chart-empty short">Sin países informados para esta cohorte.</div>

  const top = rows.slice(0, 5)
  return <ChartContainer config={config} className="chart country-chart" initialDimension={{ width: 540, height: 178 }}>
    <BarChart accessibilityLayer layout="vertical" data={top} margin={{ top: 2, right: 57, bottom: 0, left: 1 }}>
      <XAxis type="number" hide domain={[0, "dataMax"]} />
      <YAxis type="category" dataKey="label" width={89} tickLine={false} axisLine={false} interval={0} />
      <ChartTooltip content={<ChartTooltipContent hideLabel hideIndicator formatter={(_v, _n, item) => {
        const row = item.payload as ChartRow
        return <span>{row.label} · <strong>{row.display}</strong> títulos</span>
      }} />} />
      <Bar dataKey="value" fill="var(--color-value)" radius={[0, 4, 4, 0]} barSize={15} isAnimationActive={false}>
        {top.map(row => <Cell key={row.label} fill={row.label === highlighted ? "var(--chart-orange)" : "var(--color-value)"}
          stroke={row.label === highlighted ? "var(--chart-orange-edge)" : undefined} />)}
        <LabelList dataKey="display" position="right" offset={8} fill="#304a67" fontSize={11} />
      </Bar>
    </BarChart>
  </ChartContainer>
}
