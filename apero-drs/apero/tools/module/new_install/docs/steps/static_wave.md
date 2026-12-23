## Static wavelength calibration {#step-static_wave}

Find a first wavelength solution for every fiber from the HC and FP spectra
extracted in [Extract lamps](#step-extract_lamps), without any prior
solution. The result is the *static* wavelength reference that the nominal
wavelength recipes start from in
[Reference calibrations after static wavelength](#step-ref_post_wave).

The FP peaks are evenly spaced in frequency: peak number `M` of an order
sits at wavelength `cavity / M`, where the cavity length is (almost)
constant. The solver uses the HC lines (absolute wavelengths from a line
catalogue) to fix the integer `M` of the FP peaks in each order and the
cavity length, and then uses every FP peak to solve each order precisely.

### The guided parts

The stage runs in four parts, one at a time, each in its own inner tab
(a tick marks a part that has run with every fiber confirmed; the part to
do next is highlighted and opens by itself). There is no button that runs
every step at once: each fiber is looked at and confirmed before the next
part, and the files are only written once every fiber is confirmed.

1. **Load the line catalogue and the extracted lamps**: the HC line list
   (by default Redman et al. 2011, read from disk or downloaded from VizieR
   once) and the extracted HC and FP of every fiber. Nothing to check.
2. **Solve the reference fiber**: search the cavity length and the peak
   numbering of the reference fiber from scratch, then fit every order. Its
   plot is shown with a check box *The solution of fiber ... looks right*.
   Every other fiber starts from this cavity, so this plot is checked first.
3. **Solve the other fibers**: solve each other fiber from the cavity of
   the reference fiber (each on its own when `INDEPENDENT` is true). One
   plot per fiber, each confirmed on its own.
4. **Write the static wavelength files**: the `static_*wave_ref_*` files
   (one per fiber of the instrument; fibers not solved get the solution of
   the reference fiber) and the cavity file, copied into the calibration
   assets of the onboarding profile. Then approve the stage.

A part can be run again at any time (**Run this part again**). Running a
part again makes the parts after it out of date: they show *Run the
previous part first* until they are run again, and their fibers must be
confirmed again. The reference part always searches the cavity again, so
changed solver settings are always used.

#### Reading a fiber plot

- **Top left**: the cavity search (reference fiber): the summed
  significance against the cavity length; it should show one clear peak
  (red line). The other fibers name the fiber whose cavity they used.
- **Top right**: the residuals of the cavity curve D(lambda); flat and
  centred on zero.
- **Bottom left**: the residuals of the matched HC lines; centred on zero,
  with no order offset from the others (an offset order has a wrong
  integer `M`).
- **Bottom right**: the HC rms of each order; similar for every order
  (orange: orders without HC confirmation, numbered from their
  neighbours).

Click a plot to open it in the plot viewer (zoom and pan).

### Settings

The lamp pair (by default the combined HC and FP of
[Extract lamps](#step-extract_lamps)) is chosen at the top. The settings
below it are the `TOOLS.STATIC.WAVE` constants, shown like the parameters
of the processing stages: hover a name for its full description, click it
to open the constant in the docs; each row shows the default of the base
instrument and has a **Reset** button; changed rows are marked and counted
per group.

- **Fibers**: the reference fiber solved blind (`WAVE_FIBER`, usually the
  science fiber, e.g. `AB`), the fibers to solve (`FIBERS`), whether every
  fiber is solved on its own (`INDEPENDENT`) and the degree of the
  correction of the other fibers to the reference cavity (`REF_DEG`).
- **Wavelength range**: the wavelength domain of the instrument and its
  margin (`WAVE_DOMAIN`, `WAVE_APPROX`, which cut the HC catalogue), the
  central wavelengths of the first and last orders and their tolerance
  (`WAVE_FIRST`, `WAVE_LAST`, `WAVE_TOL`), the resolving power and an
  optional cavity range (`RESOLUTION`, `CAVITY_MM`).
- **Solver**: the numbers of HC lines and probe orders, the polynomial
  degrees, the FP sign, the significance and matching tolerance, the
  filling of orders without HC confirmation and the number of processes.

The constants of these settings (click one for its full description):

<!-- onboarding-constants: TOOLS.STATIC.WAVE -->

### Fixes per fiber

Each fiber has its fixes under its plot (**Fixes for fiber ...**). Use
them when the plot shows a wrong solution, then run the part of that fiber
again; a fiber whose fixes changed since it was solved cannot be confirmed
until its part runs again.

- **Orders left out**: orders the solver must skip (no lines, saturated,
  contaminated);
- **Integer M of an order**: force the peak number of one order (as shown
  by the plots of a run, with the **Offset of that run**);
- **Cavity length**: force the cavity length (nm) instead of searching it.

### What to check

- The cavity search finds one clear solution for the reference fiber.
- The residuals of every order are small and flat across the order; an
  order with a jump of one FP peak has a wrong `M` (fix it and rerun from
  the solve step).
- The solutions of the fibers agree with each other.

### Confirm and continue

When part 4 has written the static files, approve with **Review results
and continue**. Continue with
[Reference calibrations after static wavelength](#step-ref_post_wave).
