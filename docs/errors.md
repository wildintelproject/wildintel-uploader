# Errors

Every error of the web API is a **problem detail** ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)), as
`application/problem+json`:

```json
{
  "type": "https://wildintelproject.github.io/wildintel-uploader/latest/errors/#visit-locked",
  "title": "The visit can't be changed now",
  "status": 409,
  "detail": "R0003 of DONA_01 closed a deployment that is saved.",
  "instance": "/api/visits/update"
}
```

- `type` is the kind of error: its entry below. An error of no kind of its own is `about:blank`, titled as its status.
- `title` is the same for every error of the kind; `detail` is what happened this time, as the app shows it.
- `status` is the HTTP status. The same kind can come with more than one: the route says which.
- Some errors have members of their own: `field` (the field of a record of the catalog that can't be), `setting` (the setting that can't
  be), `errors` (the fields of a request that is not valid).
- A route that streams its events (NDJSON) ends a failure with `{"type": "error", "detail", "problem"}`: the same problem, with no `status`
  (the answer was a 200 already).

## The kinds

### `backup-gone`

**The backup is not there any more.** The backup made to be downloaded is no longer there — the app was restarted, or it was downloaded already. Make it again.

<small>Raised as `BackupGone`.</small>

### `backup-refused`

**The backup can't be made or restored.** Nothing was chosen, or a folder or a file can't be read or written. The detail says which; choose again.

<small>Raised as `BackupError`.</small>

### `bad-config-name`

**The config can't have that name.** A config needs a name with a letter or a digit, to name its file after.

<small>Raised as `BadConfigName`.</small>

### `bad-deployment-name`

**The deployment id is not valid.** A deployment id, or a revision, doesn't follow the rules: `R0003-DONA_01`, `R0003`.

<small>Raised as `BadDeploymentName`.</small>

### `card-copy-failed`

**The SD card could not be copied.** The SD card could not be copied; the detail says why. Check the card and the free space.

<small>Raised as `CardCopyError`.</small>

### `catalog-target-not-empty`

**The place holds a catalog already.** The place the catalog would move to holds a catalog already: it is not overwritten unless asked to (`--replace`).

<small>Raised as `TargetNotEmpty`.</small>

### `deployment-missing`

**The deployment is not there.** The deployment, or a photo of it, is not kept. Check the collection and the deployment id.

<small>Raised as `DeploymentMissing`.</small>

### `deployment-not-checked`

**The deployment can't be checked.** The deployment can't be checked at all: a folder that isn't one, a negative tolerance…

<small>Raised as `PostvalidationError`.</small>

### `deployments-failed`

**It can't be done.** Something can't be done: a folder that isn't one, a collection that can't be written… The detail says what.

<small>Raised as `DeploymentsFailed`.</small>

### `deployments-refused`

**The deployments refuse it.** What was asked of the deployments can't be done; the detail says why.

<small>Raised as `DeploymentsError`.</small>

### `epicollect-unreachable`

**Epicollect5 can't be reached.** Epicollect5 could not be reached. Check the connection, and try again.

<small>Raised as `Unreachable`.</small>

### `equipment-archived`

**The camera or the SD card is archived.** An archived camera or SD card can't be changed.

<small>Raised as `EquipmentArchived`.</small>

### `equipment-status-refused`

**The visits don't allow that status of the camera or the SD card.** The visits don't allow that status of the camera or the SD card — the detail says which visit.

<small>Raised as `EquipmentStatusRefused`.</small>

### `equipment-without-project`

**The camera or the SD card has no research project.** A camera or an SD card belongs to a research project: choose one.

<small>Raised as `EquipmentWithoutProject`.</small>

### `images-not-checked`

**The images can't be checked.** The images can't be checked at all: a folder that isn't one, a research project that can't be read…

<small>Raised as `PrevalidationError`.</small>

### `import-refused`

**The images can't be imported.** The source or the destination folder of an import can't be used; the detail says why.

<small>Raised as `DeploymentImportError`.</small>

### `invalid-request`

