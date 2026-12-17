### Objective
Design and plan the architecture for `apero_new_inst.py`, a unified tool that replaces the existing static codes (merging the coarse wavelength GUI and standard static scripts) and the current `apero_install` workflow. The ultimate goal is to streamline adding new instruments to APERO v0.8—using existing v0.7/v0.8 instruments (`SPIROU`, `NIRPS_HA`, `NIRPS_HE`, `SPIP`, `iLocater`) as references to identify which steps and parameters require instrument-specific tuning—while bringing `apero_queue` and setup workflows up to parity with `pogos_gui`.

Use sub-agents where possible using faster models for easy tasks.

### Referenced material

apero v0.7 is here: /scratch2/spirou/drs-bin/apero-drs-spirou-07XXX  (branch ilocater_v7xxx has all instruments)
   - instruments working with v0.7: spirou, nirps_he, nirps_ha, spip, ilocater
   - recipe_defintions is here /scratch2/spirou/drs-bin/apero-drs-spirou-07XXX/apero/core/instruments/{instrument}/recipe_definitions.py
   - file_definitions is here /scratch2/spirou/drs-bin/apero-drs-spirou-07XXX/apero/core/instruments/{instrument}/file_definitions.py
apero v0.8 is here: /scratch2/spirou/drs-bin/apero-drs-spirou-08XXX
   - recipe_defintions is here /scratch2/spirou/drs-bin/apero-drs-spirou-08XXX/apero-drs/apero/instruments/{instrument}/recipe_definitions.py
   - file_definitions is here /scratch2/spirou/drs-bin/apero-drs-spirou-08XXX/apero-drs/apero/instruments/{instrument}/file_definitions.py
pogos is here: /scratch2/spirou/drs-bin/pogos
sossisse (uses pogos) is here: /scratch2/spirou/drs-bin/sossisse
coarse wavelength code is here: /scratch2/spirou/drs-bin/coarse_wavelength

### Core Requirements

