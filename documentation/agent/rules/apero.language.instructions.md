# User-facing text

- New prompts, log messages, warnings, errors, and command-line help text in
  `apero-drs` and `apero-ri` must use language-database entries rather than
  inline English strings. Define entries in the appropriate language table
  under `apero-core/aperocore/drs_lang/tables/` (normally `default_text.py`
  for shared text), include translations, argument metadata, and a usage
  comment, then retrieve them in code with `textentry()`.
- When changing existing user-facing text, preserve the entry-based language
  lookup and update its language-table definition rather than adding a
  hard-coded replacement.
- Define language-table entries one at a time. Do not collect a large list of
  entry tuples (for example, `viewer_entries`) and loop over it. Create each
  item, assign its fields, then add it to the language list:
  ```python
  item = langlist.create('ENTRY_ID')
  item.value = ...
  item.description = ...
  langlist.add(item)
  ```
