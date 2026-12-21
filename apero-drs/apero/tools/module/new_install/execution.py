#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build explicit APERO execution plans for guided onboarding stages."""

from typing import Any, Dict, List

from apero.tools.module.new_install import controller
from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.execution'
SEQUENCE_STAGES = {
    'ref_pre_wave': ('ref_seq', 'pre_wave'),
    'night_pre_wave': ('calib_seq', 'pre_wave'),
    'ref_post_wave': ('ref_seq', 'post_wave'),
    'night_post_wave': ('calib_seq', 'post_wave'),
}
EXECUTION_STAGES = frozenset(SEQUENCE_STAGES) | {
    'detector_static', 'preprocess', 'extract_lamps', 'static_wave'}

# =============================================================================
# Define functions
# =============================================================================
def _occurrence(entry: dict) -> dict:
    """Copy only safe, JSON-friendly sequence occurrence fields.

    :param entry: Parsed sequence occurrence from source inventory.
    :return: Minimal execution manifest for one registered recipe occurrence.
    """
    keywords = entry.get('keywords')
    if type(keywords) is not dict:
        keywords = dict()
    return dict(recipe=entry.get('recipe'), sequence=entry.get('sequence'),
                ordinal=entry.get('ordinal'), phase=entry.get('phase'),
                optional=entry.get('onboarding', dict()).get('optional'),
                prerequisites=entry.get('onboarding', dict()).get(
                    'prerequisites'), keywords=keywords)


def _sequence_plan(discovery: dict, stage: str) -> List[dict]:
    """Select recipe occurrences by their explicit onboarding phase.

    :param discovery: Persisted source-only instrument discovery.
    :param stage: Guided stage mapped to a sequence and phase.
    :return: Ordered recipe occurrences, never inferred from recipe names.
    """
    sequence, phase = SEQUENCE_STAGES[stage]
    entries = discovery.get('sequences', dict()).get(sequence, [])
    selected = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError('Invalid discovered sequence occurrence')
        if entry.get('phase') == phase:
            selected.append(_occurrence(entry))
    if not selected:
        raise ValueError('No recipes are classified for this guided stage')
    return selected


def plan(manifest: dict, stage: str) -> dict:
    """Build a reproducible APERO plan from persisted source discovery.

    The plan names real registered recipes and required input classes but does
    not create a profile, run commands, mutate assets, or access a network.
    Execution remains a separate, explicit profile-bound action.

    :param manifest: Validated onboarding workspace manifest.
    :param stage: Guided execution stage.
    :return: Strict JSON execution plan with required evidence.
    :raises ValueError: If the source discovery or stage classification is
        unavailable.
    """
    if stage not in EXECUTION_STAGES:
        raise ValueError('Stage does not have an APERO execution plan')
    discovery = manifest['outputs'].get('discovery')
    if type(discovery) is not dict:
        raise ValueError('Configuration discovery is required')
    instrument = manifest['base_instrument'].lower()

    if stage == 'detector_static':
        recipes = [dict(recipe='apero_static_' + instrument,
                        sequence='static', ordinal=0,
                        phase='detector_static', optional=False,
                        keywords=dict(mode='detector'), prerequisites=[])]
        dprtypes = ['DARK_DARK', 'DARK_FLAT', 'FLAT_DARK', 'FLAT_FLAT']
        evidence = ['static YAML', 'detector static products']
    elif stage == 'preprocess':
        recipes = [dict(recipe='apero_preprocess_' + instrument,
                        sequence='processing', ordinal=0,
                        phase='preprocess', optional=False,
                        keywords=dict(), prerequisites=['detector_static'])]
        dprtypes = []
        evidence = ['preprocessed outputs', 'approved diagnostic plots']
    elif stage == 'extract_lamps':
        recipes = [dict(recipe='apero_extract_' + instrument,
                        sequence='processing', ordinal=0,
                        phase='extract_lamps', optional=False,
                        keywords=dict(), prerequisites=['ref_pre_wave',
                                                        'night_pre_wave'])]
        dprtypes = ['HC_HC', 'FP_FP', 'HC_FP', 'FP_HC']
        evidence = ['HC extraction products', 'FP extraction products']
    elif stage == 'static_wave':
        recipes = [dict(recipe='apero_static_' + instrument,
                        sequence='static', ordinal=0,
                        phase='static_wave', optional=False,
                        keywords=dict(mode='wavelength'),
                        prerequisites=['extract_lamps'])]
        dprtypes = ['HCONE_HCONE', 'HC_HC', 'FP_FP']
        evidence = ['static YAML', 'per-fiber wavelength solution',
                    'cavity file']
    else:
        recipes = _sequence_plan(discovery, stage)
        dprtypes = []
        evidence = ['recipe products', 'approved plots and QC results']

    decisions = manifest.get('steps', {}).get('configuration', {}).get(
        'decision', {}).get('items', {})
    removed = {group: {row.get('name') for row in decisions.get(group, [])
                      if row.get('included') is False or row.get('disabled')}
               for group in ('recipes', 'sequences', 'files', 'keywords')}
    blocked = []
    if stage == 'detector_static':
        required_keywords = {'KW_EXPTIME', 'KW_MJDEND'}
        blocked.extend(sorted(required_keywords & removed['keywords']))
    for recipe in recipes:
        name = recipe.get('recipe', '')
        for removed_name in removed['recipes']:
            if removed_name and (removed_name.removesuffix('.py') == name or
                                 removed_name.startswith(name + '_')):
                blocked.append(removed_name)
        if recipe.get('sequence') in removed['sequences']:
            blocked.append(recipe['sequence'])
    if blocked:
        raise ValueError('Stage requires excluded definitions: {0}'.format(
            ', '.join(sorted(set(blocked)))))
    return dict(stage=stage, base_instrument=manifest['base_instrument'],
                instrument=manifest['instrument'], recipes=recipes,
                dprtypes=dprtypes, stream_progress=True, stream_plots=True,
                required_evidence=evidence,
                execution='explicit isolated-profile action required')


def complete(path: workspace.PathValue,
             protected_roots: List[workspace.PathValue],
             expected_revision: int, stage: str, evidence: dict) -> dict:
    """Record reviewed evidence for one planned APERO execution stage.

    :param path: Existing isolated onboarding workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param expected_revision: Revision displayed during the run/review.
    :param stage: Guided APERO execution stage.
    :param evidence: Evidence identifying outputs, run files and approval.
    :return: Updated workspace manifest.
    """
    if stage not in EXECUTION_STAGES:
        raise ValueError('Stage is not an APERO execution stage')
    if type(evidence) is not dict or evidence.get('approved') is not True:
        raise ValueError('Stage requires explicit approval')
    outputs = evidence.get('outputs')
    runfiles = evidence.get('runfiles')
    if type(outputs) is not list or not outputs:
        raise ValueError('Stage outputs must identify reviewed products')
    if any(type(item) is not str or not item for item in outputs):
        raise ValueError('Invalid reviewed output path')
    if type(runfiles) is not list or not runfiles:
        raise ValueError('Run provenance is required')
    if any(type(item) is not str or not item for item in runfiles):
        raise ValueError('Invalid run-file provenance')
    decision = dict(approved=True, outputs=list(outputs),
                    runfiles=list(runfiles), stage_plan=stage)
    return controller.transition(path, protected_roots, expected_revision,
                                 stage, 'completed', decision)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
