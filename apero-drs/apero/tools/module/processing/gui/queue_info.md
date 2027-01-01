## Multiple profiles

By default the dashboard uses the `DRS_UCONFIG` environment variable from
startup. To manage multiple APERO 0.8 profiles through one local port, start:

```bash
export DRS_UCONFIG=/absolute/path/to/first_profile
apero_queue.py gui --headless --port 8090 --allprofiles
```

Headless startup prints the registered profile names and paths to the terminal.
Choose a registered profile from **Select profile**, or enter an absolute
`DRS_UCONFIG` directory manually, and select **Open profile**. The expandable
profile list shows the names and paths registered in `~/.apero/profiles.ini`
on the queue machine. Each profile has its own worker and URL; switching does
not stop actions in the previous profile. Restart replaces only the selected
worker, while Shutdown GUI stops the shared server. Queue tasks and submitted
Slurm jobs remain independent of the dashboard.

Anyone who can reach the queue server directly can open any profile accessible
to its operating-system user. Keep it on localhost and use an SSH tunnel.
In APERO RI, enter each queue machine path under **Admin Portal > APERO
Profiles > Queue host DRS_UCONFIG**, then configure separate queue definitions
that share the tunnel. This is not an SSHFS or ARI-server path. RI does not
expose the selector or profile list through its embedded dashboards.

## Headless connections

In headless mode, the queue logs the client IP and `DRS_UCONFIG` after a
successful dashboard response. APERO RI also reports its host name, which is
shown for loopback connections. The queue logs each IP, profile and reported
host combination again on its first successful request after five minutes;
worker restarts do not reset the interval. RI periodically probes enabled
queue definitions with open tunnels, even when no queue page is open. A probe
can start the corresponding profile worker.
SSH forwards generally appear as `127.0.0.1`. The RI host label is informational
and can be supplied by a local client; it is not authentication. The message
confirms the worker answered, not that RI accepted its identity or granted
access.

## Queue dashboard tabs

The queue dashboard (`apero_queue.py gui`) has four main tabs: **Control**
(run and manage the queue), **Processes** (the generate, reset, queue run
and Slurm batch/chain processes started around the queue - open their logs
or stop them), **Status** (inspect queue groups and tasks, click a task
to view its log) and **Stats** (how long each recipe type takes, and the
RAM, CPU and disk I/O used by queue tasks over time). The Control tab is
split into:

- **Info**: this summary of the Control tabs.
- **Generate**: fill the queue by running `apero_processing` (always in
  queue mode) with a run file and optional overrides.
- **Run**: run the next queued task(s) on this machine using APERO
  multiprocessing (`apero_queue.py run`).
- **Batch**: create (and optionally submit) classic `sbatch` scripts for
  the next queue group (`apero_queue.py batch`).
- **Chain**: create dependency-chained Slurm array jobs so queue groups
  run strictly in order (`apero_queue.py chain`).
- **Actions**: queue management actions such as retrying failed tasks,
  stopping running tasks, clearing or resetting queue states and resetting
  all APERO data (`apero_queue.py action` / `apero_queue.py reset`).
- **Template**: edit and save the named `sbatch` templates (resources and
  activation lines) used by Batch and Chain (`apero_queue.py init`).

Click a task in **Status** to open its step report. Pending tasks show steps
whose labels are known from the recipe; running tasks add dynamically named
file and fiber steps. Code and Doc open the declared work function when one is
available, or the recorded mark's source context otherwise. Queue plots appear
beside the step that created them. The viewer follows the active attempt and
reports when attempt ownership cannot be verified.

Enable these optional features before starting the queue GUI or submitting
queue work:

```bash
export APERO_QUEUE_PROGRESS=1
export APERO_QUEUE_PLOTS=1
apero_queue.py gui --headless
```

Progress recording is available independently with only
`APERO_QUEUE_PROGRESS=1`. When queue plot streaming is enabled, plot mode 0
produces summary plots; other plot modes and debug switches retain their normal
behavior. Each attempt stores up to 200 PNGs and 250 MB of plot artifacts.
Where possible, it also stores a private Matplotlib figure snapshot of up to
20 MB so the viewer can provide interactive pan and zoom. Figures that cannot
be serialized or exceed the limits remain static PNGs. Earlier attempts without
snapshots cannot be made interactive without rerunning the task.

Interactive snapshots are Python pickles: only use queue directories and
workers controlled by trusted users. The queue checks the current attempt,
owner, permissions and file type before loading them. Other processes running
under the same Unix user are trusted; this does not protect against a
compromised worker or same-user process. Remove queue tasks to clean up their
stored progress and plots. The standalone dashboard is local to the queue
machine by default; use an SSH tunnel or the authorized ARI proxy for remote
viewing.

The **Streamed plots** tab navigates from queue groups to tasks and plots,
showing plot counts and available captions. The **Project Manage** tab browses
configured profile roots, text and raster images, and FITS images, tables and
plots. Raster previews are limited to 20 MB. The browser is read-only and does
not delete or reset files. Through ARI, profile browsing and FITS access require
queue setup administrator permission.

