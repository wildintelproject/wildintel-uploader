# Camtrap Flow

![WildINTEL](img/wildIntel_logo_cropped.webp){ .logo }
![Camtrap Flow](img/wildintel-uploader-icon.svg){ .logo }

**Camtrap Flow** (formerly *WildINTEL Uploader*) is an open-source desktop web application that takes the images of a
camera-trap deployment — copied off the camera's SD card — checks them, organizes them in a
local collections folder, and sends them to [TRAPPER](https://gitlab.com/trapper-project/trapper),
the WildINTEL project's camera-trap platform.

It runs on your own computer, with a guided interface in your browser — and a command line for the
quick jobs:

- **Register the visits** — the visits to the camera traps (who went, when, to which site and what was done), by hand
  or from a CSV file. A **revision** is one visit to every location of a research project, and each visit is checked
  against the rules of a revision: a revision does not start until the one before it is finished, a camera is
  not put up where it already is, a card is not left in two cameras… The deployments are worked out from the
  visits (one goes from the visit that left a camera to the one that collected its card), and the **visit
  dashboard** shows, revision by revision, what is planned and what is done.
- **Import the images** — one folder of images, or a folder with one subfolder per deployment.
  The images are validated (corrupted, duplicated, out of order, mixed cameras…), the deployment's
  details are filled in and checked against the earlier revisions of its location, and the images
  are renamed, resized and tagged with authorship and license metadata. Your source folder is never
  touched.
- **Upload the images** — pick a collection kept locally and send its deployments: the location and
  the deployment are created in TRAPPER if they are missing, and the images go up in zips for TRAPPER
  to process. A dry run says what would happen first.
- **Utils** — maintenance of the local collections: **Repair local deployments** checks which deployments are
  still valid and writes the metadata of the others again from what their folders hold, and **Sync local
  collections** brings the collections folder up to date with what TRAPPER already holds for a
  classification project.

## Documentation Map

### [User Manual](user-manual.md)

What the web app and the command line have in common: installation, the general concepts
(deployment, revision, location, collection) and the folders and files Camtrap Flow creates. Start here.

### [User Manual — web app](user-manual-web.md)

Settings, and a step-by-step guide to every task in the web interface: registering and following the
visits, importing a deployment or several deployments at once, uploading to TRAPPER and syncing.

### [User Manual — command line](user-manual-cli.md)

The `wildintel-uploader` command: connection test, settings, TRAPPER lookups and a quick
interactive import.

### [Developer Manual](developer-manual.md)

Architecture, development setup, backend and frontend structure, the files a deployment keeps, API
reference, how to add a check, testing, building executables, documentation and the release
process.

### [Features](features.md)

What the application does, in detail — and how it differs from wildintel-tools.

### [Changelog](changelog.md)

What changed in each release.

### [About](about.md)

The WildINTEL project and its funding.
