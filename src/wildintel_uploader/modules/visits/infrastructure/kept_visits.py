"""The visits kept with the records of the research projects — their visits, the unknown ones, the revisions planned —, kept by the ids of what
they point to and told with what it is called (domain.references): the catalog says it, through its contract, as the visits see it
(infrastructure.catalog_view)."""
from __future__ import annotations

import builtins

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import cast

from wildintel_uploader.modules.catalog.domain.ports import CatalogService
from wildintel_uploader.modules.visits.infrastructure import catalog_view as view
from wildintel_uploader.modules.visits.domain import deployments as visit_deployments, references as refs_of
from wildintel_uploader.modules.visits.domain.references import Refs
from wildintel_uploader.shared import audit, storage
from wildintel_uploader.modules.visits.domain.shapes import Camera, ClosedVisit, Location, SdCard, Trapper, UnknownVisit, Visit


class KeptVisits:
    """The visits of the research projects of a collections folder, kept by the ids of what they point to and told by their names.

    Args:
        root: The collections folder.
        catalog: Gives its catalog, through its contract.
    """

    def __init__(self, root: Path, catalog: Callable[[], CatalogService]) -> None:
        self.root, self._catalog = root, catalog

    def _store(self) -> storage.ProjectStore:
        """The records of the collections folder.

        Returns:
            The store.
        """
        return storage.open_store(self.root)

    def checkpoint(self, project: str) -> Callable[[], None]:
        """See VisitRepository.checkpoint.

        Args:
            project: The research project.
        """
        return storage.checkpoint(self._store, project, ["visits", "unknown_visits", "planned_revisions"])

    def _raw(self, project: str) -> builtins.list[Visit]:
        """The visits of a research project, as they are kept.

        Args:
            project: The research project.

        Returns:
            The records.
        """
        return cast(builtins.list[Visit], self._store().read_records(project, "visits"))   # the store keeps records: these are visits

    def _write_raw(self, project: str, visits: builtins.list[Visit]) -> None:
        """Keeps the visits of a research project as they are given.

        Args:
            project: The research project.
            visits: The records.
        """
        self._store().write_records(project, "visits", cast(builtins.list[dict], visits))

    def _refs(self, project: str, trappers=None) -> Refs:
        """What the visits of a research project point to.

        Args:
            project: The research project.
            trappers: The people, when they are known already; None to read them.

        Returns:
            The references.
        """
        catalog = self._catalog()
        cameras, cards = ([{**view.seen(i), "research_project": project} for i in catalog.equipment(project, kind, include_deleted=True)]
                          for kind in ("cameras", "sd_cards"))
        people = ([view.seen(t) for t in catalog.trappers(include_deleted=True)] if trappers is None
                  else [t if isinstance(t, dict) else t.model_dump(mode="json") for t in trappers])
        return Refs(self._locations(project), cast(builtins.list[Camera], cameras), cast(builtins.list[SdCard], cards), cast(builtins.list[Trapper], people))

    def _locations(self, project: str) -> builtins.list[Location]:
        """The locations of a research project — those removed too: a visit to one still says where it was."""
        return [view.seen(loc) for loc in self._catalog().locations(project, include_deleted=True)]

    def _modifiable(self, project: str) -> None:
        """Checks that a research project can be modified.

        Args:
            project: The research project.

        Raises:
            StorageError: It is archived.
        """
        self._catalog().require_project(project, modifiable=True)

    def kept_count(self, project: str) -> int:
        """How many records of visits a research project keeps — those removed too.

        Args:
            project: The research project.

        Returns:
            How many.
        """
        return len(self._raw(project))

    def list(self, project: str, location_id: str | None = None, trappers=None) -> builtins.list[Visit]:
        """The visits kept for a research project, in the order they were registered — those to one location (found ignoring case) when it is
        given. A file kept with a day and a time only, or with the names (an earlier version), is moved to instants and to ids when it is read — in
        the timezone its locations say —, and written back so.

        Raises:
            storage.StorageError: the research project id can't be a folder name."""
        raw = self._raw(project)
        kept, visits = refs_of.read_kept(raw, self._refs(project, trappers), project)
        if kept != raw and raw:
            self._write_raw(project, kept)
        if location_id is None:
            return visits
        return [v for v in visits if str(v.get("location_id", "")).lower() == location_id.lower()]

    def add(self, project: str, visit: Visit) -> Visit:
        """Keeps a new visit — it takes the place of the unknown one of its site in its revision.

        Args:
            project: The research project.
            visit: The visit, told.

        Returns:
            It, as it was kept, told.
        """
        self.add_many(project, [visit])
        return refs_of.as_told(self._raw(project)[-1], self._refs(project))

    def add_many(self, project: str, new: builtins.list[Visit]) -> int:
        """Registers visits to a research project that's already kept here; a visit that is known takes the place of the unknown one of its site in
        its revision. Says how many."""
        self._modifiable(project)
        if new:
            self.list(project)   # an earlier file is moved to instants and to ids first
            refs = self._refs(project)
            at = audit.now()
            self._write_raw(project, self._raw(project) + [cast(Visit, audit.stamped(cast(dict, refs_of.as_kept(v, refs)), None, at)) for v in new])
            known = {(str(v.get("location_id", "")).lower(), str(v.get("session") or "").upper()) for v in new}
            unknown = self.unknown(project)
            left = [u for u in unknown if (u["location_id"].lower(), u["session"].upper()) not in known]
            if len(left) != len(unknown):
                self._write_unknown(project, left)
        return len(new)

    def update(self, project: str, location_id: str, session: str, visit: Visit, at: tuple[str, str] | None = None) -> Visit:
        """Replaces a visit kept — found by its site (ignoring case) and its revision, which is its key and does not change, and by its day and time where
        a location has two visits in a revision (#361) —; the deployment it closed stays.

        Raises:
            storage.StorageError: the research project isn't there, or it has no visit to that site in that revision."""
        self._modifiable(project)
        self.list(project)
        refs = self._refs(project)
        raw = self._raw(project)
        index = next((i for i, v in enumerate(raw) if refs_of.site(v, refs).lower() == location_id.lower()
                      and str(v.get("session") or "").upper() == session.upper()
                      # it is kept by its instant: its day and time are those it is told with
                      and (at is None or (lambda told: (told.get("date"), told.get("time")))(refs_of.as_told(v, refs)) == at)), None)
        if index is None:
            raise storage.StorageError(f"There is no visit to {location_id} in {session}.")
        kept = refs_of.as_kept({**visit, "location_id": refs_of.site(raw[index], refs), "session": raw[index]["session"]}, refs)
        if raw[index].get("deployment_id"):
            kept["deployment_id"] = raw[index]["deployment_id"]
        raw[index] = cast(Visit, audit.stamped(cast(dict, kept), cast(dict, raw[index])))
        self._write_raw(project, raw)
        return refs_of.as_told(raw[index], refs)

    def replace_all(self, project: str, visits: builtins.list[Visit]) -> None:
        """Keeps these visits — told — as all the research project's (a backup restored): each keeps its own id and its dates."""
        self._modifiable(project)
        refs = self._refs(project)
        self._write_raw(project, [refs_of.as_kept(v, refs) for v in visits])

    def write_states(self, project: str, states: Mapping[tuple[str, str], str | None]) -> int:
        """Keeps the state of the visits — found by their site (ignoring case) and their instant — where it changed; says how many changed."""
        self.list(project)
        refs = self._refs(project)
        raw = self._raw(project)
        changed = 0
        for visit in raw:
            key = (refs_of.site(visit, refs).lower(), str(visit.get("when") or ""))
            if key in states and visit.get("state") != states[key]:
                visit["state"] = states[key]
                audit.touched(cast(dict, visit))
                changed += 1
        if changed:
            self._write_raw(project, raw)
        return changed

    def closed(self, project: str) -> builtins.list[ClosedVisit]:
        """The deployments closed and not imported yet (domain.deployments.closed).

        Args:
            project: The research project.

        Returns:
            ``[{"visit", "end", "deployment_id", "collection"}, …]``.
        """
        return visit_deployments.closed(self.list(project))

    def link(self, project: str, location_id: str, date: str, time: str, deployment_id: str) -> Visit:
        """Records on a visit (found by its location, ignoring case, day and time) the deployment it closed.

        Raises:
            storage.StorageError: the visit isn't in the research project."""
        self.list(project)
        raw = self._raw(project)
        refs = self._refs(project)
        visit = next((v for v in raw if refs_of.site(v, refs).lower() == location_id.lower()
                      and (refs_of.as_told(v, refs).get("date"), refs_of.as_told(v, refs).get("time")) == (date, time)), None)
        if visit is None:
            raise storage.StorageError(f"There is no visit to {location_id} on {date} at {time} in {project}.")
        if visit.get("deployment_id") != deployment_id:
            visit["deployment_id"] = deployment_id
            audit.touched(cast(dict, visit))
        self._write_raw(project, raw)
        return refs_of.as_told(visit, refs)

    def set_no_images(self, project: str, location_id: str, date: str, time: str, reason: str | None, note: str | None) -> Visit:
        """Records on a visit (found by its location, ignoring case, day and time) why the deployment it started has no images — or that it has.

        Raises:
            storage.StorageError: the visit isn't in the research project."""
        self.list(project)
        raw = self._raw(project)
        refs = self._refs(project)
        visit = next((v for v in raw if refs_of.site(v, refs).lower() == location_id.lower()
                      and (refs_of.as_told(v, refs).get("date"), refs_of.as_told(v, refs).get("time")) == (date, time)), None)
        if visit is None:
            raise storage.StorageError(f"There is no visit to {location_id} on {date} at {time} in {project}.")
        record = cast(dict, visit)
        wanted = {"no_images": reason or None, "no_images_note": (note or None) if reason else None}
        if any(record.get(key) != value for key, value in wanted.items()):
            for key, value in wanted.items():
                if value is None:
                    record.pop(key, None)
                else:
                    record[key] = value
            audit.touched(record)
        self._write_raw(project, raw)
        return refs_of.as_told(visit, refs)

    # the unknown visits and the revisions planned

    def unknown(self, project: str) -> builtins.list[UnknownVisit]:
        """The visits known only to have been made, told.

        Args:
            project: The research project.

        Returns:
            ``[{"location_id", "session"}, …]``.
        """
        return refs_of.unknown_told(cast(builtins.list[UnknownVisit], self._store().read_records(project, "unknown_visits")), self._locations(project))

    def _write_unknown(self, project: str, unknown: builtins.list[UnknownVisit]) -> None:
        """Keeps the visits not known, each pointing to its location by id.

        Args:
            project: The research project.
            unknown: The visits not known, told.
        """
        if not unknown:
            self._store().delete_records(project, "unknown_visits")
            return
        self._store().write_records(project, "unknown_visits", cast(builtins.list[dict], refs_of.unknown_kept(unknown, self._locations(project))))

    def add_unknown(self, project: str, new: builtins.list[UnknownVisit]) -> int:
        """Keeps more unknown visits — those already kept are not repeated —; says how many were added."""
        self._modifiable(project)
        have = self.unknown(project)
        keys = {(u["location_id"].lower(), u["session"].upper()) for u in have}
        added: builtins.list[UnknownVisit] = [{"location_id": u["location_id"], "session": u["session"].upper()} for u in new
                                              if (u["location_id"].lower(), u["session"].upper()) not in keys]
        if added:
            self._write_unknown(project, [*have, *added])
        return len(added)

    def planned_revisions(self, project: str) -> builtins.list[str]:
        """The revisions planned before any visit was made to them — "R0003" —, oldest first."""
        return sorted({str(r.get("session") or "").upper() for r in self._store().read_records(project, "planned_revisions") if r.get("session")})

    def plan_revision(self, project: str, session: str) -> str:
        """Keeps a revision as planned — once.

        Args:
            project: The research project.
            session: The revision.

        Returns:
            The revision.
        """
        self._modifiable(project)
        session = session.upper()
        if session not in self.planned_revisions(project):
            records = self._store().read_records(project, "planned_revisions")
            self._store().write_records(project, "planned_revisions", [*records, {"session": session, "created_at": audit.now()}])
        return session