**The request is not valid.** The request doesn't match what the route takes: `errors` says each field that is wrong (Pydantic's `loc`, `msg`, `type`; never the value that was sent).

### `location-archived`

**The location is archived.** The status of an archived location can't be changed.

<small>Raised as `LocationArchived`.</small>

### `location-exists`

**The location exists already.** A location with that id is in the research project already.

<small>Raised as `LocationExists`.</small>

### `location-from-trapper`

**The location comes from TRAPPER.** A location taken from TRAPPER can't be deleted here.

<small>Raised as `LocationFromTrapper`.</small>

### `location-has-visits`

**The location has visits.** A location with visits can't be deleted; archive it instead.

<small>Raised as `LocationHasVisits`.</small>

### `location-status-refused`

**The visits don't allow that status of the location.** The visits of the location don't allow that status — the detail says which visit.

<small>Raised as `SiteStatusRefused`.</small>

### `location-time-fixed`

**The timezone of the location is fixed.** The timezone of a location with visits, and whether its cameras ignore summer time, can't be changed: its dates depend on them.

<small>Raised as `LocationTimeFixed`.</small>

### `new-location-status`

**A new location starts pending or planned.** A location made by hand starts pending or planned; its first visit makes it ready.

<small>Raised as `NewLocationStatus`.</small>

### `no-folder-picker`

**There is no folder picker.** This computer has no folder dialog (a server with no desktop): type the path instead.

<small>Raised as `FolderPickerUnavailable`, `PickerUnavailable`.</small>

### `no-log-file`

**There is no log file yet.** Nothing has been logged yet.

<small>Raised as `NoLogFile`.</small>

### `no-settings-file`

**The config has no file yet.** The config exists, but its file has not been written yet: save the settings once.

<small>Raised as `NoSettingsFile`.</small>

### `not-opened-by-the-app`

