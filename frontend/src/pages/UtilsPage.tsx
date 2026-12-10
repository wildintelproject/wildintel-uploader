import { useState } from 'react'
import type { ReactNode } from 'react'
import TaskCard, { ArrowIcon, MENU_ICONS, PageHeader, UTIL_ICONS } from '../components/TaskCard'
import RepairPage from './RepairPage'
import StatusHistoryPage from './StatusHistoryPage'
import SyncCollectionsPage from './SyncCollectionsPage'
import SetupWizardPage from './SetupWizardPage'
import TimeFixPage from './TimeFixPage'
import { PAGE_CLASS } from '../components/PageBar'

export type Util = 'setup' | 'timefix' | 'repair' | 'sync' | 'history'

const UTILS: { value: Util; icon: ReactNode; title: string; description: string }[] = [
  { value: 'setup', icon: UTIL_ICONS.setup, title: 'Initial setup', description: 'A guide that asks, step by step, for the research project, its trappers and their roles, its locations, its cameras and its SD cards.' },
  { value: 'timefix', icon: UTIL_ICONS.timefix, title: 'Check and fix dates and times', description: 'Compare the dates of the images in a folder with the period of the visit, when the camera clock went wrong. Shift a run of images, or remove the ones whose time cannot be trusted. Every fix is written down.' },
  { value: 'repair', icon: UTIL_ICONS.repair, title: 'Repair local deployments', description: 'Check which deployments of a local collection are still valid, and write the description files of the others again from what their folders hold.' },
  { value: 'sync', icon: UTIL_ICONS.sync, title: 'Sync local collections', description: 'Check the local folders against what TRAPPER has for a classification project, and create what is missing: research project, locations, collections and deployments.' },
  { value: 'history', icon: UTIL_ICONS.history, title: 'Rebuild the history of the states', description: 'Work out the changes of status of the locations, the cameras and the SD cards from the visits kept, for what was kept before the history was. Nothing of the history is lost.' },
]

interface Props {
  onBack: () => void
  /** Opens the settings, where the active research project is changed. */
  onOpenSettings?: (section?: 'general') => void
  settingsOpen?: boolean
  /** The utility it opens on. */
  start?: Util
  /** Goes to the main menu. */
  onMainMenu?: () => void
  /** Goes to Register visits: what comes after the initial setup. */
  onRegisterVisit?: () => void
}

/** The maintenance tasks besides importing and uploading — each shown in place of the list once chosen. */
export default function UtilsPage({ onBack, onOpenSettings, settingsOpen, start, onMainMenu, onRegisterVisit }: Props) {
  const [util, setUtil] = useState<Util | null>(start ?? null)

  if (util) {
    return (
      <div>
        {util === 'setup' ? <SetupWizardPage onBack={() => setUtil(null)} onMainMenu={onMainMenu} onRegisterVisit={onRegisterVisit} /> : util === 'timefix' ? <TimeFixPage onBack={() => setUtil(null)} onOpenSettings={onOpenSettings} settingsOpen={settingsOpen} /> : util === 'repair' ? <RepairPage onBack={() => setUtil(null)} onOpenSettings={onOpenSettings} settingsOpen={settingsOpen} /> : util === 'history' ? <StatusHistoryPage onBack={() => setUtil(null)} onOpenSettings={onOpenSettings} settingsOpen={settingsOpen} /> : <SyncCollectionsPage onBack={() => setUtil(null)} onOpenSettings={onOpenSettings} settingsOpen={settingsOpen} />}
      </div>
    )
  }

  return (
    <div className={PAGE_CLASS}>
      <PageHeader icon={MENU_ICONS.utils} title="Utilities" description="Maintenance of the local collections." parent="Menu" onParent={onBack} />
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {UTILS.map((u) => <TaskCard key={u.value} icon={u.icon} title={u.title} description={u.description} onClick={() => setUtil(u.value)} />)}
      </div>
      <div className="mt-10">
        <button type="button" className="inline-flex items-center gap-2 px-4 h-10 text-sm font-medium bg-zinc-100 dark:bg-zinc-800 text-zinc-800 dark:text-zinc-200 rounded-lg hover:bg-zinc-200 dark:hover:bg-zinc-700 transition-colors" onClick={onBack}><ArrowIcon back /> Back</button>
      </div>
    </div>
  )
}
