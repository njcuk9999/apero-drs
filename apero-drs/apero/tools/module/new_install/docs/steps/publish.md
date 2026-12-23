## Publish {#step-publish}

Make the onboarded instrument a real APERO instrument, like SPIROU or
NIRPS_HE: the last step, and the only one that writes outside the workspace
(into the APERO checkout this onboarding runs from).

During the onboarding every recipe runs as the base instrument, with the
values tuned on the stage pages in the workspace profile. Publishing turns
this into a new instrument of its own: renamed copies of the base
instrument's definitions and recipes that already hold the tuned values,
registered everywhere APERO looks for an instrument.

### Before publishing

- Every other step must be completed, including the approved
  [Review](#step-review).
- Publishing and every git or upload command are explicit actions, each
  with its own confirmation.

### Dry run

**Dry run** builds every file of the publication in the workspace
(`publish/staging/`) and lists them in a file browser; nothing in the
checkout changes. Cards at the top count the new code files, registration
edits, asset files, files made by the onboarding and files you edited
(with their sizes); click a card to show only those files, and type in the
filter box to search names and folders. **Expand all** and **Collapse all**
open or close every folder. Each file is marked:

- **new**: the instrument (`instruments/<name>/`, from the workspace
  scaffold), its recipes (`recipes/<name>/` and `tools/recipes/<name>/`,
  copied from the base instrument and renamed), its run files
  (`runfiles_<name>.py`) and its static settings (`<name>_static.yaml`: the
  detector and static wavelength settings used by the onboarding);
- **edited**: the four registration files: `apero/info.yaml`
  (DRS.INSTRUMENTS), `instruments/select.py` (the instrument class),
  `drs_run_ini.py` (the reference night: the onboarding night) and
  `aperocore/info.yaml` (the language tables of the base instrument);
- **asset**: `apero-assets/<name>/`, the base instrument's assets with the
  files the onboarding made (the detector static files, the static
  wavelength solution, a new FP mask) and run files that name the new
  recipes and reference night. Quick-look extractions and temporary files
  are not published.

Click a file to read it. Text files open in an editor on a dark
background with syntax highlighting (Python, YAML and INI): **Save** keeps your
edit (it replaces the generated text in every later dry run) and **Go back
to the generated text** drops it. An edited registration file opens on its
**Changes**. FITS files open in the FITS viewer (header, image, table and
plot), as in `apero_queue`.

The renamed config sets `OBS.INSTRUMENT_BASE` to the base instrument: code
that depends on the detector family (for example the preprocessing steps)
uses it. Asset file names (`static_dark_<base>.fits`...) and raw header
values keep the base instrument's name on purpose; the dry run lists every
line that still names the base instrument so you can check the others.

The dry run reports **conflicts** (a file that already exists, a
registration file without its expected anchor), which block the
publication, and registration files that already have uncommitted changes
(the commit would include them).

### Publish

**Publish** copies the dry run into the checkout. It is refused if the dry
run is not the latest one or a registration file changed since. Edited files
are backed up: **Undo publish** takes the publication out again (new files
deleted, edited files restored) until it is committed.

### Check the new instrument

**Run the check** imports APERO from the checkout in a new process and
checks that:

- the instrument is registered (DRS.INSTRUMENTS, `select.py`, the language
  tables, the reference night);
- its config, constants, keywords, file and recipe definitions, every recipe
  and the run files load (a recipe the base instrument defines without a
  module is reported, not failed);
- its static settings and assets are in place;
- its constants and keywords equal the values the onboarding ran with (the
  base instrument's, with the onboarding profile's values), apart from the
  instrument name, the paths and the plot switches. Any value that differs
  is listed.

To also run a whole night with the new instrument, create an APERO profile
for it with the usual setup tools and run `apero_processing` on the
onboarding night.

### Commit, push and pull request

The commit message and the pull request text are prepared from the dry run
and the approved review; edit them, **Save texts** or copy them. Each git
step shows its command, which you can copy and run yourself (then **Mark as
done**), run with **Run**, or **Skip**:

1. create the branch `onboarding_<name>`;
2. commit the published files only (not the assets, which git ignores, and
   no other change in the checkout);
3. push the branch;
4. open a pull request with `gh pr create` (without `gh`, the page links to
   GitHub's pull request page).

Attach the review report (`review/<name>_onboarding_review.pdf` in the
workspace) to the pull request.

### Upload the assets

`apero_assets.py update-remote` sends the whole `apero-assets` folder (every
instrument) to the asset server with the upload settings of the onboarding
profile, and rewrites `apero-drs/apero/data/checksums.yaml`: commit that
file afterwards. It needs the network and upload rights. Run it from the
page, or copy the command (with your own profile) and mark the step done.

### Confirm and finish

When every step is done or skipped, **Finish publishing** records the
publication.

### From the command line

The same publication runs without the GUI, one action at a time (add the
workspace options `--workspace`, `--raw` and any `--protect` to each):

```bash
apero_new_inst.py review --report            # check the review, write the PDF
apero_new_inst.py transition --stage review --status completed \
    --revision N --decision '{"marks": {...}, "notes": {...}}'
apero_new_inst.py publish dry-run            # prints the plan and its id
apero_new_inst.py publish apply --plan ID    # copy into the checkout
apero_new_inst.py publish verify             # check the new instrument
apero_new_inst.py publish git --step branch  # then commit, push, pr
apero_new_inst.py publish step --step pr --status skipped
apero_new_inst.py publish assets             # waits for the upload
apero_new_inst.py transition --stage publish --status completed --revision N
```

`publish state` shows everything at once (plan, steps, git commands,
messages), and `publish undo` takes the files out again before the commit.
The review marks are one of `ok` or `attention` for every stage, with a note
for each `attention`; failed quality control needs `"override": true` and an
`override_note`.

