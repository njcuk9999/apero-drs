# APERO GUIs

Applies to the local web GUIs built on `aperocore.gui` (the onboarding GUI
`apero_new_inst.py gui`, the queue GUI `apero_queue`, and GUIs in sibling
packages that reuse the same components, e.g. pogos). For ARI pages read the
ARI rules instead.

## Shared components
- Build GUIs on `aperocore.gui` (`webapp`, `jobs`, `progress_tree`,
  `mpl_stream`, `files`, `static/gui_*.js|css`). Extend a shared component
  when a GUI needs more; do not fork a copy into the GUI package.
- Changes to shared components must be additive: every GUI using them has to
  keep working. Add a test in `apero-core/tests/test_gui.py`.
- `webapp.render_markdown` is the one Markdown renderer of the GUIs. It
  supports headings (`#`-`####`, rendered one level lower), an explicit
  heading anchor (`## Title {#anchor}`), single-level `- ` lists, paragraphs,
  fenced code, inline code, bold, `https://` links (new tab) and
  `[text](#anchor)` links (same page). Lines holding only an html comment are
  skipped. Write GUI documentation within that subset (no tables, no nested
  lists) so the same text renders in the GUI and in ARI (Python-Markdown with
  `attr_list` gives the same anchors).

## Hover help for constants and definitions
- Every constant, keyword or definition a GUI shows by name has hover help,
  as in the queue GUI and pogos: the short description, the type, element
  type, limits and options, then the long description (`long_description` of
  `CDict.add`, rendered as Markdown). Long text is cut in the tooltip
  (onboarding: 420 characters) with a hint that a click shows the full text.
- The name itself is the click target that opens the full entry in the
  documentation (onboarding: `openDocs(docsAnchor('const', name))`). Render
  it as a button styled as text (`button.parameter-name`), not as a link
  without a target.
- The help text is read from the constant declaration (constants.py via the
  source inventory/discovery helpers), never copied into the GUI. A constant
  with no useful hover text needs a `long_description` in
  `instruments/default/constants.py`, written from how the code uses it.

## Documentation: one Markdown source, several readers
- GUI documentation is package Markdown next to the GUI code and is the
  single source for every place it is shown:
  - queue: `apero/tools/module/processing/gui/queue_info.md`, rendered by the
    queue GUI and included in its ARI page with
    `<!-- include: apero/tools/module/processing/gui/queue_info.md -->`;
  - onboarding: `apero/tools/module/new_install/docs/overview.md` and one
    `docs/steps/<stage>.md` per guided stage, assembled by
    `new_install/docs.py` (with a constants section generated from
    constants.py), served by `/api/docs` to the GUI Docs tab and expanded in
    ARI by `<!-- onboarding-docs -->` in
    `documentation/descriptions/default/dev_tools/apero_new_inst.md`.
- Never paste documentation text into an ARI description fragment, an html
  template or the lang table when a Markdown source exists: include or
  generate it (`ari_docs.expand_includes` handles `<!-- include: ... -->`
  and the onboarding directives).
- Short UI labels (buttons, headings, hints) stay in the lang table
  (`drs_lang/tables/default_text.py`) per the user-facing text rules;
  explanatory prose belongs in the Markdown documentation.

## Onboarding step documentation
- Each stage of `controller.STAGES` has `docs/steps/<stage>.md` starting
  with `## Title {#step-<stage>}`. Sections: what you enter, what runs, what
  to check, confirm and continue (as applicable). Describe what the GUI and
  code do now; mark unimplemented parts as such.
- Stable anchors (`new_install.docs.anchor`, mirrored by `docsAnchor` in
  `onboarding.js`): `overview`, `step-<stage>`, `constants`,
  `const-group-<GROUP>`, `const-<GROUP.NAME>`. Link between steps and to
  constants with `[text](#anchor)`; list a step's constant groups with
  `<!-- onboarding-constants: recipe [recipe ...] -->` (a group name
  instead of a recipe lists every constant of that group). Write constant
  and group names as inline code (`WAVE_FIBER`, `CAL.EXT`, full names):
  `docs.link_constants` links them to the constants section (short names
  only when unique); every constant the GUI shows must be in a documented
  group, so its name click lands on an entry.
- The GUI shows **Docs for this step** in the stage panel and **Open this
  step** under each step section; keep both working when stages change.
- When adding or renaming a stage, a recipe of a stage, or a stage constant
  group (`stage_parameters.RECIPE_GROUPS`, `docs.TOOL_GROUPS`), update the
  step file and run the documentation tests (every stage has a file, every
  link resolves, directives expand).

## Checks
- `node --check` the changed JavaScript.
- Run the GUI tests (`apero-core/tests/test_gui.py`,
  `apero-drs/tests/test_new_install_gui.py`, `test_new_install_docs.py`) from
  a directory outside the repository (see the test rules).
- Do not open a GUI on a user's workspace to test it (it writes drafts); use
  a temporary workspace.
