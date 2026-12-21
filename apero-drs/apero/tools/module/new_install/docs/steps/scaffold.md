## Instrument scaffold {#step-scaffold}

Copy the definitions of the base instrument into the workspace, so they can
be changed for the new instrument without touching the APERO source tree.

### What happens

**Create isolated instrument copy** copies the base instrument modules
(constants, keywords, file definitions, recipe definitions and the instrument
class) into `instruments/<name>/` in the workspace, and sets up the isolated
onboarding profile the recipes will run in.

The copy is the definition every later step uses: values you change in
[Configuration](#step-configuration) and in the **Parameters** panels of the
processing steps are written into it.

### Checks

- The base instrument source must be readable from the APERO checkout the
  GUI was started from.
- If the target directory already holds files that were not created by this
  workspace, nothing is overwritten (choose another workspace or inspect the
  directory).
- Reopening keeps files you added under the scaffold.

### Confirm and continue

The step is complete when the copy is ready (*The APERO instrument copy is
ready for review*). Continue with [Configuration](#step-configuration).
