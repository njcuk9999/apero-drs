## Raw data {#step-raw}

Teach APERO what each raw file is. APERO recognises a raw file from its FITS
header, not from its filename, and gives it a **DPRTYPE** (for example
`DARK_DARK`, `FLAT_FLAT`, `FP_FP`, `HCONE_HCONE`, `OBJ_FP`). This step finds
which header values tell the files apart and assigns a DPRTYPE to each kind
of file.

### What you do

- **Find available headers**: reads the header names of the raw files (the
  pixels are not read and the files are not changed).
- **Add header key**: choose a few header keys whose values distinguish the
  file types. The recommended keys of the base instrument are added first.
  For SPIRou, `OBSTYPE` says whether an exposure is a dark, flat, comparison
  or science observation, and `SBCCAS_P`, `SBCREF_P` and `SBCALI_P` say which
  source illuminated which fiber. For NIRPS, `HIERARCH ESO DPR TYPE` and
  `HIERARCH ESO DPR CATG` identify the observation and its fiber-lamp
  combination.
- Mark the keys that define the identity of a file as **Identity key**;
  other keys are shown for information (**View only**).
- **Read selected headers**: the files are grouped by their identity
  values. Each group is one row of the table.
- For each group, **Choose a file type**: an existing APERO DPRTYPE, a new
  DPRTYPE built from the identity keys (**Define a new APERO DPRTYPE**), or
  **Ignore this identity group for now**. A DPRTYPE is named
  `{science fiber}_{calibration fiber}`: `OBJ_FP` has the object in the
  science fiber(s) and the Fabry-Perot in the calibration fiber(s).

### Checks

- Every group needs a decision, and a DPRTYPE may be used by only one group.
- The calibration chain needs at least darks, dark/flat, flat/dark,
  flat/flat and a paired FP and HC lamp set; missing types are listed.
- The files are revalidated when you approve: if they changed since they
  were read, read the headers again.
- A new DPRTYPE can only be built from identity keys that are registered
  APERO keywords with one value for every file of the group.

### Confirm and continue

**Approve classifications and continue** saves the reviewed header cards,
the classification of every group and a snapshot of the observations (the
next steps use this snapshot, not a new directory scan). Continue with
[Instrument scaffold](#step-scaffold).
