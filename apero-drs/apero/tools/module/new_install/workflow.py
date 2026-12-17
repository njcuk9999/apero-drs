#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Profile-free guided-stage preparation for instrument onboarding."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import apero

from apero.tools.module.new_install import controller
from apero.tools.module.new_install import coarse
from apero.tools.module.new_install import discovery
from apero.tools.module.new_install import execution
from apero.tools.module.new_install import runner
from apero.tools.module.new_install import scaffold
from apero.tools.module.new_install import snapshot
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.workflow'
SCAN_MAX_FILES = 1000
SCAN_MAX_DEPTH = 8
SCAN_MAX_HEADER_BYTES = 115200
RAW_REQUIRED_TYPES = frozenset(('DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT'))
RAW_LAMP_TYPE_SETS = (
    frozenset(('FP_FP', 'HCONE_HCONE')),
    frozenset(('FP_FP', 'HCTWO_HCTWO')),
    frozenset(('FP_HCONE', 'HCONE_FP')),
    frozenset(('FP_HCTWO', 'HCTWO_FP')),
)

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def dprtypes(base: str) -> list[str]:
    """Read declared APERO DPRTYPE values from one instrument source file.

    :param base: Supported base instrument identifier.
    :return: Sorted unique preprocessing DPRTYPE strings.
    :raises ValueError: If the instrument definition is unavailable.
    """
    if base not in ('SPIROU', 'NIRPS_HA', 'NIRPS_HE'):
        raise ValueError
    path = (Path(apero.__file__).resolve().parent / 'instruments' /
            base.lower() / 'file_definitions.py')
    if not path.is_file() or path.is_symlink():
        raise ValueError
    source = path.read_text(encoding='utf-8')
    values = set(re.findall(r"KW_DPRTYPE\s*=\s*['\"]([A-Z0-9_]+)['\"]",
                            source))
    values = {value for value in values
              if not value.startswith(('TEST_', 'CALIB_'))}
    if base == 'SPIROU':
        values.discard('DARK_DARK')
    return sorted(values)


def _keyword_symbols(base: str) -> dict[str, str]:
    """Map raw FITS header names to APERO keyword registry symbols.

    :param base: Supported base instrument identifier.
    :return: Header-name to KDict symbol mapping.
    """
    path = (Path(apero.__file__).resolve().parent / 'instruments' /
            base.lower() / 'keywords.py')
    source = path.read_text(encoding='utf-8')
    pattern = r"KDict\.set\(['\"]([^'\"]+)['\"],\s*key=['\"]([^'\"]+)"
    result = dict()
    for symbol, header in re.findall(pattern, source):
        result[header.upper()] = symbol
        if header.upper().startswith('HIERARCH '):
            result[header[9:].upper()] = symbol
    return result


def _identity(record: dict, cards: list[str]) -> tuple:
    """Build one immutable selected-header identity from a raw record.

    :param record: Raw FITS observation record.
    :param cards: Header names that distinguish file types.
    :return: Ordered card names and values.
    """
    result = []
    for name in cards:
        values = []
        for card in record.get('cards', []):
            if card.get('name', '').upper() == name.upper():
                values.append(card.get('value', card.get('unsupported_type')))
        result.append((name, tuple(values)))
    return tuple(result)