1. **Dual-Mode Execution (GUI & CLI)**
   * Build the GUI using `apero_core` GUI components, while ensuring full fallback/headless compatibility via CLI.
   * Note that interactive plotting and live parameter tweaking are primary GUI features and should degrade gracefully (e.g., via config files or prompts) when run in CLI mode.
   * main recipe should be in apero-drs/apero/tools/recipes/dev
   * all functionality (related to the gui/functionality of apero_new_inst) should be in apero-drs/apero/tools/module/new_install  and then everything outside should work via optional arguments that
     do not affect the nominal running of the code (i.e. if we take out this feature the code shouldn't change other than optional arguments, where possible) 
     - exceptions to this ar ehte pogos_gui streaming and process (phase 1) which will be everywhere - but should be passive if not enabled.


2. **Phase 1: Integrate `pogos_gui` Progress & Plot Streaming**
   * First, port the progress tracking and live plot-streaming architecture from `pogos_gui` into APERO so `apero_queue` and `apero_new_inst.py` share a modern, real-time visual feedback loop.
   This is a massive step that requires at least adding progress blocks to each of the top level "recipes" (maybe not going into function) but the steps in each instruments recipes should 
   have the progress feature that pogos/sossise have (used via the gui look for the progress.step and progress.mark stuff in pogos), also stream of plots to a gui will be very important - pogos has this
   (I think via pickling an output) - will need to modify aperos plotter function to enable this and have a plot mode that is streaming (lets redefine these plots modes: 0=noplots 1=on_disk 2=stream 3=at tie of creation) - the stream plots should follow pogos_gui and be integrated into `apeor_queue` along with the process stuff when clicking on a recipe (pogos_gui has an amazing feature when you click a recipe you can see the steps (in pogos this is preamble, extraction post-extraction and the progress.mark points, in apero this would be progress.mark inside the top level recipes)) as well as see the log and the code point and the doc and the plots for each step -- I want all of this for `apero_queue` and then use this in `apero_new_inst.py` when we are tweaking parameters for a new instrument.

3. **Instrument Comparison Analysis (v0.7 vs. v0.8)**
   * Inspect how `SPIROU`, `NIRPS_HE`, and `NIRPS_HA` are currently configured in v0.8, alongside `SPIP` and `iLocater` in v0.7 (which will be migrated to v0.8 using this new tool).
   * Use the diffs across these instruments to map out the exact parameters and calibration stages that require interactive user input when onboarding a brand-new instrument.


4. **Phase 2: Unified Step-by-Step Instrument Onboarding (`apero_new_inst.py`)**
   * setup should use gui in apero-core (used in apero_setup, apero_queue and pogos_gui) but we should have more of a "next" and "previous" on steps and future steps should not appear until previous steps
     are complete - we really need to walk the user through the process (they can skip but most steps wont work until previous steps are done to some level)
   * step 0: choose an instrument to base off, choose an instrument name, setup raw paths and paths for new installation files to go (stress that this isn't the place the actual reduction will go), step place for the installation files to go (maybe not straight into the github directory until we are ready to push changes?) is this possible to have e.g. a new reipce_definitons/file_defintions/instrument.py/keywords.py and apero_flat_{instrument}.py etc in a location that isn't the github and run things successfully? Maybe we need to add this as a functionality so user can do install a new insturment in an isolated manner from the github repo for apero
   * step 1: id raw data
      * need a step that says you need these basic calibration files (i.e. look at the files required for a apero sequence (ref_seq and calib_seq in recipe_definitons) , user to provide a data directory and code looks at the files in them, guide the user how to figure out which file is which (header preferred filename as last resort) - this will tie into step 3 and looking at the file_definitions of all instruments currently installed. Note insturments can have different numbers of fibers so DPRTYPE (which is our ultimte goal to create for raw files) should aim to get a type for SCIENCE fibers and CALIBRATION fiber(s) one or more of each - then DPRTYPE is `{science_fiber}_{calibration_fiber}` and we need at least DARK_DARK, DARK_FLAT, FLAT_DARK, FLAT_FLAT, FP_FP, HC_HC  (or FP_HC and HC_FP taken one after ther other) [may have missed some calibrations] - but basically until the user has this we can't continue this setup.
   * step 2: which instrument to start from (from current instruments)
      * then copy basic structure from them (i.e. add a new directory structure under apero-drs/apero/instruments with a config.py constants.py file_defintions.py instrument.py keywords.py recipe_defintions.py etc)
   * step 3: user go through "core" constants / keywords that can / may change between instrument. Maybe we can try to autodetect from the raw data provided but basic idea is to populate keywords.py for a new instrument (I guess only group='raw') or maybe we need a new argument inthe KDict to say "this keyword is required by raw data" - you can look which keys vary between instruments and which are required in raw files (I think its mostly group='raw' but we should probably have a new flag for this 'required_new=True' or something) - thats for keywords for constants its a bit harder to figure out so look at the differences between spirou, nirps_he, nirps_ha, spip, ilocater that aren't for a specific recipe (guide the user with the descriptions and default values) - check that descriptions are okay we may need (like pogos) a description and a long description - you'll need to look up in the code what a constant does to provide a good long dessription for each. 
   I think for config (paths that would be done in setup) we can use a temporary path though actually if user wants to come back to this process maybe we want to set up these paths first too - maybe this hsould be done before step 1 with the raw data - note to the user this isn't to run apero just to add a new instrument so paths should not be confused with real paths that will be used.
   * step 4: once "core" constants / keywords are defined we can run detector statics (currently in v0.8 apero_static_spirou.py) [not wavelength or telluric yet]
   * step 5: once this is done we can run the preprocessing (in interactive mode) and use the streaming of plots and tweaking any parameters that look like they may need tweaking - preprocessing should follow whichever instrument the user decided to start with - user should have to confirm they are okay with preprocessing (probably need some plots here - I don't think we have any preprocessed plots)
   * step 6: ref-cal once preprocessing is done then run through each of the REF codes i.e. in recipe_defintions "ref_seq" (definitely dark_ref, badpix, loc, shape_ref, shape and flat) we'll have to ask user if they want thermal and leak_ref, do not do wave_ref or the second thermal (spirou has the thermal codes) not sure how we handle the differences between instruments in these - maybe if the user selected to start with an instrument without these steps don't include them? - the user is definitely going to have to modify the loc plot where we set limits - it would be nice to use the plots we produce in loc but with a way to iterate i.e. start with default parameters for the instrument selected then be able to tweak them and re-run that part - I'd like it so we use the functions and setup we have as if it changes I don't want to have to change two codes but I'm not sure how that will work.
   * step 7: night-cal this is then runnning the "calib_seq" from the recipe_defintions (again no wave_night and no second thermal if starting with an instrument that has it) - maybe in recipe_defintions in the sequence we need to add a flag for which steps should be run for a new setup i.e. have a arugmetn to the drs_recipe.DrsRunSequence.add called "required_new=True" etc (like the constants) so we can keep track in the recipe_defintions what should and shouldn't be run for each instrument on a new instrument install (as I say, any wave and any recipe after wave in a sequence shouldn't be run until after we do the static wavelength stuff)
   * step 8: extract HC_HC and FP_FP independently - maybe tweak parameters here - the FP is a good indication things are working 
   * step 9: static wavelength
      * Merge the coarse wavelength GUI, static code generation, and `apero_install` calibration setup into a single guided pipeline. There should be an option where possible to run this step indepedently but in general I'd expect it to be run as step in the whole code - maybe a way to run a gui just with this (user providing a HC_HC and FP_FP file from anywhere on disk skipping all checks) if running as part of apero_new_inst then get the HC_HC and FP_FP from step 8 - interface in the current corase_wavelength code in gui mode isn't very user friendly so break it up into steps with a clear path forward at each step.
   * step 10: running the ref_seq steps with required_new=False - again wavelength etc interactive would be best so user can tweak parameters
   * step 11: running the calib_seq steps  with required_new=False similar to step 10
   * step 12: review of all steps (what the user changed), maybe produce some sort of pdf that can be sent to others?
   * step 13: push to the github directory (copy all stuff required for a new instrument to the github repo as we were working in a temporary dir until now), push assets to repo (we have a code for this), then test installation (with raw data given?)

   ** Key point in Phase2:
   * **do not** break any functionality in the codes we have now, algorithms/plots should not change for use from apero recipes/apero processing/apero_queue
   * can add arguments/options to make functions/plots do more stuff interactively (or new plots) - as user is going to have to tweak parameters within the framework of running our current recipes.
     but do not compromise their current working
   * Agents.md should know what do do when we update/change an algorithm so the apero_new_inst.py process doesn't diverge from the nominal pipeline operation (which is what we'll update).
     This should be a general point not just for agents - it has to be easy to continue updates to apero nominal pipeline that are then passed to the apero_new_inst with out changing everything in two places.
   * Also be aware that new instruments may require new code/different steps/manually tweaking so the Step by step process should be designed in such a way that we can run each step individually and we can run up to a point in a step and stop and come back to it -- i.e. copy files and create constants as we go through not at the end of a step - e.g. if apero_flat needs changing for a new instrument we will need an apero_flat_{instrument}.py copied into the right place to be able to make these changes, then need to come back into the apero_new_inst at that point.
   * where possible for parameters than need changing have an iterative way of accessing those parts of the code (as opposed to running the whole code again) if not possible need to run the whole code again so the user can re-try new parameters
   * summary of idea is **walk through of a first run** `a1pero_new_inst.py` is essentially going to be a walk through first of the static calibrations (that can be done without much tweaking, so not the wavelength static) then walk through the
     preprocessing, reference calibrations and calibration steps, then extract at least a HC_HC and FP_FP and be happy with it, then run the static wavelength code (with the HC_HC and FP_FP files), then run the last steps in the reference calibrations and calibration steps

   * **Interactive Breakpoints & Parameter Tweaking:** Step sequentially through calibrations (starting from coarse wavelength) and pause at critical points where human tuning is required (e.g., localization limits).
   * **Metadata/Flagging Mechanism:** Implement a way to flag tuning checkpoints directly at the **plot definition level** (e.g., marking a plot as requiring user inspection alongside its associated parameters) and/or at the **parameter definition level** (flagging parameters as instrument-tunable).


5. **Documentation & Maintainability (`AGENTS.md`)**
   * Update `AGENTS.md` with clear guidelines on how future APERO features, calibration steps, or tunable parameters must be registered/flagged so they automatically integrate into `apero_new_inst.py` without breaking the onboarding workflow.

### Requested Output
Before writing full implementation code, analyze the codebase (`apero_core` GUI, `pogos_gui`, current static/install scripts, and instrument configs) and propose:
1. A phased implementation plan (starting with the `pogos_gui` streaming/progress integration).
2. The schema/design for flagging tunable parameters and interactive plot checkpoints.
3. The exact draft additions for `AGENTS.md`.




## Additional prompts

actually can we add a progress.md to /scratch2/spirou/drs-bin/apero-drs-spirou-08XXX/documentation/agent/new_inst to keep track of where we are as well as a todo.md?