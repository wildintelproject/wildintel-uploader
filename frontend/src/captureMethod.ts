/** How the camera of a deployment is triggered (#310), as Camtrap DP names it. A research project says which its cameras use: with one only, it is not asked. */
import type { DeploymentFields } from './types'

export type CaptureMethod = 'activityDetection' | 'timeLapse'

export const CAPTURE_METHOD_OPTIONS: { value: CaptureMethod; label: string }[] = [
  { value: 'activityDetection', label: 'Activity detection' },
  { value: 'timeLapse', label: 'Time-lapse' },
]

export const captureMethodLabel = (method: unknown) => CAPTURE_METHOD_OPTIONS.find((o) => o.value === method)?.label ?? String(method)

/** Whether the method is asked for: only in a research project that uses both (its sensor method is 3). */
export const asksCaptureMethod = (project: { sensor_method: number } | null | undefined) => project?.sensor_method === 3

/** Whether a camera is left out after a visit: an Installation, or a Revision that neither takes it away nor finds it stolen. Only then has the visit a method. */
export const cameraStays = (actions: string[]) => actions.includes('Installation') || (actions.includes('Revision') && !actions.includes('Desinstallation') && !actions.includes('Stolen'))

/** A deployment with its method: the only one of its research project; else what it says, else activity detection. */
export function withCaptureMethod(d: DeploymentFields, project: { sensor_method: number } | null | undefined): DeploymentFields {
  const fixed = project?.sensor_method === 1 ? 'activityDetection' : project?.sensor_method === 2 ? 'timeLapse' : null
  const method: CaptureMethod = fixed ?? d.capture_method ?? 'activityDetection'
  return method === d.capture_method ? d : { ...d, capture_method: method }
}