Run, Batch and Chain each have per-action **Stream recipe progress** and
**Stream plots** checkboxes. Their initial values follow the queue GUI's
environment defaults, but changing a checkbox affects only that action. Plot
streaming also enables progress capture so plots have an attempt identity.
The displayed CLI equivalents include `--stream_progress` and
`--stream_plots` options.

## Status Timing

The group state badge describes lifecycle: `running` if any item is running;
otherwise `pending` if any item is pending; once all items finish, `failed`
only if every item failed, and `complete` if at least one item completed.
The failed count and segmented progress bar retain mixed outcomes, such as a
running group with failures or a completed group with both successes and
failures.

**Time taken** is the wall time of that group alone: from its first item
claim to its completion. Time spent waiting behind earlier groups is not
included. Groups with no started item show `--`. The time displays as seconds
below one minute, minutes and seconds below one hour, then hours and minutes.
Groups stop counting only when every item is complete or failed; a failed item
does not stop a still-active group clock. Completed groups use the last change
to their complete/failed directories. The first claim writes a marker to
`output/group_started`. Groups queued before markers existed use the previous
group's finish, or else group creation.

The item table also shows **Time started**, recorded when the item enters
running, and **Time taken** from that start to the item's completion. Pending
items show `--` for both. Retrying an item clears its previous start and
finish. Older items without recorded timestamps use their group's start and
file modification time where possible; unavailable start times show `--`.

Group timing reads directory metadata, not every task YAML. Item timestamps
are fetched only for visible rows, up to 10,000 per request. Times refresh with
Status; they are not CPU time or recipe execution duration.

## Generation cores

Run validation reuses one loaded file-index database and recipe module per
worker, or the existing index database for serial validation. Every run still
undergoes recipe validation. Missing or zero-row prior-run history bypasses
skip-string cleanup; explicitly disabled recipes remain disabled.
Successful validation logs the first run, every 1,000 runs and the last run
rather than logging every successful call. Skip reasons and warnings remain.

Generation file progress uses timestamped info messages at the first file,
every 1,000 files and the last file. Index-entry checking follows filename
processing; table-combining messages identify the final assembly phase.
The last filename counter alone does not mean generation has finished.
The log viewer streams newline and carriage-return progress records, including
the tail of large logs. A nonempty log with an unfinished record shows a
waiting message rather than reporting that the file is empty.

In **Generate**, set **cores** to the desired worker count and
**validation_mpmode** to **process** for parallel run validation. Leaving
the backend as **None** uses the profile setting; SPIRou defaults to
**linear** validation even when several cores are selected. The same options
are available from the command line:

```bash
apero_processing.py runfile.yaml --queue_mode --cores=4 --validation_mpmode=process
```

Generation cores are independent of the **Run** tab's task concurrency.
They apply to stages with a parallel backend, not every generation stage.
After loading the run file, processing logs an info-level summary of its
resolved core count and indexing, validation and recipe execution modes.
Selecting one core reports linear modes regardless of configured backends.
File indexing follows the profile's `TOOLS.REPROCESS.MP_FINDEX` setting;
index workers stage pending entries and the parent pushes them once after
indexing finishes. Pending YAML reads register the scientific-float resolver
only once, avoiding progressively slower parsing on large datasets.

## Chain array task size

Each queue group becomes a Slurm array. Each array task runs its assigned
queue runs one after another; different array tasks can run concurrently.
The batch template's **CPUs per task** value limits concurrent array tasks
in Chain mode; Slurm may run fewer. Later groups wait for the preceding
group to succeed.

Enter **Queue runs per Slurm array task** to set the maximum runs assigned
to each array task. Leave it blank to calculate a size separately for each
group: divide its number of pending runs by the concurrency limit and round
up. For example, 24 runs with a limit of 8 produce 8 array tasks with 3
runs each. Entering 1 instead produces 24 array tasks, at most 8 at a time.

## Server recovery

The **Info** button beside Shutdown GUI shows the dashboard worker's APERO
version, user, machine, Python environment, configuration and source path.
It also shows the Git branch, commit and commit date, plus whether the queue
source files had uncommitted changes. These are captured when the worker
starts. The commit date is not the time the checkout was updated, and
already-running jobs or code loaded before a checkout changed may differ.
Git details are unavailable when the installed queue module is not tracked
by an accessible Git checkout.

**Refresh** cancels a pending status request and reads the queue again.
Requests time out after 30 seconds; polling does not accumulate duplicate
requests while the server is slow. Polling does not move queue entries.
The **Fail stale running** action can explicitly mark abandoned work as
failed; the queue also checks for stale work before run, batch and chain.

**Restart server** replaces the dashboard worker on the same public port.
Queue files are preserved. Active GUI actions may be interrupted, but
separately running tasks and submitted Slurm jobs are not stopped. Check
the Processes and Status tabs before starting more work after a restart.
If the worker crashes, reloading the page displays the recovery control.
The supervisor itself must still be running; if its process is stopped,
start `apero_queue.py gui` again from the terminal.
