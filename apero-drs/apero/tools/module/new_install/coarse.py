#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Integrate the coarse-wave static-wavelength workflow without imports."""

import importlib
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from astropy.io import fits

from apero.tools.module.new_install import workspace

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.coarse'

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def plan(folder: str, out: Optional[str] = None,
         profile: Optional[str] = None, fibers: Optional[List[str]] = None,
         ref: Optional[str] = None, independent: bool = False) -> dict:
    """Plan a coarse-wavelength run without starting a solver or network task.

    :param folder: Explicit folder containing paired HC and FP exposures.
    :param out: Optional output directory in the isolated workspace.
    :param profile: Optional coarse-wave profile name.
    :param fibers: Optional ordered fiber names.
    :param ref: Optional reference fiber.
    :param independent: Solve each fiber blind instead of sharing a cavity.
    :return: Strict JSON plan containing validated arguments only.
    """
    if type(folder) is not str or not folder.strip():
        raise ValueError('Coarse-wavelength input folder is required')
    if out is not None and type(out) is not str:
        raise ValueError('Invalid coarse-wavelength output folder')
    if profile is not None and type(profile) is not str:
        raise ValueError('Invalid coarse-wavelength profile')
    if fibers is not None:
        if type(fibers) is not list:
            raise ValueError('Fibers must be a JSON list')
        if any(type(item) is not str or not item for item in fibers):
            raise ValueError('Invalid fiber name')
    if ref is not None and type(ref) is not str:
        raise ValueError('Invalid reference fiber')
    if type(independent) is not bool:
        raise ValueError('Independent must be a boolean')
    result = dict(folder=str(folder), independent=independent)
    if out is not None:
        result['out'] = str(out)
    if profile is not None:
        result['profile'] = profile
    if fibers is not None:
        result['fibers'] = fibers
    if ref is not None:
        result['ref'] = ref
    json.dumps(result, allow_nan=False)
    return result


def inspect(folder: str) -> dict:
    """Inspect paired HC/FP exposures using the coarse-wave package.

    This adapter never downloads data or starts subprocesses. The package
    itself performs header-based pairing and reports its profiles and fibers.

    :param folder: Existing folder containing HC and FP exposures.
    :return: Plain JSON state returned by coarse-wave Session.scan().
    :raises RuntimeError: If coarse-wave is not importable.
    """
    try:
        module = importlib.import_module('coarsewave.session')
    except ImportError as error:
        raise RuntimeError('coarse-wave package is not installed') from error
    session = module.Session()
    try:
        state = session.scan(folder)
    except (OSError, ValueError, RuntimeError) as error:
        raise ValueError(str(error)) from error
    return state


def _install_products(workspace_path: Path, base_instrument: str,
                      saved: List[str]) -> List[str]:
    """Install coarse-wave products in the isolated APERO profile.

    :param workspace_path: Existing onboarding workspace root.
    :param base_instrument: APERO base instrument used for static names.
    :param saved: Coarse-wave output paths to inspect and install.
    :return: Installed isolated-profile asset paths.
    """
    asset_path = workspace_path / 'profile_data' / 'assets' / 'calib'
    asset_path.mkdir(parents=True, exist_ok=True)
    installed = []
    for filename in saved:
        source = Path(filename)
        if source.name == 'cavity_length_ll_fit.dat':
            target = asset_path / source.name
            shutil.copy2(source, target)
            installed.append(str(target))
        if not source.name.endswith('_wavesol.fits'):
            continue
        with fits.open(source, memmap=False) as hdul:
            fiber = str(hdul[0].header.get('FIBER', '')).strip()
        if not fiber:
            raise ValueError('Coarse wavelength product has no fiber')
        base = base_instrument.lower()
        target = asset_path / ('static_{0}_wave_ref_{1}.fits'.format(
            base, fiber))
        shutil.copy2(source, target)
        installed.append(str(target))
    if not installed:
        raise ValueError('Coarse wavelength produced no APERO static products')
    return installed


def run(path: workspace.PathValue,
        protected_roots: List[workspace.PathValue],
        folder: str, out: Optional[str] = None,
        profile: Optional[str] = None,
        fibers: Optional[List[str]] = None, ref: Optional[str] = None,
        independent: bool = False) -> dict:
    """Run coarse wavelength in-process and record products in the manifest.

    :param path: Existing isolated onboarding workspace.
    :param protected_roots: Protected roots used to validate workspace access.
    :param folder: Folder containing paired HC and FP exposures.
    :param out: Optional output directory, defaulting below the workspace.
    :param profile: Optional coarse-wave profile name.
    :param fibers: Optional fiber names; otherwise coarse-wave detects them.
    :param ref: Optional reference fiber.
    :param independent: Solve every fiber independently.
    :return: Coarse-wave state and explicit output paths.
    """
    manifest = workspace.load_manifest(path, protected_roots)
    workspace_path = Path(path).resolve(strict=True)
    if out is None:
        output = workspace_path / 'coarse_wavelength'
    else:
        output = Path(out)
    if not output.is_absolute():
        output = workspace_path / output
    output = output.resolve()
    if output != workspace_path and workspace_path not in output.parents:
        raise ValueError('Coarse-wavelength output must be inside workspace')
    output.mkdir(parents=True, exist_ok=True)

    try:
        session_module = importlib.import_module('coarsewave.session')
    except ImportError as error:
        raise RuntimeError('coarse-wave package is not installed') from error

    session = session_module.Session()
    state = session.scan(folder)
    selected = fibers or sorted(state['pairs'])
    if not selected:
        raise ValueError('No fiber has paired HC and FP exposures')
    reference = ref or selected[0]
    instrument_profile = dict(state['profile'])
    if profile:
        if profile not in state['profiles']:
            raise ValueError('Unknown coarse-wavelength profile')
        instrument_profile = dict(state['profiles'][profile])

    session.run(selected, reference, instrument_profile,
                independent=independent, background=False)
    if session.error:
        raise RuntimeError(session.error)
    session.save(str(output.resolve()))
    installed = _install_products(workspace_path,
                                  manifest['base_instrument'],
                                  list(session.last_save))

    result = dict(plan=plan(folder, str(output.resolve()), profile,
                            selected, reference, independent),
                  state=session.state(), output=str(output.resolve()),
                  saved=list(session.last_save), installed=installed)
    outputs = dict(manifest['outputs'])
    outputs['coarse_wavelength'] = result
    changes = dict(outputs=outputs)
    updated = workspace.update_manifest(path, protected_roots,
                                        manifest['revision'], changes)
    return dict(result=result, revision=updated['revision'])


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