def stage_plan(manifest: dict, stage: str) -> dict:
    """Describe an onboarding stage without executing it.

    :param manifest: Validated workspace manifest.
    :param stage: Stable guided-stage identifier.
    :return: Strict JSON stage description and required evidence.
    """
    if stage not in controller.STAGES:
        raise ValueError('Unknown guided stage')
    descriptions = {
        'workspace': ('Create an isolated workspace and retain its identity.',
                      ['workspace selection']),
        'raw': ('Review raw-header observations and persist the snapshot.',
                ['reviewed header cards', 'revalidation result']),
        'scaffold': ('Copy the selected base-instrument module scaffold.',
                     ['workspace instrument files']),
        'configuration': ('Review core constants, keywords and file mappings.',
                          ['configuration decision']),
        'detector_static': ('Run dark and illumination statics only.',
                            ['detector static products']),
        'preprocess': ('Run preprocessing with plot and parameter review.',
                       ['approved preprocessing products']),
        'ref_pre_wave': (
            'Run applicable pre-wavelength reference calibrations.',
            ['reference calibration products']),
        'night_pre_wave': ('Run applicable pre-wavelength night calibrations.',
                           ['night calibration products']),
        'extract_lamps': ('Extract independent HC and FP lamp products.',
                          ['HC and FP extraction products']),
        'static_wave': ('Run the guided coarse/static wavelength workflow.',
                        ['per-fiber wavelength solution']),
        'ref_post_wave': ('Review and rerun post-wavelength reference steps.',
                          ['post-wavelength reference products']),
        'night_post_wave': ('Review and rerun post-wavelength night steps.',
                            ['post-wavelength night products']),
        'review': ('Review decisions, provenance and dependent outputs.',
                   ['review decision']),
        'publish': ('Publish only after every prerequisite is completed.',
                    ['explicit publication decision']),
    }
    description, evidence = descriptions[stage]
    result = dict(stage=stage, description=description, evidence=list(evidence),
                  instrument=manifest['instrument'],
                  base_instrument=manifest['base_instrument'])
    json.dumps(result, allow_nan=False)
    return result


def raw_review(path: workspace.PathValue,
               protected_roots: List[workspace.PathValue],
               cards: List[str],
               identity_cards: List[str] | None = None) -> dict:
    """Persist a raw FITS-header snapshot and complete the raw stage.

    :param path: Existing isolated workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param cards: Primary FITS header card names to review.
    :param identity_cards: Selected cards that distinguish file types.
    :return: Raw snapshot, revision and completion result.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    raw_root = manifest['inputs'].get('raw_root')
    if type(raw_root) is not str:
        raise ValueError('Workspace has no raw root')
    saved = snapshot.create_raw_snapshot(
        raw_root, cards, SCAN_MAX_FILES, SCAN_MAX_DEPTH,
        SCAN_MAX_HEADER_BYTES, identity_cards)
    decisions = dict(manifest['decisions'])
    if decisions.get('raw_review') == saved:
        return dict(snapshot=saved, revision=manifest['revision'])
    decisions['raw_review'] = saved
    updated = workspace.update_manifest(
        path, protected_roots, manifest['revision'], dict(decisions=decisions))
    # Scanning is evidence, not approval. The user must explicitly classify the
    # observed files and complete the raw stage with validated evidence.
    return dict(snapshot=saved, revision=updated['revision'])


def revalidate_raw(path: workspace.PathValue,
                   protected_roots: List[workspace.PathValue]) -> dict:
    """Rescan and compare the persisted raw observations before later work.

    :param path: Existing isolated workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :return: Revalidation result with equal status.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    saved = manifest['decisions'].get('raw_review')
    if type(saved) is not dict:
        raise ValueError('No reviewed raw snapshot exists')
    raw_root = saved.get('root')
    if type(raw_root) is not str:
        raise ValueError('Saved raw root is invalid')
    return snapshot.revalidate(raw_root, saved, SCAN_MAX_FILES,
                              SCAN_MAX_DEPTH, SCAN_MAX_HEADER_BYTES)


