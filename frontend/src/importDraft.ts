/** What was chosen and typed in the import of a whole revision, kept in the browser so a reload of the page doesn't lose it (#413). What the checks and
 * the preparation found is not kept: they are run again. */
import type { DeploymentCheck, DeploymentFields, GuessedDetails, ImageCheck, LocalResearchProject, SessionScan } from './types'

export const IMPORT_DRAFT_KEY = 'wildintel.importDraft'

export interface ImportDraft {
  version: 1
  savedAt: string
  project: LocalResearchProject
  /** Whether it had got past the origin: it is taken up at the images, else at the origin. */
  pastOrigin: boolean
  revisionPick: number | null
  pickedVisits: string[]
  folderVisit: Record<string, string>
  folderSd: Record<string, string>
  sessionDir: string
  scan: SessionScan
  included: string[]
  /** The folders saved already: they are left out when it is taken up. */
  saved: string[]
  revision: string
  revisionFromLog: string | null
  revisionFromVisits: boolean
  drafts: Record<string, { fields: DeploymentFields; timezone: string; ignoreDst: boolean | null }>
  guessed: Record<string, GuessedDetails>
  dateSources: Record<string, string>
  datesPicked: string[]
  detailsPick: Record<string, 'merge' | 'manual'>
  imageChecks: ImageCheck[]
  requiredImageChecks: ImageCheck[]
  deploymentChecks: DeploymentCheck[]
  requiredDeploymentChecks: DeploymentCheck[]
  preprocessSteps: string[]
}

/** The draft kept; null when there is none, or it can't be read. */
export function readImportDraft(): ImportDraft | null {
  try {
    const draft = JSON.parse(window.localStorage.getItem(IMPORT_DRAFT_KEY) ?? 'null') as ImportDraft | null
    const lists = [draft?.pickedVisits, draft?.included, draft?.saved, draft?.scan?.deployments]
    const maps = [draft?.drafts, draft?.guessed, draft?.dateSources, draft?.detailsPick, draft?.folderVisit, draft?.folderSd]
    return draft && draft.version === 1 && draft.project?.acronym && lists.every(Array.isArray) && maps.every((m) => m && typeof m === 'object') ? draft : null
  } catch {
    return null
  }
}

export function writeImportDraft(draft: ImportDraft): void {
  try { window.localStorage.setItem(IMPORT_DRAFT_KEY, JSON.stringify(draft)) } catch { /* it is only kept when it can be */ }
}

export function clearImportDraft(): void {
  try { window.localStorage.removeItem(IMPORT_DRAFT_KEY) } catch { /* nothing to do */ }
}
