import type { ReactNode } from 'react'

interface PanelProps {
  title: string
  subtitle?: string
  children: ReactNode
}

export function Panel({ title, subtitle, children }: PanelProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6">
      <header className="mb-4">
        <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
      </header>
      {children}
    </section>
  )
}