def complete_raw(path: workspace.PathValue,
                 protected_roots: List[workspace.PathValue],
                 expected_revision: int, evidence: dict) -> dict:
    """Complete raw review after revalidation and explicit classification.

    :param path: Existing isolated workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param expected_revision: Revision displayed when evidence was reviewed.
    :param evidence: Approved classifications and required review summary.
    :return: Updated manifest after the raw stage transition.
    :raises ValueError: If the snapshot changed or required types are absent.
    """
    if type(evidence) is not dict or evidence.get('approved') is not True:
        raise ValueError('Raw observations require explicit approval')
    classifications = evidence.get('classifications')
    if type(classifications) is not dict or not classifications:
        raise ValueError('Raw file classifications are required')

    result = revalidate_raw(path, protected_roots)
    if result['equal'] is not True:
        raise ValueError('Raw observations changed; rescan and review them')
    observations = result['saved']['observations']
    if observations['errors'] or observations['truncations']:
        raise ValueError('Raw review is incomplete; resolve scan errors')
    records = observations['records']
    paths = {record['path'] for record in records}
    if set(classifications) != paths:
        raise ValueError('Classify every reviewed raw file exactly once')

    manifest = workspace.load_manifest(path, protected_roots)
    existing_types = set(dprtypes(manifest['base_instrument']))
    new_types = evidence.get('new_types', [])
    if type(new_types) is not list or any(type(value) is not str
                                         for value in new_types):
        raise ValueError('New file types must be a list of names')
    new_types = [value.strip().upper() for value in new_types]
    if len(set(new_types)) != len(new_types):
        raise ValueError('Duplicate new file type')
    invalid_new = any(value in existing_types or not re.fullmatch(
        r'[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+', value) for value in new_types)
    if invalid_new:
        raise ValueError('Invalid new APERO DPRTYPE')
    valid_types = existing_types | set(new_types)
    classified_types = set()
    ignored = []
    group_by_path = dict()
    saved = result['saved']
    identity_cards = saved.get('identity_cards', saved.get('cards', []))
    if not identity_cards:
        raise ValueError('Raw review has no identity headers')
    records_by_path = {record['path']: record for record in records}
    for filename, dprtype in classifications.items():
        if filename not in paths:
            raise ValueError('Classification is not in the reviewed snapshot')
        if type(dprtype) is not str or not dprtype.strip():
            raise ValueError('Each raw classification must name a DPRTYPE')
        normalized = dprtype.strip().upper()
        group_by_path[filename] = _identity(records_by_path[filename],
                                            identity_cards)
        if normalized == 'IGNORE':
            ignored.append(filename)
            continue
        if normalized not in valid_types:
            raise ValueError('Raw classification is not an APERO DPRTYPE')
        classified_types.add(normalized)

    groups_by_type: dict[str, set] = dict()
    for filename, dprtype in classifications.items():
        normalized = dprtype.strip().upper()
        if normalized != 'IGNORE':
            groups_by_type.setdefault(normalized, set()).add(
                group_by_path[filename])
    if any(len(groups) > 1 for groups in groups_by_type.values()):
        raise ValueError('One DPRTYPE cannot describe multiple identities')

    definitions = []
    keyword_symbols = _keyword_symbols(manifest['base_instrument'])
    for name in new_types:
        if name not in groups_by_type:
            raise ValueError('New file type is not used by an identity group')
        identity = next(iter(groups_by_type[name]))
        hkeys = []
        for header, values in identity:
            keyword = keyword_symbols.get(header.upper())
            if keyword is None or len(values) != 1:
                raise ValueError('New type needs registered identity headers')
            hkeys.append(dict(keyword=keyword, header=header,
                              value=values[0]))
        definitions.append(dict(dprtype=name, hkeys=hkeys))

    missing = RAW_REQUIRED_TYPES - classified_types
    if manifest['base_instrument'] == 'SPIROU':
        dark_types = frozenset(('DARK_DARK_INT', 'DARK_DARK_TEL'))
        dark_label = 'DARK_DARK_INT or DARK_DARK_TEL'
    else:
        dark_types = frozenset(('DARK_DARK',))
        dark_label = 'DARK_DARK'
    has_dark = bool(dark_types & classified_types)
    has_lamps = any(types <= classified_types for types in RAW_LAMP_TYPE_SETS)
    if not has_dark:
        missing = missing | {dark_label}
    if missing or not has_lamps:
        raise ValueError('Raw classifications do not cover required inputs')

    decision = dict(approved=True, classifications=classifications,
                    identity_cards=list(identity_cards), ignored=ignored,
                    revalidated=True, dprtypes=sorted(classified_types),
                    new_file_definitions=definitions)
    current = manifest['steps'].get('raw', {})
    if current.get('status') == 'completed' and current.get(
            'decision') == decision:
        return manifest
    return controller.transition(path, protected_roots, expected_revision,
                                 'raw', 'completed', decision)


