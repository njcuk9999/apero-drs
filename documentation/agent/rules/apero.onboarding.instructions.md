# Instrument onboarding

- Onboarding code belongs in `apero-drs/apero/tools/module/new_install`; the
  entry point belongs in `apero-drs/apero/tools/recipes/dev`. It must remain
  profile-free unless a stage explicitly opens an existing APERO profile.
- A new calibration stage or tunable parameter must be registered once and
  expose a stable stage identifier, plain-JSON evidence, prerequisite names,
  and a checkpoint. Nominal recipes stay the source of truth: onboarding may
  add optional arguments or call existing functions, but must not maintain a
  separate calibration algorithm.
- Staged work is isolated from source and profile roots. Publishing, profile
  mutation, workspace reset and deletion require explicit action after review.
  Raw classification must use persisted revalidated observations, not filename
  guesses or an unbounded directory scan.
- Progress plans, plot definitions and parameter metadata must identify the
  real function or function group that performs the work. Function names must
  be valid, source-authorized and resolved without executing the module.
