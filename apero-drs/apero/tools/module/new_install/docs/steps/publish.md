## Publish {#step-publish}

Publish the reviewed instrument: the last step, and the only one meant to
write outside the workspace.

### Before publishing

- Every other step must be completed (none pending or stale).
- Publishing is an explicit action with its own confirmation.

### What it does in this version

Completing the step records an explicit publication decision with its
evidence in the workspace manifest. Copying the instrument definitions
(`instruments/<name>/`, with the configuration decisions and the parameter
values saved during onboarding) and its static products (the detector static
files and the static wavelength solution) into an APERO installation is not
automated yet: copy them by hand, install the instrument with the normal
APERO setup tools, and run the full APERO processing on a night to confirm
the published definition reproduces the onboarding results.
