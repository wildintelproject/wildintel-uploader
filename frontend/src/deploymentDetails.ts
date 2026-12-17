import { withCaptureMethod } from './captureMethod'
import { api } from './api'
import type { DeploymentFields } from './types'

/** What a created deployment says of itself — its deployment.json, kept in its folder of the collections folder — or null when it is not there. */
export async function readDeployment(researchProjectId: string, deploymentId: string): Promise<DeploymentFields | null> {
  const { path } = await api.collectionPath(researchProjectId, deploymentId)
  const { results } = await api.listLocalDeployments(path)
  const found = results.find((d) => d.deployment_id === deploymentId) ?? null
  if (!found || found.capture_method) return found
  // one saved before the capture method was kept says what its research project uses; activity detection when it uses both (#310)
  try {
    const project = (await api.listResearchProjects()).results.find((p) => p.acronym.toLowerCase() === researchProjectId.toLowerCase())
    return project ? withCaptureMethod(found, project) : found
  } catch {
    return found
  }
}
