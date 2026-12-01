"""Moving the catalog from where it is kept to another place — the JSON files of the collections folder, a SQLite database —: everything copied as it
is kept (ids and dates too, nothing dated anew), and read back to see that it is the same. It knows only the port: any two repositories do."""
from __future__ import annotations

from dataclasses import dataclass

from wildintel_uploader.modules.catalog.domain.models import CatalogError
from wildintel_uploader.modules.catalog.domain.ports import CatalogRepository


@dataclass(frozen=True)
class CopiedCatalog:
    """What a move of the catalog copied.

    Attributes:
        trappers: How many people.
        projects: How many research projects.
        locations: How many locations.
    """
    trappers: int
    projects: int
    locations: int = 0


class TargetNotEmpty(CatalogError):
    """Where the catalog would go holds a catalog already: it is not overwritten unless asked to."""

    def __init__(self) -> None:
        super().__init__("catalog_storage", "Where the catalog would go already holds one: replace it, or choose another place.")


def copy_catalog(source: CatalogRepository, target: CatalogRepository, *, replace: bool = False) -> CopiedCatalog:
    """Copies the people, the research projects and their locations from one place to another, as they are kept — ids and dates too, nothing dated
    anew —, and reads them back to see that they are the same. It knows only the port: any two repositories do.

    Args:
        source: Where the catalog is.
        target: Where it goes.
        replace: Whether what ``target`` holds is replaced: the people, and the research projects with the acronyms of those of ``source``.

    Returns:
        How many of each were copied.

    Raises:
        TargetNotEmpty: ``target`` holds records and ``replace`` is off.
        CatalogError: What was copied does not read back as it was — the catalog stays where it was.

    Example::

        copy_catalog(JsonCatalogRepository(root), SqlCatalogRepository(engine))
        CopiedCatalog(trappers=12, projects=2, locations=40)
    """
    trappers, projects = source.read_trappers(), source.read_projects()
    if not replace and (target.read_trappers() or target.read_projects()):
        raise TargetNotEmpty()
    locations = {p.acronym: source.read_locations(p.acronym) for p in projects}
    target.write_trappers(trappers)
    for project in projects:
        if target.read_project(project.acronym) is not None:
            target.save_project(project)
        else:
            target.add_project(project)
        target.write_locations(project.acronym, locations[project.acronym])
    if (target.read_trappers() != trappers or any(target.read_project(p.acronym) != p for p in projects)
            or any(target.read_locations(a) != kept for a, kept in locations.items())):
        raise CatalogError("catalog_storage", "What was copied does not read back as it was: the catalog stays where it was.")
    return CopiedCatalog(trappers=len(trappers), projects=len(projects), locations=sum(len(v) for v in locations.values()))
