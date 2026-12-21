## Workspace {#step-workspace}

Create the isolated directory everything of this onboarding is kept in, or
open one created earlier.

### What you enter

- **Workspace directory**: a new directory below an existing parent, or an
  existing empty directory. Use **Choose this directory** in the browser to
  pick it.
- **Instrument name**: the name of the new instrument (it becomes the name
  of the copied instrument definitions).
- **Base instrument**: the existing APERO instrument whose definitions,
  recipes and sequences are copied as the starting point. Pick the one
  closest to your instrument (detector, fibers, file types). Neither name
  changes an installed APERO profile.
- **Existing raw directory**: the night directory holding the raw FITS files
  to onboard with. It is only read.
- **Excluded workspace locations** (optional): directories the workspace must
  not be placed in or around (shared data, other profiles). This is a
  placement guard, not a sandbox.

### What happens

**Create workspace** writes the manifest (`workspace.json`) and the empty
workspace layout. **Open workspace** reopens an existing workspace with its
saved settings, decisions and drafts: you continue where you stopped.

If the directory already is an onboarding workspace you can open it, or
reset it. A reset deletes only the contents of that validated workspace and
needs `RESET` typed to confirm.

### Checks

- The parent directory and the raw directory must exist.
- The workspace must not overlap the raw directory, the APERO checkout or
  an excluded location.
- A workspace written by an incompatible onboarding version is refused
  (create a new one; the old files are left untouched).

### Confirm and continue

The step is complete as soon as the workspace is created or opened. Continue
with [Raw data](#step-raw).