def complete_configuration(path: workspace.PathValue,
                           protected_roots: List[workspace.PathValue],
                           expected_revision: int, evidence: dict) -> dict:
    """Complete configuration after isolated source discovery is reviewed.

    :param path: Existing isolated workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param expected_revision: Revision displayed during review.
    :param evidence: Explicit review approval and reviewed source groups.
    :return: Updated manifest after the configuration transition.
    """
    if type(evidence) is not dict or evidence.get('approved') is not True:
        raise ValueError('Configuration requires explicit approval')
    reviewed = evidence.get('reviewed')
    required = {'constants', 'keywords', 'files', 'sequences', 'recipes'}
    if type(reviewed) is not list or set(reviewed) != required:
        raise ValueError('Configuration review must cover all source groups')
    manifest = workspace.load_manifest(path, protected_roots)
    if type(manifest['outputs'].get('discovery')) is not dict:
        raise ValueError('Configuration discovery must be prepared first')
    review = discovery.configuration_review(manifest['outputs']['discovery'],
                                            manifest)
    items = evidence.get('items')
    if items is None:
        items = {
            group: [dict(row, confirmed=True) for row in review[group]]
            for group in required
        }
    if type(items) is not dict or set(items) != required:
        raise ValueError('Configuration item review is required')
    items = discovery.validate_review_items(review, items)
    keyword_items = dict()
    header_cards = dict()
    for item in items['keywords']:
        keyword_items[item['name']] = item
        keyword_items[item.get('display_name', item['name'])] = item
    for file_item in items['files']:
        if file_item.get('included') is False:
            continue
        for hkey in file_item.get('hkeys', []):
            keyword_name = hkey['keyword']
            current_card = header_cards.get(keyword_name)
            if (current_card is not None and hkey.get('header_key') and
                    current_card != hkey['header_key']):
                raise ValueError(
                    'FITS card mapping for {0} conflicts across file rules. '
                    'Use one card name everywhere.'.format(keyword_name))
            if hkey.get('header_key'):
                header_cards[keyword_name] = hkey['header_key']
            keyword = keyword_items.get(hkey['keyword'])
            if keyword is not None and hkey.get('header_key'):
                keyword['value'] = hkey['header_key']
    decision = dict(approved=True, reviewed=sorted(reviewed), items=items)
    for group in ('constants', 'keywords'):
        included = [item for item in items[group]
                    if item.get('included') is not False]
        scaffold.apply_registry_values(path, protected_roots, group,
                                       included)
    included_files = [item for item in items['files']
                      if item.get('included') is not False]
    scaffold.apply_file_values(path, protected_roots, included_files)
    scaffold.apply_recipe_decisions(path, protected_roots, items)
    report = dict(instrument=manifest['instrument'],
                  base_instrument=manifest['base_instrument'], groups=dict())
    for group in sorted(required):
        report['groups'][group] = [
            dict(name=item['name'], included=item.get('included', True),
                 disabled=item.get('disabled', False),
                 reviewed=item.get('confirmed', False),
                 missing_dprtypes=item.get('missing_dprtypes', []))
            for item in items[group]]
    report_path = Path(path).resolve(strict=True) / 'reports'
    report_path.mkdir(exist_ok=True)
    report_path = report_path / 'configuration.json'
    report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    decision['report'] = str(report_path)
    return controller.transition(path, protected_roots, expected_revision,
                                 'configuration', 'completed', decision)


