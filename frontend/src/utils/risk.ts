import type { RiskName } from '../types/api'

export const RISK_ORDER: RiskName[] = ['LOW', 'MODERATE', 'HIGH', 'SEVERE', 'NO_TRAVEL']

export const RISK_LABEL: Record<RiskName | 'UNAVAILABLE', string> = {
  LOW: 'Low',
  MODERATE: 'Moderate',
  HIGH: 'High',
  SEVERE: 'Severe',
  NO_TRAVEL: 'No Travel',
  UNAVAILABLE: 'No data',
}

// Colour is never the only signal: labels and symbols accompany it everywhere it is used.
export const RISK_COLOR: Record<RiskName | 'UNAVAILABLE', string> = {
  LOW: '#2e9e5b',
  MODERATE: '#e6c229',
  HIGH: '#f08a24',
  SEVERE: '#d62f2f',
  NO_TRAVEL: '#3a1a5c',
  UNAVAILABLE: '#8a8f98',
}

export const RISK_SYMBOL: Record<RiskName | 'UNAVAILABLE', string> = {
  LOW: '●', MODERATE: '▲', HIGH: '◆', SEVERE: '■', NO_TRAVEL: '✕', UNAVAILABLE: '?',
}