**The page was not opened by the app.** The page was not opened by the app, or by an app started before (#193). Close it and open the app again, or open the address the app printed.

### `not-same-origin`

**The request is not of this page.** What changes something is only answered when it comes from the page the app serves, not from another page of this computer (another port of `127.0.0.1`).

<small>Raised by `web.access`, with a 403.</small>

### `preprocessing-refused`

**The images can't be processed.** The images can't be processed: bad paths, an unknown timezone, metadata without ExifTool…

<small>Raised as `PreprocessingError`.</small>

### `project-archived`

**The research project is archived.** An archived research project can't be changed, nor its locations, cameras, SD cards or roles.

<small>Raised as `ProjectArchived`.</small>

### `project-exists`

**The research project exists already.** A research project with that acronym is kept already: choose another acronym, or open that one.

<small>Raised as `ProjectExists`.</small>

### `project-has-visits`

**The research project has visits.** A research project with visits can't go back to planned.

<small>Raised as `ProjectHasVisits`.</small>

### `project-not-active`

**The research project is not active.** New visits are only kept for a research project that is active: change its status first.

<small>Raised as `ProjectNotActive`.</small>

### `project-not-empty`

**The research project holds collections.** Its folder holds collections, deployments or images: it is not removed. Move or delete them first.

<small>Raised as `ProjectNotEmpty`.</small>

### `project-sensor-method-fixed`

**The sensor method can only be changed to both.** A research project with visits keeps its sensor method, or changes it to both: what its visits kept of their cameras stays true.

<small>Raised as `ProjectSensorMethodFixed`.</small>

### `record-refused`

**The record can't be.** A record of the catalog can't be as it was asked. The detail says why, and `field` which field.

<small>Raised as `CatalogError`.</small>

### `report-format`

**The report is not had in that format.** A report is had as `json` or `csv`.

<small>Raised as `BadFormat`.</small>

### `report-missing`

**The report is not there.** The report, or an image of it, is not there any more.

<small>Raised as `ReportMissing`.</small>

### `server-error`

**The app failed.** The app failed where it didn't expect to. The log of the app (Settings › General) says what; report it with the log.

### `setting-refused`

**The setting can't be.** A setting can't have that value; the detail says why, and `setting` which one.

<small>Raised as `SettingsError`.</small>

### `source-refused`

**Epicollect5 can't give it.** Epicollect5 can't give what was asked: no project set, a private project without its keys… The detail says which.

<small>Raised as `SourceError`.</small>

### `storage-failed`

**The records can't be read or kept.** The records can't be read or kept: the disk, or the folder of the research project. The detail says why.

<small>Raised as `StorageError`.</small>

### `timefix-refused`

**The dates can't be fixed.** The dates can't be fixed: a folder that isn't one, a fix that isn't there…

<small>Raised as `TimeFixError`.</small>

### `trapper-forbidden`

**TRAPPER doesn't allow it.** The account may not do it in TRAPPER: ask for the permission.

<small>Raised as `Forbidden`.</small>

### `trapper-not-authorized`

**TRAPPER refused the account.** TRAPPER refused the user and the password. Check them in Settings › Uploader.

<small>Raised as `NotAuthorized`.</small>

### `trapper-not-there`

**TRAPPER doesn't have it.** TRAPPER doesn't have what was asked for: a research project, a classification project, a location…

<small>Raised as `NotThere`.</small>

### `trapper-timed-out`

**TRAPPER took too long to answer.** TRAPPER took too long to answer. Try again later.

<small>Raised as `TimedOut`.</small>

### `trapper-unreachable`

**TRAPPER can't be reached.** TRAPPER could not be reached. Check its address and the connection.

<small>Raised as `Unreachable`.</small>

### `unknown-camera`

**No such camera.** The camera is not one of the research project's. Add it in Settings › Entities.

<small>Raised as `UnknownCamera`.</small>

### `unknown-config`

**No such config.** There is no config with that id. List them in Settings › Config.

<small>Raised as `UnknownConfig`.</small>

### `unknown-location`

**No such location.** The location is not in the research project. Check its id, or add it.

<small>Raised as `UnknownLocation`.</small>

### `unknown-project`

**No such research project.** The research project is not kept, or it was removed. Check its acronym.

<small>Raised as `UnknownProject`.</small>

### `unknown-session`

**No such session of the wizard.** There is no such session of the wizard: it was finished or discarded.

<small>Raised as `InvalidTaskId`.</small>

### `unknown-setting`

**No such setting.** There is no setting, or no section, by that name.

<small>Raised as `UnknownSetting`.</small>

### `unknown-trapper`

**No such trapper.** There is no trapper with that username. Add the person first.

<small>Raised as `UnknownTrapper`.</small>

### `unreadable-settings`

**The settings file can't be read.** The settings file is not TOML, or what it says is not settings. Fix it, or choose another.

<small>Raised as `UnreadableSettings`.</small>

### `upload-refused`

**The upload can't be done.** The upload can't be done; the detail says why.

<small>Raised as `UploaderError`.</small>

### `visit-locked`

**The visit can't be changed now.** The visit, or the revision, can't be changed now: its deployment is imported, or it is closed.

<small>Raised as `VisitLocked`.</small>

### `visit-missing`

**No such visit.** There is no such visit.

<small>Raised as `VisitMissing`.</small>

### `visit-refused`

**The visit breaks a rule.** The visit, or the change, breaks a rule of the visits — the detail says which.

<small>Raised as `VisitRefused`.</small>

### `visits-failed`

**The visits can't be read or kept.** The records, a source or a file can't give the visits: a research project that is not kept…

<small>Raised as `VisitsFailed`.</small>

### `visits-file-refused`

**The file can't be read as visits.** The file can't be read as visits: it has no rows, or no column for something a visit needs.

<small>Raised as `VisitsCsvError`.</small>

### `visits-refused`

**The visits refuse it.** What was asked of the visits can't be done; the detail says why.

<small>Raised as `VisitsError`.</small>

### `wrong-host`

**The request is not for this computer.** The request named another computer in its `Host` header: the app answers only its own (DNS rebinding, #193).