def prepare_stage(path: workspace.PathValue,
                  protected_roots: List[workspace.PathValue],
                  stage: str, options: Optional[dict] = None) -> dict:
    """Prepare or complete one supported onboarding stage.

    Stages that execute existing tools call their isolated adapter. Stages that
    require a real APERO profile return an explicit plan and require the caller
    to review evidence before recording completion.

    :param path: Existing isolated workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param stage: Stable guided-stage identifier.
    :param options: Stage-specific plain JSON options.
    :return: Strict JSON preparation or completion result.
    """
    if type(options) is not dict:
        options = dict()
    manifest = workspace.load_manifest(path, protected_roots)
    plan = stage_plan(manifest, stage)
    state = controller.progress(path, protected_roots)
    visible = {item['id']: item for item in state['steps']}
    if stage not in visible or not visible[stage]['can_complete']:
        raise ValueError('Stage is not ready for preparation')

    if stage == 'scaffold':
        checkout = options.get('checkout')
        if type(checkout) is not str:
            raise ValueError('Source checkout is required for scaffolding')
        if options.get('review_only') is True:
            result = scaffold.plan(path, protected_roots,
                                   manifest['instrument'],
                                   manifest['base_instrument'], checkout)
            return dict(plan=plan, result=result,
                        revision=manifest['revision'],
                        requires_confirmation=True)
        result = scaffold.scaffold_instrument(
            path, protected_roots, manifest['instrument'],
            manifest['base_instrument'], checkout)
        current = workspace.load_manifest(path, protected_roots)
        completed = current['steps'].get('scaffold', {})
        if completed.get('status') == 'completed':
            decision = completed.get('decision', {})
            if decision.get('scaffold') == result:
                return dict(plan=plan, result=result,
                            revision=current['revision'])
        updated = controller.transition(path, protected_roots,
                                        current['revision'], stage,
                                        'completed', dict(scaffold=result))
        return dict(plan=plan, result=result, revision=updated['revision'])

    if stage == 'static_wave':
        folder = options.get('folder')
        if type(folder) is not str:
            raise ValueError('Coarse-wavelength folder is required')
        result = coarse.run(path, protected_roots, folder,
                            out=options.get('out'),
                            profile=options.get('profile'),
                            fibers=options.get('fibers'),
                            ref=options.get('ref'),
                            independent=bool(options.get('independent', False)))
        transition_args = [path, protected_roots, result['revision'], stage,
                           'completed', dict(coarse=result['result'])]
        updated = controller.transition(*transition_args)
        return dict(plan=plan, result=result['result'],
                    revision=updated['revision'])

    if stage == 'configuration':
        checkout = options.get('checkout')
        if type(checkout) is not str:
            raise ValueError('Source checkout is required for discovery')
        existing = manifest['outputs'].get('discovery')
        discovered = discovery.discover(path, protected_roots, checkout)
        if discovery.is_current(existing) and existing == discovered:
            result = dict(existing)
            result['review'] = discovery.configuration_review(existing,
                                                               manifest)
            return dict(plan=plan, result=result,
                        revision=manifest['revision'])
        outputs = dict(manifest['outputs'])
        outputs['discovery'] = discovered
        updated = workspace.update_manifest(path, protected_roots,
                                            manifest['revision'],
                                            dict(outputs=outputs))
        result = dict(discovered)
        result['review'] = discovery.configuration_review(discovered, updated)
        return dict(plan=plan, result=result,
                    revision=updated['revision'])

    if stage == 'raw':
        cards = options.get('cards')
        if type(cards) is not list:
            raise ValueError('Raw-header cards are required')
        identity_cards = options.get('identity_cards', cards)
        result = raw_review(path, protected_roots, cards, identity_cards)
        return dict(plan=plan, result=result)

    if stage in execution.EXECUTION_STAGES:
        prepared = runner.prepare(path, protected_roots, stage,
                                  options.get('include_optional'), options)
        manifest = workspace.load_manifest(path, protected_roots)
        return dict(plan=plan, result=prepared,
                    revision=manifest['revision'])

    if stage == 'review':
        reviewed = dict(options)
        updated = controller.transition(path, protected_roots,
                                        manifest['revision'], stage,
                                        'completed', dict(review=reviewed))
        return dict(plan=plan, result=reviewed,
                    revision=updated['revision'])

    evidence = options.get('evidence')
    if type(evidence) is not dict or not evidence:
        raise ValueError('Stage completion requires explicit evidence')
    updated = controller.transition(path, protected_roots,
                                    manifest['revision'], stage,
                                    'completed', dict(evidence=evidence))
    return dict(plan=plan, result=dict(prepared=True),
                revision=updated['revision'])


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
