#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Pseudo constants (function) definitions for NO INSTRUMENT

Created on 2019-01-18 at 14:44

@author: cook
"""
import os
import string
import sys
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from astropy.table import Table
from astropy.time import Time
from astropy import coordinates as coord
from astropy import units as uu

from apero.base import base
from apero.base import drs_db
from apero.base import gaia
from apero.core.core import drs_base_classes as base_class
from apero.core.core import drs_exceptions
from apero.core.core import drs_misc
from apero.core.core import drs_text

# =============================================================================
# Define variables
# =============================================================================
# Name of program
__NAME__ = 'instruments.default.pseudo_const'
__PATH__ = 'instruments.default'
__PACKAGE__ = base.__PACKAGE__
__version__ = base.__version__
__author__ = base.__author__
__date__ = base.__date__
__release__ = base.__release__
# get not implemented error
NOT_IMPLEMENTED = ('Definition Error: Must be overwritten in instrument '
                   'pseudo_const not {0} \n\t i.e. in apero.core.'
                   'instruments.spirou.pseudoconst.py \n\t method = {1}')
# get database columns
DatabaseColumns = drs_db.DatabaseColumns
# get display func
display_func = drs_misc.display_func
# define bad characters for objects (alpha numeric + "_")
BAD_OBJ_CHARS = [' '] + list(string.punctuation.replace('_', ''))
# null text
NULL_TEXT = ['', 'None', 'Null']


# =============================================================================
# Define Constants class (pseudo constants)
# =============================================================================
# noinspection PyMethodMayBeStatic,PyPep8Naming
class DefaultPseudoConstants:
    # set class name
    class_name = 'DefaultPseudoConstants'

    def __init__(self, instrument: Union[str, None] = None):
        """
        Pseudo Constants constructor

        :param instrument: str, the drs instrument name
        """
        # set function name
        # _ = display_func('__init__', __NAME__, self.class_name)
        # set instrument name
        self.instrument = instrument
        # storage of things we don't want to compute twice without need
        self.header_cols: Optional[DatabaseColumns] = None
        self.index_cols: Optional[DatabaseColumns] = None
        self.calibration_cols: Optional[DatabaseColumns] = None
        self.telluric_cols: Optional[DatabaseColumns] = None
        self.logdb_cols: Optional[DatabaseColumns] = None
        self.objdb_cols: Optional[DatabaseColumns] = None
        self.rejectdb_cols: Optional[DatabaseColumns] = None

    def __getstate__(self) -> dict:
        """
        For when we have to pickle the class
        :return:
        """
        # set function name
        # _ = display_func('__getstate__', __NAME__, self.class_name)
        # set state to __dict__
        state = dict(self.__dict__)
        # return dictionary state
        return state

    def __setstate__(self, state: dict):
        """
        For when we have to unpickle the class

        :param state: dictionary from pickle
        :return:
        """
        # set function name
        # _ = display_func('__setstate__', __NAME__, self.class_name)
        # update dict with state
        self.__dict__.update(state)

    def __str__(self) -> str:
        """
        string representation of PseudoConstants
        :return:
        """
        # set function name
        # _ = display_func('__str__', __NAME__, self.class_name)
        # return string representation
        return self.__repr__()

    def __repr__(self) -> str:
        """
        string representation of PseudoConstants
        :return:
        """
        # set function name
        # _ = display_func('__repr__', __NAME__, self.class_name)
        # return string representation
        return '{0}[{1}]'.format(self.class_name, self.instrument)

    def _not_implemented(self, method_name: str):
        """
        Raise a Not Implemented Error (for methods that are required to be
        defined by PseudoConstants child class i.e. the instrument class)

        :param method_name: str, the method name that needs overriding

        :raises: NotImplementedError

        :return: None
        """
        emsg = '{0} must be defined at instrument level'
        raise NotImplementedError(emsg.format(method_name))

    # =========================================================================
    # File and Recipe definitions
    # =========================================================================
    def FILEMOD(self) -> base_class.ImportModule:
        """
        The import for the file definitions
        :return: file_definitions
        """
        # set function name
        func_name = display_func('FILEMOD', __NAME__, self.class_name)
        # set module name
        module_name = 'apero.core.instruments.default.file_definitions'
        # try to import module
        try:
            return base_class.ImportModule('default.file_definitions',
                                           module_name)
        except Exception as e:
            # raise coded exception
            eargs = [module_name, 'system', func_name, type(e), str(e), '']
            ekwargs = dict(codeid='00-000-00003', level='error',
                           targs=eargs, func_name=func_name)
            raise drs_exceptions.DrsCodedException(**ekwargs)

    def RECIPEMOD(self) -> base_class.ImportModule:
        """
        The import for the recipe defintions

        :return: file_definitions
        """
        # set function name
        func_name = display_func('RECIPEMOD', __NAME__, self.class_name)
        # set module name
        module_name = 'apero.core.instruments.default.recipe_definitions'
        # try to import module
        try:
            return base_class.ImportModule('default.recipe_definitions',
                                           module_name)
        except Exception as e:
            # raise coded exception
            eargs = [module_name, 'system', func_name, type(e), str(e), '']
            ekwargs = dict(codeid='00-000-00003', level='error',
                           targs=eargs, func_name=func_name)
            raise drs_exceptions.DrsCodedException(**ekwargs)

    # =========================================================================
    # HEADER SETTINGS
    # =========================================================================
    def VALID_RAW_FILES(self) -> List[str]:
        """
        Return the extensions that are valid for raw files

        :return: a list of strings of valid extensions
        """
        # set function name
        # _ = display_func('VALID_RAW_FILES', __NAME__, self.class_name)
        # set valid extentions
        valid = ['.fits']
        return valid

    def NON_CHECK_DUPLICATE_KEYS(self) -> List[str]:
        """
        Post process do not check these duplicate keys
        """
        # set function name
        # _ = display_func('NON_CHECK_DUPLICATE_KEYS', __NAME__,
        #                  self.class_name)
        # set forbidden keys
        keys = ['SIMPLE', 'EXTEND', 'NEXTEND']
        # return forbiiden keys
        return keys

    def FORBIDDEN_OUT_KEYS(self) -> List[str]:
        """
        Defines the keys in a HEADER file not to copy when copying over all
        HEADER keys to a new fits file

        :return forbidden_keys: list of strings, the keys in a HEADER file not
                                to copy from and old fits file
        """
        # set function name
        # _ = display_func('FORBIDDEN_COPY_KEYS', __NAME__, self.class_name)
        # set forbidden keys
        forbidden_keys = ['SIMPLE', 'BITPIX', 'NAXIS', 'NAXIS1', 'NAXIS2',
                          'EXTEND', 'COMMENT', 'CRVAL1', 'CRPIX1', 'CDELT1',
                          'CRVAL2', 'CRPIX2', 'CDELT2', 'BSCALE', 'BZERO',
                          'PHOT_IM', 'FRAC_OBJ', 'FRAC_SKY', 'FRAC_BB',
                          'NEXTEND']
        # return keys
        return forbidden_keys

    def FORBIDDEN_COPY_KEYS(self):
        """
        Defines the keys in a HEADER file not to copy when copying over all
        HEADER keys to a new fits file

        :return forbidden_keys: list of strings, the keys in a HEADER file not
                                to copy from and old fits file
        """
        # set function name
        # _ = display_func('FORBIDDEN_COPY_KEYS', __NAME__, self.class_name)
        # raise implementation error
        self._not_implemented('FORBIDDEN_COPY_KEYS')

    def FORBIDDEN_HEADER_PREFIXES(self) -> List[str]:
        """
        Define the QC keys prefixes that should not be copied (i.e. they are
        just for the input file not the output file)

        :return keys:
        """
        # set function name
        # _ = display_func('FORBIDDEN_HEADER_PREFIXES', __NAME__,
        #                  self.class_name)
        # set qc prefixes
        prefixes = ['QCC', 'INF1', 'INF2', 'INF3', 'INP1']
        # return keys
        return prefixes

    def FORBIDDEN_DRS_KEY(self) -> List[str]:
        """
        Define a list of keys that should not be copied from headers to new
        headers

        :return: list of strings, the header keys to not be copied
        """
        # set function name
        # _ = display_func('FORBIDDEN_DRS_KEY', __NAME__, self.class_name)
        # DRS OUTPUT KEYS
        forbidden_keys = ['WAVELOC', 'REFRFILE', 'DRSPID', 'VERSION',
                          'DRSOUTID']
        # return keys
        return forbidden_keys

    def HEADER_FIXES(self, params: Any,  header: Any,
                     hdict: Any, filename: str, check_aliases: bool = False,
                     objdbm: Any = None):
        """
        This should do nothing unless an instrument header needs fixing

        :param params: ParamDict, the parameter dictionary of constants
        :param recipe: DrsRecipe instance, the recipe instance the call came
                       from
        :param header: drs_fits.Header or astropy.io.fits.Header - containing
                       key words, can be unset if hdict set
        :param hdict:  drs_fits.Header, alternate source for keys, can be
                       unset if header set
        :param filename: str, used for filename reported in exceptions
        :param check_aliases: bool, if True check aliases (using database)
        :param objdbm: drs_database.ObjectDatabase - the database to check
                       aliases in
                       
        :return: the fixed header
        """
        # set function name
        # _ = display_func('HEADER_FIXES', __NAME__, self.class_name)
        # do nothing
        _ = params, header, hdict, filename, check_aliases, objdbm
        # raise implementation error
        self._not_implemented('HEADER_FIXES')

    def DRS_OBJ_NAME(self, objname: str) -> str:
        """
        Clean and standardize an object name

        Default action: make upper case and remove white spaces

        Should only be used when we do not have to worry about aliases to
        object names - use:
            objdbm = drs_database.ObjectDatabase(params)
            objdbm.load_db()
            objdbm.find_objname(pconst, objname)
        instead to deal with aliases

        :param objname: str, input object name
        :return:
        """
        # return object name
        return clean_object(objname)

    def GET_OBJNAME(self, params: Any, header: Any, filename: str,
                    check_aliases, objdbm: Any = None):
        """
        Get a cleaned version of the object name from the header

        :param params: ParamDict, the parameter dictionary of constants
        :param header: fits header, the header to get the object name from
        :param filename: str, the filename the header belongs to

        :return: str, the cleaned object name
        """
        # cannot get dprtye without instrument
        _ = params,  header, filename, check_aliases, objdbm
        # raise implementation error
        self._not_implemented('DRS_DPRTYPE')

    def DRS_DPRTYPE(self, params: Any, header: Any, filename: str):
        """
        Get the dprtype for a specific header

        :param params: ParamDict, the parameter dictionary of constants
        :param recipe: DrsRecipe instance (used to get file mod) - used to
                       get correct header keys to check dprtype
        :param header: fits.Header or drs_fits.Header - the header with
                       header keys to id file
        :param filename: str, the filename name header belongs to (for error
                         logging)
        :return: the dprtype - the database type in each fiber (e.g. {AB}_{C}
                 or DARK_DARK)
        """
        # cannot get dprtye without instrument
        _ = params, header, filename
        # raise implementation error
        self._not_implemented('DRS_DPRTYPE')

    def DRS_MIDMJD(self, params: Any, header: Any, filename: str):
        """
        Get the midmjd for a specific header

        :param params: ParamDict, the parameter dictionary of constants
        :param header: fits.Header or drs_fits.Header - the header with
                       header keys to id file
        :param filename: str, the filename name header belongs to (for error
                         logging)

        :return: float the
        """
        # cannot get mid mjd without header definitions
        _ = params, header, filename
        # raise implementation error
        self._not_implemented('DRS_MIDMJD')

    def GET_AREL_DATE(self, params: Any, header: Any,
                      delta_key: str):
        """
        Get the apero release date

        :param delta_key: str, the key to use for the time delta
        :return:
        """
        # cannot get mid mjd without header definitions
        _ = params, header, delta_key
        # raise implementation error
        self._not_implemented('GET_AREL_DATE')

    def FRAME_TIME(self, params: Any, header: Any):
        """
        Get the frame time (either from header or constants depending on
        instrument)

        :param params: ParamDict, the parameter dictionary of constants
        :param header: fits.Header or drs_fits.Header - the header with
                       header keys to id file
        :return: float the frame time in seconds
        """
        # cannot get frame time without instrument
        _ = params, header
        # raise implementation error
        self._not_implemented('FRAME_TIME')

    def SATURATION(self, params: Any, header: Any):
        """
        Get the saturation (either from header or constants depending on
        instrument)

        :param params: ParamDict, the parameter dictionary of constants
        :param header: fits.Header or drs_fits.Header - the header with
                       header keys to id file
        :return: float the frame time in seconds
        """
        # cannot get saturation without instrument
        _ = params, header
        # raise implementation error
        self._not_implemented('SATURATION')

    def GET_STOKES_FROM_HEADER(self, params: Any, header: Any, wlog: Any):
        """
        Get the stokes parameter and exposure number from the header

        :param params: ParamDict, the parameter dictionary of constants
        :param header: fits.Header, the fits header to get keys from
        :param wlog: logger for error reporting

        :return: tuple, 1. The stokes parameter, 2. the exposure number
        """
        _ = params, header, wlog
        # raise implementation error
        self._not_implemented('DRS_MIDMJD')

    def GET_POLAR_TELLURIC_BANDS(self):
        """
        Define regions where telluric absorption is high

        :return: list of bands each element is a list of a minimum wavelength
                 and a maximum wavelength of that band
        """
        # raise implementation error
        self._not_implemented('GET_POLAR_TELLURIC_BANDS')

    def GET_LSD_LINE_REGIONS(self):
        """
        Define regions to select lines in the LSD analysis

        :return: list of regions each element is a list of a minimum wavelength
                 and a maximum wavelength of that band
        """
        # raise implementation error
        self._not_implemented('GET_LSD_LINE_REGIONS')

    def GET_LSD_ORDER_RANGES(self):
        """
        Define the valid wavelength ranges for each order in SPIrou.

        :return orders: array of float pairs for wavelength ranges
        """
        # raise implementation error
        self._not_implemented('GET_LSD_ORDER_RANGES')

    # =========================================================================
    # INDEXING SETTINGS
    # =========================================================================
    def FILEINDEX_HEADER_COLS(self) -> DatabaseColumns:
        """
        Which header keys should we have in the index database.

        Only keys where you have to read many files to get these should be
        added - if you access file by file do not need header key to be here.

        Must overwrite for each instrument

        :return:
        """
        # check for pre-existing values
        if self.header_cols is not None:
            return self.header_cols
        # set keyts
        header_cols = DatabaseColumns()
        # check that filedef keys are present
        for fkey in self.FILEDEF_HEADER_KEYS():
            if fkey not in header_cols.names:
                emsg = __NAME__ + '.FILEINDEX_HEADER_COLS() missing key "{0}"'
                raise AttributeError(emsg.format(fkey))
        # return index header keys
        self.header_cols = header_cols
        return header_cols

    def FILEDEF_HEADER_KEYS(self) -> List[str]:
        """
        Define the keys allowed to be used in file definitions

        :return: list of keys
        """
        keys = []
        return keys

    # =========================================================================
    # DISPLAY/LOGGING SETTINGS
    # =========================================================================
    def CHARACTER_LOG_LENGTH(self) -> int:
        """
        Define the maximum length of characters in the log

        :return: int,  the maximum length of characters
        """
        # set function name
        # _ = display_func('CHARACTER_LOG_LENGTH', __NAME__,
        #                  self.class_name)
        # set default log character length
        length = 80
        return length

    def COLOUREDLEVELS(self, params=None) -> dict:
        """
        Defines the colours if using coloured log.
        Allowed colour strings are found here:
                see here:
                http://ozzmaker.com/add-colour-to-text-in-python/
                or in drs_misc.Colors (colour class):
                    HEADER, OKBLUE, OKGREEN, WARNING, FAIL,
                    BOLD, UNDERLINE

        :return clevels: dictionary, containing all the keys identical to
                         LOG_TRIG_KEYS or WRITE_LEVEL, values must be strings
                         that prodive colour information to python print statement
                         see here:
                             http://ozzmaker.com/add-colour-to-text-in-python/
        """
        # set function name
        # _ = display_func('COLOUREDLEVELS', __NAME__, self.class_name)
        # reference:
        colors = drs_misc.Colors()
        if params is not None:
            if 'THEME' in params:
                colors.update_theme(params['THEME'])
        # http://ozzmaker.com/add-colour-to-text-in-python/
        clevels = dict(error=colors.fail,  # red
                       warning=colors.warning,  # yellow
                       info=colors.okblue,  # blue
                       graph=colors.ok,  # magenta
                       all=colors.okgreen,  # green
                       debug=colors.debug)  # green
        return clevels

    def EXIT(self, params: Any) -> Any:
        """
        Defines how to exit based on the string defined in
        spirouConst.LOG_EXIT_TYPE()

        :param params: ParamDict, parameter dictionary of constants

        :return my_exit: function
        """
        # set function name
        # _ = display_func('EXIT', __NAME__, self.class_name)
        # try to key exit type
        my_exit = params.get('DRS_LOG_EXIT_TYPE', 'sys')
        if my_exit == 'sys':
            return sys.exit
        if my_exit == 'os':
            if hasattr(os, '_exit'):
                return getattr(os, '_exit')
        # return func that returns nothing in all other circumstances
        return lambda pos: None

    def EXIT_LEVELS(self) -> List[str]:
        """
        Defines which levels (in spirouConst.LOG_TRIG_KEYS and
        spirouConst.WRITE_LEVELS) trigger an exit of the DRS after they are
        logged
        (must be a list of strings)

        :return exit_levels: list of strings, the keys in
                             spirouConst.LOG_TRIG_KEYS and
                             spirouConst.WRITE_LEVELS which trigger an exit
                             after they are logged
        """
        # set function name
        # _ = display_func('EXIT_LEVELS', __NAME__, self.class_name)
        # set exit levels
        exit_levels = ['error']
        return exit_levels

    def LOG_FILE_NAME(self, params: Any,
                      dir_data_msg: Union[str, None] = None) -> str:
        """
        Define the log filename and full path.

        The filename is defined as:
            DRS-YYYY-MM-DD  (GMT date)
        The directory is defined as dir_data_msg (or params['DRS_DATA_MSG']
            if not defined)

        if params['DRS_USED_DATE'] is set this date is used instead
        if no utime is defined uses the time now (in gmt time)

        :param params: parameter dictionary, ParamDict containing constants
            Must contain at least:
                    DRS_DATA_MSG: string, the directory that the log messages
                                  should be saved to (if "dir_data_msg" not
                                  defined)
                    DRS_USED_DATE: string, the used date (if not defined or
                                   set to "None" then "utime" is used or if
                                   "utime" not defined uses the time now
        :param dir_data_msg: string or None, if defined the p

        :return lpath: string, the full path and file name for the log file
        """
        # set function name
        # _ = display_func('LOG_FILE_NAME', __NAME__, self.class_name)
        # deal with no dir_data_msg
        if dir_data_msg is None:
            dir_data_msg = str(params['DRS_DATA_MSG'])
        # deal with no PID
        if 'PID' not in params:
            pid = 'UNKNOWN-PID'
        else:
            pid = str(params['PID'])
        # deal with no recipe
        if 'RECIPE' not in params:
            recipe = 'UNKNOWN-RECIPE'
        else:
            recipe = str(params['RECIPE'].replace('.py', ''))
        # construct the logfile path
        largs = [pid, recipe]
        lpath = os.path.join(dir_data_msg, 'APEROL-{0}_{1}.log'.format(*largs))

        # return lpath
        return lpath

    def LOG_STORAGE_KEYS(self) -> Dict[str, str]:
        """
        Create a dictionary of all the levels of logging available (values
        are the params[KEY] to save them in

        :return: dictionary of strings keys are logging levels, values are
                 params[KEY] to save them to
        """
        # set function name
        # _ = display_func('LOG_STORAGE_KEYS', __NAME__, self.class_name)
        # The storage key to use for each key
        storekey = dict(all='LOGGER_ALL', error='LOGGER_ERROR',
                        warning='LOGGER_WARNING',
                        info='LOGGER_INFO', graph='LOGGER_ALL',
                        debug='LOGGER_DEBUG')
        return storekey

    def LOG_CAUGHT_WARNINGS(self) -> bool:
        """
        Defines a reference switch, whether to report warnings that are caught in

        >> with warnings.catch_warnings(record=True) as w:
        >>     code_that_may_gen_warnings

        :return warn: bool, if True reports warnings, if False does not
        """
        # set function name
        # _ = display_func('LOG_CAUGHT_WARNINGS', __NAME__, self.class_name)
        # Define whether we warn
        warn = True
        return warn

    def LOG_TRIG_KEYS(self) -> Dict[str, str]:
        """
        The log trigger key characters to use in log. Keys must be the same as
        spirouConst.WRITE_LEVELS()

        i.e.

        if the following is defined:
        >> trig_key[error] = '!'
        and the following log is used:
        >> WLOG(p, 'error', 'message')
        the output is:
        >> print("TIMESTAMP - ! |program|message")

        :return trig_key: dictionary, contains all the trigger keys and the
                          characters/strings to use in logging. Keys must be the
                          same as spirouConst.WRITE_LEVELS()
        """
        # set function name
        # _ = display_func('LOG_TRIG_KEYS', __NAME__, self.class_name)
        # The trigger character to display for each
        trig_key = dict(all='  ', error='!!', warning='@@',
                        info='**', graph='~~', debug='++')
        return trig_key

    def ADJUST_SUBLEVEL(self, code: str, sublevel: Optional[int] = None):
        """
        Adjust the log code based on sub level (minor and major)

        :param code: str, the default code for logging
        :param sublevel: float, required for giving levels sub level
                         (can filter by this) sets the priority of the message
                         (0 being the lowest, 9 being the highest)

        :return:
        """
        if sublevel is None:
            return code
        # deal with major and minor codes
        if sublevel > 5:
            return '{0}!'.format(code[0])
        else:
            return '{0}$'.format(code[0])

    def WRITE_LEVEL(self) -> Dict[str, int]:
        """
        The write levels. Keys must be the same as spirouConst.LOG_TRIG_KEYS()

        The write levels define which levels are logged and printed (based on
        constants "PRINT_LEVEL" and "LOG_LEVEL" in the primary config file

        i.e. if
        >> PRINT_LEVEL = 'warning'
        then no level with a numerical value less than
        >> write_level['warning']
        will be printed to the screen

        similarly if
        >> LOG_LEVEL = 'error'
        then no level with a numerical value less than
        >> write_level['error']
        will be printed to the log file

        :return write_level: dictionary, contains the keys and numerical levels
                             of each trigger level. Keys must be the same as
                             spirouConst.LOG_TRIG_KEYS()
        """
        # set function name
        # _ = display_func('WRITE_LEVEL', __NAME__, self.class_name)
        # set the write levels
        write_level = dict(error=3, warning=2, info=1,
                           graph=0, all=0, debug=0)
        return write_level

    def REPORT_KEYS(self) -> dict:
        """
        The report levels. Keys must be the same as spirouConst.LOG_TRIG_KEYS()

        If True then the input code is printed (used for errors /warning/debug)

        if False just the message is printed

        :returns: dictionary of True and False for each level
        """
        # set function name
        # _ = display_func('REPORT_KEYS', __NAME__, self.class_name)
        # set the report level
        report_level = dict(error=True, warning=True,
                            info=False, graph=False, all=False, debug=False)
        return report_level

    def SPLASH(self) -> List[str]:
        """
        The splash image for the instrument
        :return:
        """
        # set function name
        # _ = display_func('SPLASH', __NAME__, self.class_name)
        # set the logo
        logo = [r".----------------.  .----------------.  .----------------.  ",
                r"| .--------------. || .--------------. || .--------------. |",
                r"| |  ________    | || |  _______     | || |    _______   | |",
                r"| | |_   ___ `.  | || | |_   __ \    | || |   /  ___  |  | |",
                r"| |   | |   `. \ | || |   | |__) |   | || |  |  (__ \_|  | |",
                r"| |   | |    | | | || |   |  __ /    | || |   '.___`-.   | |",
                r"| |  _| |___.' / | || |  _| |  \ \_  | || |  |`\____) |  | |",
                r"| | |________.'  | || | |____| |___| | || |  |_______.'  | |",
                r"| |              | || |              | || |              | |",
                r"| '--------------' || '--------------' || '--------------' |",
                r" '----------------'  '----------------'  '----------------' "]
        return logo

    def LOGO(self) -> List[str]:
        """
        The apero logo (coloured)

        Font Author: ?

        More Info:
            https://web.archive.org/web/20120819044459/http://www.roysac.com/
                 thedrawfonts-tdf.asp

        FIGFont created with: http://patorjk.com/figfont-editor

        :return:
        """
        # set function name
        # _ = display_func('LOGO', __NAME__, self.class_name)

        # logo = ["  █████╗ ██████╗ ███████╗██████╗  ██████╗  ",
        #         " ██╔══██╗██╔══██╗██╔════╝██╔══██╗██╔═══██╗ ",
        #         " ███████║██████╔╝█████╗  ██████╔╝██║   ██║ ",
        #         " ██╔══██║██╔═══╝ ██╔══╝  ██╔══██╗██║   ██║ ",
        #         " ██║  ██║██║     ███████╗██║  ██║╚██████╔╝ ",
        #         " ╚═╝  ╚═╝╚═╝     ╚══════╝╚═╝  ╚═╝ ╚═════╝  "]
        # set the logo
        logo = ["\t\033[1;91;1m  █████\033[1;37m╗\033[1;91;1m ██████\033[1;37m╗"
                "\033[1;91;1m ███████\033[1;37m╗\033[1;91;1m██████\033[1;37m╗"
                "\033[1;91;1m  ██████\033[1;37m╗\033[1;91;1m  ",

                "\t ██\033[1;37m╔\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m██\033[1;37m╗\033[1;91;1m██\033[1;37m╔"
                "\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m██"
                "\033[1;37m╗\033[1;91;1m██\033[1;37m╔\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m"
                "\033[1;37m═\033[1;91;1m\033[1;37m╝\033[1;91;1m██\033[1;37m╔"
                "\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m██"
                "\033[1;37m╗\033[1;91;1m██\033[1;37m╔\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m██"
                "\033[1;37m╗\033[1;91;1m ",

                "\t ███████\033[1;37m║\033[1;91;1m██████\033[1;37m╔\033[1;91;1m"
                "\033[1;37m╝\033[1;91;1m█████\033[1;37m╗\033[1;91;1m  ██████"
                "\033[1;37m╔\033[1;91;1m\033[1;37m╝\033[1;91;1m██\033[1;37m║"
                "\033[1;91;1m   ██\033[1;37m║\033[1;91;1m ",

                "\t ██\033[1;37m╔\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m██\033[1;37m║\033[1;91;1m██\033[1;37m╔\033[1;91;1m"
                "\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m\033[1;37m╝\033[1;91;1m ██\033[1;37m╔\033[1;91;1m"
                "\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m╝"
                "\033[1;91;1m  ██\033[1;37m╔\033[1;91;1m\033[1;37m═\033[1;91;1m"
                "\033[1;37m═\033[1;91;1m██\033[1;37m╗\033[1;91;1m██\033[1;37m║"
                "\033[1;91;1m   ██\033[1;37m║\033[1;91;1m ",

                "\t ██\033[1;37m║\033[1;91;1m  ██\033[1;37m║\033[1;91;1m██"
                "\033[1;37m║\033[1;91;1m     ███████\033[1;37m╗\033[1;91;1m██"
                "\033[1;37m║\033[1;91;1m  ██\033[1;37m║\033[1;91;1m\033[1;37m╚"
                "\033[1;91;1m██████\033[1;37m╔\033[1;91;1m\033[1;37m╝"
                "\033[1;91;1m ",

                "\t \033[1;37m╚\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m╝"
                "\033[1;91;1m  \033[1;37m╚\033[1;91;1m\033[1;37m═\033[1;91;1m"
                "\033[1;37m╝\033[1;91;1m\033[1;37m╚\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m\033[1;37m╝\033[1;91;1m     \033[1;37m╚"
                "\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m"
                "\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m╝\033[1;91;1m"
                "\033[1;37m╚\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m╝"
                "\033[1;91;1m  \033[1;37m╚\033[1;91;1m\033[1;37m═\033[1;91;1m"
                "\033[1;37m╝\033[1;91;1m \033[1;37m╚\033[1;91;1m\033[1;37m═"
                "\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m"
                "\033[1;37m═\033[1;91;1m\033[1;37m═\033[1;91;1m\033[1;37m╝"
                "\033[1;91;1m  \033[0;0m"]

        return logo

    # =========================================================================
    # FIBER SETTINGS
    # =========================================================================
    def FIBER_SETTINGS(self, params: Any, fiber: str) -> Any:
        """
        Get the fiber settings for localisation setup for a specific fiber
        (keys must be stored in params as a set of parameters with all fibers
         provided for i.e. MYKEY_AB, MYKEY_A, MYKEY_B, MYKEY_C)

        :param params: ParamDict the parameter dictionary of constants
        :param fiber: str, the fiber to get keys for
        :return:
        """
        # set function name
        func_name = display_func('FIBER_SETTINGS', __NAME__,
                                 self.class_name)
        # do nothing
        _ = params
        _ = fiber
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_LOCALISATION(self, fiber):
        """
        Return which fibers to calculate localisation for

        :param fiber: str, fiber name

        :return: list of strings, the fibers to find localisation for
        """
        # set function name
        func_name = display_func('FIBER_LOCALISATION', __NAME__,
                                 self.class_name)
        # do nothing
        _ = fiber
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_DILATE(self, fiber: str):
        """
        whether we are dilate the imagine due to fiber configuration this should
        only be used when we want a combined localisation solution
        i.e. AB from A and B

        :param fiber: str, the fiber name
        :return: bool, True if we should dilate, False otherwise
        """
        # set function name
        func_name = display_func('FIBER_DILATE', __NAME__,
                                 self.class_name)
        # do nothing
        _ = fiber
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_DOUBLETS(self, fiber: str):
        """
        whether we have orders coming in doublets (i.e. SPIROUs AB --> A + B)

        :param fiber: str, the fiber name
        :return: bool, True if we have fiber 'doublets', False otherwise
        """
        # set function name
        func_name = display_func('FIBER_DOUBLETS', __NAME__,
                                 self.class_name)
        # do nothing
        _ = fiber
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    # noinspection PyTypeChecker
    def FIBER_DOUBLET_PARITY(self, fiber: str) -> Union[int, None]:
        """
        Give the doublt fibers parity - all other fibers should not use this
        function

        :param fiber: str, the fiber name
        :return: int or None, either +/-1 (for fiber A/B) or None)
        """
        # set function name
        func_name = display_func('FIBER_DOUBLET_PARITY', __NAME__,
                                 self.class_name)
        # do nothing
        _ = fiber
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_LOC_TYPES(self, fiber: str) -> str:
        """
        The fiber localisation types to use (i.e. some fiber types should use
        another fiber for localisation e.g. SPIRou A or B --> AB

        :param fiber: str, the input fiber

        :return: str, the fiber to use for input fiber
        """
        # set function name
        # _ = display_func('FIBER_LOC_TYPES', __NAME__, self.class_name)
        # return input fiber
        return fiber

    def FIBER_WAVE_TYPES(self, fiber: str) -> str:
        """
        The fiber localisation types to use (i.e. some fiber types should use
        another fiber for localisation e.g. SPIRou A or B --> AB

        :param fiber: str, the input fiber

        :return: str, the fiber to use for input fiber
        """
        # set function name
        # _ = display_func('FIBER_WAVE_TYPES', __NAME__, self.class_name)
        # return input fiber
        return fiber

    def FIBER_DPR_POS(self, dprtype: str, fiber: str):
        """
        When we have a DPRTYPE figure out what is in the fiber requested

        :param dprtype: str in form fiber1_fiber2 type in each
                        (e.g. DARK, FLAT, FP, HC, OBJ etc)
        :param fiber: str, the fiber requested

        :return:
        """
        # set function name
        func_name = display_func('FIBER_DPR_POS', __NAME__,
                                 self.class_name)
        # do nothing
        _ = dprtype
        _ = fiber
        # raise not implemented yet error
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_DPRTYPE(self, dprtype: str):
        """
        Input DPRTYPE tells you which fiber we are correcting for

        :param dprtype: str, the dprtype (probably either FLAT_DARK or DARK_FLAT
        :return: str, the fiber
        """
        # set function name
        func_name = display_func('FIBER_DPRTYPE', __NAME__,
                                 self.class_name)
        # do nothing
        _ = dprtype
        # raise not implemented yet error
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_LOC_PROPS(self, fiber: str, lprops_all: dict):
        # get the cent coefficients
        _ccoeffs = lprops_all[fiber]['CENT_COEFFS']
        fccoeffs, nbo = self.FIBER_LOC_COEFF_EXT(_ccoeffs, fiber)
        # get the wid coefficients
        _wcoeffs = lprops_all[fiber]['WID_COEFFS']
        fwcoeffs, _ = self.FIBER_LOC_COEFF_EXT(_wcoeffs, fiber)
        # get the ycent positions
        _ycent = lprops_all[fiber]['YCENT']
        fycent, _ = self.FIBER_LOC_COEFF_EXT(_ycent, fiber)
        # set the localisation properties
        lprops = dict()
        lprops['LOCOFILE'] = str(lprops_all[fiber]['LOCOFILE'])
        lprops['LOCOTIME'] = float(lprops_all[fiber]['LOCOTIME'])
        lprops['LOCOOBJECT'] = lprops_all[fiber]['LOCOOBJECT']
        lprops['CENT_COEFFS'] = fccoeffs
        lprops['WID_COEFFS'] = fwcoeffs
        lprops['YCENT'] = fycent
        lprops['NBO'] = int(nbo)
        lprops['NBXPIX'] = int(lprops_all[fiber]['NBXPIX'])
        lprops['DEG_C'] = int(lprops_all[fiber]['DEG_C'])
        lprops['DEG_W'] = int(lprops_all[fiber]['DEG_W'])
        lprops['MERGED'] = lprops_all[fiber]['MERGED'] != nbo
        lprops['NSET'] = int(lprops_all[fiber]['NSET'])
        lprops['LOC_POLY_TYPE'] = str(lprops_all[fiber]['LOC_POLY_TYPE'])
        return lprops

    def FIBER_LOC_COEFF_EXT(self, coeffs: np.ndarray, fiber: str):
        """
        Extract the localisation coefficients based on how they are stored
        FIBER_LOC_TYPES

        :param coeffs: the input localisation coefficients
        :param fiber: str, the fiber

        :returns: the update coefficients and the number of orders
        """
        # set function name
        func_name = display_func('FIBER_LOC_COEFF_EXT', __NAME__,
                                 self.class_name)
        # do nothing
        _ = coeffs
        _ = fiber
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_DATA_TYPE(self, dprtype, fiber):
        """
        Return the data type from a DPRTYPE

        i.e. for OBJ_FP   fiber = 'fiber1'  --> 'OBJ'
             for OBJ_FP   fiber = 'fiber2'  --> 'FP'

        :param dprtype: str, the DPRTYPE (data type {fiber1}_{fiber2})
        :param fiber: str, the current fiber

        :return:
        """
        # set function name
        func_name = display_func('FIBER_DATA_TYPE', __NAME__,
                                 self.class_name)
        # do nothing
        _ = dprtype
        _ = fiber
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_CCF(self):
        """
        Get the science and reference fiber to use in the CCF process

        :return: the science and reference fiber
        """
        # set function name
        func_name = display_func('FIBER_CCF', __NAME__, self.class_name)
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_KINDS(self):
        """
        Set the fiber kinds (those to be though as as "science" and those to be
        though as as "reference" fibers.

        :return: list of science fibers and the reference fiber
        """
        # set function name
        func_name = display_func('FIBER_KINDS', __NAME__, self.class_name)
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def FIBER_LOC(self, fiber: str) -> Any:
        """
        Set the localisation fibers
        AB --> A, B
        C --> C

        :param fiber:
        :return:
        """
        _ = fiber
        # set function name
        func_name = display_func('FIBER_KINDS', __NAME__, self.class_name)
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    def INDIVIDUAL_FIBERS(self):
        """
        List the individual fiber names

        :return: list of strings, the individual fiber names
        """
        # set function name
        func_name = display_func('INDIVIDUAL_FIBERS', __NAME__,
                                 self.class_name)
        raise NotImplementedError(NOT_IMPLEMENTED.format(__NAME__, func_name))

    # photometric bands for SNR calculation
    def MEAS_SNR_PHOT_BANDS(self) -> Dict[str, List[float]]:
        """
        Define the photometric bands for SNR calculation

        :return: list of strings, the photometric bands
        """
        bands = dict()
        bands['U'] = [305.511, 403.064]
        bands['G'] = [379.764, 555.304]
        bands['R'] = [541.823, 699.442]
        bands['I'] = [669.241, 840.032]
        bands['Z'] = [796.47, 1087.33]
        bands['Y'] = [938.6, 1113.4]
        bands['J'] = [1153.6, 1354.4]
        bands['H'] = [1462.9, 1808.5]
        bands['K'] = [1957.8, 2343.1]
        return bands




    # tellu fudge
    def TAPAS_INST_CORR(self, mask_water: Table,
                        mask_others: Table) -> Tuple[Table, Table]:
        """
        Default here is to do nothing

        :param mask_water: astropy table the water TAPAS mask table
        :param mask_others: astropy table the others TAPAS mask table

        :return: tuple, 1. the updated mask_water table, 2. the update
                 mask_others table
        """
        # default is to just return full mask in both cases
        return mask_water, mask_others

    def TELLU_BAD_WAVEREGIONS(self) -> List[Tuple[float, float]]:
        """
        Define bad wavelength regions to mask before correcting tellurics

        :return:  list of tuples (float, float), each tuple is a region from
                  min wavelength to max wavelength
        """
        # by default we mask no regions
        return []

    def TELLU_FLUORESCENCE(self):
        """
        Define regions where fluorescence of oxygen lines that biases the
        telluric absorption calculation (when observation are taken early in the
        night)

        :return:
        """
        # TODO: Move to params for 0.8
        return [[1240, 1290]]

    # =========================================================================
    # PLOT SETTINGS
    # =========================================================================
    def FONT_DICT(self, params: Any) -> dict:
        """
        Font manager for matplotlib fonts - added to matplotlib.rcParams as a
        dictionary

        :param params: ParamDict, the parameter dictionary of constants

        :return font: rcParams dictionary (must be accepted by
                      maplotlbi.rcParams)

        see:
          https://matplotlib.org/api/
              matplotlib_configuration_api.html#matplotlib.rc
        """
        # set function name
        # _ = display_func('FONT_DICT', __NAME__, self.class_name)
        # set up font storage
        font = dict()
        if params['DRS_PLOT_FONT_FAMILY'] != 'None':
            font['family'] = params['DRS_PLOT_FONT_FAMILY']
        if params['DRS_PLOT_FONT_WEIGHT'] != 'None':
            font['weight'] = params['DRS_PLOT_FONT_WEIGHT']
        if params['DRS_PLOT_FONT_SIZE'] > 0:
            font['size'] = params['DRS_PLOT_FONT_SIZE']
        return font

    # =========================================================================
    # DATABASE SETTINGS
    # =========================================================================
    def GET_DB_COLS(self, tname: str) -> Union[DatabaseColumns, None]:
        """
        Get a DB column definition based on tname (database table name)

        :param tname: str, the database table name

        :return: DatabaseColumn class if valid otherwise None
        """
        # get definitions from base
        database_names = base.DATABASE_NAMES
        database_col_classes = base.DATABASE_COL_CLASS
        # loop around database types
        for it, key in enumerate(database_names):
            if tname == key:

                if database_col_classes[it] is None:
                    return None
                else:
                    return getattr(self, database_col_classes[it])

    def CALIBRATION_DB_COLUMNS(self) -> DatabaseColumns:
        """
        Define the columns used in the calibration database
        :return: list of columns (strings)
        """
        # set function name
        # _ = display_func('CALIBRATION_DB_COLUMNS', __NAME__,
        #                  self.class_name)
        # check for pre-existing values
        if self.calibration_cols is not None:
            return self.calibration_cols
        # set columns
        calib_columns = DatabaseColumns()
        calib_columns.add(name='KEYNAME', datatype='VARCHAR(20)',
                          is_index=True, is_unique=True)
        calib_columns.add(name='FIBER', datatype='VARCHAR(10)',
                          is_unique=True)
        calib_columns.add(name='REFCAL', datatype='INT',
                          is_unique=True)
        calib_columns.add(name='FILENAME', datatype='VARCHAR(200)',
                          is_unique=True)
        calib_columns.add(name='HUMANTIME', datatype='VARCHAR(50)')
        calib_columns.add(name='UNIXTIME', datatype='DOUBLE', is_index=True)
        calib_columns.add(name='PID', datatype='VARCHAR(80)', is_index=True)
        calib_columns.add(name='PDATE', datatype='VARCHAR(50)')
        calib_columns.add(name='USED', datatype='INT')
        # return columns
        self.calibration_cols = calib_columns
        return calib_columns

    def TELLURIC_DB_COLUMNS(self) -> DatabaseColumns:
        """
        Define the columns used in the telluric database
        :return: list of columns (strings)
        """
        # set function name
        # _ = display_func('TELLURIC_DB_COLUMNS', __NAME__, self.class_name)
        # check for pre-existing values
        if self.telluric_cols is not None:
            return self.telluric_cols
        # set columns
        tellu_columns = DatabaseColumns()
        tellu_columns.add(name='KEYNAME', datatype='VARCHAR(20)', is_index=True,
                          is_unique=True)
        tellu_columns.add(name='FIBER', datatype='VARCHAR(5)',
                          is_unique=True)
        tellu_columns.add(name='REFCAL', datatype='INT',
                          is_unique=True)
        tellu_columns.add(name='FILENAME', datatype='VARCHAR(200)',
                          is_unique=True)
        tellu_columns.add(name='HUMANTIME', datatype='VARCHAR(50)')
        tellu_columns.add(name='UNIXTIME', datatype='DOUBLE', is_index=True)
        tellu_columns.add(name='OBJECT', datatype='VARCHAR(80)', is_index=True)
        tellu_columns.add(name='AIRMASS', datatype='DOUBLE')
        tellu_columns.add(name='TAU_WATER', datatype='DOUBLE')
        tellu_columns.add(name='TAU_OTHERS', datatype='DOUBLE')
        tellu_columns.add(name='PID', datatype='VARCHAR(80)', is_index=True)
        tellu_columns.add(name='PDATE', datatype='VARCHAR(50)')
        tellu_columns.add(name='USED', datatype='INT')
        # return columns and ctypes
        self.telluric_cols = tellu_columns
        return tellu_columns

    def FILEINDEX_DB_COLUMNS(self) -> DatabaseColumns:
        """
        Define the columns used in the index database

        Currently defined columns
            - PATH: the path under which files are stored (based on KIND)
            - DIRECTORY: the sub-directory in PATH which files are stored
            - FILENAME: the name of the file (basename)
            - KIND: either raw/tmp/red/calib/tellu/asset
            - LAST_MODIFIED: float, the last modified time of this file
                             (for sorting)
            - RUNSTRING: the arguments entered to make this file
                         (used for checksum)
            - {HKEYS}: see INDEX_HEADER_KEYS()
            - USED: int, whether entry should be used or ignored

        :return: tuple, list of columns (strings), list of types, list of
                 columns that should be unique
        """
        # set function name
        # _ = display_func('FILEINDEX_DB_COLUMNS', __NAME__, self.class_name)
        # check for pre-existing values
        if self.index_cols is not None:
            return self.index_cols
        # column definitions
        index_cols = DatabaseColumns()

        index_cols.add(name='ABSPATH', datatype='TEXT', is_unique=True)
        index_cols.add(name='OBS_DIR', datatype='VARCHAR(200)',
                       is_index=True)
        index_cols.add(name='FILENAME', is_index=True, datatype='VARCHAR(200)')
        index_cols.add(name='BLOCK_KIND', is_index=True, datatype='VARCHAR(20)')
        index_cols.add(name='LAST_MODIFIED', datatype='DOUBLE')
        index_cols.add(name='RECIPE', datatype='VARCHAR(200)')
        index_cols.add(name='RUNSTRING', datatype='TEXT')
        index_cols.add(name='INFILES', datatype='TEXT')
        # get header keys
        header_columns = self.FILEINDEX_HEADER_COLS()
        # add header columns to index columns
        index_cols += header_columns
        # add extra columns
        index_cols.add(name='USED', datatype='INT')
        index_cols.add(name='RAWFIX', datatype='INT')
        # manage index groups
        index_cols.index_groups.append(['BLOCK_KIND', 'OBS_DIR', 'USED'])
        index_cols.index_groups.append(['BLOCK_KIND', 'OBS_DIR', 'FILENAME'])
        # return columns and column types
        self.index_cols = index_cols
        return index_cols

    def REJECT_DB_COLUMNS(self) -> DatabaseColumns:
        """
        Define the columns use in the reject database
        :return: list of columns (strings)
        """
        # set function name
        # _ = display_func('LOG_DB_COLUMNS', __NAME__,
        #                  self.class_name)
        # check for pre-existing values
        if self.rejectdb_cols is not None:
            return self.rejectdb_cols
        # set columns (dictionary form for clarity
        rejectdb_cols = DatabaseColumns(name_prefix='rlog.')
        rejectdb_cols.add(name='IDENTIFIER', datatype='VARCHAR(255)',
                          is_index=True,
                          comment='Identifier column')
        rejectdb_cols.add(name='PP', datatype='INT',
                          comment='Whether this file should not be '
                                  'preprocessed')
        rejectdb_cols.add(name='TEL', datatype='INT',
                          comment='Whether this file should be used for '
                                  'telluric')
        rejectdb_cols.add(name='RV', datatype='INT',
                          comment='Whether this file should be used for RV')
        rejectdb_cols.add(name='USED', datatype='INT',
                          comment='Whether flags should be used')
        rejectdb_cols.add(name='DATE_ADDED', datatype='VARCHAR(26)')
        rejectdb_cols.add(name='COMMENT', datatype='TEXT')
        # return columns and ctypes
        self.rejectdb_cols = rejectdb_cols
        return rejectdb_cols

    def LOG_DB_COLUMNS(self) -> DatabaseColumns:
        """
        Define the columns use in the log database
        :return: list of columns (strings)
        """
        # set function name
        # _ = display_func('LOG_DB_COLUMNS', __NAME__,
        #                  self.class_name)
        # check for pre-existing values
        if self.logdb_cols is not None:
            return self.logdb_cols
        # set columns (dictionary form for clarity
        log_columns = DatabaseColumns(name_prefix='rlog.')
        log_columns.add(name='RECIPE', datatype='VARCHAR(200)',
                        comment='Recipe name from recipe log')
        log_columns.add(name='SHORTNAME', datatype='VARCHAR(20)',
                        comment='Recipe shortname from recipe log')
        log_columns.add(name='BLOCK_KIND', is_index=True,
                        datatype='VARCHAR(20)', comment='Recipe block type')
        log_columns.add(name='RECIPE_TYPE', datatype='VARCHAR(80)',
                        comment='Recipe type')
        log_columns.add(name='RECIPE_KIND', datatype='VARCHAR(80)',
                        comment='Recipe kind')
        log_columns.add(name='PROGRAM_NAME', datatype='VARCHAR(80)',
                        comment='Recipe Program Name')
        log_columns.add(name='PID', datatype='VARCHAR(80)', is_index=True,
                        comment='Recipe drs process id number')
        log_columns.add(name='HUMANTIME', datatype='VARCHAR(25)',
                        comment='Recipe process time (human format)')
        log_columns.add(name='UNIXTIME', datatype='DOUBLE', is_index=True,
                        comment='Recipe process time (unix format)')
        log_columns.add(name='GROUPNAME', datatype='VARCHAR(200)',
                        comment='Recipe group name')
        log_columns.add(name='LEVEL', datatype='INT',
                        comment='Recipe level name')
        log_columns.add(name='SUBLEVEL', datatype='INT',
                        comment='Recipe sub-level name')
        log_columns.add(name='LEVELCRIT', datatype='VARCHAR(80)',
                        comment='Recipe level/sub level description')
        log_columns.add(name='INPATH', datatype='TEXT',
                        comment='Recipe inputs path')
        log_columns.add(name='OUTPATH', datatype='TEXT',
                        comment='Recipe outputs path')
        log_columns.add(name='OBS_DIR', datatype='VARCHAR(200)', is_index=True,
                        comment='Recipe observation directory')
        log_columns.add(name='LOGFILE', datatype='TEXT',
                        comment='Recipe log file path')
        log_columns.add(name='PLOTDIR', datatype='TEXT',
                        comment='Recipe plot file path')
        log_columns.add(name='RUNSTRING', datatype='TEXT',
                        comment='Recipe run string')
        log_columns.add(name='ARGS', datatype='TEXT',
                        comment='Recipe argument list')
        log_columns.add(name='KWARGS', datatype='TEXT',
                        comment='Recipe keyword argument list')
        log_columns.add(name='SKWARGS', datatype='TEXT',
                        comment='Recipe special argument list')
        log_columns.add(name='START_TIME', datatype='VARCHAR(25)',
                        comment='Recipe start time YYYY-mm-dd HH:MM:SS.SSS')
        log_columns.add(name='END_TIME', datatype='VARCHAR(25)',
                        comment='Recipe end time YYYY-mm-dd HH:MM:SS.SSS')
        log_columns.add(name='STARTED', datatype='INT',
                        comment='flag recipe started')
        log_columns.add(name='PASSED_ALL_QC', datatype='INT',
                        comment='flag recipe passed all quality control')
        log_columns.add(name='QC_STRING', datatype='TEXT',
                        comment='full quality control string')
        log_columns.add(name='QC_NAMES', datatype='TEXT',
                        comment='full quality control names')
        log_columns.add(name='QC_VALUES', datatype='TEXT',
                        comment='full quality control values')
        log_columns.add(name='QC_LOGIC', datatype='TEXT',
                        comment='full quality control logic')
        log_columns.add(name='QC_PASS', datatype='TEXT',
                        comment='full quality control pass/fail')
        log_columns.add(name='ERRORMSGS', datatype='TEXT',
                        comment='recipe errors')
        log_columns.add(name='ENDED', datatype='INT',
                        comment='flag for recipe ended '
                                '(false at time of writing)')
        log_columns.add(name='FLAGNUM', datatype='INT',
                        comment='binary flag decimal number')
        log_columns.add(name='FLAGSTR', datatype='TEXT',
                        comment='binary flag names (one for each binary flag)')
        log_columns.add(name='USED', datatype='INT',
                        comment='Whether file should be used (always true)')
        log_columns.add(name='RAM_USAGE_START', datatype='DOUBLE',
                        comment='RAM usuage at start of recipe / GB')
        log_columns.add(name='RAM_USAGE_END', datatype='DOUBLE',
                        comment='RAM usuage at end of recipe / GB')
        log_columns.add(name='RAW_TOTAL', datatype='DOUBLE',
                        comment='Total RAM at start')
        log_columns.add(name='SWAP_USAGE_START', datatype='DOUBLE',
                        comment='SWAP usuage at start of recipe / GB')
        log_columns.add(name='SWAP_USAGE_END', datatype='DOUBLE',
                        comment='SWAP usuage at end of recipe / GB')
        log_columns.add(name='SWAP_TOTAL', datatype='DOUBLE',
                        comment='Total SWAP at start')
        log_columns.add(name='CPU_USAGE_START', datatype='DOUBLE',
                        comment='CPU usage at the start  or recipe (percent)')
        log_columns.add(name='CPU_USAGE_END', datatype='DOUBLE',
                        comment='CPU usage at the end  or recipe (percent)')
        log_columns.add(name='CPU_NUM', datatype='INT',
                        comment='Total number of CPUs at start')
        log_columns.add(name='LOG_START', datatype='VARCHAR(25)',
                        comment='log sub-level start time '
                                'YYYY-mm-dd HH:MM:SS.SSS')
        log_columns.add(name='LOG_END', datatype='VARCHAR(25)',
                        comment='Log sub-level end time '
                                'YYYY-mm-dd HH:MM:SS.SSS')

        # return columns and ctypes
        self.logdb_cols = log_columns
        return log_columns

    def ASTROMETRIC_DB_COLUMNS(self) -> DatabaseColumns:
        """
        Define the columns use in the object database
        :return: list of columns (strings)
        """
        # set function name
        # _ = display_func('ASTROMETRIC_DB_COLUMNS', __NAME__,
        #                  self.class_name)
        # check for pre-existing values
        if self.objdb_cols is not None:
            return self.objdb_cols
        # set columns
        obj_columns = DatabaseColumns()
        obj_columns.add(name='OBJNAME', datatype='VARCHAR(80)', is_index=True,
                        is_unique=True)
        obj_columns.add(name='ORIGINAL_NAME', datatype='VARCHAR(80)')
        obj_columns.add(name='ALIASES', datatype='TEXT')
        obj_columns.add(name='RA_DEG', datatype='DOUBLE')
        obj_columns.add(name='RA_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='DEC_DEG', datatype='DOUBLE')
        obj_columns.add(name='DEC_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='EPOCH', datatype='DOUBLE')
        obj_columns.add(name='PMRA', datatype='DOUBLE')
        obj_columns.add(name='PMRA_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='PMDE', datatype='DOUBLE')
        obj_columns.add(name='PMDE_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='PLX', datatype='DOUBLE')
        obj_columns.add(name='PLX_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='RV', datatype='DOUBLE')
        obj_columns.add(name='RV_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='TEFF', datatype='DOUBLE')
        obj_columns.add(name='TEFF_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='SP_TYPE', datatype='VARCHAR(80)')
        obj_columns.add(name='SP_SOURCE', datatype='VARCHAR(80)')
        obj_columns.add(name='NOTES', datatype='TEXT')
        obj_columns.add(name='USED', datatype='INT')
        obj_columns.add(name='DATE_ADDED', datatype='VARCHAR(26)')
        # return columns and ctypes
        self.objdb_cols = obj_columns
        return obj_columns

    def GET_EPOCH(self, params, header):
        """
        Get the EPOCH in JD from a input header file (instrument specific)
        """
        _ = params, header
        # raise implementation error
        self._not_implemented('GET_EPOCH')


    def COMBINE_FILE_SUFFIX(self, basenames: List[str], suffix: str):

        """
        Get a possible suffix from the basename

        :param basenames: list of strings, the base filenames
        :param suffix: str, the original suffix to add to the base filename

        :return: str, the new filename
        """
        _ = basenames, suffix
        # raise implementation error
        self._not_implemented('COMBINE_FILE_SUFFIX')

    # =========================================================================
    # CROSSMATCHING
    # =========================================================================
    # noinspection SqlDialectInspection
    def PM_TAP_DICT(self, params: Any) -> Dict[str, Dict[str, str]]:
        """
        Once we have an id for a proper motion catalogue we can cross-match
        against this catalogue and get back variables. To do this we have
        to set up a TAP query. These are done per proper motion catalogue and
        stored as a dictionary.

        Each entry should have:

        query: SELECT {ra} as ra, {dec} as dec, {pmra} as pmde,
                      {pmde} as pmde, {plx} as {plx}, epoch as {epoch}
               FROM {cat} WHERE {id}={idnum}
        url: TAP url

        :return:
        """
        # storage
        tap_dict = dict()
        # ---------------------------------------------------------------------
        QUERY1 = ('SELECT TOP 5 {id} as sid, {ra} as ra, {dec} as dec, '
                  '{pmra} as pmra, {pmde} as pmde, {plx} as plx, '
                  '{epoch} as epoch FROM {cat} WHERE {id}=\'{idnum}\'')


        # ---------------------------------------------------------------------
        # Gaia DR4 (default/preferred release)
        # ---------------------------------------------------------------------
        qkargs = dict(ra='ra', dec='dec', pmra='pmra', pmde='pmdec',
                      plx='parallax', epoch='ref_epoch',
                      cat=gaia.GAIA_RELEASE_TABLES['dr4'],
                      id='source_id', idnum='{0}')
        params.set('TAP_GAIA_DR4_URL',
                   'https://gea.esac.esa.int/tap-server/tap')
        tap_dict['Gaia DR4 '] = dict()
        tap_dict['Gaia DR4 ']['QUERY'] = QUERY1.format(**qkargs)
        tap_dict['Gaia DR4 ']['URL'] = str(params['TAP_GAIA_DR4_URL'])
        # ---------------------------------------------------------------------
        # Gaia DR3
        # ---------------------------------------------------------------------
        qkargs = dict(ra='ra', dec='dec', pmra='pmra', pmde='pmdec',
                      plx='parallax', epoch='ref_epoch',
                      cat='gaiadr3.gaia_source', id='source_id', idnum='{0}')
        params.set('TAP_GAIA_DR3_URL',
                   'https://gea.esac.esa.int/tap-server/tap')
        tap_dict['Gaia DR3 '] = dict()
        tap_dict['Gaia DR3 ']['QUERY'] = QUERY1.format(**qkargs)
        tap_dict['Gaia DR3 ']['URL'] = str(params['TAP_GAIA_DR3_URL'])
        # ---------------------------------------------------------------------
        # Gaia EDR3
        # ---------------------------------------------------------------------
        qkargs = dict(ra='ra', dec='dec', pmra='pmra', pmde='pmdec',
                      plx='parallax', epoch='ref_epoch',
                      cat='gaiaedr3.gaia_source', id='source_id', idnum='{0}')
        params.set('TAP_GAIA_EDR3_URL',
                   'https://gea.esac.esa.int/tap-server/tap')
        tap_dict['Gaia EDR3 '] = dict()
        tap_dict['Gaia EDR3 ']['QUERY'] = QUERY1.format(**qkargs)
        tap_dict['Gaia EDR3 ']['URL'] = str(params['TAP_GAIA_EDR3_URL'])
        # ---------------------------------------------------------------------
        # Gaia DR2
        # ---------------------------------------------------------------------
        qkargs = dict(ra='ra', dec='dec', pmra='pmra', pmde='pmdec',
                      plx='parallax', epoch='ref_epoch',
                      cat='gaiadr2.gaia_source', id='source_id', idnum='{0}')
        params.set('TAP_GAIA_DR2_URL',
                   'https://gea.esac.esa.int/tap-server/tap')
        tap_dict['Gaia DR2 '] = dict()
        tap_dict['Gaia DR2 ']['QUERY'] = QUERY1.format(**qkargs)
        tap_dict['Gaia DR2 ']['URL'] = str(params['TAP_GAIA_DR2_URL'])
        # ---------------------------------------------------------------------
        # Gaia DR1
        # ---------------------------------------------------------------------
        qkargs = dict(ra='ra', dec='dec', pmra='pmra', pmde='pmdec',
                      plx='parallax', epoch='ref_epoch',
                      cat='gaiadr1.gaia_source', id='source_id', idnum='{0}')
        params.set('TAP_GAIA_DR1_URL',
                   'https://gea.esac.esa.int/tap-server/tap')
        tap_dict['Gaia DR1 '] = dict()
        tap_dict['Gaia DR1 ']['QUERY'] = QUERY1.format(**qkargs)
        tap_dict['Gaia DR1 ']['URL'] = str(params['TAP_GAIA_DR1_URL'])
        # ---------------------------------------------------------------------
        # UCAC 4
        # ---------------------------------------------------------------------
        QUERY2 = ('SELECT TOP 5 {id} as sid, {ra} as ra, {dec} as dec, '
                  '{pmra}*3600*1000 as pmra, {pmde}*3600*1000 as pmde,'
                  '0 as plx, 2000.0 as epoch'
                  ' FROM {cat} WHERE {id}=\'UCAC4-{idnum}\'')
        qkargs = dict(ra='raj2000', dec='dej2000', pmra='pmra', pmde='pmde',
                      cat='ucac4.main', id='ucacid', idnum='{0}')
        params.set('TAP_UCAC4_URL', 'http://dc.zah.uni-heidelberg.de/tap')
        tap_dict['UCAC4 '] = dict()
        tap_dict['UCAC4 ']['QUERY'] = QUERY2.format(**qkargs)
        tap_dict['UCAC4 ']['URL'] = str(params['TAP_UCAC4_URL'])
        # ---------------------------------------------------------------------
        # Hipparcos
        # ---------------------------------------------------------------------
        QUERY3 = ('SELECT TOP 5 {id} as sid, {ra} as ra, {dec} as dec, '
                  '{pmra} as pmra, {pmde} as pmde,'
                  '{plx} as plx, 1991.25 as epoch'
                  ' FROM {cat} WHERE {id}=\'{idnum}\'')
        qkargs = dict(ra='ra', dec='dec', pmra='pm_ra', pmde='pm_de',
                      plx='plx', id='hip', idnum='{0}',
                      cat='public.hipparcos_newreduction')
        params.set('TAP_HIP_URL', 'https://gea.esac.esa.int/tap-server/tap')
        tap_dict['HIP '] = dict()
        tap_dict['HIP ']['QUERY'] = QUERY3.format(**qkargs)
        tap_dict['HIP ']['URL'] = str(params['TAP_HIP_URL'])
        # ---------------------------------------------------------------------
        # return dictionary
        return tap_dict


# =============================================================================
# Functions used by pseudo const
# =============================================================================
def clean_object(rawobjname: str) -> str:
    """
    Clean a 'rawobjname' to allow it to be consistent

    :param rawobjname: str, the raw object name to clean

    :return: str, the cleaned object name
    """
    # if raw object name contains null text - return Null string
    if drs_text.null_text(rawobjname, NULL_TEXT):
        return 'Null'
    # this is weird if this happens - but test for it any way
    if not isinstance(rawobjname, str):
        emsg = 'rawobjname={0} must be a string'
        eargs = [rawobjname]
        raise TypeError(emsg.format(*eargs))
    # strip spaces off raw object
    objectname = rawobjname.strip()
    # replace + and - with "p" and "m"
    objectname = objectname.replace('+', 'p')
    objectname = objectname.replace('-', 'm')
    # now remove bad characters
    for bad_char in BAD_OBJ_CHARS:
        objectname = objectname.replace(bad_char, '_')
    objectname = objectname.upper()
    # deal with multiple underscores in a row
    while '__' in objectname:
        objectname = objectname.replace('__', '_')
    # strip leading / trailing '_'
    objectname = objectname.strip('_')
    # return cleaned object name
    return objectname


def get_sun_altitude(params: Any, header: Any, hdict: Any) -> Tuple[Any, Any]:
    """
    Deal with flagging observations taken in the day and getting the
    twilight and sun altitude keywords

    :param params: ParamDict, parameter dictionary of constants
    :param header: drs_fits.Header or astropy.io.fits.Header, the header to
                   check for objname (if "objname" not set)
    :param hdict: drs_fits.Header the output header dictionary to update with
                  objname (as well as "header" if "objname" not set)

    :return: the updated header/hdict
    """
    # get longitude and latitude from params
    obs_lat = params['OBS_LAT'] * uu.deg
    obs_long = params['OBS_LONG'] * uu.deg
    # get the definitions of civil, nautical and astronomical twilight
    night_def = params['NIGHT_DEFINITION']
    civ_twil_angle = base.CIVIL_TWILIGHT
    nau_twil_angle = base.NAUTICAL_TWILIGHT
    ast_twil_angle = base.ASTRONOMIAL_TWILIGHT
    # get header keys
    kwmidobstime = params['KW_MID_OBS_TIME'][0]
    kw_night_obs, _, kw_night_obs_comment = params['KW_NIGHT_OBS']
    kw_civ_twil, _, kw_civ_twil_comment = params['KW_CIV_TWIL']
    kw_nau_twil, _, kw_nau_twil_comment = params['KW_NAU_TWIL']
    kw_ast_twil, _, kw_ast_twil_comment = params['KW_AST_TWIL']
    kw_sun_elev, _, kw_sun_elev_comment = params['KW_SUN_ELEV']
    # -------------------------------------------------------------------------
    # get the mid exposure time
    mjdmid = header[kwmidobstime]
    # -------------------------------------------------------------------------
    # calculate the location of the observatory
    location = coord.EarthLocation(lon=obs_long, lat=obs_lat)
    # calculate sun time
    sun_time = Time(mjdmid, format='mjd')
    # get the alt-az angle
    alt_az = coord.AltAz(obstime=sun_time, location=location)
    # get the sun's elevation
    sun_elevation = 90 - coord.get_sun(sun_time).transform_to(alt_az).zen.value
    # calculate the twilight angles
    civ_twil = sun_elevation < civ_twil_angle
    nau_twil = sun_elevation < nau_twil_angle
    ast_twil = sun_elevation < ast_twil_angle
    # -------------------------------------------------------------------------
    # decide on flag for an observation to be a night observation
    if night_def == 'CIVIL':
        night_obs = civ_twil
    elif night_def == 'NAUTICAL':
        night_obs = nau_twil
    elif night_def == 'ASTRONOMICAL':
        night_obs = ast_twil
    else:
        night_obs = civ_twil
    # -------------------------------------------------------------------------
    # push values into header and hdict
    # -------------------------------------------------------------------------
    # night observation
    header[kw_night_obs] = (night_obs, kw_night_obs_comment)
    hdict[kw_night_obs] = (night_obs, kw_night_obs_comment)
    # civil twilight
    header[kw_civ_twil] = (civ_twil, kw_civ_twil_comment)
    hdict[kw_civ_twil] = (civ_twil, kw_civ_twil_comment)
    # nautical twilight
    header[kw_nau_twil] = (nau_twil, kw_nau_twil_comment)
    hdict[kw_nau_twil] = (nau_twil, kw_nau_twil_comment)
    # astronomical twilight
    header[kw_ast_twil] = (ast_twil, kw_ast_twil_comment)
    hdict[kw_ast_twil] = (ast_twil, kw_ast_twil_comment)
    # sun elevation
    header[kw_sun_elev] = (sun_elevation, kw_sun_elev_comment)
    header[kw_sun_elev] = (sun_elevation, kw_sun_elev_comment)
    # -------------------------------------------------------------------------
    # return header and hdict
    return header, hdict


# =============================================================================
# End of code
# =============================================================================
