#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Static calibration general functionality

Deal with:
- loading static calibration yaml file
- saving the static files
- updating the assets repository (with static calibrations)
- processing a static night (for wave calibration we require extracted HC/FP)

Created on 2025-05-26 at 09:40

@author: cook
"""
import json
import os
import shutil
import time
from typing import Any, Callable, Dict, List, Optional, Union

import numpy as np
from astropy.table import Table

from aperocore import checkpoint
from aperocore import progress
from aperocore.base import base
from aperocore.constants import param_functions
from aperocore.core import drs_log
from aperocore.core import drs_text
from aperocore import drs_lang

from apero.base import base as apero_base
from apero.core.drs_file import DrsFitsFile
from apero.io import drs_fits
from apero.utils import drs_data
from apero.tools.module.setup import drs_assets

from apero.tools.recipes.bin import apero_processing
from apero.tools.recipes.bin import apero_remove
from apero.utils.drs_startup import find_recipe


# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.static.static_detector.py'
__INSTRUMENT__ = 'None'
# Get version and author
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# get param dict
ParamDict = param_functions.ParamDict
# Get Logging function
WLOG = drs_log.wlog
# Get the text types
textentry = drs_lang.textentry
# get exceptions
AperoCodedException = drs_log.AperoCodedException
# parameter sections whose values are step inputs for checkpoints
CHECKPOINT_SECTIONS = ('CAL', 'OBJ', 'TOOLS', 'PP', 'IMAGE', 'DATA', 'REF',
                       'OBS', 'GLOBAL')

# =============================================================================
# Define functions
# =============================================================================
def get_output_path(params: ParamDict, sparams: Dict[str, Any],
                    static_path_key: str) -> str:
    """Resolve a static product directory from the YAML output override.

    :param params: APERO parameter dictionary.
    :param sparams: Static setup parameters loaded from YAML.
    :param static_path_key: Static path constant key, without its group.
    :return: Absolute or relative static product directory.
    """
    outpath = sparams.get('outpath')
    if outpath is None:
        outpath = params['PATH.ASSETS']
    parameter_key = 'TOOLS.STATIC.{0}'.format(static_path_key)
    return str(os.path.join(outpath, params[parameter_key]))


def has_custom_output_path(sparams: Dict[str, Any]) -> bool:
    """Return whether static products use an explicit YAML output path.

    :param sparams: Static setup parameters loaded from YAML.
    :return: ``True`` when ``outpath`` is not YAML null.
    """
    return sparams.get('outpath') is not None


def load(params: ParamDict) -> Dict[str, Any]:
    """
    Load the static parameters YAML file.

    :param params: APERO parameter dictionary containing the YAML path.
    :return: Parsed static parameter mapping.
    """
    # get yaml file
    yamlfile = params['INPUTS']['yamlfile']
    # deal with bad yaml file
    if not os.path.exists(yamlfile):
        # try to add the default path
        default_path = os.path.join(params['PATH.OTHER'], 'static')
        # if path exists try the yaml file there
        if os.path.exists(default_path):
            yamlfile = os.path.join(default_path, os.path.basename(yamlfile))
        # if still doesn't exist raise error
        if not os.path.exists(yamlfile):
            # Raise an error that we cannot find the yaml file
            eargs = [params['INPUTS']['yamlfile'], yamlfile]
            # error: yamlfile not found. Tried \n {0} \n {1}
            raise AperoCodedException(params, '09-518-00001', targs=eargs)
    # load parameters
    sparams = base.load_yaml(yamlfile)
    # print progress
    margs = [yamlfile]
    # log: Loaded static parameters from {0}
    WLOG(params, '', textentry('40-518-00005', args=margs))
    # return sparams
    return sparams


def save_static_file(params: ParamDict, recipe: Any,
                     static_file: DrsFitsFile,
                     desc: str,
                     data_list: List[Union[np.ndarray, Table]],
                     datatype_list: List[str] = None,
                     name_list: List[str] = None,
                     hdr_kwargs: Dict[str, Any] = None,
                     header_list: List[Dict[str, Any]] = None) -> None:
    """
    Save a static file using the standard apero file instance

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: Recipe providing the output file and index registration.
    :param static_file: DrsInputFile, the apero static file
    :param desc: str, description from writing status
    :param data_list: list, list of data to be saved [np.ndarray and/or Table]
    :param datatype_list: list, list of datatypes to be saved "image" or "table"
    :param name_list: list, list of names to be saved (the EXTNAME in a fits
                      file)
    :param hdr_kwargs: dict, keyword arguments (in params) i.e. KW_XXX
                       to push into the headers
    :param header_list: list, list of headers to be saved to each extension

    :return: None. Writes the FITS file and registers it as a recipe output.
    """
    # set function name
    func_name = __NAME__ + '.save_static_file()'
    # -------------------------------------------------------------------------
    # if names_list is None get from static_file definition
    if name_list is None:
        name_list = static_file.get_hdulist_names()
    # if datatype_list is None get from static_file definition
    if datatype_list is None:
        datatype_list = static_file.get_hdulist_datatypes()
    # -------------------------------------------------------------------------
    # print progress
    margs = [desc, static_file.filename]
    # log: Writing {0}: {1}
    WLOG(params, '', textentry('40-518-00006', args=margs))
    # add core values (that should be in all headers)
    static_file.add_core_hkeys(params)
    # add instrument
    static_file.add_hkey('KW_INSTRUMENT', params['OBS.INSTRUMENT'])
    # add any other header keywords
    if hdr_kwargs is not None:
        for key in hdr_kwargs:
            # get the value
            value = hdr_kwargs[key]
            # if value is a dictionary we assume it is 1D or 2D (and follows
            # the correct format)
            if isinstance(value, dict):
                # deal with keys
                for rkey in ['DIM', 'VALUES']:
                    # deal with key not in value
                    if rkey not in value:
                        eargs = [key, rkey, func_name]
                        # error: If hdr_kwargs[{0}] is a dict it must have a {1}
                        #     key \n Function: {2}
                        raise AperoCodedException(params, '09-518-00004',
                                                  targs=eargs)
                # deal with the 1D case
                if value['DIM'] == 1:
                    static_file.add_hkey_1d(key, values=value['VALUES'],
                                            dim1name=value.get('DIM1', None))
                # deal with the 2D case
                elif value['DIM'] == 2:
                    static_file.add_hkey_2d(key, values=value['VALUES'],
                                            dim1name=value.get('DIM1', None),
                                            dim2name=value.get('DIM2', None))    
            else:
                # add single value
                static_file.add_hkey(key, hdr_kwargs[key])
    # save to disk
    static_file.write_multi(data_list=data_list,
                            datatype_list=datatype_list,
                            name_list=name_list,
                            block_kind='static',
                            runstring='None', header_list=header_list)
    # add to output files (for indexing)
    recipe.add_output_file(static_file)


def checkpoint_tracked(key: str) -> bool:
    """Decide whether a parameter is a step input for checkpoints.

    Only constants of the science sections count: logging, paths, debug,
    plotting, database and run values (e.g. the process id) change from
    run to run without changing any step result.

    :param key: Parameter name.
    :return: True when a change of the parameter makes results stale.
    """
    section = key.split('.', 1)[0].upper() if '.' in key else ''
    return section in CHECKPOINT_SECTIONS


def step_plan(step_info: List[Any],
              parent_path: Optional[List[str]] = None) -> List[dict]:
    """Declare static steps for progress views.

    :param step_info: (key, step label, dotted path of the work function)
                      per step, in run order.
    :param parent_path: Names of the enclosing progress steps (e.g. the
                        Recipe step opened by drs_startup), or None.
    :return: JSON-friendly plan matching the progress step paths.
    """
    nodes = [progress.node(label, func=work) for _, label, work in step_info]
    # nest the steps under the steps that are already open
    for parent in reversed(parent_path or []):
        nodes = [progress.node(parent, *nodes)]
    return nodes


def run_static_steps(params: ParamDict, steps: List[checkpoint.Step],
                     plan: Callable[[Optional[List[str]]], List[dict]],
                     context: Dict[str, Any]) -> Dict[str, Any]:
    """Run checkpointable static steps.

    With APERO_CHECKPOINT_DIR set the state is saved after every step,
    APERO_CHECKPOINT_RESUME continues from a saved checkpoint (with the
    current parameters) and APERO_CHECKPOINT_STOP stops after a step (see
    aperocore.checkpoint).

    :param params: APERO parameter dictionary.
    :param steps: Ordered steps.
    :param plan: Function returning the progress plan for a parent path.
    :param context: Provenance stored with (and compared against) every
                    checkpoint.
    :return: checkpoint.run() result.
    """
    # show the steps as pending in progress views
    if progress.active():
        progress.publish_plan(plan(progress.current_path()))
    controls = checkpoint.from_environment()

    def _on_resume(meta: Dict[str, Any],
                   warnings_list: List[Dict[str, Any]]) -> None:
        """Log the accepted checkpoint and anything that changed."""
        # log: Resumed from checkpoint: {0} (after step {1})
        WLOG(params, 'info', textentry('40-518-00908',
                                       args=[controls['resume'],
                                             meta['step']]))
        for warning in warnings_list:
            wargs = [warning.get('step', meta['step']), warning['kind'],
                     warning.get('name', '')]
            # warning: Checkpoint {0}: {1} changed since it was saved ({2})
            WLOG(params, 'warning', textentry('10-518-00012', args=wargs))

    run_kwargs = dict(params=params, context=context,
                      track=checkpoint_tracked, on_resume=_on_resume,
                      **controls)
    try:
        result = checkpoint.run(steps, **run_kwargs)
    except checkpoint.CheckpointError as error:
        if error.reason == 'stale':
            changes = ', '.join('{step}:{name}'.format(**change)
                                for change in error.details['changes'])
            eargs = [error.details['step'], changes]
            # error: Checkpoint after step {0} is out of date ...
            raise AperoCodedException(params, '09-518-00018', targs=eargs)
        eargs = [error.reason, json.dumps(error.details, default=str)]
        # error: Checkpoint cannot be used ({0}): {1}
        raise AperoCodedException(params, '09-518-00017', targs=eargs)
    if result['stopped_after'] is not None:
        wargs = [result['stopped_after'], controls['save_dir']]
        # log: Stopped after step {0}; checkpoints saved in: {1}
        WLOG(params, 'info', textentry('40-518-00909', args=wargs))
    return result


def recipe_definition(instrument: str) -> Any:
    """Adapt the existing static recipe definition to a selected instrument.

    :param instrument: Instrument selected by the active APERO profile.
    :return: Recipe module adapter accepted by APERO startup.
    """
    from types import SimpleNamespace
    from apero.instruments.spirou import recipe_definitions
    from apero.utils import drs_recipe

    recipe = drs_recipe.DrsRecipe(instrument=instrument)
    recipe.copy(recipe_definitions.apero_static)
    recipe.name = 'apero_static.py'
    recipe.path = 'apero.tools.recipes.dev'
    recipe.instrument = instrument
    for output in recipe.outputs.values():
        output.instrument = instrument
    return SimpleNamespace(recipes=[recipe])


def update_repo(params: ParamDict, recipe: Any, save_path: str,
                outdir: str = '',
                extra_files: Optional[List[str]] = None) -> None:
    """
    Update the local github repository for APERO with the new version of the
    files (up to now they have been saved to the installation path not the
    python module path)

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: Recipe whose output files are copied into the assets tree.
    :param save_path: str, path the static files were saved to
    :param outdir: str, sub-directory of the instrument assets
    :param extra_files: absolute paths of other files below save_path to
                        copy (files that are not recipe outputs, e.g. text
                        files)

    :return: None. Copies confirmed files and removes them from recipe outputs.
    """
    if os.environ.get('APERO_ONBOARDING') == '1':
        return
    # Step 1. use recipe.output_files and change det_path to assets path
    # Step 2. copy files to APERO local python module directory
    # Step 3. remove files from recipe.output_files (don't want to index)
    # get path to yaml file
    _asset_path = params['IPATH.RESET_ASSETS']
    # get the absolute path to the assets dir
    abs_asset_path = drs_data.construct_path(params, '', _asset_path)
    # get the instrument
    instrument = params['OBS.INSTRUMENT'].lower()
    # -------------------------------------------------------------------------
    # add outdir if set to abs_asset_path
    abs_asset_path = os.path.join(abs_asset_path, instrument, outdir)
    # make sure abs_asset_path exists
    os.makedirs(abs_asset_path, exist_ok=True)
    # ------------------------------------------------------------------------
    # the files to copy: (recipe output key or None, path, basename)
    entries = []
    for key in list(recipe.output_files.keys()):
        entries.append((key, recipe.output_files[key]['PATH'],
                        recipe.output_files[key]['FILENAME']))
    for filename in extra_files or []:
        entries.append((None, os.path.dirname(filename),
                        os.path.basename(filename)))
    # loop around files
    for key, in_path, basename in entries:
        in_file = str(os.path.join(in_path, basename))
        # skip anything that does not exist (shouldn't happen, but just in case)
        if not os.path.exists(in_file):
            continue
        # get the out path
        out_path = in_path.replace(save_path, abs_asset_path)
        out_file = str(os.path.join(out_path, basename))
        # Get user to confirm removal of file
        question = '\n\nUpdate and replace {0}?'.format(out_file)
        uinput = drs_text.user_input(question, dtype='YN')
        # only if user confirms removal of this file
        if uinput:
            # remove old file
            if os.path.exists(out_file):
                os.remove(out_file)
            # print progress
            margs = [out_file]
            # log: Replacing {0}
            WLOG(params, '', textentry('40-518-00008', args=margs))
            # copy file
            shutil.copy(in_file, out_file)
        # to avoid input issues on some systems
        time.sleep(0.25)
        # remove from recipe outputs (we don't want to index this file)
        if key is not None:
            del recipe.output_files[key]


def update_assets(params: ParamDict) -> None:
    """
    Update the assets to the remote repo

    :param params: ParamDict, parameter dictionary of constants

    :return: None. Uploads the assets directory when the user confirms.
    """
    # Ask user if they wish to update the remote assets
    question = '\n\nUpdate REMOTE assets with all changes?'
    uinput = drs_text.user_input(question, dtype='YN', color='m')
    # deal with no --> return
    if not uinput:
        return
    # get path to yaml file
    _asset_path = params['IPATH.RESET_ASSETS']
    # get the absolute path to the assets dir
    abs_asset_path = drs_data.construct_path(params, '', _asset_path)
    # upload assets
    drs_assets.update_remote_assets(params, abs_asset_path)



# =============================================================================
# Define proxy night functions
# =============================================================================
def proxy_processing(params: ParamDict, recipe: Any,
                     sparams: Dict[str, Any],
                     cal_path: str, ofiles: Dict[str, Any],
                     fibers: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    Proxy preprocess function for static wavelength calibration.

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: Recipe providing extraction output file definitions.
    :param sparams: Static parameters loaded from the configuration YAML.
    :param cal_path: Destination directory for extracted static products.
    :param ofiles: Existing static output-file mapping to update.
    :param fibers: Fibers whose extracted files are kept (see
                   get_q2ds_files).

    :return: Updated output-file mapping containing the extracted HC and FP
        file instances.
    """
    # print progress
    # log: Processing static night (to extract HC and FP)
    WLOG(params, 'info', textentry('40-518-00001'))
    # get the raw files
    raw_files = dict()
    raw_files['DARK'] = sparams['files']['raw_dark_files']
    raw_files['DARK_FLAT'] = sparams['files']['raw_dark_flat_files']
    raw_files['FLAT_DARK'] = sparams['files']['raw_flat_dark_files']
    raw_files['FLAT_FLAT'] = sparams['files']['raw_flat_files']

    if isinstance(sparams['files']['raw_hc_file'], list):
        raw_files['HCONE_HCONE'] = sparams['files']['raw_hc_file']
    else:
        raw_files['HCONE_HCONE'] = [sparams['files']['raw_hc_file']]
    if isinstance(sparams['files']['raw_fp_file'], list):
        raw_files['FP_FP'] = sparams['files']['raw_fp_file']
    else:
        raw_files['FP_FP'] = [sparams['files']['raw_fp_file']]
    # ------------------------------------------------------------------------
    # get the input directory from sparams
    input_dir = os.path.dirname(sparams['inpath'])
    # create fake night directory
    raw_night_dir = os.path.join(params['PATH.RAW'], 'STATIC')
    # ------------------------------------------------------------------------
    # delete night directory if it exists
    if os.path.exists(raw_night_dir):
        shutil.rmtree(raw_night_dir)
    os.makedirs(raw_night_dir, exist_ok=True)
    # ------------------------------------------------------------------------
    # copy raw files to night directory (as symbolic links)
    for key in raw_files:
        for raw_file in raw_files[key]:
            # get the in file
            in_file = os.path.join(input_dir, raw_file)

            # deal with file not found
            if not os.path.exists(in_file):
                eargs = [key, in_file]
                # error: Raw {0} file not found: {1}
                raise AperoCodedException(params, '09-518-00003', targs=eargs)

            # get the out file
            out_file = os.path.join(raw_night_dir, raw_file)
            # create symbolic link
            os.symlink(in_file, out_file)
    # ------------------------------------------------------------------------
    # run the static run yaml file
    _ = apero_processing.main('static_run.yaml')
    # ------------------------------------------------------------------------
    # copy out the data we require (for HC and FP)
    # ------------------------------------------------------------------------
    ofiles = get_q2ds_files(params, recipe, sparams, cal_path, ofiles,
                            fibers=fibers, night_dir='STATIC')
    # return the output files
    return ofiles


