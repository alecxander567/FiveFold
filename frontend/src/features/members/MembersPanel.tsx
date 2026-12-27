// src/features/members/MembersPanel.tsx

import { useState } from 'react'

import InvitationsPanel from './InvitationsPanel'
import JoinRequestsPanel from './JoinRequestsPanel'
import MemberDirectory from './MemberDirectory'
import type { CurrentUser } from '../auth/types'

interface MembersPanelProps {
  user: CurrentUser
  onReady?: () => void
}

type Tab = 'directory' | 'invitations' | 'join-requests'

function MembersPanel({ user, onReady }: MembersPanelProps) {
  const canManage = user.role === 'admin' || user.role === 'co_admin'
  const [tab, setTab] = useState<Tab>('directory')

  const tabs: { id: Tab; label: string }[] = [
    { id: 'directory', label: 'Directory' },
    ...(canManage ? [{ id: 'invitations' as Tab, label: 'Invitations' }] : []),
    { id: 'join-requests', label: 'Join requests' },
  ]

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2">
        {tabs.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={`rounded-full px-4 py-2 text-sm font-bold transition-colors ${
              tab === item.id ? 'bg-dark text-cream' : 'bg-light text-secondary hover:text-dark'
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === 'directory' && <MemberDirectory user={user} onReady={onReady} />}
      {tab === 'invitations' && canManage && <InvitationsPanel />}
      {tab === 'join-requests' && <JoinRequestsPanel user={user} />}
    </div>
  )
}

export default MembersPanel
