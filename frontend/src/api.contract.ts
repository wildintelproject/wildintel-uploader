/**
 * #252 — what the backend answers is what the frontend expects. The OpenAPI of the backend (`openapi.json`) makes `api.generated.ts`; each line here says
 * that an answer of the backend can be used as the type the frontend has written by hand for it. When a route changes what it answers, the generated
 * type changes, the line stops compiling (`npm run build`, and CI), and the hand-written type — or the route — is the one to fix.
 */
import type { components } from './api.generated'
import type {
  AccessCheck, DeploymentCheckResult, FieldDeployment, GuessedDetails, LogEntry, ScanResult, SessionScan, SessionSummary, StoredVisit, Timeline, UploadCollection, ValidationResult,
} from './types'

type Schemas = components['schemas']

/**
 * What the backend sends of a schema. The routes answer with `response_model_exclude_unset`, so a key that is optional is left out when it has no value
 * and never sent as `null`: the `| null` the OpenAPI says of it is dropped here. A key that is required keeps its `null`.
 */
type Sent<T> = T extends (infer Item)[] ? Sent<Item>[]
  : T extends object ? { [K in keyof T]: unknown extends T[K] ? T[K] : undefined extends T[K] ? Sent<NonNullable<T[K]>> | undefined : Sent<T[K]> }
  : T

/** `true` when what the backend answers (`Backend`) can be used as what the frontend expects (`Frontend`). */
type Answers<Backend, Frontend> = [Sent<Backend>] extends [Frontend] ? true : false

/** Fails to compile unless every entry is `true`. */
type AllTrue<T extends Record<string, true>> = T

export type Contract = AllTrue<{
  validateImages: Answers<Schemas['ValidateImagesAnswer'], ValidationResult>
  validateDeployment: Answers<Schemas['ValidateDeploymentAnswer'], DeploymentCheckResult>
  guessDetails: Answers<Schemas['GuessDetailsAnswer'], GuessedDetails>
  scanFolder: Answers<Schemas['ScanFolderAnswer'], ScanResult>
  scanSession: Answers<Schemas['ScanSessionAnswer'], SessionScan>
  logEntry: Answers<Schemas['LogEntryAnswer'], LogEntry>
  checkAccess: Answers<Schemas['Check'], AccessCheck>
  sessions: Answers<Schemas['ListSessionsItem'], SessionSummary>
  collections: Answers<Schemas['LocalCollection'], UploadCollection>
  timefixTimeline: Answers<Schemas['TimelineAnswer'], Timeline>
  fieldDeployments: Answers<Schemas['DeploymentOfVisits'], FieldDeployment>
  // A visit is told with only the fields it has, so none is required here: what is checked is the type of every one that comes.
  closeWithoutImages: Answers<Schemas['CloseWithoutImagesAnswer'], Partial<StoredVisit>>
}>