def get_q2ds_files(params: ParamDict, recipe: Any,
                   sparams: Dict[str, Any], cal_path: str,
                   ofiles: Dict[str, Any],
                   fibers: Optional[List[str]] = None,
                   night_dir: Optional[str] = None) -> Dict[str, Any]:
    """Copy extracted HC/FP files and register them in the output mapping.

    The extracted files are read from night_dir, else wavelength.night_dir,
    else the STATIC directory written by proxy_processing.

    :param params: APERO parameter dictionary.
    :param recipe: Recipe providing extraction output definitions.
    :param sparams: Static wavelength setup parameters.
    :param cal_path: Destination directory for copied extraction files.
    :param ofiles: Existing static output-file mapping to update.
    :param fibers: Fibers to copy (the wave fiber when None).
    :param night_dir: Observation directory of the extracted files.
    :return: Updated mapping: STATIC_HC_Q2DS and STATIC_FP_Q2DS (wave fiber)
             and STATIC_Q2DS (fiber: (HC file, FP file)).
    """
    # print progress
    # log: Loading static night extracted HC and FP files
    WLOG(params, 'info', textentry('40-518-00002'))
    wparams = sparams['wavelength']
    # the wave (reference) fiber
    wave_fiber = wparams['wave_fiber']
    if fibers is None:
        fibers = [wave_fiber]
    # get the raw files
    raw_files = dict()
    raw_files['HCONE_HCONE'] = sparams['files']['raw_hc_file']
    raw_files['FP_FP'] = sparams['files']['raw_fp_file']
    # get the instrument name
    instrument = params['OBS.INSTRUMENT'].lower()
    # ------------------------------------------------------------------------
    # the night directory holding the extracted files
    if night_dir is None:
        night_dir = wparams.get('night_dir') or 'STATIC'
    raw_night_dir = os.path.join(params['PATH.RAW'], night_dir)
    red_night_dir = os.path.join(params['PATH.RED'], night_dir)
    # ------------------------------------------------------------------------
    # get the recipe definition for apero_extract (from the instrument's
    #    recipe module: apero_static itself is a core tool recipe)
    ext_recipe, _ = find_recipe(f'apero_extract_{instrument}.py',
                                params['OBS.INSTRUMENT'])
    q2dsff_fileinst = getattr(ext_recipe, 'outputs')['Q2DSFF_FILE']
    # ------------------------------------------------------------------------
    # copy out the data we require (for HC and FP) for every fiber
    # ------------------------------------------------------------------------
    q2ds_files = dict()
    for fiber in fibers:
        instances = []
        # we rename the .fits to _pp_q2dsff_{fiber}.fits
        for key in ['HCONE_HCONE', 'FP_FP']:
            # get the raw file
            raw_file = raw_files[key]
            if isinstance(raw_file, list):
                raw_file = raw_file[0]
            # get basename e2dsff file (including fiber)
            basename = raw_file.replace('.fits',
                                        '_pp_q2dsff_{0}.fits'.format(fiber))
            # get the in file
            in_file = os.path.join(red_night_dir, basename)
            # deal with file not found
            if not os.path.exists(in_file):
                eargs = [key, in_file]
                # error: {0} file not found: {1}. Please make sure that
                #     apero_processing (via wavelength.run_generate_night)
                #     has been run successfully
                raise AperoCodedException(params, '09-518-00002',
                                          targs=eargs)
            # get the out file
            out_file = os.path.join(cal_path, basename)
            # print that we are copying
            margs = [key, in_file, out_file]
            # log: Copying {0} file: {1} to {2}
            WLOG(params, '', textentry('40-518-00007', args=margs))
            # copy file
            shutil.copy(in_file, out_file)
            # construct the DrsFitsFile instance
            instances.append(q2dsff_fileinst.newcopy(filename=out_file,
                                                     params=params,
                                                     fiber=fiber))
        q2ds_files[fiber] = tuple(instances)
    # ------------------------------------------------------------------------
    # store the HCONE_HCONE and FP_FP files in recipe output files
    ofiles['STATIC_Q2DS'] = q2ds_files
    if wave_fiber in q2ds_files:
        ofiles['STATIC_HC_Q2DS'] = q2ds_files[wave_fiber][0]
        ofiles['STATIC_FP_Q2DS'] = q2ds_files[wave_fiber][1]
    # ------------------------------------------------------------------------
    # deal with user wanting to remove the processed static data
    if wparams['remove_processed']:
        # remove all mentions of the static night directory using apero
        #    remove
        apero_remove.main(obsdir=night_dir, rawdb=True, nowarn=True)
        # remove the raw data too
        if os.path.exists(raw_night_dir):
            shutil.rmtree(raw_night_dir)
        # remove the reduced data too
        if os.path.exists(red_night_dir):
            shutil.rmtree(red_night_dir)
    # return the output files
    return ofiles


def get_hc_cat_file(params: ParamDict, recipe: Any,
                    sparams: Dict[str, Any],
                    cal_path: str, ofiles: Dict[str, Any]) -> Dict[str, Any]:
    """
    Get the static HC catalogue file

    :param params: ParamDict, parameter dictionary of constants
    :param recipe: DrsRecipe, the apero recipe instance
    :param sparams: dict, static parameters from yaml file
    :param cal_path: str, path to save the static files to
    :param ofiles: dict, dictionary of output files

    :return ofiles: dict, updated dictionary of output files
    """
    # print progress
    # log: Obtaining HC catalogue
    WLOG(params, 'info', textentry('40-518-00003'))
    # get static file
    static_file = recipe.outputs['STATIC_HC_CAT'].newcopy(params=params)
    # construct the filename from file instance
    static_file.construct_filename(path=cal_path)
    # return the output files
    ofiles['STATIC_HC_CAT'] = static_file
    # return the output files
    return ofiles


# =============================================================================
# Start of code
# =============================================================================
if __name__ == "__main__":
    print('Hello world')

# =============================================================================
# End of code
# =============================================================================
