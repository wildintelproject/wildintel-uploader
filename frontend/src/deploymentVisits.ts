/** The visits of a deployment among those kept: the one that left the camera and the one that collected its card. */
type Kept = { session: string; location_id: string; date: string; time: string }

/** The first visit to the site in the revision the camera was left in, and the first one after it in the revision it was collected in: a location installed and
 * removed for good in one revision has both in it (#361), so the revision alone does not tell them apart. */
export function deploymentVisits<V extends Kept>(visits: V[], site: string, startSession: string | null, endSession: string | null): { visit: V; end: V | null } | null {
  const when = (v: Kept) => `${v.date}T${v.time}`
  const there = visits.filter((v) => v.location_id.toLowerCase() === site.toLowerCase()).sort((a, b) => when(a).localeCompare(when(b)))
  const visit = there.find((v) => v.session === startSession)
  if (!visit) return null
  return { visit, end: there.find((v) => v.session === endSession && when(v) > when(visit)) ?? null }
}
