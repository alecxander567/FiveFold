// src/features/clients/labels.ts

import type { ClientServiceType } from './types'

export const serviceTypeLabels: Record<ClientServiceType, string> = {
  website: 'Website',
  mobile_app: 'Mobile app',
  software: 'Custom software',
  ui_ux: 'UI/UX design',
  automation: 'Automation',
  it_consulting: 'IT consulting',
  other: 'Other',
}

export const serviceTypeOptions = (
  Object.keys(serviceTypeLabels) as ClientServiceType[]
).map((value) => ({ value, label: serviceTypeLabels[value] }))
