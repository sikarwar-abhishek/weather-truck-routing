import { useState } from 'react'
import type { AnalysisRequest } from '../../types/api'
import { defaultDeparture, toRequest, validate, type FormErrors, type FormValues } from '../../utils/validation'

interface Props {
  busy: boolean
  onSubmit: (req: AnalysisRequest) => void
}

export function RouteForm({ busy, onSubmit }: Props) {
  const [values, setValues] = useState<FormValues>({
    origin: '', destination: '', departure: defaultDeparture(), loadWeight: '38000', interval: '25',
  })
  const [errors, setErrors] = useState<FormErrors>({})
  const set = (k: keyof FormValues) => (e: { target: { value: string } }) =>
    setValues((v) => ({ ...v, [k]: e.target.value }))

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    const found = validate(values)
    setErrors(found)
    if (Object.keys(found).length === 0) onSubmit(toRequest(values))
  }

  const field = (k: keyof FormValues, label: string, input: React.ReactNode) => (
    <div className="field">
      <label htmlFor={k}>{label}</label>
      {input}
      {errors[k] && <p className="field-error" id={`${k}-error`} role="alert">{errors[k]}</p>}
    </div>
  )
  const a11y = (k: keyof FormValues) => ({ id: k, 'aria-invalid': !!errors[k], 'aria-describedby': errors[k] ? `${k}-error` : undefined })

  return (
    <form className="panel" onSubmit={submit} noValidate>
      <h2>Plan a trip</h2>
      {field('origin', 'Origin', <input {...a11y('origin')} value={values.origin} onChange={set('origin')} placeholder="Denver, CO" autoComplete="off" />)}
      {field('destination', 'Destination', <input {...a11y('destination')} value={values.destination} onChange={set('destination')} placeholder="Kansas City, MO" autoComplete="off" />)}
      {field('departure', 'Departure (your local time)', <input {...a11y('departure')} type="datetime-local" value={values.departure} onChange={set('departure')} />)}
      <div className="row">
        {field('loadWeight', 'Load (lb)', <input {...a11y('loadWeight')} inputMode="numeric" value={values.loadWeight} onChange={set('loadWeight')} />)}
        {field('interval', 'Checkpoint every', (
          <select {...a11y('interval')} value={values.interval} onChange={set('interval')}>
            <option value="10">10 miles</option>
            <option value="25">25 miles</option>
            <option value="50">50 miles</option>
          </select>
        ))}
      </div>
      <button type="submit" className="primary" disabled={busy}>{busy ? 'Analysing…' : 'Analyse routes'}</button>
    </form>
  )
}
