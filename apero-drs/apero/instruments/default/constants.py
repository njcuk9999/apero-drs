"""
Default constants for NO INSTRUMENT

This is the default constants config file

Created on 2019-01-17

@author: cook
"""

# This is the main config file
import numpy as np

from aperocore.base import base
from aperocore.constants import constant_functions
from apero.base import base as apero_base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.instruments.default.constants.py'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Constants class
Const = constant_functions.Const
CDict = constant_functions.ConstantsDict(__NAME__)


# set the title for output yaml files
CDict.title = CDict.yaml_title('APERO[{INSTRUMENT}] constants file',
                               setup_program='apero_setup.py',
                               version=__version__, date=__date__)


# =============================================================================
# DRS DATA SETTINGS
# =============================================================================
cgroup = 'DATA'
CDict.add_group(cgroup, description='DRS DATA SETTINGS')

# Define the data engineering path
CDict.add('DATA_ENGINEERING', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the data engineering path')

# Define the time delta (in years) to add to the KW_IRELDATE key by default
#   for raw files
#   if there is no other way to determine the public release date (can be zero)
CDict.add('AREL_RDELTA', value=None, dtype=float,
          source=__NAME__, group=cgroup,  minimum=0.0, maximum=20.0,
          description='Define the time delta (in years) to add to the '
                      'KW_IRELDATE key by default for raw files if there is '
                      'no other way to determine the public release '
                      'date (can be zero)')

# Define the time delta (in years) to add to the KW_IRELDATE key by default
#   for APERO files
#   if there is no other way to determine the public release date (can be zero)
CDict.add('AREL_ADELTA', value=None, dtype=float,
          source=__NAME__, group=cgroup,  minimum=0.0, maximum=20.0,
          description='Define the time delta (in years) to add to the '
                      'KW_IRELDATE key by default for APERO files if there is '
                      'no other way to determine the public release '
                      'date (can be zero)')

# Define the time delta (in years) to add to the KW_IRELDATE key by default
#   for LBL files
#   if there is no other way to determine the public release date (can be zero)
CDict.add('AREL_LDELTA', value=None, dtype=float,
          source=__NAME__, group=cgroup,  minimum=0.0, maximum=20.0,
          description='Define the time delta (in years) to add to the '
                      'KW_IRELDATE key by default for LBL files if there is '
                      'no other way to determine the public release '
                      'date (can be zero)')


# Define the googlesheet URL for the apero release date lookup
CDict.add('AREL_GSHEET_URL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the googlesheet URL for the apero release date '
                      'lookup')

# Define the googlesheet sheet id for the apero release date lookup
# (there should be one sheet per instrument)
CDict.add('AREL_GSHEET_ID', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the googlesheet sheet id for the apero release '
                      'date lookup (there should be one sheet per instrument)')

# Define the googlesheet sheet column for the apero release date
CDict.add('AREL_GSHEET_ACOL', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the googlesheet sheet column for the '
                      'apero release date')

# Define the googlesheet sheet column for the lbl release date
CDict.add('AREL_GSHEET_LCOL', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the googlesheet sheet column for the '
                      'lbl release date')

# =============================================================================
# ASTROMETRIC DATABASE SETTINGS
# =============================================================================
cgroup = 'ASTROM'
CDict.add_group(cgroup, description='ASTROMETRIC DATABASE SETTINGS')

# Define the SIMBAD TAP URLs for astrometric resolution: main server first,
#   then mirrors. The first responding server is remembered for the
#   session (a restart tries the main server again) and failed queries fall
#   back to the next server
CDict.add('SIMBAD_TAPURLS', value=None, dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define the SIMBAD TAP URLs for astrometric '
                      'resolution: main server first, then mirrors. The '
                      'first responding server is remembered for the '
                      'session (a restart tries the main server again) and '
                      'failed queries fall back to the next server. Used by core.drs_astrometrics and the '
                      'astroquery SIMBAD calls in apero_astrometrics')

# Define the ordered Gaia TAP URLs for astrometric resolution
CDict.add('GAIA_TAPURLS', value=None, dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define the Gaia TAP endpoint URLs in preference order; '
                      'failed, rate-limited, or unavailable endpoints fall '
                      'through to the next mirror')

# Define the primary Gaia TAP URL for astrometric resolution
CDict.add('GAIA_URL',
          value='https://gea.esac.esa.int/tap-server/tap/sync',
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the Gaia TAP endpoint URL for '
                      'astrometric resolution')

# Define the default Gaia catalogue release for astrometric resolution
CDict.add('GAIA_RELEASE', value=None, dtype=str, source=__NAME__, group=cgroup,
          description='Define the default Gaia release for astrometric '
                      'resolution (DR4, DR3, DR2, or DR1)')

# Define the VizieR TAP URL for astrometric resolution
CDict.add('VIZIER_TAPURL',
          value='https://tapvizier.cds.unistra.fr/TAPVizieR/tap/sync',
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the VizieR TAP endpoint URL for '
                      'astrometric resolution')

# =============================================================================
# COMMON IMAGE SETTINGS
# =============================================================================
cgroup = 'IMAGE'
CDict.add_group(cgroup, description='COMMON IMAGE SETTINGS')

# Define the rotation of the pp files in relation to the raw files
#     nrot = 0 -> same as input
#     nrot = 1 -> 90deg counter-clock-wise
#     nrot = 2 -> 180deg
#     nrot = 3 -> 90deg clock-wise
#     nrot = 4 -> flip top-bottom
#     nrot = 5 -> flip top-bottom and rotate 90 deg counter-clock-wise
#     nrot = 6 -> flip top-bottom and rotate 180 deg
#     nrot = 7 -> flip top-bottom and rotate 90 deg clock-wise
#     nrot >=8 -> performs a modulo 8 anyway
CDict.add('RAW_PP_ROT', dtype=int, value=None,
          source=__NAME__, group=cgroup,
          options=[0, 1, 2, 3, 4, 5, 6, 7],
          description='Define the rotation of the pp files in '
                      'relation to the raw files, '
                      '\n\tnrot = 0 -> same as input, '
                      '\n\tnrot = 1 -> 90deg counter-clock-'
                      'wise, '
                      '\n\tnrot = 2 -> 180deg, '
                      '\n\tnrot = 3 -> 90deg clock-wise,  '
                      '\n\tnrot = 4 -> flip top-bottom, '
                      '\n\tnrot = 5 -> flip top-bottom and '
                      'rotate 90 deg counter-clock-wise'
                      '\n\tnrot = 6 -> flip top-bottom and '
                      'rotate 180 deg, '
                      '\n\tnrot = 7 -> flip top-bottom and '
                      'rotate 90 deg clock-wise, '
                      '\n\tnrot >=8 -> performs a modulo '
                      '8 anyway')

# Measured detector gain in all places that use gain
CDict.add('EFFGAIN', dtype=float, value=None, source=__NAME__,
          group=cgroup, minimum=0,
          description='Measured detector gain in all places that use '
                      'gain')

# Define raw image size (mostly just used as a check and in places where we
#   don't have access to this information) in x dim
CDict.add('X_FULL', dtype=int, value=None, source=__NAME__,
          group=cgroup,
          description=('Define raw image size (mostly just used as '
                       'a check and in places where we dont have '
                       'access to this information) in x dim'))

# Define raw image size (mostly just used as a check and in places where we
#   don't have access to this information) in y dim
CDict.add('Y_FULL', dtype=int, value=None, source=__NAME__,
          group=cgroup,
          description=('Define raw image size (mostly just used as '
                       'a check and in places where we dont have '
                       'access to this information) in y dim'))

# Define the fibers
CDict.add('FIBER_TYPES', dtype=list, dtypei=str,
          value=None, source=__NAME__,
          group=cgroup, description='Define the fibers')

# Defines whether to by default combine images that are inputted at the same
# time
CDict.add('COMBINE_INPUT', dtype=bool, value=True,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='Defines whether to by default combine'
                      ' images that are inputted at the '
                      'same time')

# Defines whether to, by default, flip images that are inputted
CDict.add('FLIP_INPUT', dtype=bool, value=True,
          source=__NAME__, group=cgroup,
          description=('Defines whether to, by default, '
                       'flip images that are inputted'))

# Defines how to flip the image
CDict.add('FLIP_METHOD', dtype=str, value=None,
          options=['None', 'x', 'y', 'both'],
          source=__NAME__, group=cgroup,
          description=('Defines default method to '
                       'flip images that are inputted'))

# Defines whether to, by default, resize images that are inputted
CDict.add('RESIZE_IMAGE', dtype=bool, value=True,
          source=__NAME__, group=cgroup,
          description=('Defines whether to, by default, '
                       'resize images that are inputted'))

# Defines the resized image
CDict.add('X_LOW', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup,
          description='Defines the resized image')
CDict.add('X_HIGH', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='')
CDict.add('Y_LOW', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='')
CDict.add('Y_HIGH', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='')

# Define the pixel size in km/s / pix
#    also used for the median sampling size in tellu correction
CDict.add('PIXEL_SIZE', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define the pixel size in km/s / pix '
                       'also used for the median sampling '
                       'size in tellu correction'))

# Define whether we apply an upper bound when calibrating pp images
# This sets values above saturate / frmtime
CDict.add('APPLY_UPPER_BOUND', value=True, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('Define whether we apply an upper bound when '
                       'calibrating pp images. This sets values above '
                       'saturate / frmtime'))

# Define whether we apply a lower bound when calibrating pp images
# This sets values below  -10 * (sigdet * gain) / frmtime to nans
CDict.add('APPLY_LOWER_BOUND', value=True, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('Define whether we apply a lower bound when '
                       'calibrating pp images. This sets values below '
                       '-10 * (sigdet * gain) / frmtime to nans'))

# Define mean line width expressed in pix
CDict.add('FWHM_PIXEL_LSF', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define mean line width expressed in pix')

# Define the point at which the detector saturates
CDict.add('SATURATION', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define the point at which the detector '
                      'saturates')

# Define the frame time for an image
CDict.add('FRAME_TIME', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define the frame time for an image')

# Define all polar rhomb positions
CDict.add('POLAR_RHOMB_POS', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define all polar rhomb positions')


# =========================================================================
# GENERAL REFERENCE FILE SETTINGS
# =========================================================================
cgroup = 'REF'
CDict.add_group(cgroup, description='REF: GENERAL REF FILE SETTINGS')

# Define the time column (in the database) to use for filtering reference
# files by (start date and end date format must match this)
CDict.add('FIND_TIMECOL', value=None, dtype=str, active=False, user=True,
          source=__NAME__, group=cgroup,
          description='Define the time column (in the database) to use for '
                      'filtering reference files by (start date and end date '
                      'format must match this)')

# Define the start date for reference calibrations (date format must match
# that in REF.FIND_TIMECOL). This is used as the first date allowed for
# reference files (i.e. any file before this date will be ignored)
CDict.add('FIND_STARTDATE', value=None, dtype=str, active=True,
          user=True, source=__NAME__, group=cgroup,
          description='Define the start date for reference calibrations '
                      '(date format must match that in REF.FIND_TIMECOL). '
                      'This is used as the first date allowed for reference '
                      'files (i.e. any file before this date will be ignored)')

# Define the end date for reference calibrations (date format must match that in
# REF_FIND_TIME_COL). This is used as the last date allowed for reference files
# (i.e. any file after this date will be ignored)
CDict.add('FIND_ENDDATE', value=None, dtype=str, active=True,
          user=True, source=__NAME__, group=cgroup,
          description='Define the end date for reference calibrations '
                      '(date format must match that in REF.FIND_TIMECOL). '
                      'This is used as the last date allowed for reference '
                      'files (i.e. any file after this date will be ignored)')

# =========================================================================
# HEADER SETTINGS
# =========================================================================
cgroup = 'HEADER'
CDict.add_group(cgroup, description='DRS.HEADER: HEADER SETTINGS')

# post process do not check these duplicate keys
CDict.add('NON_CHECK_DUPLICATE_KEYS',
          value=['SIMPLE', 'EXTEND', 'NEXTEND'],
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='post process do not check these '
                      'duplicate keys')

# Post process primary extension should not have these keys
CDict.add('FORBIDDEN_OUT_KEYS',
          value=['BITPIX', 'NAXIS', 'NAXIS1', 'NAXIS2',
                 'XTENSION'],
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Post process primary extension should '
                      'not have these keys')

# Defines the keys in a HEADER file not to copy when copying over all
# HEADER keys to a new fits file
CDict.add('FORBIDDEN_COPY_KEYS',
          value=['SIMPLE', 'BITPIX', 'NAXIS', 'NAXIS1',
                 'NAXIS2', 'EXTEND', 'COMMENT', 'CRVAL1',
                 'CRPIX1', 'CDELT1', 'CRVAL2', 'CRPIX2',
                 'CDELT2', 'BSCALE', 'BZERO', 'PHOT_IM',
                 'FRAC_OBJ', 'FRAC_SKY', 'FRAC_BB',
                 'NEXTEND'],
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Defines the keys in a HEADER file not '
                      'to copy when copying over all HEADER '
                      'keys to a new fits file')

# Define the QC keys prefixes that should not be copied (i.e. they are
# just for the input file not the output file)
CDict.add('FORBIDDEN_HEADER_PREFIXES',
          value=['QCC', 'INF1', 'INF2', 'INF3', 'INP1'],
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define the QC keys prefixes '
                      'that should not be copied '
                      '(i.e. they are just for the '
                      'input file not the output file)')

# Define a list of keys that should not be copied from headers to new headers
CDict.add('FORBIDDEN_DRS_KEY',
          value=['WAVELOC', 'REFRFILE', 'DRSPID', 'VERSION',
                 'DRSOUTID'],
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define a list of keys that should not '
                      'be copied from headers to new headers')

# =============================================================================
# CALIBRATION: GENERAL SETTINGS
# =============================================================================
cgroup = 'CAL.GEN'
CDict.add_group(cgroup, description='CALIBRATION.GENERAL: '
                                    'CALIBRATION: GENERAL SETTINGS')

# Define the maximum number of files that can be used in a group
CDict.add('GROUP_FILE_LIMIT', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=1,
          description='Define the maximum number of files that '
                      'can be used in a group')

# Define the maximum time (in days) that a calibration can be separated from
#   an observation in order to use it
CDict.add('MAX_DTIME', value=None, dtype=float,
          source=__NAME__, group=cgroup, minimum=1.0,
          description='Define the maximum time (in days) that a '
                      'calibration can be separated from an '
                      'observation in order to use it')

# Define whether we check the calibration and observation separation
CDict.add('DTIME_CHECK', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='Define whether we check the '
                      'calibration and observation '
                      'separation')

# define whether the user wants to bin the calibration times to a specific
#   day fraction (i.e. midnight, midday) using CALIB_DB_DAYFRAC
CDict.add('BIN_IN_TIME', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('define whether the user wants to '
                       'bin the calibration times to a '
                       'specific day fraction (i.e. midnight,'
                       ' midday) using CALIB_DB_DAYFRAC'))

# Define the the fraction of the day to bin to (0 = midnight  before
#     observation, 0.5 = noon, and 1.0 = midnight after
CDict.add('DAYFRAC', value=None, dtype=float,
          source=__NAME__, group=cgroup, minimum=0.0,
          maximum=1.0,
          description=('Define the the fraction of the day to '
                       '(0 = midnight  before observation, '
                       ' 0.5 = noon, and 1.0 = midnight after'))

# Define the threshold under which a file should not be combined
#  (metric is compared to the median of all files 1 = perfect, 0 = noise)
CDict.add('CMETRIC1_THRES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0, maximum=1,
          description=('Define the threshold under '
                       'which a file should not be '
                       'combined (metric is compared '
                       'to the median of all files 1 '
                       '= perfect, 0 = noise)'))

# Define the DPRTYPES allowed for the combine metric 1 comparison
CDict.add('CMETRIC1_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define the DPRTYPES allowed for '
                       'the combine metric 1 comparison'))

# Assuming that the FPs peaks cover a certain fraction of the frame
# (5% in SPIRou+NIRPS, 1% in ILocater), we check that the 1-FP_coverage is
# far higher (defined as N times the readout noise in reference pixels;
# variable name X) than the median of frame.
CDict.add('CHECKFP_PERCENTILE', value=None,
          dtype=int, minimum=0, source=__NAME__,
          group=cgroup,
          description='Assuming that the FPs peaks cover a certain fraction '
                      'of the frame (5% in SPIRou+NIRPS, 1% in ILocater), '
                      'we check that the 1-FP_coverage is far higher '
                      '(defined as N times the readout noise in reference '
                      'pixels; variable name X) than the median of frame.',
          long_description=('Percentile of the central region of an FP image '
                            'taken as its peak flux by the FP check (shape '
                            'and wavelength recipes). With FP peaks covering '
                            'a few percent of the frame, a high percentile '
                            '(e.g. 95) lands on the FP lines.'))

# define the check FP threshold qc parameter
CDict.add('CHECK_FP_THRES', value=None,
          dtype=float, minimum=0.0, source=__NAME__,
          group=cgroup,
          description='Minimum FP peak flux over the reference-pixel noise '
                      'for an FP file to be used',
          long_description=('The FP check divides the '
                            'CAL.GEN.CHECKFP_PERCENTILE percentile of the '
                            'central region of each FP image by the median '
                            'absolute deviation of the top PP.NUM_REF_TOP '
                            'reference rows (the read noise). Files below '
                            'this ratio are skipped with a warning; the '
                            'recipe stops if no FP file is left. Used by '
                            'apero_shape and the wavelength recipes.'))

# define the check FP center image size [px]
CDict.add('CHECK_FP_CENT_SIZE', value=None,
          dtype=int, minimum=0, source=__NAME__,
          group=cgroup,
          description='Half-size [px] of the central region used by the FP '
                      'check',
          long_description=('The FP check measures the FP flux in a box of '
                            '+/- this many pixels around the image centre '
                            '(see CAL.GEN.CHECK_FP_THRES).'))

# Define whether to force wave solution from calibration database (instead of
#  using header wave solution if available)
CDict.add('FORCE_WAVESOL', value=None, dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='Define whether to force wave solution from '
                      'calibration database (instead of using header wave '
                      'solution if available)')

# =============================================================================
# CALIBRATION: FIBER SETTINGS
# =============================================================================
cgroup = 'CAL.FIBER'
CDict.add_group(cgroup, description='CAL.FIBER: CALIBRATION FIBER SETTINGS')

# Number of orders to skip at start of image
CDict.add('FIRST_ORDER_JUMP', value=None, dtype=dict, dtypei=int,
          source=__NAME__, group=cgroup,
          description='Number of orders to skip at start of image')

# Maximum number of order to use
CDict.add('MAX_NUM_ORDERS', value=None,
          dtype=dict, dtypei=int, source=__NAME__, group=cgroup,
          description='Maximum number of order to use')

# Number of fibers
CDict.add('SET_NUM_FIBERS', value=None,
          dtype=dict, dtypei=int, source=__NAME__,
          group=cgroup, description='Number of fibers')

# Get the science and reference fiber to use in the CCF process
CDict.add('CCF', value=None, dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Get the science and reference fiber to use in '
                      'the CCF process')

# List the individual fiber names
CDict.add('INDIVIDUAL', value=None, dtype=list,
          dtypei=str, source=__NAME__, group=cgroup,
          description='List the individual fiber names')

# List the sky fibers to use for the science channel and the calib channel
CDict.add('SKYFIBERS', value=None, dtype=list,
          source=__NAME__, group=cgroup,
          description='List the sky fibers to use for the science '
                      'channel and the calib channel')

# =============================================================================
# PRE-PROCESSING SETTINGS
# =============================================================================
cgroup = 'PP'
CDict.add_group(cgroup, description='PP: PRE-PROCESSING SETTINGS')

# Define object (science or telluric)
CDict.add('OBJ_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define object (science or telluric)',
          long_description=('DPRTYPEs that are science or telluric '
                            'observations. apero_preprocess resolves the '
                            'target (object name, Gaia ID, astrometry) only '
                            'for raw files whose DPRTYPE is in this list, '
                            'and the rejection check of the raw directory '
                            'uses it to find science files. Calibration '
                            'DPRTYPEs must not be listed here.'))

# Defines the box size surrounding hot pixels to use
CDict.add('HOTPIX_BOXSIZE', value=None, dtype=int,
          minimum=1, source=__NAME__, group=cgroup,
          description=('Defines the box size surrounding '
                       'hot pixels to use'),
          long_description=('Box size in pixels of the median filter used by '
                            'apero_pphotpix to find hot pixels. A hot pixel '
                            'is a pixel far above the median of this box '
                            'while the box itself is well behaved. Only used '
                            'when the hot pixel list (PP.HOTPIX_FILE) is '
                            'made; it does not change apero_preprocess '
                            'itself.'))

# Defines the size around badpixels that is considered part of the bad pixel
CDict.add('CORRUPT_MED_SIZE', value=None, dtype=int,
          minimum=1, source=__NAME__, group=cgroup,
          description=('Defines the size around badpixels '
                       'that is considered part of the '
                       'bad pixel'),
          long_description=('Half-width in pixels of the box cut around each '
                            'known hot pixel in the corruption check of '
                            'apero_preprocess. The boxes (2 x size + 1 '
                            'pixels wide) are stacked and median combined: a '
                            'sharp peak at the centre (the hot pixels in '
                            'place) gives a high PP.CORRUPT_SNR_HOTPIX and '
                            'also measures any detector shift (dx, dy). Hot '
                            'pixels closer than this to the edge are not '
                            'used.'))

# Define the fraction of the required exposure time that is required for a
#   valid observation
CDict.add('BAD_EXPTIME_FRACTION', value=None,
          dtype=float, minimum=0, source=__NAME__,
          group=cgroup,
          description=('Define the fraction of the '
                       'required exposure time that '
                       'is required for a valid '
                       'observation'),
          long_description=('Quality control of apero_preprocess: the '
                            'exposure time (KW_EXPTIME) must be at least '
                            'this fraction of the requested exposure time '
                            '(KW_EXPREQ). Files with a shorter exposure '
                            '(e.g. aborted exposures) fail quality control '
                            'and are not used further.'))

# Defines the threshold in sigma that selects hot pixels
CDict.add('CORRUPT_HOT_THRES', value=None, dtype=int,
          minimum=0, source=__NAME__, group=cgroup,
          description=('Defines the threshold in sigma that '
                       'selects hot pixels'),
          long_description=('Threshold in sigma above the local median for a '
                            'pixel to be listed as hot by apero_pphotpix '
                            '(with PP.HOTPIX_BOXSIZE). Higher values keep '
                            'fewer, brighter hot pixels in PP.HOTPIX_FILE.'))

# Define the total number of amplifiers
CDict.add('TOTAL_AMP_NUM', value=None, dtype=int,
          minimum=0, source=__NAME__, group=cgroup,
          description='Define the total number of amplifiers',
          long_description=('Total number of readout amplifiers (output '
                            'channels) across the detector. The image is '
                            'split into this many equal-width strips along '
                            'the readout direction for the per-amplifier '
                            'corrections of apero_preprocess (reference '
                            'pixel, cosmic and dark amplifier corrections) '
                            'and for the amplifier dark model of the '
                            'detector static stage. The detector width must '
                            'divide exactly by it.'))

# Define the number of dark amplifiers
CDict.add('NUM_DARK_AMP', value=None, dtype=int,
          minimum=0, source=__NAME__, group=cgroup,
          description='Define the number of dark amplifiers',
          long_description=('Number of amplifiers at the start of the image '
                            '(lowest x) that receive no light (dark '
                            'amplifiers). apero_preprocess uses them to '
                            'build the common amplifier pattern (median '
                            'filter of the dark amplifiers), and the '
                            'corruption check uses this region for its RMS '
                            'tests. 0 if every amplifier is illuminated.'))

# Define the number of bins used in the dark median process
CDict.add('DARK_MED_BINNUM', value=None, dtype=int,
          minimum=0, source=__NAME__, group=cgroup,
          description=('Define the number of bins used in the '
                       'dark median process - [apero_preprocess]'),
          long_description=('Number of bins along y used to make the '
                            'low-frequency model of the dark amplifiers '
                            '(median-binned image, then smoothed back to '
                            'full size) before their common pattern is '
                            'measured in apero_preprocess. More bins follow '
                            'faster changes but are noisier.'))

#   Defines the pp hot pixel file (located in the data folder)
CDict.add('HOTPIX_FILE', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Defines the pp hot pixel file (located in '
                      'the data folder)',
          long_description=('File name of the hot pixel list (csv x/y '
                            'positions) in the engineering assets directory '
                            '(DATA.DATA_ENGINEERING). apero_preprocess reads '
                            'it for the corruption check and detector shift; '
                            'it is made by apero_pphotpix (the detector '
                            'static stage).'))

#   Defines the pp hot pixel file type
CDict.add('HOTPIX_FILE_FMT', value='csv', dtype=str, source=__NAME__,
          group=cgroup, options=['fits', 'csv'],
          description='Defines the pp hot pixel file type (fits or csv)',
          long_description=('Table format of PP.HOTPIX_FILE as understood by '
                            'astropy.table (e.g. csv or fits).'))

#   Defines the pp amplifier bias model (located in the data folder)
CDict.add('AMP_ERROR_MODEL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Defines the pp amplifier bias model '
                      '(located in the data folder)',
          long_description=('File name of the amplifier bias model in the '
                            'engineering assets directory '
                            '(DATA.DATA_ENGINEERING), made by the detector '
                            'static stage. apero_preprocess subtracts it to '
                            'remove the amplifier-dependent bias pattern.'))

# Define the number of un-illuminated reference pixels at top of image
CDict.add('NUM_REF_TOP', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Define the number of un-illuminated '
                       'reference pixels at top of image'),
          long_description=('Number of non-illuminated reference rows at the '
                            'top of the image. apero_preprocess uses them '
                            '(with PP.NUM_REF_BOTTOM) to remove the '
                            'per-amplifier offset and as the variance '
                            'reference in the cosmic-ray masking; they are '
                            'not masked as cosmics. The FP check of the '
                            'calibration recipes ignores these rows.'))

# Define the number of un-illuminated reference pixels at bottom of image
CDict.add('NUM_REF_BOTTOM', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Define the number of un-illuminated '
                       'reference pixels at bottom of image'),
          long_description=('Number of non-illuminated reference rows at the '
                            'bottom of the image. Used with PP.NUM_REF_TOP '
                            'for the per-amplifier offset correction and the '
                            'cosmic-ray variance reference in '
                            'apero_preprocess.'))

# Define the number of un-illuminated reference pixels at left of image
CDict.add('NUM_REF_LEFT', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Define the number of un-illuminated '
                       'reference pixels at left of image'),
          long_description=('Number of non-illuminated reference columns at '
                            'the left of the image. apero_preprocess '
                            'median-combines them (with PP.NUM_REF_RIGHT), '
                            'median filters this profile and subtracts it '
                            'from every column to remove correlated (1/f) '
                            'readout noise along the readout direction.'))

# Define the number of un-illuminated reference pixels at right of image
CDict.add('NUM_REF_RIGHT', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Define the number of un-illuminated '
                       'reference pixels at right of image'),
          long_description=('Number of non-illuminated reference columns at '
                            'the right of the image, used with '
                            'PP.NUM_REF_LEFT for the correlated noise '
                            'correction of apero_preprocess.'))

# Define the percentile value for the rms normalisation (0-100)
CDict.add('RMS_PERCENTILE', value=None, dtype=int,
          minimum=0, maximum=100, source=__NAME__, group=cgroup,
          description=('Define the percentile value for the '
                       'rms normalisation (0-100)'),
          long_description=('Percentile (0-100) of the image used to '
                            'normalise the four RMS values of the corruption '
                            'check of apero_preprocess (row/column noise of '
                            'the dark amplifiers). The normalised RMS values '
                            'are compared with PP.CORRUPT_RMS_THRES.'))

# Define the lowest rms value of the rms percentile allowed if the value of
#   the pp_rms_percentile-th is lower than this this value is used
CDict.add('LOWEST_RMS_PERCENTILE', value=None,
          dtype=float, minimum=0.0, source=__NAME__,
          group=cgroup,
          description=('Define the lowest rms value of '
                       'the rms percentile allowed if '
                       'the value of the '
                       'pp_rms_percentile-th is lower '
                       'than this this value is used'),
          long_description=('Lower limit of the normalisation value of the '
                            'corruption check: when the PP.RMS_PERCENTILE '
                            'percentile of the image is below this (a dark '
                            'or nearly empty image), this value is used '
                            'instead so the RMS values are not inflated by a '
                            'tiny normaliser.'))

# Defines the snr hotpix threshold to define a corrupt file
CDict.add('CORRUPT_SNR_HOTPIX', value=None, dtype=float,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('Defines the snr hotpix threshold '
                       'to define a corrupt file'),
          long_description=('Quality control of apero_preprocess: minimum '
                            'signal-to-noise of the stacked hot pixels (see '
                            'PP.CORRUPT_MED_SIZE). A corrupt or wrongly read '
                            'file loses the hot pixel peak and fails. Lower '
                            'this if valid files fail; the value is logged '
                            'for each file.'))

# Defines the RMS threshold to also catch corrupt files
CDict.add('CORRUPT_RMS_THRES', value=None, dtype=float,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('Defines the RMS threshold to also '
                       'catch corrupt files'),
          long_description=('Quality control of apero_preprocess: maximum '
                            'normalised RMS of the dark amplifier region '
                            '(see PP.RMS_PERCENTILE). Files with stronger '
                            'row or column noise than this are flagged as '
                            'corrupt. The threshold is drawn on the PP '
                            'quality control plot.'))

# super-pessimistic noise estimate. Includes uncorrected common noise
CDict.add('COSMIC_NOISE_EST', value=None,
          dtype=float, minimum=0.0, source=__NAME__,
          group=cgroup,
          description=('super-pessimistic noise '
                       'estimate. Includes uncorrected '
                       'common noise'),
          long_description=('Pessimistic read noise estimate (ADU) added to '
                            'the expected signal in the cosmic-ray masking '
                            'of apero_preprocess. The measured slope '
                            'variance is compared with signal + noise '
                            'squared; a larger value makes the test less '
                            'sensitive at low flux.'))

# define the cuts in sigma where we should look for cosmics (variance)
CDict.add('COSMIC_VARCUT1', value=None, dtype=float,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('define the cuts in sigma where we '
                       'should look for cosmics (variance)'),
          long_description=('Cosmic-ray masking on the slope variance '
                            '(apero_preprocess): pixels whose normalised '
                            'variance excess is above this value seed the '
                            'mask. The mask then grows into neighbouring '
                            'pixels above PP.COSMIC_VARCUT2. Lower values '
                            'mask more pixels.'))

# define the cuts in sigma where we should look for cosmics (variance)
CDict.add('COSMIC_VARCUT2', value=None, dtype=float,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('define the cuts in sigma where we '
                       'should look for cosmics (variance)'),
          long_description=('Second (lower) threshold of the slope variance '
                            'cosmic-ray mask: pixels above it are masked '
                            'only when they touch a pixel above '
                            'PP.COSMIC_VARCUT1, so the whole cosmic-ray '
                            'track is removed.'))

# define the cuts in sigma where we should look for cosmics (intercept)
CDict.add('COSMIC_INTCUT1', value=None, dtype=float,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('define the cuts in sigma where we '
                       'should look for cosmics (intercept)'),
          long_description=('Cosmic-ray masking on the ramp intercept '
                            '(apero_preprocess): pixels whose squared, '
                            'normalised intercept deviation is above this '
                            'value seed the mask; it then grows into '
                            'neighbours above PP.COSMIC_INTCUT2. This '
                            'catches hits in the first reads. Reference '
                            'pixels are never masked.'))

# define the cuts in sigma where we should look for cosmics (intercept)
CDict.add('COSMIC_INTCUT2', value=None, dtype=float,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('define the cuts in sigma where we '
                       'should look for cosmics (intercept)'),
          long_description=('Second (lower) threshold of the intercept '
                            'cosmic-ray mask: pixels above it are masked '
                            'only when they touch a pixel above '
                            'PP.COSMIC_INTCUT1.'))

# random box size [in pixels] to speed-up low-frequency band computation
CDict.add('COSMIC_BOXSIZE', value=None, dtype=int,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('random box size [in pixels] to '
                       'speed-up low-frequency band '
                       'computation'),
          long_description=('Box size in pixels of the regions whose median '
                            'intercept is removed before the intercept '
                            'cosmic-ray test, so that large-scale intercept '
                            'structure is not taken for cosmic rays.'))

# Define whether to skip preprocessed files that have already be processed
CDict.add('SKIP_DONE', value=None, dtype=bool,
          source=__NAME__, user=True, active=False, group=cgroup,
          description='Define whether to skip preprocessed files '
                      'that have already be processed',
          long_description=('If True, apero_preprocess skips raw files whose '
                            'preprocessed (_pp) file already exists. Leave '
                            'False to always make the file again (the '
                            'onboarding runs choose which files to run).'))

# Define dark dprtypes for threshold quality control check (PP_DARK_THRES)
CDict.add('DARK_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, active=False, group=cgroup,
          description='Define dark dprtypes for threshold '
                      'quality control check (PP_DARK_THRES)',
          long_description=('DPRTYPEs that should be dark exposures. '
                            'apero_preprocess checks that the 90th '
                            'percentile of these images is below '
                            'PP.DARK_THRES; brighter images (e.g. light '
                            'leaks, wrong DPRTYPE) fail quality control.'))

# Define the threshold for a suitable dark dprtypes (above this will not be
#    processed)
CDict.add('DARK_THRES', value=None, dtype=float,
          source=__NAME__, active=False, group=cgroup,
          description='Define the threshold for a suitable dark '
                      'dprtypes (above this will not be processed)',
          long_description=('Maximum 90th percentile of the image of a file '
                            'listed in PP.DARK_DPRTYPES for it to pass the '
                            'dark quality control of apero_preprocess.'))

# Define allowed preprocess reference file types (PP DPRTYPE)
CDict.add('ALLOWED_PPM_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define allowed preprocess reference '
                      'filetypes (PP DPRTYPE)',
          long_description=('DPRTYPEs that apero_pp_ref accepts to build the '
                            'preprocessing reference mask (instruments that '
                            'use one).'))

# Define the allowed number of sigma for preprocessing reference mask
CDict.add('PPM_MASK_NSIG', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define allowed preprocess reference mask '
                      'number of sigma',
          long_description=('Number of sigma used to build the preprocessing '
                            'reference mask in apero_pp_ref; the value is '
                            'written to the header (KW_PP_REF_NSIG).'))

# Define the amplitude of the flux-dependent along-readout-axis derivative
#     component
CDict.add('CX_AMP_FLUX', value=None,
          dtype=float, minimum=0.0, source=__NAME__,
          group=cgroup,
          description='Define the amplitude of the '
                      'flux-dependent along-readout-axis '
                      'derivative component',
          long_description=('Capacitive coupling correction of '
                            'apero_preprocess: amplitude of the term '
                            'proportional to the flux. Together with '
                            'PP.CX_AMP_DFLUX and PP.CX_AMP_D2FLUX it builds '
                            'the "butterfly" map of signal leaking between '
                            'neighbouring pixels along the readout axis, '
                            'which is subtracted (not for DPRTYPEs in '
                            'PP.NOSCI_CAPC_DPRTYPES).'))

# Define amplitude of the flux-dependent along-readout-axis 1st derivative
#     component
CDict.add('CX_AMP_DFLUX', value=None,
          dtype=float, minimum=0.0, source=__NAME__,
          group=cgroup,
          description='Define amplitude of the '
                      'flux-dependent along-readout-axis '
                      '2nd derivative component',
          long_description=('Capacitive coupling correction: amplitude of '
                            'the term proportional to the first derivative '
                            'of the flux along the readout axis (see '
                            'PP.CX_AMP_FLUX).'))

# Define amplitude of the flux-dependent along-readout-axis 2nd derivative
#     component
CDict.add('CX_AMP_D2FLUX', value=None,
          dtype=float, minimum=0.0, source=__NAME__,
          group=cgroup,
          description='Define amplitude of the '
                      'flux-dependent along-readout-axis '
                      '2nd derivative component',
          long_description=('Capacitive coupling correction: amplitude of '
                            'the term proportional to the second derivative '
                            'of the flux along the readout axis (see '
                            'PP.CX_AMP_FLUX).'))

# Define the partial APERO DPRTYPES which we should not do the science
#    capacitive coupling
CDict.add('NOSCI_CAPC_DPRTYPES', value=None,
          dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the partial APERO DPRTYPES '
                      'which we should not do the '
                      'science capacitive coupling',
          long_description=('Parts of DPRTYPE names for which '
                            'apero_preprocess does not apply the '
                            'flux-dependent capacitive coupling correction '
                            '(e.g. HCONE, HCTWO: any DPRTYPE containing one '
                            'of these strings). Use it for very bright, '
                            'line-dominated exposures where the model does '
                            'not hold.'))

# Define the default file type for pp_ref (used as --filtetype argument)
CDict.add('REF_FILETYPE', value=None, dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define the default file type for pp_ref '
                      '(used as --filetype argument). Must be a list '
                      'even if only one file type is given.',
          long_description=('Default --filetype of apero_pp_ref (the '
                            'DPRTYPEs combined into the preprocessing '
                            'reference). Must be a list even for one file '
                            'type.'))

# =============================================================================
# CALIBRATION: DARK SETTINGS
# =============================================================================
cgroup = 'CAL.DARK'
CDict.add_group(cgroup, description='CALIBRATION.DARK: '
                                    'CALIBRATION: DARK SETTINGS')

# Min dark exposure time
CDict.add('QC_DARK_TIME', value=None, dtype=float, minimum=0.0,
          source=__NAME__, group=cgroup,
          description='Min dark exposure time',
          long_description=('Minimum exposure time (s) of a dark for '
                            'apero_dark. A shorter dark stops the recipe '
                            'with an error, because its dark current cannot '
                            'be measured reliably.'))

# Max dark median level [ADU/s]
CDict.add('QC_MAX_DARKLEVEL', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Max dark median level [ADU/s]',
          long_description=('Quality control of apero_dark: maximum median '
                            'dark current (ADU/s) of the whole image. A '
                            'higher median (light leak, warm detector) fails '
                            'quality control and the dark is not added to '
                            'the calibration database.'))

# Max fraction of dark pixels (percent)
CDict.add('QC_MAX_DARK', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='Max fraction of dark pixels (percent)',
          long_description=('Quality control of apero_dark: maximum '
                            'percentage of pixels brighter than '
                            'CAL.DARK.CUTLIMIT. Raise it if a valid detector '
                            'has more hot pixels.'))

# Max fraction of dead pixels
CDict.add('QC_MAX_DEAD', value=None, dtype=float, source=__NAME__,
          group=cgroup, description='Max fraction of dead pixels',
          long_description=('Quality control of apero_dark: maximum '
                            'percentage of pixels that are either non-finite '
                            '(dead) or brighter than CAL.DARK.CUTLIMIT.'))

# Defines the resized blue image
CDict.add('X_BLUE_LOW', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup,
          description='Defines the resized blue image',
          long_description=('Start column (x) of the "blue" region of the '
                            'image used by apero_dark to measure dark '
                            'statistics (median, percentiles, histogram) '
                            'separately from the red region; also drawn on '
                            'the dark plot. The blue and red regions are '
                            'rectangles X_*_LOW:X_*_HIGH, Y_*_LOW:Y_*_HIGH '
                            'on the preprocessed image.'))
CDict.add('X_BLUE_HIGH', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='',
          long_description=('End column (x) of the blue dark statistics '
                            'region (see CAL.DARK.X_BLUE_LOW).'))
CDict.add('Y_BLUE_LOW', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='',
          long_description=('Start row (y) of the blue dark statistics '
                            'region (see CAL.DARK.X_BLUE_LOW).'))
CDict.add('Y_BLUE_HIGH', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='',
          long_description=('End row (y) of the blue dark statistics region '
                            '(see CAL.DARK.X_BLUE_LOW).'))

# Defines the resized red image
CDict.add('X_RED_LOW', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup,
          description='Defines the resized red image',
          long_description=('Start column (x) of the "red" region of the '
                            'image used by apero_dark to measure dark '
                            'statistics separately from the blue region (see '
                            'CAL.DARK.X_BLUE_LOW).'))
CDict.add('X_RED_HIGH', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='',
          long_description=('End column (x) of the red dark statistics '
                            'region.'))
CDict.add('Y_RED_LOW', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='',
          long_description=('Start row (y) of the red dark statistics '
                            'region.'))
CDict.add('Y_RED_HIGH', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, description='',
          long_description='End row (y) of the red dark statistics region.')

# Define a bad pixel cut limit (in ADU/s)
CDict.add('CUTLIMIT', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='Define a bad pixel cut limit (in ADU/s)',
          long_description=('Dark current (ADU/s) above which a pixel counts '
                            'as a bad (hot) dark pixel. Used for the '
                            'CAL.DARK.QC_MAX_DARK and CAL.DARK.QC_MAX_DEAD '
                            'quality control of apero_dark.'))

# Defines the lower and upper percentiles when measuring the dark
CDict.add('QMIN', value=None, dtype=int, source=__NAME__,
          minimum=0, maximum=100, group=cgroup,
          description=('Defines the lower and upper percentiles when '
                       'measuring the dark'),
          long_description=('Lower percentile (0-100) of the dark image '
                            'logged by apero_dark (with CAL.DARK.QMAX) for '
                            'the full image and the blue and red regions. '
                            'Only reported, not used in quality control.'))
CDict.add('QMAX', value=None, dtype=int, source=__NAME__,
          minimum=0, maximum=100, group=cgroup, description='',
          long_description=('Upper percentile (0-100) of the dark image '
                            'logged by apero_dark (see CAL.DARK.QMIN).'))

# The number of bins in dark histogram
CDict.add('HISTO_BINS', value=None, dtype=int, source=__NAME__,
          minimum=1, group=cgroup,
          description='The number of bins in dark histogram',
          long_description=('Number of bins of the dark current histogram '
                            'drawn by apero_dark.'))

# The range of the histogram in ADU/s
CDict.add('HISTO_RANGE_LOW', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='The minimum of the histogram in ADU/s',
          long_description=('Lower edge (ADU/s) of the dark current '
                            'histogram drawn by apero_dark.'))
CDict.add('HISTO_RANGE_HIGH', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='The maximum of the histogram in ADU/s',
          long_description=('Upper edge (ADU/s) of the dark current '
                            'histogram drawn by apero_dark.'))

#  Define the allowed DPRTYPES for finding files for DARK_REF will
#      only find those types define by 'filetype' but 'filetype' must
#      be one of theses
CDict.add('ALLOWED_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define the allowed DPRTYPES for '
                       'finding files for DARK_REF will '
                       'only find those types define by '
                       'filetype but filetype must be one '
                       'of theses'),
          long_description=('DPRTYPEs apero_dark_ref may combine into the '
                            'reference dark. Requested file types '
                            '(--filetype) outside this list are refused.'))

# Define the file type to use by default in the dark reference code
# Must be a list even if only one given
CDict.add('REF_FILETYPE', value=None, dtype=list, dtypei=str, source=__NAME__,
          group=cgroup,
          description=('Define the file types to use by default in the '
                       'dark reference code. '
                       'Must be a list even if only one given.'),
          long_description=('Default --filetype of apero_dark_ref: the '
                            'DPRTYPEs combined into the reference dark (each '
                            'must also be in CAL.DARK.ALLOWED_TYPES). Must '
                            'be a list even for one file type.'))

# Define the maximum time span to combine dark files over (in hours)
CDict.add('REF_MTIME', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Define the maximum time span to '
                       'combine dark files over (in '
                       'hours)'),
          long_description=('apero_dark_ref groups dark files taken within '
                            'this many hours of each other; each group is '
                            'combined first, then the groups are combined '
                            'into the reference dark.'))

# median filter size for dark reference
CDict.add('REF_MEDSIZE', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='median filter size for dark reference',
          long_description=('Number of neighbouring dark groups (on each '
                            'side) median combined in apero_dark_ref to '
                            'remove the low-frequency (slowly varying) part '
                            'of each group before the final combination.'))

# define the maximum number of files to use in the dark reference
CDict.add('REF_MAXFILES', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='define the maximum number of files '
                      'to use in the dark reference',
          long_description=('Maximum number of dark files combined by '
                            'apero_dark_ref. When more are available, files '
                            'spread uniformly in time are kept.'))

# define the minimimum allowed exptime for dark files to be used in
#    dark ref
CDict.add('REF_MIN_EXPTIME', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='define the minimimum allowed exptime '
                      'for dark files to be used in',
          long_description=('Minimum exposure time (s) of a dark file for '
                            'apero_dark_ref to use it; shorter darks are '
                            'skipped.'))

# =============================================================================
# CALIBRATION: BAD PIXEL MAP SETTINGS
# =============================================================================
cgroup = 'CAL.BPIX'
CDict.add_group(cgroup, description='CALIBRATION.BAD_PIXEL_MAP: '
                                    'CALIBRATION: BAD PIXEL MAP SETTINGS')

# Defines the full detector flat file (located in the data folder)
CDict.add('FULL_FLAT', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Defines the full detector flat file '
                       '(located in the data folder)'),
          long_description=('File name of the full-detector engineering flat '
                            'in the assets directory. apero_badpix marks '
                            'pixels whose response in this flat is below '
                            'CAL.BPIX.FULL_THRES as bad (in addition to the '
                            'dark and flat criteria).'))

# Percentile to normalise to when normalising and median filtering
#    image [percentage]
CDict.add('NORM_PERCENTILE', value=None,
          dtype=float, source=__NAME__,
          minimum=0.0, maximum=100.0, group=cgroup,
          description=('Percentile to normalise to when '
                       'normalising and median filtering '
                       'image [percentage]'),
          long_description=('Percentile (0-100) of the median-filtered flat '
                            'used by apero_badpix to normalise it, so that '
                            'the illuminated orders are close to 1. The '
                            'normalised image is compared with '
                            'CAL.BPIX.ILLUM_CUT.'))

# Define the median image in the x dimension over a boxcar of this width
CDict.add('FLAT_MED_WID', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('Define the median image in the x '
                       'dimension over a boxcar of this '
                       'width'),
          long_description=('Width in pixels of the running median along x '
                            'used by apero_badpix to build a smooth version '
                            'of the flat (and to remove scattered light from '
                            'the dark). Each flat pixel is compared with '
                            'this median; the width must be small enough to '
                            'follow the order profile but larger than '
                            'clusters of bad pixels.'))

# Define the maximum differential pixel cut ratio
CDict.add('FLAT_CUT_RATIO', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the maximum differential '
                       'pixel cut ratio'),
          long_description=('apero_badpix flags a flat pixel as bad when its '
                            'ratio to the running median '
                            '(CAL.BPIX.FLAT_MED_WID) differs from 1 by more '
                            'than this value. Lower values flag more pixels.'))

# Define the illumination cut parameter
CDict.add('ILLUM_CUT', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description='Define the illumination cut parameter',
          long_description=('Normalised flat level below which a pixel is '
                            'considered un-illuminated; there the flat ratio '
                            'test is skipped and only the dark decides '
                            'whether the pixel is bad.'))

# Define the maximum flux in ADU/s to be considered too hot to be used
CDict.add('MAX_HOTPIX', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the maximum flux in ADU/s to '
                       'be considered too hot to be used'),
          long_description=('Dark current (ADU/s, after removing the running '
                            'median) above which apero_badpix flags a pixel '
                            'as hot (bad).'))

# Defines the threshold on the full detector flat file to deem pixels as good
CDict.add('FULL_THRES', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Defines the threshold on the full '
                       'detector flat file to deem pixels '
                       'as good'),
          long_description=('Pixels whose value in the full engineering flat '
                            '(CAL.BPIX.FULL_FLAT) is below this threshold '
                            'are flagged as bad by apero_badpix.'))

#   Defines areas that are large/small for bad pixel erosion
CDict.add('ERODE_SIZE', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description=('Defines areas that are large/small '
                       'for bad pixel erosion'),
          long_description=('Radius in pixels of the circular erosion '
                            'applied to the bad pixel map in apero_badpix. '
                            'Bad pixel regions that survive the erosion '
                            'count as large regions; isolated bad pixels '
                            'disappear in this step and are kept unchanged.'))

#   Defines how much larger to make eroded bad pixel regions
CDict.add('DILATE_SIZE', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description=('Defines how much larger to make '
                       'eroded bad pixel regions'),
          long_description=('Radius in pixels of the circular dilation '
                            'applied to the large bad pixel regions found '
                            'with CAL.BPIX.ERODE_SIZE, so that their edges '
                            'are flagged as bad too. Must be larger than '
                            'CAL.BPIX.ERODE_SIZE to grow the regions.'))

# =============================================================================
# CALIBRATION: BACKGROUND CORRECTION SETTINGS
# =============================================================================
cgroup = 'CAL.BCORR'
CDict.add_group(cgroup, description='CALIBRATION.BACKGROUND_CORRECTION: '
                                    'CALIBRATION: BACKGROUND CORRECTION '
                                    'SETTINGS')

#  Width of the box to produce the background mask
CDict.add('BKGR_BOXSIZE', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('Width of the box to produce the background '
                       'mask'),
          long_description=('Box width in pixels used by apero_badpix to '
                            'make the background map: in each box the '
                            'darkest pixels (CAL.BCORR.BKGR_PERCENTAGE) '
                            'define the local minimum, and pixels close to '
                            'it are marked as background (between the '
                            'orders). The map tells the background '
                            'correction which pixels to fit.'))

#  Do background percentile to compute minimum value (%)
CDict.add('BKGR_PERCENTAGE', value=None, dtype=float,
          source=__NAME__, minimum=0.0, maximum=100.0,
          group=cgroup,
          description=('Do background percentile to compute '
                       'minimum value (%)'),
          long_description=('Percentile (0-100) of each '
                            'CAL.BCORR.BKGR_BOXSIZE box taken as the local '
                            'minimum when apero_badpix makes the background '
                            'map.'))

#  Size in pixels of the convolve tophat for the background mask
CDict.add('BKGR_MASK_CSIZE', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description=('Size in pixels of the convolve '
                       'tophat for the background mask'),
          long_description=('Size in pixels of the top-hat used by '
                            'apero_badpix to convolve the background map, so '
                            'that pixels next to the orders (wings of the '
                            'order profile) are not counted as background.'))

#  If a pixel has this or more "dark" neighbours, we consider it dark
#      regardless of its initial value
CDict.add('NBAD_NEIGHBOURS', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('If a pixel has this or more "dark" '
                       'neighbours, we consider it dark '
                       'regardless of its initial value'),
          long_description=('In the background map of apero_badpix, a pixel '
                            'with at least this many background ("dark") '
                            'neighbours is marked as background whatever its '
                            'own value, which fills small gaps.'))

#  Do not correct for background measurement (True or False)
CDict.add('NO_CORR', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('Do not correct for background '
                       'measurement (True or False)'),
          long_description=('If True, no background is subtracted from '
                            'calibrated images (the background map is still '
                            'made). Use only to test whether the background '
                            'correction is the cause of a problem.'))

#  Kernel amplitude determined from drs_local_scatter.py
#    If zero the scattering is skipped
CDict.add('KER_AMP', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description=('Kernel amplitude determined from '
                       'drs_local_scatter.py, '
                       'If zero the scattering is skipped'),
          long_description=('Amplitude of the scattered-light kernel of the '
                            'old local background correction (0 skips it). '
                            'Used only by the older background correction '
                            '(background.correction), which the calibration '
                            'recipes no longer call: the lower-envelope fit '
                            '(CAL.BCORR.ENV_*) replaced it.'))

#  Background kernel width in x and y [pixels]
CDict.add('KER_WX', value=None, dtype=int, source=__NAME__,
          group=cgroup,
          description='Background kernel width in x [pixels]',
          long_description=('Width in x (pixels) of the 2D Gaussian '
                            'scattered-light kernel. Used only by the older '
                            'background correction (background.correction), '
                            'which the calibration recipes no longer call: '
                            'the lower-envelope fit (CAL.BCORR.ENV_*) '
                            'replaced it.'))
CDict.add('KER_WY', value=None, dtype=int, source=__NAME__,
          group=cgroup,
          description='Background kernel width in y [pixels]',
          long_description=('Width in y (pixels) of the 2D Gaussian '
                            'scattered-light kernel. Used only by the older '
                            'background correction (background.correction), '
                            'which the calibration recipes no longer call: '
                            'the lower-envelope fit (CAL.BCORR.ENV_*) '
                            'replaced it.'))

#  construct a convolution kernel. We go from -IC_BKGR_KER_SIG to
#      +IC_BKGR_KER_SIG sigma in each direction. Its important no to
#      make the kernel too big as this slows-down the 2D convolution.
#      Do NOT make it a -10 to +10 sigma gaussian!
CDict.add('KER_SIG', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='construct a convolution kernel. We go from '
                      '-IC_KER_SIG to +IC_KER_SIG sigma '
                      'in each direction. Its important no to make '
                      'the kernel too big as this slows-down the '
                      '2D convolution. Do NOT make it a -10 to +10 '
                      'sigma gaussian!',
          long_description=('Extent of the scattered-light kernel in sigma '
                            '(from -KER_SIG to +KER_SIG); larger kernels '
                            'slow the 2D convolution. Used only by the older '
                            'background correction (background.correction), '
                            'which the calibration recipes no longer call: '
                            'the lower-envelope fit (CAL.BCORR.ENV_*) '
                            'replaced it.'))

#  correction_lower_envelope: degree of the 2D background polynomial
#      along the columns (x direction)
CDict.add('ENV_XORDER', value=None, dtype=int, source=__NAME__,
          minimum=0, group=cgroup,
          description='correction_lower_envelope: degree of the 2D '
                      'background polynomial along the columns '
                      '(x direction)',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Degree of the 2D polynomial surface along x '
                            '(columns). Higher degrees follow more structure '
                            'but can start to fit the orders.'))

#  correction_lower_envelope: degree of the 2D background polynomial
#      along the rows (y direction)
CDict.add('ENV_YORDER', value=None, dtype=int, source=__NAME__,
          minimum=0, group=cgroup,
          description='correction_lower_envelope: degree of the 2D '
                      'background polynomial along the rows (y direction)',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Degree of the 2D polynomial surface along y '
                            '(rows).'))

#  correction_lower_envelope: what a pixel above the fitted surface costs
#      relative to one below it, either a float or 'auto' (solves for the
#      value that puts half the believable pixels on each side of the
#      surface)
CDict.add('ENV_FPOS', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description="correction_lower_envelope: what a pixel above the "
                      "fitted surface costs relative to one below it, "
                      "either a float or 'auto' (solves for the value "
                      "that puts half the believable pixels on each side "
                      "of the surface)",
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Cost of a pixel above the fitted surface '
                            'relative to one below it (an asymmetric fit '
                            'that stays under the light from the orders). '
                            "'auto' solves for the value that puts half of "
                            'the believable pixels on each side of the '
                            'surface; a number fixes it.'))

#  correction_lower_envelope: prior on a pixel being bad rather than noise
CDict.add('ENV_FBAD', value=None, dtype=float, source=__NAME__,
          minimum=0.0, group=cgroup,
          description='correction_lower_envelope: prior on a pixel being '
                      'bad rather than noise',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Prior probability that a pixel is bad (an '
                            'outlier) rather than noise. Higher values '
                            'reject outliers more readily.'))

#  correction_lower_envelope: sigma inflation factors of the first passes,
#      so nothing is rejected while the surface first walks down
CDict.add('ENV_ANNEAL', value=None, dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='correction_lower_envelope: sigma inflation '
                      'factors of the first passes, so nothing is '
                      'rejected while the surface first walks down',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Sigma inflation factors of the first passes of '
                            'the fit (e.g. 8, 4, 2, 1.4, 1), so that nothing '
                            'is rejected while the surface first walks down '
                            'from its starting guess.'))

#  correction_lower_envelope: maximum number of passes after the annealing
CDict.add('ENV_NITER', value=None, dtype=int, source=__NAME__,
          minimum=1, group=cgroup,
          description='correction_lower_envelope: maximum number of '
                      'passes after the annealing',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Maximum number of passes of the fit after the '
                            'annealing passes (CAL.BCORR.ENV_ANNEAL); it '
                            'stops earlier when it converges '
                            '(CAL.BCORR.ENV_TOL).'))

#  correction_lower_envelope: the quantile taken in each tile for the
#      first guess of the surface
CDict.add('ENV_START_Q', value=None, dtype=float, source=__NAME__,
          minimum=0.0, maximum=1.0, group=cgroup,
          description='correction_lower_envelope: the quantile taken in '
                      'each tile for the first guess of the surface',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Quantile (0-1) of each tile used as the first '
                            'guess of the surface (tiles set by '
                            'CAL.BCORR.ENV_NBIN). A low quantile starts near '
                            'the background between the orders.'))

#  correction_lower_envelope: number of tiles (in y, in x) used for the
#      first guess of the surface
CDict.add('ENV_NBIN', value=None, dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description='correction_lower_envelope: number of tiles '
                      '(in y, in x) used for the first guess of the '
                      'surface',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Number of tiles [in y, in x] used for the first '
                            'guess of the surface.'))

#  correction_lower_envelope: convergence tolerance - stop when the
#      surface moves by less than this many sigma
CDict.add('ENV_TOL', value=None, dtype=float, source=__NAME__,
          minimum=0.0, group=cgroup,
          description='correction_lower_envelope: convergence tolerance '
                      '- stop when the surface moves by less than this '
                      'many sigma',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Convergence tolerance: the fit stops when the '
                            'surface moves by less than this many sigma '
                            'between passes.'))

#  correction_lower_envelope: median-binning factor used for fitting
CDict.add('ENV_BIN_SIZE', value=None, dtype=int, source=__NAME__,
          minimum=1, group=cgroup,
          description='correction_lower_envelope: median-binning factor '
                      'used to fit the surface before evaluating it on the '
                      'full detector frame',
          long_description=('The 2D lower-envelope background fit '
                            '(correction_lower_envelope) is applied to every '
                            'calibrated image (after dark and bad pixel '
                            'corrections) unless CAL.BCORR.NO_CORR is True. '
                            'Median-binning factor of the image before the '
                            'fit (the surface is then evaluated on the full '
                            'detector). Larger values are faster and less '
                            'sensitive to bad pixels.'))

# =============================================================================
# CALIBRATION: LOCALISATION SETTINGS
# =============================================================================
cgroup = 'CAL.LOC'
CDict.add_group(cgroup, description='CALIBRATION.LOCALISATION: '
                                    'CALIBRATION: LOCALISATION SETTINGS')

# median-binning size in the dispersion direction. This is just used to
#     get an order-of-magnitude of the order profile along a given column
CDict.add('BINSIZE', value=None, dtype=int, source=__NAME__,
          group=cgroup, minimum=1,
          description='median-binning size in the dispersion '
                      'direction. This is just used to get an '
                      'order-of-magnitude of the order profile '
                      'along a given column',
          long_description=('apero_loc finds the orders by thresholding the '
                            'flat image, labelling connected regions and '
                            'fitting each region. Width in pixels (along the '
                            'dispersion direction) of the columns '
                            'median-combined to build the illumination '
                            'threshold. It only needs to give an '
                            'order-of-magnitude profile; the same number of '
                            'columns is ignored at each edge of the image.'))

# the zero point percentile of a box
CDict.add('BOX_PTILE_LOW', value=None,
          dtype=int, minimum=0, source=__NAME__,
          group=cgroup,
          description='the zero point percentile of a '
                      'box',
          long_description=('apero_loc finds the orders by thresholding the '
                            'flat image, labelling connected regions and '
                            'fitting each region. Percentile (0-100) of the '
                            'running filter that gives the zero point (the '
                            'level between the orders). The threshold is '
                            'this level plus half of the '
                            'CAL.LOC.BOX_PTILE_HIGH level.'))

# the percentile of a box that is always an illuminated pixel
CDict.add('BOX_PTILE_HIGH', value=None,
          dtype=int, minimum=0, source=__NAME__,
          group=cgroup,
          description='the percentile of a box that is '
                      'always an illuminated pixel',
          long_description=('apero_loc finds the orders by thresholding the '
                            'flat image, labelling connected regions and '
                            'fitting each region. Percentile (0-100) of the '
                            'running filter assumed to always be an '
                            'illuminated pixel; a pixel is in an order when '
                            'it is above zero point + half of this value.'))

# the size of the percentile filter - should be a bit bigger than the
# inter-order gap
CDict.add('PTILE_FILTER_SIZE', value=None,
          minimum=1, dtype=int,
          source=__NAME__, group=cgroup,
          description='the size of the pecentile '
                      'filter - should be a bit '
                      'bigger than the inter-order '
                      'gap',
          long_description=('apero_loc finds the orders by thresholding the '
                            'flat image, labelling connected regions and '
                            'fitting each region. Size in pixels (across the '
                            'orders) of the running percentile filters of '
                            'CAL.LOC.BOX_PTILE_LOW/HIGH. It must be a bit '
                            'larger than the gap between orders, so each '
                            'window contains both an order and the gap.'))

# the fiber dilation number of iterations this should only be used when
#     we want a combined localisation solution i.e. AB from A and B
CDict.add('FIBER_DILATE_ITRS', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          minimum=1,
          description='the fiber dilation number of '
                      'iterations this should only '
                      'be  used when we want a '
                      'combined  localisation '
                      'solution i.e. AB from A and B',
          long_description=('apero_loc finds the orders by thresholding the '
                            'flat image, labelling connected regions and '
                            'fitting each region. Number of binary dilations '
                            'of the order mask for fibers whose orders come '
                            'as doublets (e.g. AB from A and B), which '
                            'merges the two slices into one region. Other '
                            'fibers are dilated once.'))

# the minimum area (number of pixels) that defines an order
CDict.add('MIN_ORDER_AREA', value=None, minimum=1,
          dtype=int, source=__NAME__, group=cgroup,
          description='the minimum area (number of pixels) '
                      'that defines an order',
          long_description=('apero_loc finds the orders by thresholding the '
                            'flat image, labelling connected regions and '
                            'fitting each region. Minimum number of pixels '
                            'of a connected region for it to count as an '
                            'order. Smaller regions (bad pixels, fragments) '
                            'are ignored. Lower it if short or faint orders '
                            'are missed.'))

# Order of polynomial to fit for widths
CDict.add('WID_POLYDEG', value=None, minimum=1,
          dtype=int, source=__NAME__, group=cgroup,
          description='Order of polynomial to fit for widths',
          long_description=('Degree of the polynomial fitted along x to the '
                            'width of each order in apero_loc (the width is '
                            'measured at CAL.LOC.NUM_WID_SAMPLES points). '
                            'Also recorded in the header (KW_LOC_DEG_W).'))

# Order of polynomial to fit for positions
CDict.add('CENT_POLYDEG', value=None, minimum=1,
          dtype=int, source=__NAME__, group=cgroup,
          description='Order of polynomial to fit for '
                      'positions',
          long_description=('Degree of the Chebyshev polynomial fitted along '
                            'x to the centre of each order in apero_loc. '
                            'These coefficients define where the orders are '
                            'for all later recipes.'))

# range width size (used to fit the width of the orders at certain points)
CDict.add('RANGE_WID_SUM', value=None, minimum=1,
          dtype=int, source=__NAME__, group=cgroup,
          description='range width size (used to fit the width '
                      'of the orders at certain points)',
          long_description=('apero_loc measures the order width at '
                            'CAL.LOC.NUM_WID_SAMPLES positions along x by '
                            'counting illuminated pixels within +/- this '
                            'many columns of each position.'))

# define the minimum detector position where the centers of the orders should
#   fall (across order direction)
CDict.add('YDET_MIN', value=None, dtype=int, source=__NAME__,
          group=cgroup, minimum=0,
          description='define the minimum detector position where '
                      'the centers of the orders should fall '
                      '(across order direction)',
          long_description=('Minimum y position (across the orders) of an '
                            'order centre at the middle of the detector. '
                            'apero_loc drops orders centred below it '
                            '(partial orders at the edge); the localisation '
                            'statistics only use rows between '
                            'CAL.LOC.YDET_MIN and CAL.LOC.YDET_MAX.'))

# define the maximum detector position where the centers of the orders should
#   fall (across order direction)
CDict.add('YDET_MAX', value=None, dtype=int, source=__NAME__,
          group=cgroup, minimum=0,
          description='define the maximum detector position where '
                      'the centers of the orders should fall '
                      '(across order direction)',
          long_description=('Maximum y position of an order centre at the '
                            'middle of the detector; orders centred above it '
                            'are dropped by apero_loc (see '
                            'CAL.LOC.YDET_MIN).'))

# define the number of width samples to use in localisation
CDict.add('NUM_WID_SAMPLES', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=1,
          description='define the number of width samples to '
                      'use in localisation',
          long_description=('Number of positions along x where apero_loc '
                            'measures the order width before fitting it '
                            '(CAL.LOC.WID_POLYDEG).'))

# Size of the order_profile smoothed box
#   (from pixel - size to pixel + size)
CDict.add('ORDERP_BOXSIZE', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Size of the order_profile smoothed '
                       'box (from pixel - size to pixel '
                       '+ size)'),
          long_description=('Half-size in pixels of the box along x of the '
                            'running median used to make the smoothed order '
                            'profile image (from pixel - size to pixel + '
                            'size, for every row). The order profile is used '
                            'for the optimal extraction weights.'))

# Definition of the central column for use in localisation
CDict.add('MIDDLE_PIXEL_COL', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('Definition of the central column '
                       'for use in localisation'),
          long_description=('Used by the localisation statistics of '
                            'apero_loc (signal, background and number of '
                            'orders measured in a band around the central '
                            'column) and their quality control. Central '
                            'column (x) of the band.'))

# Half spacing between orders
CDict.add('HALF_ORDER_SPACING', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description='Half spacing between orders',
          long_description=('Used by the localisation statistics of '
                            'apero_loc (signal, background and number of '
                            'orders measured in a band around the central '
                            'column) and their quality control. Half of the '
                            'spacing between orders (pixels): the minimum '
                            'and maximum of the profile are measured in '
                            'boxes of this size.'))

# Minimum amplitude to accept (in e-)
CDict.add('MINPEAK_AMP', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Minimum amplitude to accept '
                       '(in e-)'),
          long_description=('Used by the localisation statistics of '
                            'apero_loc (signal, background and number of '
                            'orders measured in a band around the central '
                            'column) and their quality control. Minimum '
                            'peak-to-valley amplitude for a position to '
                            'count as illuminated in the statistics.'))

# Normalised amplitude threshold to accept pixels for background calculation
CDict.add('BKGRD_THRES', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Normalised amplitude threshold to '
                       'accept pixels for background '
                       'calculation'),
          long_description=('Used by the localisation statistics of '
                            'apero_loc (signal, background and number of '
                            'orders measured in a band around the central '
                            'column) and their quality control. Normalised '
                            'amplitude (0-1, relative to the local minimum '
                            'and maximum) below which a pixel counts as '
                            'background.'))

# Option for archiving the location image
CDict.add('SAVE_SUPERIM_FILE', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description=('Option for archiving the '
                       'location image'),
          long_description=('If True, apero_loc also saves the image with '
                            'the fitted order centres drawn over it (set to '
                            'zero), to check the localisation by eye.'))

# set the zoom in levels for the plots (xmin values)
CDict.add('PLOT_CX_ZOOM1', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('set the zoom in levels for '
                       'the plots (xmin values)'),
          long_description=('Lower x limits of the zoomed panels of the '
                            'localisation plot (one per panel; the four '
                            'PLOT_C*_ZOOM* lists must have the same length).'))

# set the zoom in levels for the plots (xmax values)
CDict.add('PLOT_CX_ZOOM2', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('set the zoom in levels for the '
                       'plots (xmax values)'),
          long_description=('Upper x limits of the zoomed panels of the '
                            'localisation plot.'))

# set the zoom in levels for the plots (ymin values)
CDict.add('PLOT_CY_ZOOM1', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('set the zoom in levels for the '
                       'plots (ymin values)'),
          long_description=('Lower y limits of the zoomed panels of the '
                            'localisation plot.'))

# set the zoom in levels for the plots (ymax values)
CDict.add('PLOT_CY_ZOOM2', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('set the zoom in levels for the '
                       'plots (ymax values)'),
          long_description=('Upper y limits of the zoomed panels of the '
                            'localisation plot.'))

# =============================================================================
# CALIBRATION: SHAPE SETTINGS
# =============================================================================
cgroup = 'CAL.SHAPE'
CDict.add_group(cgroup, description='CALIBRATION.SHAPE: '
                                    'CALIBRATION: SHAPE SETTINGS')

#  Define the allowed DPRTYPES for finding files for SHAPE_REF will
#      only find those types define by 'filetype' but 'filetype' must
#      be one of theses
CDict.add('ALLOWED_FP_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define the allowed DPRTYPES for finding '
                       'files for SHAPE_REF will only find '
                       'those types define by filetype but '
                       'filetype must be one of theses '),
          long_description=('DPRTYPEs apero_shape_ref accepts as the FP '
                            'input; any other type stops the recipe with an '
                            'error.'))

# Define the maximum time span to combine fp files over (in hours)
CDict.add('FP_REF_MATCH_TIME', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Define the maximum time span to '
                       'combine fp files over (in hours)'),
          long_description=('apero_shape_ref groups FP files taken within '
                            'this many hours of each other; each group is '
                            'combined, aligned to the reference FP and then '
                            'all groups are combined into the reference FP.'))

# Define the percentile at which the FPs are normalised when getting the
#    fp reference in shape reference recipe
CDict.add('FP_REF_PERCENT_THRES', value=None,
          dtype=float, minimum=0, maximum=100,
          source=__NAME__, group=cgroup,
          description=('Define the percentile at which '
                       'the FPs are normalised when '
                       'getting the fp reference in shape '
                       'reference recipe'),
          long_description=('Percentile (0-100) used to normalise each FP '
                            'before the FPs are combined into the reference '
                            'FP of apero_shape_ref.'))

#  Define the largest standard deviation allowed for the shift in
#   x or y when doing the shape reference fp linear transform
CDict.add('QC_LTRANS_RTHRES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Define the largest standard '
                       'deviation allowed for the '
                       'shift in x or y when doing the '
                       'shape reference fp linear '
                       'transform'),
          long_description=('Largest standard deviation allowed for the x or '
                            'y shift of the linear transform between an FP '
                            'group and the reference FP in apero_shape_ref. '
                            'Groups with a worse fit are not used.'))

# define the maximum number of files to use in the shape reference recipe
CDict.add('REF_MAX_FILES', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description=('define the maximum number of '
                       'files to use in the shape '
                       'reference recipe'),
          long_description=('Maximum number of FP files combined by '
                            'apero_shape_ref. When more are available, files '
                            'spread uniformly in time are kept.'))

#  Define the percentile which defines a true FP peak [0-100]
CDict.add('REF_VALIDFP_PTILE',
          value=None, dtype=float, minimum=0,
          maximum=100, source=__NAME__,
          group=cgroup,
          description=('Define the percentile '
                       'which defines a true FP '
                       'peak [0-100]'),
          long_description=('The FP images are aligned with the reference FP '
                            'by a linear transform (shift, scale, rotation) '
                            'fitted on the FP peaks, in apero_shape_ref '
                            '(combining FPs) and apero_shape (night FP vs '
                            'reference). Percentile (0-100) of the image '
                            'above which a pixel can be an FP peak (with '
                            'CAL.SHAPE.REF_VALIDFP_THRES).'))

#  Define the fractional flux an FP much have compared to its neighbours
CDict.add('REF_VALIDFP_THRES',
          value=None, dtype=float, minimum=0,
          source=__NAME__, group=cgroup,
          description=('Define the fractional '
                       'flux an FP much have '
                       'compared to its neighbours'),
          long_description=('The FP images are aligned with the reference FP '
                            'by a linear transform (shift, scale, rotation) '
                            'fitted on the FP peaks, in apero_shape_ref '
                            '(combining FPs) and apero_shape (night FP vs '
                            'reference). A pixel is used as an FP peak only '
                            'if it is this many times brighter than its '
                            'neighbours.'))

#  Define the number of iterations used to get the linear transform params
CDict.add('REF_LINTRANS_NITER', value=None,
          dtype=int, minimum=1, source=__NAME__,
          group=cgroup,
          description=('Define the number of '
                       'iterations used to get the '
                       'linear transform params'),
          long_description=('The FP images are aligned with the reference FP '
                            'by a linear transform (shift, scale, rotation) '
                            'fitted on the FP peaks, in apero_shape_ref '
                            '(combining FPs) and apero_shape (night FP vs '
                            'reference). Number of iterations of the fit; '
                            'the first uses the large search box '
                            '(CAL.SHAPE.REF_FP_IBOXSIZE), later ones the '
                            'small box (CAL.SHAPE.REF_FP_SBOXSIZE).'))

#  Define the initial search box size (in pixels) around the fp peaks
CDict.add('REF_FP_IBOXSIZE', value=None,
          dtype=int, minimum=1, source=__NAME__,
          group=cgroup,
          description=('Define the initial search '
                       'box size (in pixels) around '
                       'the fp peaks'),
          long_description=('The FP images are aligned with the reference FP '
                            'by a linear transform (shift, scale, rotation) '
                            'fitted on the FP peaks, in apero_shape_ref '
                            '(combining FPs) and apero_shape (night FP vs '
                            'reference). Size in pixels of the box searched '
                            'around each FP peak in the first iteration. It '
                            'must cover the largest expected offset between '
                            'the images.'))

#  Define the small search box size (in pixels) around the fp peaks
CDict.add('REF_FP_SBOXSIZE',
          value=None, dtype=int, minimum=1,
          source=__NAME__, group=cgroup,
          description=('Define the small search '
                       'box size (in pixels) '
                       'around the fp peaks'),
          long_description=('The FP images are aligned with the reference FP '
                            'by a linear transform (shift, scale, rotation) '
                            'fitted on the FP peaks, in apero_shape_ref '
                            '(combining FPs) and apero_shape (night FP vs '
                            'reference). Size in pixels of the box searched '
                            'around each FP peak after the first iteration.'))

#  Define which fiber should be used for fiber-dependent calibrations in
#   shape reference recipe
CDict.add('REF_FIBER', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define which fiber should be used '
                       'for fiber-dependent calibrations '
                       'in shape reference'),
          long_description=('Fiber whose localisation apero_shape_ref uses '
                            'to build the shape maps (e.g. AB, the combined '
                            'science fibers).'))

#  Define the shape reference dx rms quality control criteria (per order)
CDict.add('REF_DX_RMS_QC', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define the shape reference dx rms'
                      'quality control criteria (per '
                      'order)',
          long_description=('Quality control of apero_shape_ref: maximum RMS '
                            '(pixels) of the residual dx map of each order. '
                            'Any order above it fails the reference shape.'))

# The number of iterations to run the shape finding out to
CDict.add('NUM_ITER', value=None, dtype=int,
          minimum=1, source=__NAME__, group=cgroup,
          description=('The number of iterations to run '
                       'the shape finding out to'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Number of '
                            'iterations of the dx map measurement. The first '
                            'uses the large angle range '
                            '(CAL.SHAPE.LANGLE_MIN/MAX), later ones the '
                            'small range around the previous solution. Also '
                            'the number of iterations shown on the shape '
                            'plot.'))

# The order to use on the shape plot
CDict.add('PLOT_SORDER', value=None,
          dtype=int, minimum=0, source=__NAME__,
          group=cgroup,
          description=('The order to use on the '
                       'shape plot'),
          long_description='Order number shown on the shape (dx map) plot.')

# The fit order to fit to the slope of the shape of the fibers
CDict.add('FIT_SLOPE_DEG', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description=('Degree of the polynomial fitted along x to the '
                       'section slopes of each order (dx map)'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Degree of '
                            'the polynomial fitted along x to the slopes '
                            'measured in the sections of an order.'))

# number of sections per order to split the order into
CDict.add('NSECTIONS', value=None, dtype=int,
          minimum=1, source=__NAME__, group=cgroup,
          description=('Number of sections along x in which the slope of '
                       'each order is measured (dx map)'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Number of '
                            'sections along x in which the slope is measured '
                            'independently (the slopes are then fitted with '
                            'CAL.SHAPE.FIT_SLOPE_DEG).'))

# the range of angles (in degrees) for the first iteration (large)
# and subsequent iterations (small)
CDict.add('LANGLE_MIN', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('the range of angles (in degrees) '
                       'for the first iteration (large) '
                       'and subsequent iterations (small)'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Lower end '
                            '(degrees) of the range of angles tried in the '
                            'first iteration. It must include the true tilt '
                            'of the slit.'))

# the range of angles (in degrees) for the first iteration (large)
# and subsequent iterations (small)
CDict.add('LANGLE_MAX', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('the range of angles (in degrees) '
                       'for the first iteration (large) '
                       'and subsequent iterations (small)'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Upper end '
                            '(degrees) of the range of angles tried in the '
                            'first iteration.'))

# the range of angles (in degrees) for the first iteration (large)
# and subsequent iterations (small)
CDict.add('SANGLE_MIN', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('the range of angles (in degrees) '
                       'for the first iteration (large) '
                       'and subsequent iterations (small)'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Lower end '
                            '(degrees) of the range of angles tried around '
                            'the previous solution in the later iterations.'))

# the range of angles (in degrees) for the first iteration (large)
# and subsequent iterations (small)
CDict.add('SANGLE_MAX', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('the range of angles (in degrees) '
                       'for the first iteration (large) '
                       'and subsequent iterations (small)'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Upper end '
                            '(degrees) of the range of angles tried in the '
                            'later iterations.'))

# max sigma clip (in sigma) on points within a section
CDict.add('SIGCLIP_MAX', value=None, dtype=float,
          minimum=0.0, source=__NAME__, group=cgroup,
          description=('max sigma clip (in sigma) on points '
                       'within a section'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Sigma '
                            'clipping limit when the section slopes are '
                            'fitted along the order; sections further away '
                            'are rejected.'))

# the size of the median filter to apply along the order (in pixels)
CDict.add('MED_FILT_SIZE', value=None,
          dtype=int, minimum=0, source=__NAME__,
          group=cgroup,
          description=('the size of the median filter '
                       'to apply along the order '
                       '(in pixels)'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Size in '
                            'pixels of the median filter along the order '
                            'used to remove the continuum before the FP '
                            'lines are cross-correlated.'))

# The minimum value for the cross-correlation to be deemed good
CDict.add('MIN_GOOD_CORR', value=None,
          dtype=float, minimum=0.0, source=__NAME__,
          group=cgroup,
          description=('The minimum value for the '
                       'cross-correlation to be '
                       'deemed good'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Minimum '
                            'peak of the cross-correlation (Pearson r) for a '
                            'position along the slit to be used in the dx '
                            'measurement.'))

# Define the first pass (short) median filter width for dx
CDict.add('SHORT_DX_MEDFILT_WID', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description=('Define the first pass (short) '
                       'median filter width for dx'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Width of '
                            'the first (short) median filter applied to the '
                            'measured dx along x, which removes isolated '
                            'outliers.'))

# Define the second pass (long) median filter width for dx.
#  Used to fill NaN positions in dx that are not covered by short pass
CDict.add('LONG_DX_MEDFILT_WID', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Width of '
                            'the second (long) median filter applied to the '
                            'dx values after the short filter.'))

#  Defines the largest allowed standard deviation for a given
#  per-order and per-x-pixel shift of the FP peaks
CDict.add('QC_DXMAP_STD', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Defines the largest allowed standard '
                       'deviation for a given per-order and '
                       'per-x-pixel shift of the FP peaks'),
          long_description=('apero_shape_ref measures the tilt of the slit '
                            'image (dx map) order by order from the FP: each '
                            'order is cut into sections along x, and the '
                            'slope that best aligns the FP lines across the '
                            'order is found by cross-correlation. Largest '
                            'standard deviation allowed for the per-order, '
                            'per-x-pixel shift of the dx map update; larger '
                            'values stop the measurement with a quality '
                            'control failure.'))

# define the names of the unique fibers (i.e. not AB) for use in
#   getting the localisation coefficients for dymap
CDict.add('UFIBERS', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('define the names of the unique '
                       'fibers (i.e. not AB) for use in '
                       'getting the localisation '
                       'coefficients for dymap'),
          long_description=('Comma-separated names of the individual fibers '
                            '(e.g. "A, B", not the combined AB) whose '
                            'localisations apero_shape_ref uses to build the '
                            'dy map (the vertical offset of the orders).'))

#  Define first zoom plot for shape local zoom debug plot
#     should be a string list (xmin, xmax, ymin, ymax)
CDict.add('LOCAL_PZOOM1', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('Define first zoom plot for shape local '
                       'zoom debug plot should be a string '
                       'list (xmin, xmax, ymin, ymax)'),
          long_description=('First zoom [xmin, xmax, ymin, ymax] of the '
                            'local shape debug plot (image before and after '
                            'the shape correction).'))

#  Define second zoom plot for shape local zoom debug plot
#     should be a string list (xmin, xmax, ymin, ymax)
CDict.add('LOCAL_PZOOM2', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('Define second zoom plot for shape '
                       'local zoom debug plot should be a '
                       'string list (xmin, xmax, ymin, ymax)'),
          long_description=('Second zoom [xmin, xmax, ymin, ymax] of the '
                            'local shape debug plot.'))

# =============================================================================
# CALIBRATION: FLAT SETTINGS
# =============================================================================
cgroup = 'CAL.FLAT'
CDict.add_group(cgroup, description='CALIBRATION.FLAT: '
                                    'CALIBRATION: FLAT SETTINGS')

# TODO: is blaze_size needed with sinc function?
# Half size blaze smoothing window (expressed in native pixels) also used for
# SNR calculation (half width from center to calculate SNR=flux/error)
CDict.add('HALF_WINDOW', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Half size blaze smoothing window (expressed in native '
                      'pixels)  also used for SNR calculation '
                      '(half width from center to calculate SNR=flux/error)',
          long_description=('Half-width (native pixels, multiplied by the '
                            'extraction oversampling) of the window at the '
                            'centre of each order where the signal-to-noise '
                            '(flux / error) of an extraction is measured. '
                            'The SNR is recorded in the headers and used by '
                            'quality control and later recipes.'))

# Define the sinc fit median filter width (we want to fit the shape of the
#   order not line structures)
CDict.add('BLAZE_SINC_MED_SIZE', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          long_description=('Median filter width of the sinc blaze fit '
                            '(calculate_blaze_flat_sinc). That fit is no '
                            'longer called by apero_flat, so the value has '
                            'no effect.'))

# Define the orders not to plot on the RMS plot should be a string
#     containing a list of integers
CDict.add('RMS_SKIP_ORDERS', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('Define the orders not to plot on the '
                       'RMS plot should be a string '
                       'containing a list of integers'),
          long_description=('Orders left out of the CAL.FLAT.QC_MAX_RMS '
                            'quality control of apero_flat (e.g. orders in '
                            'telluric bands or at the detector edge whose '
                            'flat RMS is always high).'))

# Maximum allowed RMS of flat field
CDict.add('QC_MAX_RMS', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='Maximum allowed RMS of flat field',
          long_description=('Quality control of apero_flat: maximum RMS of '
                            'the flat field in any order (except '
                            'CAL.FLAT.RMS_SKIP_ORDERS). Above it the flat '
                            'fails and is not added to the calibration '
                            'database.'))

# Define the order to plot in summary plots
CDict.add('PLOT_ORDER', value=None, dtype=int, source=__NAME__,
          group=cgroup,
          description='Define the order to plot in summary plots',
          long_description=('Order shown in the apero_flat plots and summary '
                            'plots of the blaze and flat.'))

# Define whether to always extract flat files (i.e. overwrite existing files)
CDict.add('ALWAYS_EXTRACT', value=None, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description=('Define whether to always extract flat files '
                       '(i.e. overwrite existing files)'),
          long_description=('If True, apero_flat extracts the flat files '
                            'again even when their extracted (e2ds) files '
                            'already exist. The --forceext argument takes '
                            'precedence.'))

# Maximum Voronoi half-cell width for flat-response convolution, in detector
# pixels.  Prevents a sample at a gap edge from claiming half the gap.
CDict.add('RESPONSE_MAX_HALF_CELL', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Maximum Voronoi cell half-width in detector pixels '
                       'used by the flat-response convolve_irregular call; '
                       'caps cells that border detector gaps'),
          long_description=('apero_flat resamples the flat response onto the '
                            'output pixel grid with an irregular-grid '
                            'convolution (each input sample owns a Voronoi '
                            'cell). This caps the half-width of a cell '
                            '(detector pixels, times the oversampling) so '
                            'that samples next to detector gaps do not '
                            'spread over the gap.'))

# Gaussian FWHM (in oversampled output pixels) for flat-response convolution
CDict.add('RESPONSE_FWHM_PIX', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Gaussian FWHM in oversampled output pixels for '
                       'the flat-response convolve_irregular kernel'),
          long_description=('FWHM (oversampled output pixels) of the '
                            'Gaussian kernel of the irregular-grid '
                            'convolution that makes the flat response in '
                            'apero_flat. Larger values smooth the response '
                            'more.'))

# Effective blackbody temperature of the flat lamp used in the physical
# blaze model fit (BB_photon * Trans * sinc^2 * dlambda/dpix)
CDict.add('BLAZE_TEFF', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Effective blackbody temperature of the flat lamp '
                       'in Kelvin used by the physical blaze model fit'),
          long_description=('apero_flat fits a physical blaze model '
                            '(blackbody lamp spectrum times an order '
                            'transmission) to each flat response. Effective '
                            'temperature (K) of the lamp blackbody. It is '
                            'the starting value of the fit and is written to '
                            'the header.'))

# Red wavelength limit (nm) beyond which the blaze model is not fitted;
# the detector cut-off is sharper than the model can follow there.
CDict.add('BLAZE_WAVE_FIT_MAX', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Red wavelength limit in nm: the physical blaze '
                       'model is only fitted blueward of this; the model '
                       'is still evaluated there as an extrapolation'),
          long_description=('apero_flat fits a physical blaze model '
                            '(blackbody lamp spectrum times an order '
                            'transmission) to each flat response. Red '
                            'wavelength limit (nm): the model is fitted only '
                            'bluewards of it and extrapolated redwards (e.g. '
                            'where the lamp or thermal background is not '
                            'reliable).'))

# Sigma-clipping threshold for iterative outlier rejection in the blaze fit
CDict.add('BLAZE_SIGMA_CLIP', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Sigma-clipping threshold used in iterative '
                       'rejection of outlier pixels during the physical '
                       'blaze model fit'),
          long_description=('apero_flat fits a physical blaze model '
                            '(blackbody lamp spectrum times an order '
                            'transmission) to each flat response. Sigma '
                            'clipping threshold of the iterative rejection '
                            'of outlier pixels during the fit.'))

# Half-width in pixels of the window around each order peak used to place
# transmission spline knots (one knot per order, at its peak)
CDict.add('BLAZE_PEAK_HW', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Half-width in pixels around each order peak used '
                       'to derive the spline knot value for the '
                       'transmission component of the blaze model'),
          long_description=('apero_flat fits a physical blaze model '
                            '(blackbody lamp spectrum times an order '
                            'transmission) to each flat response. Half-width '
                            'in pixels around the peak of each order used to '
                            'set the transmission spline value of that '
                            'order.'))

# Polynomial degree of the log-transmission spline in the blaze model;
# 1 = piecewise-linear between order peaks (recommended)
CDict.add('BLAZE_SPLINE_K', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Degree of the interpolating spline used for '
                       'log(transmission) in the physical blaze model; '
                       '1 gives piecewise-linear interpolation between '
                       'order peaks'),
          long_description=('apero_flat fits a physical blaze model '
                            '(blackbody lamp spectrum times an order '
                            'transmission) to each flat response. Degree of '
                            'the spline through the order transmissions (in '
                            'log); 1 gives piecewise-linear interpolation '
                            'between order peaks.'))

# =============================================================================
# CALIBRATION: LEAKAGE SETTINGS
# =============================================================================
cgroup = 'CAL.LEAK'
# Define the types of input file allowed by the leakage reference recipe
CDict.add('ALLOWED_REF_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define the types of input file '
                       'allowed by the leakage reference '
                       'recipe'),
          long_description=('DPRTYPEs apero_leak_ref accepts (e.g. DARK_FP: '
                            'dark science fibers with the FP in the '
                            'reference fiber). Requested file types outside '
                            'this list are refused.'))

# define whether to always extract leak reference files
#      (i.e. overwrite existing files)
CDict.add('ALWAYS_EXTRACT', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('define whether to always extract '
                       'leak reference files (i.e. overwrite '
                       'existing files)'),
          long_description=('If True, apero_leak_ref extracts the input '
                            'files again even when their extracted files '
                            'already exist. The --forceext argument takes '
                            'precedence.'))

# Define whether we want to correct leakage by default
CDict.add('CORRECT_LEAK', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define whether we want to correct '
                      'leakage by default',
          long_description=('Default of the --leakcorr argument of '
                            'apero_extract: whether to correct the FP leak '
                            'into the science fibers. Extraction removes the '
                            'FP leak from the science fibers: the leak '
                            'reference is scaled, order by order, to the FP '
                            'amplitude measured in the reference fiber of '
                            'the observation, then subtracted. It is skipped '
                            'in quick-look mode, for flats and when no leak '
                            'reference exists.'))

# Define DPRTYPE in reference fiber to do correction
CDict.add('REF_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define DPRTYPE in reference fiber to do '
                      'correction',
          long_description=('Fiber types of the reference fiber for which '
                            'the leak correction is done (e.g. FP). '
                            'Observations with another reference fiber type '
                            '(dark, HC) are not corrected.'))

# define the maximum number of files to use in the leak reference
CDict.add('REF_MAX_FILES', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=0,
          description='define the maximum number of files to '
                      'use in the leak reference',
          long_description=('Maximum number of DARK_FP files combined by '
                            'apero_leak_ref; when more are available, files '
                            'spread uniformly in time are kept.'))

# define the type of file to use for the leak correction (currently allowed are
#     'E2DS_FILE' or 'E2DSFF_FILE' (linked to recipe definition outputs)
#     must match with LEAKREF_EXTRACT_TYPE
CDict.add('EXT_FILE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('define the type of file to use for the '
                       'leak correction (currently allowed are '
                       'E2DSFF_FILE (linked to '
                       'recipe definition outputs) must match '
                       'with LEAKREF_EXTRACT_TYPE'),
          long_description=('Output file definition (recipe definitions) of '
                            'the extraction product corrected for the leak '
                            'and used to build the leak reference (e.g. '
                            'E2DSFF_FILE).'))

# define the extraction files which are 2D images (i.e. order num x nbpix)
CDict.add('EXT2D_FILES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('define the extraction files which '
                       'are 2D images (i.e. order num x '
                       'nbpix)'),
          long_description=('Output file definitions of the extraction '
                            'products that are 2D (order x pixel) and are '
                            'corrected for the leak.'))

# define the thermal background percentile for the leak and leak reference
CDict.add('BCKGRD_PTILE', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('define the thermal background '
                       'percentile for the leak and '
                       'leak reference'),
          long_description=('apero_leak_ref builds the leak reference from '
                            'DARK_FP files: in each order of the science '
                            'fibers it removes the pedestal (thermal '
                            'background) and normalises by the reference '
                            '(FP) fiber amplitude, so it measures how much '
                            'FP light leaks into the science fibers. '
                            'Extraction removes the FP leak from the science '
                            'fibers: the leak reference is scaled, order by '
                            'order, to the FP amplitude measured in the '
                            'reference fiber of the observation, then '
                            'subtracted. Percentile (0-100) of each order '
                            'taken as the pedestal (thermal background) '
                            'removed before the FP amplitude is measured.'))

# define the normalisation percentile for the leak and leak reference
CDict.add('NORM_PTILE', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('define the normalisation percentile '
                       'for the leak and leak reference'),
          long_description=('apero_leak_ref builds the leak reference from '
                            'DARK_FP files: in each order of the science '
                            'fibers it removes the pedestal (thermal '
                            'background) and normalises by the reference '
                            '(FP) fiber amplitude, so it measures how much '
                            'FP light leaks into the science fibers. '
                            'Percentile (0-100) of each order used to '
                            'normalise the leak reference.'))

# define the e-width of the smoothing kernel for leak reference
CDict.add('REF_WSMOOTH', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('define the e-width of the smoothing kernel '
                       'for leak reference'),
          long_description=('apero_leak_ref builds the leak reference from '
                            'DARK_FP files: in each order of the science '
                            'fibers it removes the pedestal (thermal '
                            'background) and normalises by the reference '
                            '(FP) fiber amplitude, so it measures how much '
                            'FP light leaks into the science fibers. E-width '
                            '(pixels) of the Gaussian kernel used to smooth '
                            'the leak reference along each order.'))

# define the kernel size for leak reference
CDict.add('REF_KERSIZE', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description='define the kernel size for leak reference',
          long_description=('apero_leak_ref builds the leak reference from '
                            'DARK_FP files: in each order of the science '
                            'fibers it removes the pedestal (thermal '
                            'background) and normalises by the reference '
                            '(FP) fiber amplitude, so it measures how much '
                            'FP light leaks into the science fibers. Extent '
                            'of the smoothing kernel in units of '
                            'CAL.LEAK.REF_WSMOOTH (the kernel runs from '
                            '-size x width to +size x width).'))

# define the lower bound percentile for leak correction
CDict.add('LOW_PTILE', value=None, dtype=float,
          source=__NAME__, minimum=0.0, maximum=100.0,
          group=cgroup,
          description=('define the lower bound percentile '
                       'for leak correction'),
          long_description=('Extraction removes the FP leak from the science '
                            'fibers: the leak reference is scaled, order by '
                            'order, to the FP amplitude measured in the '
                            'reference fiber of the observation, then '
                            'subtracted. Lower percentile (0-100) of the '
                            'reference fiber flux used to measure the FP '
                            'amplitude; with CAL.LEAK.HIGH_PTILE it ignores '
                            'a few hot or dark pixels along the order.'))

# define the upper bound percentile for leak correction
CDict.add('HIGH_PTILE', value=None, dtype=float,
          source=__NAME__, minimum=0.0, maximum=100.0,
          group=cgroup,
          long_description=('Extraction removes the FP leak from the science '
                            'fibers: the leak reference is scaled, order by '
                            'order, to the FP amplitude measured in the '
                            'reference fiber of the observation, then '
                            'subtracted. Upper percentile (0-100) of the '
                            'reference fiber flux used to measure the FP '
                            'amplitude (see CAL.LEAK.LOW_PTILE).'))

# define the limit on surpious FP ratio (1 +/- limit)
CDict.add('BAD_RATIO_OFFSET', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('define the limit on surpious FP '
                       'ratio (1 +/- limit)'),
          long_description=('Extraction removes the FP leak from the science '
                            'fibers: the leak reference is scaled, order by '
                            'order, to the FP amplitude measured in the '
                            'reference fiber of the observation, then '
                            'subtracted. The measured FP ratio of an order '
                            'must agree with the approximate ratio within 1 '
                            '+/- this fraction; otherwise it is spurious (a '
                            'warning is logged) and the approximate ratio is '
                            'used.'))

# =============================================================================
# CALIBRATION: EXTRACTION SETTINGS
# =============================================================================
cgroup = 'CAL.EXT'
CDict.add_group(cgroup, description='CALIBRATION.EXTRACTION: '
                                    'CALIBRATION: EXTRACTION SETTINGS')

#    Whether extraction code is done in quick look mode (do not use for
#       final products)
CDict.add('QUICKLOOK', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('Whether extraction code is done in quick '
                       'look mode (do not use for final '
                       'products)'),
          long_description=('Quick-look mode: extraction skips the '
                            'barycentric correction, the wavelength solution '
                            'and the s1d and other products, and calibration '
                            'files are searched more loosely. Only for fast '
                            'checks; never for final products.'))

# Maximum fraction of unusable profile pixels allowed in a fit column
CDict.add('TRACE_NAN_FRAC', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Maximum missing profile fraction for a fit column',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'A column of an order is fitted only if at most '
                            'this fraction of its profile pixels is missing '
                            '(NaN); otherwise it is left as NaN.'))

# Fraction of pixels retained by the robust trimmed fit start
CDict.add('TRIM_KEEP', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Fraction of pixels retained by the fit start',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'Fraction (0-1) of the pixels of each column '
                            'kept by the trimmed starting fit (the pixels '
                            'with the largest residuals are dropped '
                            'repeatedly), which gives a start that ignores '
                            'cosmic rays and bad pixels.'))

# Number of iteratively reweighted least-squares passes
CDict.add('IRLS_ITER', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Number of robust extraction fit iterations',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'Number of iterations of the robust (iteratively '
                            'reweighted) fit that follows the trimmed start.'))

# Student-t degrees of freedom used by robust extraction fitting
CDict.add('FIT_NU', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Student-t degrees of freedom for extraction fitting',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'Degrees of freedom of the Student-t weights of '
                            'the robust fit. Small values down-weight '
                            'outliers strongly; large values tend to a '
                            'Gaussian (least-squares) fit.'))

# Initial readout-noise estimate used before the fit is refined
CDict.add('RON_START', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Initial readout-noise estimate in electrons',
          long_description=('Before the fit, the extraction models the '
                            'background between the orders with a coarse '
                            'NaN-aware median filter and measures the read '
                            'noise. Starting read noise (electrons) of the '
                            'noise fit and the noise used when the read '
                            'noise is not fitted (CAL.EXT.FIT_RON).'))

# Whether and how the readout-noise estimate is refined
CDict.add('FIT_RON', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='Fit readout noise from the science residuals',
          long_description=('If True, the extraction fits the read noise '
                            'that makes the residuals (image minus model) '
                            'one sigma wide and extracts again with it; '
                            'otherwise CAL.EXT.RON_START is used.'))
CDict.add('RON_STRIDE', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Spatial stride used by the readout-noise fit',
          long_description=('Spatial stride (pixels) used to subsample the '
                            'image when the read noise is fitted '
                            '(CAL.EXT.FIT_RON); larger is faster.'))
CDict.add('RON_LAG', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Pixel lag used by the between-order noise check',
          long_description=('Before the fit, the extraction models the '
                            'background between the orders with a coarse '
                            'NaN-aware median filter and measures the read '
                            'noise. Pixel lag of the pair differences '
                            'between pixels outside the orders used to '
                            'estimate the read noise between the orders.'))

# Straight-frame background model controls
CDict.add('BKG_BOX', value=None, dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description='Background median-filter box as rows and columns',
          long_description=('Before the fit, the extraction models the '
                            'background between the orders with a coarse '
                            'NaN-aware median filter and measures the read '
                            'noise. Median filter box [rows, columns] of the '
                            'background model. The box must be larger than '
                            'an order in rows so the orders do not leak into '
                            'the background.'))
CDict.add('BKG_STRIDE_FRAC', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Fraction of the background box used as grid stride',
          long_description=('Before the fit, the extraction models the '
                            'background between the orders with a coarse '
                            'NaN-aware median filter and measures the read '
                            'noise. Step of the coarse background grid as a '
                            'fraction of CAL.EXT.BKG_BOX (smaller is '
                            'smoother but slower).'))
CDict.add('MASK_NSIG1', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Sigma threshold that seeds hysteresis masking',
          long_description=('Before the fit, the extraction models the '
                            'background between the orders with a coarse '
                            'NaN-aware median filter and measures the read '
                            'noise. Hysteresis masking of outliers: pixels '
                            'more than this many sigma from the background '
                            'model seed the mask.'))
CDict.add('MASK_NSIG2', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Sigma threshold that grows hysteresis masking',
          long_description=('Before the fit, the extraction models the '
                            'background between the orders with a coarse '
                            'NaN-aware median filter and measures the read '
                            'noise. Hysteresis masking: pixels above this '
                            'many sigma are masked when they touch a pixel '
                            'above CAL.EXT.MASK_NSIG1.'))

# Robust ribbon-fit controls
CDict.add('FIT_ROBUST', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='Use robust reweighted simultaneous profile fitting',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'If True, use the robust reweighted fit with '
                            'residual clipping (slower, more resistant to '
                            'cosmic rays); otherwise a plain weighted fit.'))
CDict.add('FIT_NCLIP', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Number of residual clipping passes for robust fitting',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'Number of refit passes with residual clipping '
                            '(robust fit).'))
CDict.add('FIT_NSIG_CLIP', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Residual sigma threshold for fit clipping',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'Residual threshold in sigma above which a pixel '
                            'is clipped before the next refit pass.'))
CDict.add('FIT_ZP_MAD_CUT', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='MAD threshold for rejecting fit zero-point columns',
          long_description=('The model extraction fits each order ribbon of '
                            'the straightened image as the profiles of the '
                            'two fibers plus a zero point, column by column. '
                            'Columns whose fitted zero point differs from '
                            'the median by more than this many MADs are '
                            'rejected and refitted.'))

# Irregular spectrum-grid extraction controls
CDict.add('SAVGOL_WINDOW', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Local polynomial fitting window in pixels',
          long_description=('The final spectrum is extracted in the unshaped '
                            'science frame by a local weighted polynomial '
                            'fit (Savitzky-Golay like) of flux / profile '
                            'along x, onto the output grid. Width (pixels) '
                            'of the local fit window.'))
CDict.add('SAVGOL_POLYORDER', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Local polynomial degree for spectrum extraction',
          long_description=('The final spectrum is extracted in the unshaped '
                            'science frame by a local weighted polynomial '
                            'fit (Savitzky-Golay like) of flux / profile '
                            'along x, onto the output grid. Degree of the '
                            'local polynomial.'))
CDict.add('SAVGOL_CUT', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Local-fit support radius in window widths',
          long_description=('The final spectrum is extracted in the unshaped '
                            'science frame by a local weighted polynomial '
                            'fit (Savitzky-Golay like) of flux / profile '
                            'along x, onto the output grid. Radius of the '
                            'local fit, in window widths: samples further '
                            'away are not used.'))
CDict.add('SAVGOL_MINPTS', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Minimum extra samples required by local fits',
          long_description=('The final spectrum is extracted in the unshaped '
                            'science frame by a local weighted polynomial '
                            'fit (Savitzky-Golay like) of flux / profile '
                            'along x, onto the output grid. Minimum number '
                            'of samples beyond the polynomial degree needed '
                            'for a local fit; output points with fewer are '
                            'NaN.'))
CDict.add('SAVGOL_WEIGHT', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Local-fit distance weight, gauss or triangular',
          long_description=('The final spectrum is extracted in the unshaped '
                            'science frame by a local weighted polynomial '
                            'fit (Savitzky-Golay like) of flux / profile '
                            'along x, onto the output grid. Distance '
                            "weighting of the local fit: 'gauss' or "
                            "'triangular'."))
# Shape-transform spline order used by model extraction
CDict.add('SPLINE_ORDER', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Shape-transform spline order for model extraction',
          long_description=('Spline order of the shape transform used to '
                            'straighten the image for the model extraction '
                            "('spline3' for cubic, or an integer)."))

# Oversampling factor for the flat-response convolution grid (integer >= 1)
CDict.add('EXTRACTION_OVERSAMPLING', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Integer oversampling factor for the extracted spectrum'
                       ' and flat-response convolution grid; the output '
                       'x-grid has ncols * EXTRACTION_OVERSAMPLING points.'
                       'For example if the preprocessed e2ds has 4088 pixels,'
                       ' and EXTRACTION_OVERSAMPLING=2, the output will have '
                       '8176 pixels.'),
          long_description=('Oversampling of the extracted spectrum grid: '
                            'the output has ncols x this many points per '
                            'order (e.g. 4088 pixels and 2 gives 8176). The '
                            'flat response, SNR window '
                            '(CAL.FLAT.HALF_WINDOW) and wavelength solution '
                            'use the same grid.'))

# Half-zone extraction width left side (formally plage1)
CDict.add('RANGE1', value=None,
          dtype=dict, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('Half-zone extraction width left side '
                       '(formally plage1)'),
          long_description=('Half-width of the extraction zone on one side '
                            'of the order centre, per fiber. Only drawn on '
                            'the flat order edge plot; the model extraction '
                            'uses the fiber profiles instead.'))

# Half-zone extraction width right side (formally plage2)
CDict.add('RANGE2', value=None,
          dtype=dict, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('Half-zone extraction width right side '
                       '(formally plage2)'),
          long_description=('Half-width of the extraction zone on the other '
                            'side of the order centre, per fiber (see '
                            'CAL.EXT.RANGE1).'))

# Saturation level reached warning
CDict.add('QC_FLUX_MAX', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Saturation level reached warning',
          long_description=('Saturation level (per frame) recorded with the '
                            'extraction; the level for a combined file is '
                            'this times the number of frames. Only written '
                            'to the header and used for warnings.'))

# Define which extraction file (recipe definitons) linked to EXT_S1D_INTYPE
CDict.add('S1D_INFILE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define which extraction file (recipe '
                       'definitons) linked to EXT_S1D_INTYPE'),
          long_description=('Output file definition (recipe definitions) of '
                            'the extraction used to make the s1d spectra of '
                            'the leak correction (e.g. E2DSFF_FILE).'))

# Define the start s1d wavelength (in nm)
CDict.add('S1D_WAVESTART', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the start s1d wavelength '
                       '(in nm)'),
          long_description=('Start wavelength (nm) of the s1d spectra and of '
                            'the instrument range: also the lower bound of '
                            'the FP cavity fit in the wavelength solution '
                            'and of the telluric grids.'))

# Define the end s1d wavelength (in nm)
CDict.add('S1D_WAVEEND', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description='Define the end s1d wavelength (in nm)',
          long_description=('End wavelength (nm) of the s1d spectra and of '
                            'the instrument range (see '
                            'CAL.EXT.S1D_WAVESTART).'))

#  Define the s1d spectral bin for S1D spectra (nm) when uniform in wavelength
CDict.add('S1D_BIN_UWAVE', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the s1d spectral bin for S1D '
                       'spectra (nm) when uniform in '
                       'wavelength'),
          long_description=('Bin (nm) of the s1d spectra on a grid uniform '
                            'in wavelength.'))

#  Define the s1d spectral bin for S1D spectra (km/s) when uniform in velocity
CDict.add('S1D_BIN_UVEL', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the s1d spectral bin for '
                       'S1D spectra (km/s) when uniform in '
                       'velocity'),
          long_description=('Bin (km/s) of the s1d spectra on a grid uniform '
                            'in velocity; also the velocity step of the '
                            'telluric grids.'))

#  Define the s1d smoothing kernel for the transition between orders in pixels
CDict.add('S1D_EDGE_SSIZE', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description=('Define the s1d smoothing kernel '
                       'for the transition between '
                       'orders in pixels'),
          long_description=('Size (pixels) of the smoothing kernel of the '
                            'weights at the order edges when orders are '
                            'merged into the s1d, so overlapping orders '
                            'blend smoothly.'))

#    Define dprtypes to calculate berv for
CDict.add('ALLOWED_BERV_DPRTYPES', value=None,
          dtype=str, source=__NAME__, group=cgroup,
          description=('Define dprtypes to calculate '
                       'berv for'),
          long_description=('DPRTYPEs for which extraction computes the '
                            'barycentric correction (BERV). Other files get '
                            'no BERV.'))

#    Define which BERV calculation to use ('barycorrpy' or 'estimate' or 'None')
CDict.add('BERV_KIND', value=None, dtype=str, source=__NAME__,
          options=['barycorrpy', 'estimate', 'None'], group=cgroup,
          description=('Define which BERV calculation to use '
                       '(barycorrpy or estimate or None)'),
          long_description=('How the barycentric correction is computed: '
                            "'barycorrpy' (accurate, needs its IERS data), "
                            "'estimate' (faster, about CAL.EXT.BERV_EST_ACC "
                            "accuracy) or 'None' (no correction)."))

#   Define the barycorrpy iers file
CDict.add('BERV_IERS_FILE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the barycorrpy iers file',
          long_description=('IERS table file used by barycorrpy, in the '
                            'assets core/barycorrpy directory.'))

#    Define the accuracy of the estimate (for logging only) [m/s]
CDict.add('BERV_EST_ACC', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define the accuracy of the estimate '
                       '(for logging only) [m/s]'),
          long_description=('Accuracy (m/s) quoted in the log when the BERV '
                            'is an estimate; it does not change the '
                            'calculation.'))

# Define the order to plot in summary plots
CDict.add('PLOT_ORDER', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Define the order to plot in '
                       'summary plots'),
          long_description=('Order shown in the extraction plots and summary '
                            'plots (apero_extract and the flat response '
                            'plot).'))

# Define the wavelength lower bounds for s1d plots
#     (must be a string list of floats) defines the lower wavelength in nm
CDict.add('S1D_PLOT_ZOOM1', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description=('Define the wavelength lower '
                       'bounds for s1d plots (must be a '
                       'string list of floats) defines '
                       'the lower wavelength in nm'),
          long_description=('Lower wavelengths (nm) of the zoomed panels of '
                            'the s1d plots; one value per panel, matching '
                            'CAL.EXT.S1D_PLOT_ZOOM2.'))

# Define the wavelength upper bounds for s1d plots
#     (must be a string list of floats) defines the upper wavelength in nm
CDict.add('S1D_PLOT_ZOOM2', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description=('Define the wavelength upper '
                       'bounds for s1d plots (must be a '
                       'string list of floats) defines '
                       'the upper wavelength in nm'),
          long_description=('Upper wavelengths (nm) of the zoomed panels of '
                            'the s1d plots.'))

# Photometric bands to use in peak-2-peak calculation (and their definitions)
CDict.add('MEAS_SNR_PHOT_BANDS', value=apero_base.PHOT_BANDS,
          dtype=dict, source=__NAME__, group=cgroup,
          description='Photometric bands to use in peak-2-peak calculation '
                       '(and their definitions)',
          long_description=('Photometric bands {name: [start, end] nm} in '
                            'which the extraction measures the '
                            'point-to-point scatter (a noise metric recorded '
                            'in the header) and the telluric code builds its '
                            'band masks.'))

# =============================================================================
# CALIBRATION: THERMAL SETTINGS
# =============================================================================
cgroup = 'CAL.THERM'
CDict.add_group(cgroup, description='CALIBRATION.THERMAL: '
                                    'CALIBRATION: THERMAL SETTINGS')

# whether to apply the thermal correction to extractions
CDict.add('THERMAL_CORR', value=None, dtype=bool,
          source=__NAME__, user=True, active=False, group=cgroup,
          description='whether to apply the thermal correction '
                      'to extractions',
          long_description=('If True, extraction subtracts the thermal '
                            'background (made by apero_thermal) from '
                            'extracted spectra of the DPRTYPEs in '
                            'CAL.THERM.CORR_TYPE1/2. It is never applied to '
                            'flats or in quick-look mode.'))

# define whether to always extract thermals (i.e. overwrite existing files)
CDict.add('ALWAYS_EXTRACT', value=None,
          dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='define whether to always extract '
                      'thermals (i.e. overwrite existing '
                      'files)',
          long_description=('If True, apero_thermal extracts the dark files '
                            'again even when their extracted files already '
                            'exist. The --forceext argument takes '
                            'precedence.'))

# define DPRTYPEs we need to correct thermal background using
#  telluric absorption (TAPAS)
CDict.add('CORR_TYPE1', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('define DPRTYPEs we need to '
                       'correct thermal background using '
                       'telluric absorption (TAPAS)'),
          long_description=('Parts of DPRTYPE names (science, e.g. OBJ, '
                            'POLAR) corrected with thermal method 1, which '
                            'uses the telluric (TAPAS) absorption to measure '
                            'the thermal level. Thermal method 1 (science '
                            'DPRTYPEs, CAL.THERM.CORR_TYPE1) scales the '
                            'thermal background (from apero_thermal) to the '
                            'observation using the pixels of the scaling '
                            'order where the atmosphere is opaque (TAPAS '
                            'transmission), then subtracts it.'))

# define DPRTYPEs we need to correct thermal background using
#   method 2
CDict.add('CORR_TYPE2', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('define DPRTYPEs we need to '
                       'correct thermal background '
                       'using method 2'),
          long_description=('Parts of DPRTYPE names (calibrations, e.g. FP, '
                            'HC, FLAT) corrected with thermal method 2. '
                            'Thermal method 2 (calibration DPRTYPEs, '
                            'CAL.THERM.CORR_TYPE2) scales the thermal '
                            'background using the lower envelope of the '
                            'spectrum in the scaling order, then subtracts '
                            'it.'))

# define the order to perform the thermal background scaling on
CDict.add('SCALE_ORDER', value=None, dtype=int, source=__NAME__,
          group=cgroup,
          description=('define the order to perform the thermal '
                       'background scaling on'),
          long_description=('Order (normally the reddest) in which the '
                            'thermal background is scaled to the '
                            'observation, for both thermal methods.'))

# width of the median filter used for the background
CDict.add('FILT_WID', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('width of the median filter used for '
                       'the background'),
          long_description=('Width (pixels) of the median filter used to '
                            'find the lower envelope of the spectrum in '
                            'thermal method 2, and the low-pass filter width '
                            'of the excess emissivity correction.'))

# define thermal limit - below this we do not correct thermal emission
#   because we know from first principles that it should be too small
CDict.add('MIN_WAVE_LIM', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='define thermal limit - below this '
                      'we do not correct thermal emission '
                      'because we know from first principles '
                      'that it should be too small',
          long_description=('Wavelength (nm) below which no thermal '
                            'correction is applied, because the thermal '
                            'emission is negligible there.'))

# define thermal red limit (in nm)
CDict.add('RED_WAVE_LIM', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='define thermal red limit (in nm)',
          long_description=('Red wavelength limit (nm) of the scaling domain '
                            'of both thermal methods (the red end of the '
                            'TAPAS model for method 1).'))

# define thermal blue limit (in nm)
CDict.add('BLUE_WAVE_LIM', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='define thermal blue limit (in nm)',
          long_description=('Thermal method 2 (calibration DPRTYPEs, '
                            'CAL.THERM.CORR_TYPE2) scales the thermal '
                            'background using the lower envelope of the '
                            'spectrum in the scaling order, then subtracts '
                            'it. Blue wavelength limit (nm) of the scaling '
                            'domain.'))

# maximum tapas transmission to be considered completely opaque for the
# purpose of background determination in last order.
CDict.add('THRES_TAPAS', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('maximum tapas transmission to be '
                       'considered completely opaque for '
                       'the purpose of background '
                       'determination in last order.'),
          long_description=('Thermal method 1 (science DPRTYPEs, '
                            'CAL.THERM.CORR_TYPE1) scales the thermal '
                            'background (from apero_thermal) to the '
                            'observation using the pixels of the scaling '
                            'order where the atmosphere is opaque (TAPAS '
                            'transmission), then subtracts it. Maximum TAPAS '
                            'transmission for a pixel to count as opaque and '
                            'be used to measure the scale.'))

# define the percentile to measure the background for correction type 2
CDict.add('ENVELOPE_PTILE', value=None,
          dtype=float, source=__NAME__,
          minimum=0, maximum=100, group=cgroup,
          description=('define the percentile to '
                       'measure the background for '
                       'correction type 2'),
          long_description=('Thermal method 2 (calibration DPRTYPEs, '
                            'CAL.THERM.CORR_TYPE2) scales the thermal '
                            'background using the lower envelope of the '
                            'spectrum in the scaling order, then subtracts '
                            'it. Percentile (0-100) of the spectrum taken as '
                            'its lower envelope (the thermal level).'))

# define the order to plot on the thermal debug plot
CDict.add('PLOT_START_ORDER', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description=('define the order to plot on the '
                       'thermal debug plot'),
          long_description='First order shown on the thermal debug plot.')

# define the dprtypes for which to apply the excess emissivity file
CDict.add('EXCESS_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('define the dprtypes for which '
                       'to apply the excess emissivity '
                       'file'),
          long_description=('DPRTYPEs of the thermal files (e.g. '
                            'DARK_DARK_TEL) to which the excess emissivity '
                            'correction (CAL.THERM.EXCESS_EMISSIVITY_FILE) '
                            'is applied.'))

# define the thermal emissivity file
CDict.add('EXCESS_EMISSIVITY_FILE',
          value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='define the thermal '
                      'emissivity file',
          long_description=('Table (csv) of the excess emissivity, in the '
                            'calibration assets directory, added to the '
                            'thermal of the CAL.THERM.EXCESS_DPRTYPES files '
                            '(e.g. telescope emission missing from internal '
                            'darks).'))

# =============================================================================
# CALIBRATION: WAVE GENERAL SETTINGS
# =============================================================================
cgroup = 'CAL.WAVE.GEN'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_GENERAL: '
                                    'CALIBRATION: WAVE EA GENERAL SETTINGS')

# Define the coefficients of the fit of wavelength vs d
CDict.add('CAVITY_LL_FILE', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description=('Define the coefficients of the fit of '
                       'wavelength vs d'),
          long_description=('File name (in the wavelength assets directory) '
                            'of the coefficients of the FP cavity length as '
                            'a function of wavelength. The static wavelength '
                            'stage writes it; the wavelength solution reads '
                            'it as its starting cavity. If unset, the static '
                            'stage does not write it.'))

# Define wave reference fiber (controller fiber)
CDict.add('REF_FIBER', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define wave reference fiber (controller '
                      'fiber)',
          long_description=('Fiber whose wavelength solution is the '
                            'reference (controller) for the others (e.g. '
                            'AB): the other fibers are matched to it, and '
                            'later recipes (telluric, templates) use its '
                            'solution.'))

# Define the wave solution polynomial fit degree
CDict.add('WAVESOL_FIT_DEG', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          minimum=0, maximum=20,
          description='Define the wave solution '
                      'polynomial fit degree',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Degree of '
                            'the polynomial in pixel fitted to the line '
                            'positions of each order.'))

# Define the cavity fit polynomial fit degree for wave solution
#   Note default: 9 for spirou  3 for NIRPS
CDict.add('CAVITY_FIT_DEG', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          minimum=0, maximum=20,
          description='Define the cavity fit polynomial '
                      'fit degree for wave solution',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Degree of '
                            'the Chebyshev polynomial of the FP cavity '
                            'length against wavelength; also the default '
                            'when a wavelength file has no cavity '
                            'coefficients.'))

# Define the number of sigmas to use in wave sol robust fits
CDict.add('NSIG_CUT', value=None, dtype=int, source=__NAME__,
          group=cgroup, minimum=0, maximum=20,
          description='Define the number of sigmas to use in wave '
                      'sol robust fits',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Sigma '
                            'clipping threshold of the robust polynomial '
                            'fits (per-order solution and cavity).'))

# Define the sigma cut used when correcting FP peak numbers order-to-order
CDict.add('FP_COUNT_CORR_NSIGCUT', value=None, dtype=float,
          source=__NAME__, group=cgroup, minimum=0,
          description='Define the sigma cut used when correcting FP '
                      'peak numbers order-to-order',
          long_description=('The FP peak numbers are checked from order to '
                            'order and orders whose peaks were miscounted '
                            'are corrected. Sigma cut of the robust fit used '
                            'for that check.'))

# Define the polynomial degree used when correcting FP peak numbers
CDict.add('FP_COUNT_CORR_FIT_DEG', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=1, maximum=20,
          description='Define the polynomial degree used when '
                      'correcting FP peak numbers order-to-order',
          long_description=('Degree of the polynomial across orders used to '
                            'check and correct FP peak numbers (see '
                            'CAL.WAVE.GEN.FP_COUNT_CORR_NSIGCUT).'))

# Define the maximum correction attempts for FP peak-number correction
CDict.add('FP_COUNT_CORR_MAX_TRIES', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=1,
          description='Define the maximum number of attempts when '
                      'correcting FP peak numbers order-to-order',
          long_description=('Maximum number of passes of the FP peak-number '
                            'correction.'))

# Define the minimum number of HC lines in an order to try to find
#   absolute numbering
CDict.add('MIN_HC_LINES', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=1,
          description='Define the minimum number of HC lines '
                      'in an order to try to find absolute '
                      'numbering',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). An order '
                            'needs more than this many valid HC lines to fix '
                            'its absolute FP peak numbering from the HC; '
                            'otherwise its numbering comes from the '
                            'neighbouring orders.'))

# Define the minimum number of FP lines in an order to try to find
#   absolute numbering
CDict.add('MIN_FP_LINES', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=1,
          description='Define the minimum number of FP lines '
                      'in an order to try to find absolute '
                      'numbering',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Minimum '
                            'number of valid FP lines for an order to be '
                            'fitted; orders with fewer are skipped '
                            '(warning).'))

# Define the maximum offset in FP peaks to explore when FP peak counting
CDict.add('MAX_FP_COUNT_OFFSET', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          minimum=1,
          description='Define the maximum offset in FP '
                      'peaks to explore when FP peak '
                      'counting',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Largest '
                            'offset in FP peak number (+/-) tried when '
                            'matching the FP peak numbering of an order to '
                            'its HC lines.'))

# Define the number of iterations required to converge the FP peak counting
#   offset loop
CDict.add('FP_COUNT_OFFSET_ITRS', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          minimum=1,
          description='Define the number of iterations '
                      'required to converge the FP '
                      'peak counting offset loop',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Number of '
                            'iterations of the FP peak-number offset search.'))

# Define the number of iterations required to converge on a cavity fit
#  (first time this is done)
CDict.add('CAVITY_FIT_ITRS1', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          minimum=1,
          description='Define the number of iterations '
                      'required to converge on a cavity '
                      'fit (first time this is done)',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Number of '
                            'iterations of the first cavity fit (per order, '
                            'with the HC lines).'))

# Define the required precision that the cavity width change must converge
#   to (will be a fraction of the error)
CDict.add('DCAVITY_ERR_THRES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0,
          description='Define the required precision'
                      ' that the cavity width change'
                      ' must converge  to (will be '
                      'a fraction of the error)',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). The global '
                            'cavity fit repeats until the change of the '
                            'cavity width is below this fraction of its '
                            'error (at most 20 times).'))

# Define the number of iterations required to converge on a cavity fit
#  (second time this is done)
CDict.add('CAVITY_FIT_ITRS2', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          minimum=1,
          description='Define the number of iterations '
                      'required to converge on a cavity '
                      'fit (second time this is done)',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Number of '
                            'iterations of the second (global) cavity fit '
                            'with all orders.'))

# Define the odd ratio that is used in generating the weighted mean
CDict.add('HC_VEL_ODDRATIO', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0,
          description='Define the odd ratio that is used '
                      'in generating the weighted mean',
          long_description=('apero_wave_ref and apero_wave_night fit the '
                            'wavelength solution order by order from the HC '
                            'lines (absolute wavelengths) and the FP lines '
                            '(FP peak number and cavity length). Odd ratio '
                            '(prior probability of an outlier) of the '
                            'weighted mean of the HC line velocity residuals '
                            'used to measure the HC/FP offset.'))

# Define orders that we cannot fit HC or FP lines to (list of strings)
CDict.add('REMOVE_ORDERS', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description='Define orders that we cannot fit HC '
                      'or FP lines to (list of strings)',
          long_description=('Orders where no HC or FP line can be fitted '
                            '(e.g. fully absorbed or outside the lamp '
                            'range); the wavelength solution skips them and '
                            'fills them from the global fit.'))

# define the wave fiber comparison plot order number
CDict.add('FIBER_COMP_PLOT_ORD', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description=('define the wave fiber '
                       'comparison plot order number'),
          long_description=('Order shown on the plot comparing the solutions '
                            'of the fibers.'))

# Define the line list file (located in the DRS_WAVE_DATA directory)
CDict.add('LINELIST_FILE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the line list file (located in '
                       'the DRS_WAVE_DATA directory)'),
          long_description=('Line list of the HC lamp (in the wavelength '
                            'assets directory) with the wavelengths and '
                            'amplitudes of the lines used to fit the HC '
                            'spectra.'))

# Define the line list file format (must be astropy.table format)
CDict.add('LINELIST_FMT', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the line list file format (must '
                       'be astropy.table format)'),
          long_description=('Table format of CAL.WAVE.GEN.LINELIST_FILE as '
                            'understood by astropy.table (e.g. ascii.csv).'))

# Define the line list file column names
# and must be equal to the number of columns in file)
CDict.add('LINELIST_COLS', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define the line list file column '
                       'names and must be equal to the number '
                       'of columns in file)'),
          long_description=('Column names of CAL.WAVE.GEN.LINELIST_FILE; '
                            'must match the number of columns in the file.'))

# Define the line list file row the data starts
CDict.add('LINELIST_START', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Define the line list file row the '
                       'data starts'),
          long_description=('Row of CAL.WAVE.GEN.LINELIST_FILE where the '
                            'data start.'))

# Define the line list file wavelength column and amplitude column
#  Must be in WAVE_LINELIST_COLS
CDict.add('LINELIST_WAVECOL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the line list file '
                       'wavelength column and amplitude '
                       'column Must be in '
                       'WAVE_LINELIST_COLS'),
          long_description=('Column of the line list holding the wavelength '
                            '(nm); must be one of '
                            'CAL.WAVE.GEN.LINELIST_COLS.'))
CDict.add('LINELIST_AMPCOL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the line list file amplitude column',
          long_description=('Column of the line list holding the line '
                            'amplitude; must be one of '
                            'CAL.WAVE.GEN.LINELIST_COLS.'))

# define whether to always extract HC/FP files in the wave code (even if they
#    have already been extracted
CDict.add('ALWAYS_EXTRACT', value=None, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='define whether to always extract '
                      'HC/FP files in the wave code '
                      '(even if they',
          long_description=('If True, apero_wave_ref and apero_wave_night '
                            'extract the HC and FP files again even when '
                            'their extracted files already exist. The '
                            '--forceext argument takes precedence.'))


# =============================================================================
# CALIBRATION: WAVE LINES REFERENCE SETTINGS
# =============================================================================
cgroup = 'CAL.WAVE.LL'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_LINES_REFERENCE: '
                                    'CALIBRATION: WAVE LINES REFERENCE '
                                    'SETTINGS')

# min SNR to consider the line (for HC)
CDict.add('NSIG_MIN_HC', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description='min SNR to consider the line',
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. An HC line whose fitted '
                            'amplitude is below this many sigma is flagged '
                            'as invalid (NaN); it stays in the table so all '
                            'tables have the same length.'))

# min SNR to consider the line (for FP)
CDict.add('NSIG_MIN_FP', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description='min SNR to consider the line',
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. An FP line whose fitted '
                            'amplitude is below this many sigma is flagged '
                            'as invalid (NaN).'))

# minimum distance to the edge of the array to consider a line
CDict.add('REF_EDGE_WMAX', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('minimum distance to the edge of the '
                       'array to consider a line'),
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. Lines closer than this '
                            'many pixels to either edge of the detector are '
                            'dropped.'))

# value in pixel (+/-) for the box size around each HC line to perform fit
CDict.add('REF_HC_BOXSIZE', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('value in pixel (+/-) for the box size '
                       'around each HC line to perform fit'),
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. Half width (pixels) of the '
                            'window around each expected HC line in which '
                            'the line is fitted.'))

# get valid hc dprtypes
CDict.add('REF_HC_FIBTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='get valid hc dprtypes',
          long_description=('DPRTYPE fiber types that hold an HC lamp '
                            'spectrum; their line list is built from the HC '
                            'line list (CAL.WAVE.GEN.LINELIST_FILE).'))

# get valid fp dprtypes
CDict.add('REF_FP_FIBTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          long_description=('DPRTYPE fiber types that hold an FP spectrum; '
                            'their line list is built from the FP peak '
                            'numbers and the cavity length.'))

# get the degree to fix reference wavelength to in hc mode
CDict.add('REF_FITDEG', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description=('get the degree to fix reference wavelength '
                       'to in hc mode'),
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. Degree of the polynomial '
                            'fitted to pixel against wavelength in each '
                            'order to predict the pixel position of each '
                            'catalogue HC line.'))

# define the lowest N for fp peaks
CDict.add('REF_FP_NLOW', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description='define the lowest N for fp peaks',
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. Lowest FP peak number '
                            '(interference order) considered; must be below '
                            'the lowest peak number on the detector.'))

# define the highest N for fp peaks
CDict.add('REF_FP_NHIGH', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description='define the highest N for fp peaks',
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. Highest FP peak number '
                            'considered; must be above the highest peak '
                            'number on the detector.'))

# define the number of iterations required to do the FP polynomial inversion
CDict.add('REF_FP_POLYINV', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description=('define the number of iterations '
                       'required to do the FP polynomial '
                       'inversion'),
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. Number of iterations used '
                            'to invert the cavity polynomial (find the '
                            'wavelength of each FP peak number).'))

# define the guess HC exponetial width [pixels]
CDict.add('REF_HC_GUESS_EWID', value=None, dtype=float,
          source=__NAME__, minimum=0, group=cgroup,
          description=('define the guess HC exponetial '
                       'width [pixels]'),
          long_description=('The HC and FP line lists (HCLINES/FPLINES '
                            'tables) are built for each fiber from the '
                            'extracted HC and FP spectra and a first-guess '
                            'wavelength solution. First-guess e-width '
                            '(pixels) of the Gaussian fitted to each HC '
                            'line; fits with a width outside 0.5 to 2 times '
                            'this value are rejected.'))

# Define the fiber offset (in pixels) away from reference fiber
CDict.add('FIBER_OFFSET_MOD', value=None,
          dtype=dict, dtypei=float,
          source=__NAME__, group=cgroup,
          description='Define the fiber offset (in pixels) '
                      'away from reference fiber',
          long_description=('Per-fiber pixel offset applied to the reference '
                            'fiber wavelength solution before it is used as '
                            'the first guess of another fiber. Use when '
                            'fibers are shifted on the detector; 0 for none.'))

# Define the fiber scale factor from reference fiber
CDict.add('FIBER_SCALE_MOD', value=None,
          dtype=dict, dtypei=float,
          source=__NAME__, group=cgroup,
          description='Define the fiber scale factor '
                      'from reference fiber',
          long_description=('Per-fiber pixel scale applied to the reference '
                            'fiber wavelength solution before it is used as '
                            'the first guess of another fiber; 1 for none.'))

# =============================================================================
# CALIBRATION: WAVE RESOLUTION MAP SETTINGS
# =============================================================================
cgroup = 'CAL.WAVE.RESMAP'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_RES_MAP: '
                                    'CALIBRATION: WAVE RESOLUTION MAP SETTINGS')

# define the number of bins in order direction to use in the resolution map
CDict.add('ORDER_BINS', value=None, dtype=int, source=__NAME__, minimum=1,
          group=cgroup,
          description='define the number of bins in '
                      'order direction to use in the '
                      'resolution map',
          long_description=('apero_wave_ref builds a resolution map: the HC '
                            'lines are stacked in a grid of cells (orders x '
                            'pixel position) and a line profile is fitted in '
                            'each cell. Number of cells along the order '
                            'direction.'))

# define the number of bins in spatial direction to use in the resolution map
CDict.add('SPATIAL_BINS', value=None,
          dtype=int, source=__NAME__, minimum=1,
          group=cgroup,
          description='define the number of bins in '
                      'spatial direction to use in the '
                      'resolution map',
          long_description=('apero_wave_ref builds a resolution map: the HC '
                            'lines are stacked in a grid of cells (orders x '
                            'pixel position) and a line profile is fitted in '
                            'each cell. Number of cells along the pixel '
                            '(spatial) direction.'))

# define the low pass filter size for the HC E2DS file in the resolution map
CDict.add('FILT_SIZE', value=None,
          dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description='define the low pass filter size '
                      'for the HC E2DS file in the '
                      'resolution map',
          long_description=('apero_wave_ref builds a resolution map: the HC '
                            'lines are stacked in a grid of cells (orders x '
                            'pixel position) and a line profile is fitted in '
                            'each cell. Size (pixels) of the low-pass filter '
                            'subtracted from each HC order to remove the '
                            'continuum before the lines are stacked.'))

# define the broad resolution map velocity cut off (in km/s)
CDict.add('VEL_CUTOFF1', value=None,
          dtype=float, source=__NAME__, minimum=0,
          group=cgroup,
          description='define the broad resolution map '
                      'velocity cut off (in km/s)',
          long_description=('apero_wave_ref builds a resolution map: the HC '
                            'lines are stacked in a grid of cells (orders x '
                            'pixel position) and a line profile is fitted in '
                            'each cell. Lines are first kept within this '
                            'velocity (km/s) of their centre (broad window).'))

# define the tight resolution map velocity cut off (in km/s)
CDict.add('VEL_CUTOFF2', value=None,
          dtype=float, source=__NAME__, minimum=0,
          group=cgroup,
          description='define the tight resolution map '
                      'velocity cut off (in km/s)',
          long_description=('apero_wave_ref builds a resolution map: the HC '
                            'lines are stacked in a grid of cells (orders x '
                            'pixel position) and a line profile is fitted in '
                            'each cell. Then only points within this '
                            'velocity (km/s) of the line centre enter the '
                            'profile fit (tight window).'))

# =============================================================================
# CALIBRATION: WAVE CCF SETTINGS
# =============================================================================
cgroup = 'CAL.WAVE.CCF'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_CCF: '
                                    'CALIBRATION: WAVE CCF SETTINGS')

#   The value of the noise for wave dv rms calculation
#       snr = flux/sqrt(flux + noise^2)
CDict.add('NOISE_SIGDET', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,

          description=('The value of the noise for wave '
                       'dv rms calculation '
                       '\n\tsnr = flux/sqrt(flux + '
                       'noise^2)'),
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Read noise (electrons) '
                            'used in the CCF photon-noise estimate: snr = '
                            'flux / sqrt(flux + noise^2).'))

#   The size around a saturated pixel to flag as unusable for wave dv rms
#      calculation
CDict.add('NOISE_BOXSIZE', value=None, dtype=int,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('The size around a saturated pixel '
                       'to flag as unusable for wave dv '
                       'rms calculation'),
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Pixels within this '
                            'distance of a saturated pixel are not used.'))

#   The maximum flux for a good (unsaturated) pixel for wave dv rms calculation
CDict.add('NOISE_THRES', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('The maximum flux for a good '
                       '(unsaturated) pixel for wave dv '
                       'rms calculation'),
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Flux above which a '
                            'pixel is treated as saturated.'))

#   The CCF step size to use for the FP CCF
CDict.add('STEP', value=None, dtype=float, source=__NAME__,
          minimum=0.0, group=cgroup,
          description='The CCF step size to use for the FP CCF',
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Velocity step (km/s) '
                            'of the CCF.'))

#   The CCF width size to use for the FP CCF
CDict.add('WIDTH', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description='The CCF width size to use for the FP CCF',
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Half width (km/s) of '
                            'the CCF around CAL.WAVE.CCF.TARGET_RV.'))

#   The target RV (CCF center) to use for the FP CCF
CDict.add('TARGET_RV', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('The target RV (CCF center) to use for '
                       'the FP CCF'),
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Centre (km/s) of the '
                            'CCF; 0 for an FP.'))

#  The filename of the CCF Mask to use for the FP CCF
CDict.add('MASK', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description=('The filename of the CCF Mask to use for '
                       'the FP CCF'),
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. File name of the FP '
                            'mask (in the assets CCF mask directory, '
                            'CAL.WAVE.CCF.MASK_PATH). If '
                            'CAL.WAVE.CCF.UPDATE_MASK is True, '
                            'apero_wave_ref rewrites it from the new cavity.'))

# Define the wavelength units for the mask for the FP CCF
CDict.add('MASK_UNITS', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the wavelength units for '
                       'the mask for the FP CCF'),
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Wavelength units of '
                            'the mask file (e.g. nm).'))

# Define the ccf mask path the FP CCF
CDict.add('MASK_PATH', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the ccf mask path the FP CCF',
          long_description=('Subdirectory of the assets directory holding '
                            'the CCF masks.'))

#  Define the width of the template line (if 0 use natural)
CDict.add('MASK_WIDTH', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define the width of the template '
                       'line (if 0 use natural)'),
          long_description=('The wavelength recipes cross-correlate each '
                            'fiber FP spectrum with an FP line mask (FP '
                            'CCF); this measures the drift between fibers '
                            'and the simultaneous FP. Width (km/s) of each '
                            'mask line; 0 uses the natural line width. Saved '
                            'in the CCF header.'))

#  Define the number of orders (from zero to ccf_num_orders_max) to use
#      to calculate the FP CCF
CDict.add('NORD_MAX', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description=('Define the number of orders (from '
                       'zero to ccf_num_orders_max) to use '
                       'to calculate the FP CCF'),
          long_description=('The FP CCF of the wavelength recipes only '
                            'uses orders 0 to this number - 1; the higher '
                            'orders are left out (NaN) of the per-order CCF '
                            'and of the stacked CCF. Also written to the CCF '
                            'header (KW_CCF_NMAX).'))

#  Define whether to regenerate the fp mask (WAVE_CCF_MASK) when we
#      update the cavity width in the reference wave solution recipe
CDict.add('UPDATE_MASK', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('Define whether to regenerate the '
                       'fp mask (WAVE_CCF_MASK) when we '
                       'update the cavity width in the '
                       'reference wave solution recipe'),
          long_description=('If True, apero_wave_ref writes a new FP mask '
                            '(CAL.WAVE.CCF.MASK) from the new cavity width. '
                            'The mask is written into the assets directory.'))

# define the width of the lines in the smart mask [km/s]
CDict.add('SMART_MASK_WID', value=None,
          dtype=float, source=__NAME__,
          minimum=0, group=cgroup,
          description=('define the width of the lines '
                       'in the smart mask [km/s]'),
          long_description=('Width (km/s) of each line of the FP mask '
                            'written by apero_wave_ref.'))

# define the minimum wavelength for the smart mask [nm]
CDict.add('SMART_MASK_MINLAM', value=None,
          dtype=float, source=__NAME__,
          minimum=0, group=cgroup,
          description=('define the minimum wavelength '
                       'for the smart mask [nm]'),
          long_description=('Shortest wavelength (nm) of the FP mask written '
                            'by apero_wave_ref.'))

# define the maximum wavelength for the smart mask [nm]
CDict.add('SMART_MASK_MAXLAM', value=None,
          dtype=float, source=__NAME__,
          minimum=0, group=cgroup,
          description=('define the maximum wavelength '
                       'for the smart mask [nm]'),
          long_description=('Longest wavelength (nm) of the FP mask written '
                            'by apero_wave_ref.'))

# define a trial minimum FP N value (should be lower than true
#     minimum FP N value)
CDict.add('SMART_MASK_TRIAL_NMIN',
          value=None, dtype=int, source=__NAME__,
          minimum=0, group=cgroup,
          description='define a trial minimum FP '
                      'N value (should be lower '
                      'than true minimum FP N '
                      'value)',
          long_description=('Lowest trial FP peak number used to build the '
                            'FP mask; must be below the true lowest peak '
                            'number. Peaks outside the wavelength range are '
                            'cut later.'))

# define a trial maximum FP N value (should be higher than true
#     maximum FP N value)
CDict.add('SMART_MASK_TRIAL_NMAX',
          value=None, dtype=int, source=__NAME__,
          minimum=0, group=cgroup,
          description=('define a trial maximum FP '
                       'N value (should be higher '
                       'than true maximum FP N '
                       'value)'),
          long_description=('Highest trial FP peak number used to build the '
                            'FP mask; must be above the true highest peak '
                            'number.'))

# define the converges parameter for dwave in smart mask generation
CDict.add('SMART_MASK_DWAVE_THRES',
          value=None, dtype=float,
          source=__NAME__, minimum=0,
          group=cgroup,
          description=('define the converges '
                       'parameter for dwave '
                       'in smart mask '
                       'generation'),
          long_description=('Convergence threshold (nm) of the iteration '
                            'that finds the wavelength of each FP peak from '
                            'the cavity polynomial when building the mask.'))

# define the quality control threshold from RV of CCF FP between reference
#    fiber and other fibers, above this limit fails QC [m/s]
CDict.add('RV_THRES_QC', value=None, dtype=float,
          source=__NAME__, minimum=0, group=cgroup,
          description=('define the quality control '
                       'threshold from RV of CCF FP between '
                       'reference fiber and other fibers, '
                       'above this limit fails QC [m/s]'),
          long_description=('Quality control of the wavelength solution '
                            '(m/s). The velocity offset between each fiber '
                            'and the reference fiber, measured from the FP '
                            'lines, must be below this value. The median '
                            'per-order FP CCF RV difference must be below 10 '
                            'times this value.'))

# =============================================================================
# CALIBRATION: WAVE HC SETTINGS
# =============================================================================
cgroup = 'CAL.WAVE.HC'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_HC: '
                                    'CALIBRATION: WAVE HC SETTINGS')

# Defines the dv span for PLOT_WAVE_HC_RESMAP debug plot, should be a
#    string list containing a min and max dv value
CDict.add('RESMAP_DVSPAN', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description=('Defines the dv span for '
                       'PLOT_WAVE_HC_RESMAP debug plot, '
                       'should be a string list '
                       'containing a min and max dv '
                       'value'),
          long_description=('Velocity span (km/s, min and max) of the old '
                            'WAVE_HC_RESMAP debug plot. That plot function '
                            'is no longer called, so this currently has no '
                            'effect.'))

# Defines the x limits for PLOT_WAVE_HC_RESMAP debug plot, should be a
#   string list containing a min and max x value
CDict.add('RESMAP_XLIM', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description=('Defines the x limits for '
                       'PLOT_WAVE_HC_RESMAP debug plot, '
                       'should be a string list containing '
                       'a min and max x value'),
          long_description=('X-axis limits (km/s) of the old WAVE_HC_RESMAP '
                            'debug plot. That plot function is no longer '
                            'called, so this currently has no effect.'))

# Defines the y limits for PLOT_WAVE_HC_RESMAP debug plot, should be a
#   string list containing a min and max y value
CDict.add('RESMAP_YLIM', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description=('Defines the y limits for '
                       'PLOT_WAVE_HC_RESMAP debug plot, '
                       'should be a string list containing a '
                       'min and max y value'),
          long_description=('Y-axis limits (normalised flux, min and max) of '
                            'the line-profile panels of the WAVE_RESMAP '
                            'debug plot made with the resolution map in '
                            'apero_wave_ref.'))

# Define whether to fit line profiles with "gaussian" or "super-gaussian"
CDict.add('RESMAP_FITTYPE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define whether to fit line '
                      'profiles with "gaussian" or '
                      '"super-gaussian"',
          long_description=('Profile fitted to the stacked HC lines of each '
                            'resolution map cell: "gaussian" or '
                            '"super-gaussian" (a Gaussian with a free '
                            'exponent). The fitted width gives the '
                            'resolution stored in the resolution map.'))

# =============================================================================
# CALIBRATION: WAVE LITTROW SETTINGS
# =============================================================================
cgroup = 'CAL.WAVE.LIT'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_LITTROW: '
                                    'CALIBRATION: WAVE LITTROW SETTINGS')

#   Maximum littrow Deviation from wave solution (at x cut points)
CDict.add('QC_DEV_MAX', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Maximum littrow Deviation from '
                       'wave solution (at x cut points)'),
          long_description=('Sets the y-axis range (+/- this value) of the '
                            'Littrow check plot (WAVE_LITTROW_CHECK). The '
                            'old quality control on the Littrow deviation is '
                            'no longer applied.'))

# =============================================================================
# CALIBRATION: WAVE FP SETTINGS
# =============================================================================
cgroup = 'CAL.WAVE.FP'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_FP: '
                                    'CALIBRATION: WAVE FP SETTINGS')

# Define the initial value of FP effective cavity width 2xd in nm
CDict.add('DOPD0', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the initial value of FP effective '
                       'cavity width 2xd in nm'),
          long_description=('Pedestal (nm) of the FP effective cavity width '
                            '2d: the cavity polynomial is fitted relative to '
                            'this value. The wavelength of FP peak number N '
                            'is (cavity + DOPD0) / N. When a cavity file is '
                            'loaded, the value stored in its header replaces '
                            'this one.'))

#  Define the polynomial fit degree between FP line numbers and the
#      measured cavity width for each line
CDict.add('CAVFIT_DEG', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('Define the polynomial fit degree '
                       'between FP line numbers and the '
                       'measured cavity width for each line'),
          long_description=('Degree of the Chebyshev fit of the cavity '
                            'length against wavelength used when the FP line '
                            'list is built.'))

# define the dprtype for generating FPLINES (string list)
CDict.add('DPRLIST', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('define the dprtype for generating '
                       'FPLINES (string list)'),
          long_description=('DPRTYPEs for which FP line tables (FPLINES) are '
                            'made when files are extracted or leak-corrected '
                            '(e.g. OBJ_FP); other types get none.'))

# define the override for reference fiber for generating FPLINES
#    None for no override
CDict.add('FIBER_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Fibers for which FP line tables (FPLINES) are made',
          long_description=('Fibers for which FP line tables are made at '
                            'extraction. A fiber not in this list is '
                            'replaced by the reference FP fiber, and FPLINES '
                            'are only made for that fiber.'))

# =============================================================================
# OBJ.LIST: OBJECT LIST SETTINGS
# =============================================================================
cgroup = 'OBJ.LIST'
CDict.add_group(cgroup, description='CALIBRATION.WAVE_NIGHT: '
                                    'CALIBRATION: WAVE NIGHT SETTINGS')

 
# Define the bad list header key
CDict.add('REJECT_DRS_HKEY', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the bad list header key')

# Define the bad list google spreadsheet value column
CDict.add('REJECT_VALCOL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the bad list google '
                      'spreadsheet value column')

# Define the bad list google spreadsheet mask column for preprocessing
CDict.add('REJECT_MASKCOL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the bad list google '
                      'spreadsheet mask column for '
                      'preprocessing')

# Define the google sheet to use for update the reject list
CDict.add('RLIST_GSHEET_URL', value=None,
          dtype=str, source=__NAME__, group=cgroup,
          description=('Define the google sheet to use '
                       'for crossmatch'))

# Define the google sheet id to use for update the reject list
CDict.add('RLIST_GSHEET_MAINLIST_ID', value=None,
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the google sheet '
                      'objname list main list id '
                      'number')

# Define the google sheet name to use for the reject list
CDict.add('RLIST_GSHEET_SHEETNAME',
          value=None,
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the google sheet name'
                      ' to use for the reject list')


# =============================================================================
# OBJECT: SKY CORR SETTINGS
# =============================================================================
cgroup = 'OBJ.SKY_CORR'
CDict.add_group(cgroup, description='OBJECT.SKY_CORR: '
                                    'OBJECT: SKY CORR SETTINGS')

# the OUTPUT type (KW_OUTPUT header key) and DrsFitsFile name required for
#   input sky files
CDict.add('SKYMODEL_FILETYPE', value=None, dtype=str,
          source=__NAME__,
          description='the OUTPUT type (KW_OUTPUT header key) '
                      'and DrsFitsFile name required for '
                      'input sky files')

# Define the order to get the snr from (for input data qc check)
CDict.add('MODEL_EXT_SNR_ORDER', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description='Define the order to get the '
                      'snr from (for input data qc '
                      'check)')

# Define the minimum exptime to use a sky in the model [s]
CDict.add('MODEL_MIN_EXPTIME', value=None,
          dtype=float, source=__NAME__, minimum=0,
          group=cgroup,
          description='Define the minimum exptime to use a '
                      'sky in the model [s]')

# Define the maximum number of files to have open simultaneously
CDict.add('MODEL_MAX_OPEN_FILES', value=None,
          dtype=int, source=__NAME__, minimum=1,
          group=cgroup,
          description='Define the maximum number of '
                      'files to have open simultaneously')

# define the sigma that positive exursions need to have to be identified
#   as lines
CDict.add('MODEL_LINE_SIG', value=None,
          dtype=float, source=__NAME__, minimum=0,
          group=cgroup,
          description='define the sigma that positive '
                      'exursions need to have to be '
                      'identified as lines')

# define the erosion size to use on a line
CDict.add('MODEL_LINE_ERODE_SIZE', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description='define the erosion size to use '
                      'on a line')

# define the dilatation size to use on a line
CDict.add('MODEL_LINE_DILATE_SIZE', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description='define the dilatation size to '
                      'use on a line')

# define the number of weight iterations to use when construct sky model
#       weight vector
CDict.add('MODEL_WEIGHT_ITERS', value=None,
          dtype=int, source=__NAME__, minimum=1,
          group=cgroup,
          description='define the number of weight '
                      'iterations to use when construct '
                      'sky model weight vector')

# define the erosion size for the sky model line weight calculation
CDict.add('MODEL_WEIGHT_ERODE_SIZE', value=None,
          dtype=int, source=__NAME__, minimum=0,
          group=cgroup,
          description='define the erosion size for '
                      'the sky model line weight '
                      'calculation')

# Define the allowed DPRTYPEs for sky correction
CDict.add('ALLOWED_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define the allowed DPRTYPEs for'
                      ' sky correction')

# Define the number of iterations used to create sky correction weights
CDict.add('WEIGHT_ITERS', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description='Define the number of iterations '
                      'used to create sky correction '
                      'weights')

# Define the size of the fine low pass filter (must be an odd integer)
CDict.add('LOWPASS_SIZE1', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description='Define the size of the fine low '
                      'pass filter (must be an odd '
                      'integer)')

# Define the size of the coarse low pass filter (msut be an odd integer)
CDict.add('LOWPASS_SIZE2', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description='Define the size of the coarse low '
                      'pass filter (msut be an odd '
                      'integer)')

# Define the number of iterations to use for the coarse low pass filter
CDict.add('LOWPASS_ITRS', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description='Define the number of iterations'
                      ' to use for the coarse low '
                      'pass filter')

# Define the number of sigma threshold for sky corr sigma clipping
CDict.add('NSIG_THRES', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Define the number of sigma threshold '
                      'for sky corr sigma clipping')

# Define the flux ratio of sky lines that can not be corrected for
CDict.add('RATIO_THRES', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define the flux ratio of sky lines '
                      'that can not be corrected for')

# =============================================================================
# OBJECT: TELLURIC SETTINGS
# =============================================================================
cgroup = 'OBJ.TELL.GEN'
CDict.add_group(cgroup, description='OBJECT.TELLURIC: '
                                    'OBJECT: TELLURIC SETTINGS')

# Define the name of the tapas file to use
CDict.add('TAPAS_FILE', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the name of the tapas file to use')

# Define the format (astropy format) of the tapas file "TAPAS_FILE"
CDict.add('TAPAS_FILE_FMT', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description=('Define the format (astropy format) of the '
                       'tapas file "TAPAS_FILE"'))

# The allowed input DPRTYPES for input telluric files
CDict.add('ALLOWED_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('The allowed input DPRTYPES for '
                       'input telluric files'))

# the INPUT type (KW_OUTPUT header key) and DrsFitsFile name required for
# input telluric files
CDict.add('FILETYPE', value=None, dtype=str, source=__NAME__, group=cgroup,
          description='the INPUT type (KW_OUTPUT header key) and '
                      'DrsFitsFile name required for input telluric files')

# the fiber required for input template files
CDict.add('FIBER_TYPE', value=None, dtype=str, source=__NAME__, group=cgroup,
          description='the fiber required for input template files')

# Define level above which the blaze is high enough to accurately
#    measure telluric
CDict.add('CUT_BLAZE_NORM', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define level above which the blaze '
                       'is high enough to accurately '
                       'measure telluric'),
          long_description=('When an e2ds spectrum is resampled to the s1d '
                            'grids (extraction, and the wavelength recipes '
                            'rewriting the s1d of their extracted files), '
                            'pixels whose normalised blaze is below this '
                            'value are not used.'))

# Define telluric include/exclude list directory
CDict.add('LIST_DIR', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define telluric include/exclude list '
                       'directory'))

# Define telluric white list name
CDict.add('ALLOWLIST_NAME', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define telluric white list name')

# Define telluric black list name
CDict.add('REJECTLIST_NAME', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define telluric black list name')

# Force only pre-cleaning (not recommended - only for debugging)
CDict.add('ONLY_PRECLEAN', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='Force only pre-cleaning (not '
                      'recommended - only for debugging)')

# Whether to fit line of sight velocity in telluric pre-cleaning
CDict.add('ABSO_FIT_LOSVEL', value=False,
          dtype=bool, source=__NAME__, group=cgroup,
          description='whether to fit line of sight '
                      'velocity in telluric '
                      'pre-cleaning')

# Define bad wavelength regions to mask before correcting tellurics
CDict.add('BAD_WAVE_REGIONS', value=[],
          dtype=list, dtypei=list,
          source=__NAME__, group=cgroup,
          description='Define bad wavelength regions to '
                      'mask before correcting tellurics')

# Define regions where fluorescence of oxygen lines that biases the
# telluric absorption calculation (when observation are taken early in the
# night)
CDict.add('FLUORESCENCE', value=[],
          dtype=list, dtypei=list, source=__NAME__, group=cgroup,
          description='Define regions where fluorescence of oxygen '
                      'lines that biases the telluric absorption '
                      'calculation (when observation are taken early '
                      'in the night)')

# =============================================================================
# OBJECT: TELLURIC PRE-CLEANING SETTINGS
# =============================================================================
cgroup = 'OBJ.TELL.PCLEAN'
CDict.add_group(cgroup, description='OBJECT.TELLURIC_PRECLEANING: '
                                    'OBJECT: TELLURIC PRE-CLEANING SETTINGS')

# define whether we do pre-cleaning
CDict.add('DO_PRECLEANING', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='define whether we do pre-cleaning')

# define whether we do finite resolution correct (if we have a template)
CDict.add('DO_FINITE_RES_CORR', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='define whether we do finite '
                      'resolution correct (if we have '
                      'a template)')

# width in km/s for the ccf scan to determine the abso in pre-cleaning
CDict.add('CCF_SCAN_RANGE', value=None, dtype=float,
          source=__NAME__, group=cgroup, minimum=0.0,
          description=('width in km/s for the ccf scan to '
                       'determine the abso in '
                       'pre-cleaning'))

# define whether to clean OH lines
CDict.add('CLEAN_OHLINES', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='define whether to clean OH lines')

# Define the number of bright OH lines that will be individually adjusted
#     in amplitude. Done only on lines that are at an SNR > 1
CDict.add('OHLINE_N_BRIGHT', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Define the number of bright OH '
                      'lines that will be individually '
                      'adjusted in amplitude. Done only on '
                      'lines that are at an SNR > 1')

# define the OH line pca file
CDict.add('OHLINE_PCA_FILE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='define the OH line pca file')

# define the orders not to use in pre-cleaning fit (due to thermal
# background)
CDict.add('REMOVE_ORDERS', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('define the orders not to use in '
                       'pre-cleaning fit (due to thermal '
                       'background)'))

# define the minimum snr to accept orders for pre-cleaning fit
CDict.add('SNR_MIN_THRES', value=None, dtype=float,
          source=__NAME__, group=cgroup, minimum=0.0,
          description=('define the minimum snr to accept '
                       'orders for pre-cleaning fit'))

# define dexpo convergence threshold
CDict.add('DEXPO_CONV_THRES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0.0,
          description=('define dexpo convergence '
                       'threshold'))

# define the maximum number of iterations to try to get dexpo
# convergence
CDict.add('DEXPO_MAX_ITR', value=None, dtype=int,
          source=__NAME__, group=cgroup, minimum=1,
          description=('define the maximum number of '
                       'iterations to try to get dexpo '
                       'convergence'))

# define the kernel threshold in abso_expo
CDict.add('ABSO_EXPO_KTHRES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0.0,
          description=('define the kernel threshold in '
                       'abso_expo'))

# define the gaussian width of the kernel used in abso_expo
CDict.add('ABSO_EXPO_KWID', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0.0,
          description=('define the gaussian width of the '
                       'kernel used in abso_expo'))

# define the gaussian exponent of the kernel used in abso_expo
#   a value of 2 is gaussian, a value >2 is boxy
CDict.add('ABSO_EXP_KEXP', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0.0,
          description=('define the gaussian exponent of '
                       'the kernel used in abso_expo a '
                       'value of 2 is gaussian, a '
                       'value >2 is boxy'))

# define the transmission threshold (in exponential form) for keeping
#   valid transmission
CDict.add('TRANS_THRES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('define the transmission threshold '
                       '(in exponential form) for keeping '
                       'valid transmission'))

# define the threshold for discrepant transmission (in sigma)
CDict.add('TRANS_SIGLIM', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0.0,
          description=('define the threshold for discrepant '
                       'transmission (in sigma)'))

# define whether to force airmass fit to header airmass value
CDict.add('FORCE_AIRMASS', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('define whether to force airmass '
                       'fit to header airmass value'))

# set the typical water abso exponent. Compare to values in header for
#    high-snr targets later
CDict.add('DWATER_ABSO', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          minimum=0.0,
          description=('set the typical water abso exponent. '
                       'Compare to values in header for '
                       'high-snr targets later'))

# set the lower and upper bounds (String list) for the exponent of
#  the other species of absorbers as a ratio to the airmass
#  i.e. value/airmass compared to bound
CDict.add('OTHER_BOUNDS', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='set the lower and upper bounds '
                      '(String list) for the exponent of '
                      'the other species of absorbers as a '
                      'ratio to the airmass i.e. '
                      'value/airmass compared to bound')

# set the lower and upper bounds (string list) for the exponent of
#  water absorber as a ratio to the airmass i.e. value/airmass compared to bound
CDict.add('WATER_BOUNDS', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='set the lower and upper bounds '
                      '(string list) for the exponent of '
                      'water absorber as a ratio to the '
                      'airmass i.e. value/airmass compared '
                      'to bound')

# set the plot order for the finite resolution plot
CDict.add('FINITE_RES_ORDER', value=None, dtype=int,
          minimum=0, source=__NAME__, group=cgroup,
          description='set the plot order for the finite '
                      'resolution plot')

# =============================================================================
# OBJECT: MAKE TELLURIC SETTINGS
# =============================================================================
cgroup = 'OBJ.TELL.MAKE'
CDict.add_group(cgroup, description='OBJECT.MAKE_TELLURIC: '
                                    'OBJECT: MAKE TELLURIC SETTINGS')

# value below which the blaze in considered too low to be useful
#     for all blaze profiles, we normalize to the 95th percentile.
#     That's pretty much the peak value, but it is resistent to
#     eventual outliers
CDict.add('BLAZE_PTILE', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('value below which the blaze in '
                       'considered too low to be useful '
                       'for all blaze profiles, we '
                       'normalize to the 95th '
                       'percentile. Thats pretty much '
                       'the peak value, but it is '
                       'resistent to eventual outliers'))
CDict.add('CUT_BLAZE_NORM', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description='')

# Define list of absorbers in the tapas fits table
CDict.add('ABSORBERS', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define list of absorbers in the tapas '
                       'fits table'))

# define the default convolution width [in pixels]
CDict.add('DEF_CONV_WID', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description=('define the default convolution'
                       ' width [in pixels]'))

# median-filter the template. we know that stellar features
#    are very broad. this avoids having spurious noise in our
#    templates [pixel]
CDict.add('TEMP_MED_FILT', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('median-filter the template. we '
                       'know that stellar features are '
                       'very broad. this avoids having '
                       'spurious noise in our templates '
                       '[pixel]'))

# Define the orders to plot (not too many)
CDict.add('PLOT_ORDER_NUM', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('Define the orders to plot '
                       '(not too many)'))

# Set an upper limit for the allowed line-of-sight optical depth of water
CDict.add('TAU_WATER_ULIMIT', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Set an upper limit for the '
                       'allowed line-of-sight optical '
                       'depth of water'))

#   Define the order to use for SNR check when accepting tellu files
#      to the telluDB
CDict.add('QC_SNR_ORDER', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('Define the order to use for SNR '
                       'check when accepting tellu files '
                       'to the telluDB'))

# Defines the maximum allowed value for the recovered water vapor optical
#    depth
CDict.add('TRANS_MAX_WATERCOL', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Defines the maximum allowed '
                       'value for the recovered water '
                       'vapor optical depth'))

# Defines the minimum allowed value for the recovered water vapor optical
#    depth (should not be able 1)
CDict.add('TRANS_MIN_WATERCOL', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Defines the minimum allowed '
                       'value for the recovered water '
                       'vapor optical depth (should '
                       'not be able 1)'))

# minimum transmission required for use of a given pixel in the TAPAS
#    and SED fitting
CDict.add('THRES_TRANSFIT', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('minimum transmission required '
                       'for use of a given pixel in the '
                       'TAPAS and SED fitting'))

# Defines the bad pixels if the spectrum is larger than this value.
#    These values are likely an OH line or a cosmic ray
CDict.add('TRANS_FIT_UBAD', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Defines the bad pixels if '
                       'the spectrum is larger '
                       'than this value. These '
                       'values are likely an OH line '
                       'or a cosmic ray'))

#  Define the minimum SNR for order "QC_TELLU_SNR_ORDER" that will be
#      accepted to the telluDB
CDict.add('QC_SNR_MIN', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the minimum SNR for order '
                       '"QC_TELLU_SNR_ORDER" that will be '
                       'accepted to the telluDB'))

# Define the allowed difference between recovered and input airmass
CDict.add('QC_AIRMASS_DIFF', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('Define the allowed difference '
                       'between recovered and input '
                       'airmass'))

# define the sigma cut for tellu transmission model
CDict.add('TRANSMODEL_SIG', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('define the sigma cut for tellu '
                       'transmission model'))

# =============================================================================
# OBJECT: FIT TELLURIC SETTINGS
# =============================================================================
cgroup = 'OBJ.TELLU.FIT'
CDict.add_group(cgroup, description='OBJECT.FIT_TELLURIC: '
                                    'OBJECT: FIT TELLURIC SETTINGS')

#   Define the order to use for SNR check when accepting tellu files
#      to the telluDB
CDict.add('QC_SNR_ORDER', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('Define the order to use for SNR '
                       'check when accepting tellu files '
                       'to the telluDB'))

#  Define the minimum SNR for order "QC_TELLU_SNR_ORDER" that will be
#      accepted to the telluDB
CDict.add('QC_SNR_MIN', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Define the minimum SNR for order '
                       '"QC_TELLU_SNR_ORDER" that will be '
                       'accepted to the telluDB'))

# The number of principle components to use in PCA fit
CDict.add('NUM_PCA', value=None,
          dtype=int, source=__NAME__, minimum=1,
          user=True, active=False, group=cgroup,
          description='The number of principle '
                      'components to use in PCA fit')

# The number of transmission files to use in the PCA fit (use this number of
#    trans files closest in expo_H2O and expo_water
CDict.add('NUM_TRANS', value=None, dtype=int,
          source=__NAME__, minimum=1,
          user=True, active=False, group=cgroup,
          description='The number of transmission files to use '
                      'in the PCA fit (use this number of '
                      'trans files closest in expo_H2O and '
                      'expo_water')

# Define whether to add the first derivative and broadening factor to the
#     principal components this allows a variable resolution and velocity
#     offset of the PCs this is performed in the pixel space and NOT the
#     velocity space as this is should be due to an instrument shift
CDict.add('ADD_DERIV_PCA', value=None, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='Define whether to add the first '
                      'derivative and broadening factor to '
                      'the principal components this allows '
                      'a variable resolution and velocity '
                      'offset of the PCs this is performed '
                      'in the pixel space and NOT the '
                      'velocity space as this is should be '
                      'due to an instrument shift')

# Define whether to fit the derivatives instead of the principal components
CDict.add('FIT_DERIV_PCA', value=None, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='Define whether to fit the derivatives '
                      'instead of the principal components')

# The number of pixels required (per order) to be able to interpolate the
#    template on to a berv shifted wavelength grid
CDict.add('FIT_KEEP_NUM', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('The number of pixels required (per '
                       'order) to be able to interpolate the '
                       'template on to a berv shifted '
                       'wavelength grid'))

# The minimium transmission allowed to define good pixels (for reconstructed
#    absorption calculation)
CDict.add('FIT_MIN_TRANS', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('The minimium transmission allowed '
                       'to define good pixels (for '
                       'reconstructed absorption '
                       'calculation)'))

# The minimum wavelength constraint (in nm) to calculate reconstructed
#     absorption
CDict.add('LAMBDA_MIN', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('The minimum wavelength constraint '
                       '(in nm) to calculate reconstructed '
                       'absorption'))

# The maximum wavelength constraint (in nm) to calculate reconstructed
#     absorption
CDict.add('LAMBDA_MAX', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('The maximum wavelength constraint '
                       '(in nm) to calculate reconstructed '
                       'absorption'))

# The gaussian kernel used to smooth the template and residual spectrum [km/s]
CDict.add('KERNEL_VSINI', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('The gaussian kernel used to smooth '
                       'the template and residual spectrum '
                       '[km/s]'))

# The number of iterations to use in the reconstructed absorption calculation
CDict.add('FIT_ITERS', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description=('The number of iterations to use in the '
                       'reconstructed absorption calculation'))

# The minimum log absorption the is allowed in the molecular absorption
#     calculation
CDict.add('FIT_RECON_LIM', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('The minimum log absorption the is '
                       'allowed in the molecular '
                       'absorption calculation'))

# Define the orders to plot (not too many) for recon abso plot
CDict.add('PLOT_ORDER_NUMS', value=None,
          dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description=('Define the orders to plot (not '
                       'too many) for recon abso plot '))

# Define the selected fit telluric order for debug plots (when not in loop)
CDict.add('SPLOT_ORDER', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description=('Define the selected fit telluric '
                       'order for debug plots (when not in '
                       'loop)'))

# =============================================================================
# OBJECT: MAKE TEMPLATE SETTINGS
# =============================================================================
cgroup = 'OBJ.TELLU.TEMPLATE'
CDict.add_group(cgroup, description='OBJECT.MAKE_TEMPLATE: '
                                    'OBJECT: MAKE TEMPLATE SETTINGS')

# the OUTPUT type (KW_OUTPUT header key) and DrsFitsFile name required for
#   input template files
CDict.add('FILETYPE', value=None, dtype=str,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='the OUTPUT type (KW_OUTPUT header key) '
                      'and DrsFitsFile name required for input '
                      'template files')

# the fiber required for input template files
CDict.add('FIBER_TYPE', value=None, dtype=str,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='the fiber required for input '
                      'template files')

# the OUTPUT type (KW_OUTPUT header key) and DrsFitsFile name required for
#   input template files
CDict.add('FILETYPE', value=None, dtype=str,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='the OUTPUT type (KW_OUTPUT header '
                      'key) and DrsFitsFile name required '
                      'for input template files')

# the fiber required for input template files
CDict.add('FIBER_TYPE', value=None, dtype=str,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='the fiber required for input '
                      'template files')

# the order to use for signal to noise cut requirement
CDict.add('FILESOURCE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          options=['telludb', 'disk'],
          description=('the order to use for signal to '
                       'noise cut requirement'))

# the order to use for signal to noise cut requirement
CDict.add('SNR_ORDER', value=None, dtype=int,
          source=__NAME__, minimum=0, group=cgroup,
          description=('the order to use for signal to '
                       'noise cut requirement'))

# The number of iterations to filter low frequency noise before medianing
#   the template "big cube" to the final template spectrum
CDict.add('E2DS_ITNUM', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description=('The number of iterations to filter '
                       'low frequency noise before '
                       'medianing the template "big cube" '
                       'to the final template spectrum'))

# The size (in pixels) to filter low frequency noise before medianing
#   the template "big cube" to the final template spectrum
CDict.add('E2DS_LOWF_SIZE', value=None,
          dtype=int, source=__NAME__, minimum=1,
          group=cgroup,
          description=('The size (in pixels) to filter '
                       'low frequency noise before '
                       'medianing the template "big '
                       'cube" to the final template '
                       'spectrum'))

# The number of iterations to filter low frequency noise before medianing
#   the s1d template "big cube" to the final template spectrum
CDict.add('S1D_ITNUM', value=None, dtype=int,
          source=__NAME__, minimum=1, group=cgroup,
          description=('The number of iterations to filter '
                       'low frequency noise before '
                       'medianing the s1d template "big '
                       'cube" to the final template '
                       'spectrum'))

# The size (in pixels) to filter low frequency noise before medianing
#   the s1d template "big cube" to the final template spectrum
CDict.add('S1D_LOWF_SIZE', value=None,
          dtype=int, source=__NAME__, minimum=1,
          group=cgroup,
          description=('The size (in pixels) to filter '
                       'low frequency noise before '
                       'medianing the s1d template '
                       '"big cube" to the final '
                       'template spectrum'))

# Define the minimum allowed berv coverage to construct a template
#   in km/s  (default is double the resolution in km/s)
CDict.add('BERVCOR_QCMIN', value=None,
          dtype=float, source=__NAME__, minimum=0.0,
          group=cgroup,
          description=('Define the minimum allowed berv '
                       'coverage to construct a '
                       'template in km/s (default '
                       'is double the resolution in '
                       'km/s)'))

# Define the core SNR in order to calculate required BERV coverage
CDict.add('BERVCOV_CSNR', value=None,
          dtype=float, source=__NAME__, minimum=0.0,
          group=cgroup,
          description=('Define the core SNR in order to '
                       'calculate required BERV '
                       'coverage'))

# Define the resolution in km/s for calculating BERV coverage
CDict.add('BERVCOV_RES', value=None,
          dtype=float, source=__NAME__, minimum=0.0,
          group=cgroup,
          description=('Defome the resolution in km/s for '
                       'calculating BERV coverage'))

# Define whether to run template making in debug mode (do not bin the
#   data when medianing)
CDict.add('DEBUG_MODE', value=False,
          dtype=bool, source=__NAME__,
          group=cgroup,
          description='Define whether to run template '
                      'making in debug mode (do not bin '
                      'the data when medianing)')

# Define the max number of files to be allowed into a bin (if not in debug
#   mode)
CDict.add('MAX_OPEN_FILES', value=50,
          dtype=int, source=__NAME__, minimum=1,
          group=cgroup,
          description='Define the max number of files '
                      'to be allowed into a bin '
                      '(if not in debug mode)')

# Define the fwhm of hot star convolution kernel size in km/s so it is half
#     the minimum v sin i of our hot stars
CDict.add('HOTSTAR_KER_VEL', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description='Define the fwhm of hot star '
                      'convolution kernel size in '
                      'km/s  so it is half the '
                      'minimum v sin i of our hot '
                      'stars')

# Define the threshold for the Lucy-Richardson deconvolution steps. This is
#    the maximum  value of the 99th percentile of the feed-back term
CDict.add('DECONV_ITR_THRES', value=None,
          dtype=float, source=__NAME__, minimum=0,
          group=cgroup,
          description='Define the threshold for the '
                      'Lucy-Richardson deconvolution '
                      'steps. This is the maximum '
                      'value of the 99th percentile '
                      'of the feed-back term')

# Define the max number of iterations to run if the iteration threshold
#     is not met
CDict.add('DECONV_ITR_MAX', value=None,
          dtype=float, source=__NAME__, minimum=0,
          group=cgroup,
          description='Define the max number of '
                      'iterations to run if the '
                      'iteration threshold is not '
                      'met')

# =============================================================================
# CALIBRATION: CCF SETTINGS
# =============================================================================
cgroup = 'OBJ.CCF'
CDict.add_group(cgroup, description='OBJECT.CCF: '
                                    'OBJECT: CCF SETTINGS')

# Define the ccf mask path
CDict.add('MASK_PATH', value=None, dtype=str, source=__NAME__,
          group=cgroup, description='Define the ccf mask path',
          long_description=('CCF masks (science masks and the FP mask of the '
                            'wavelength recipes) are read from '
                            'PATH.ASSETS/<this directory>/<mask file>.'))

# Define the TEFF mask table for when CCF_DEFAULT_MASK is TEFF
CDict.add('TEFF_MASK_TABLE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='# Define the TEFF mask table for '
                      'when CCF_DEFAULT_MASK is TEFF')

# Define target rv the null value for CCF (only change if changing code)
CDict.add('NO_RV_VAL', value=np.nan, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define target rv the null value for CCF'
                       ' (only change if changing code)'))

# Define target rv header null value
#     (values greater than absolute value are set to zero)
CDict.add('RV_NULL_VAL', value=1000, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define target rv header null value '
                       '(values greater than absolute value '
                       'are set to zero)'))

# Define the default CCF MASK to use (filename or TEFF to decide based on
#    object temperature) - for TEFF setup see CCF_TEFF_MASK_TABLE file
CDict.add('DEFAULT_MASK', value=None, dtype=str,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='Define the default CCF MASK to use '
                      '(filename or TEFF to decide based on '
                      'object temperature) - for TEFF setup '
                      'see CCF_TEFF_MASK_TABLE file')

# Define the default CCF MASK normalisation mode
#   options are:
#     'None'         for no normalization
#     'all'          for normalization across all orders
#     'order'        for normalization for each order
CDict.add('MASK_NORM', value=None,
          dtype=str, options=['None', 'all', 'order'],
          source=__NAME__, group=cgroup,
          description='Normalisation of the CCF mask weights: None, all or '
                      'order',
          long_description=("'all' divides the mask weights by their mean "
                            "absolute value over the whole mask, 'order' "
                            'divides the weights of the lines in each order '
                            "by their mean in that order, 'None' keeps the "
                            'weights of the mask file. Used by every CCF '
                            '(apero_ccf can override it with its mask '
                            'normalisation argument).'))

# Define the wavelength units for the mask
CDict.add('MASK_UNITS', value=None, dtype=str,
          source=__NAME__,
          options=['AA', 'Angstrom', 'nm', 'nanometer', 'um',
                   'micron', 'mm', 'millimeter', 'cm',
                   'centimeter', 'm', 'meter'],
          user=True, active=False, group=cgroup,
          description='Define the wavelength units for the mask')

# Define the CCF mask format (must be an astropy.table format)
CDict.add('MASK_FMT', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Table format of the CCF mask files',
          long_description=('The astropy.table format the CCF mask files are '
                            'read with (e.g. ascii); the table must have the '
                            'columns ll_mask_s, ll_mask_e and w_mask.'))

#  Define the weight of the CCF mask (if 1 force all weights equal)
CDict.add('MASK_MIN_WEIGHT', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup)

#  Define the width of the template line (if 0 use natural)
CDict.add('MASK_WID', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup)

#  Define the maximum allowed ratio between input CCF STEP and CCF WIDTH
#     i.e. error will be generated if CCF_STEP > (CCF_WIDTH / RATIO)
CDict.add('WID_STEP_RATIO', value=None,
          dtype=float, source=__NAME__, minimum=1.0,
          group=cgroup,
          description=('Define the maximum allowed '
                       'ratio between input CCF STEP '
                       'and CCF WIDTH i.e. error will '
                       'be generated if CCF_STEP > '
                       '(CCF_WIDTH / RATIO)'))

# Define the width of the CCF range [km/s]
CDict.add('DEFAULT_WID', value=None, dtype=float,
          source=__NAME__, minimum=0.0,
          user=True, active=False, group=cgroup,
          description='Define the width of the CCF '
                      'range [km/s]')

# Define the computations steps of the CCF [km/s]
CDict.add('DEFAULT_STEP', value=None, dtype=float,
          source=__NAME__, minimum=0.0,
          user=True, active=False, group=cgroup,
          description='Define the computations steps of'
                      ' the CCF [km/s]')

#   The value of the noise for wave dv rms calculation
#       snr = flux/sqrt(flux + noise^2)
CDict.add('NOISE_SIGDET', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup)

#   The size around a saturated pixel to flag as unusable for wave dv rms
#      calculation
CDict.add('NOISE_BOXSIZE', value=None, dtype=int,
          source=__NAME__, minimum=0.0, group=cgroup)

#   The maximum flux for a good (unsaturated) pixel for wave dv rms calculation
CDict.add('NOISE_THRES', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup)

#  Define the number of orders (from zero to ccf_num_orders_max) to use
#      to calculate the CCF and RV
CDict.add('N_ORD_MAX', value=None, dtype=int, source=__NAME__,
          minimum=1, group=cgroup,
          description='Number of orders (from order 0) used in the '
                      'science CCF',
          long_description='The science CCF (apero_ccf) only uses orders 0 '
                           'to this number - 1; the CCF of later orders is '
                           'left as NaN and does not enter the combined CCF '
                           'or the RV. Also written to the CCF header '
                           '(KW_CCF_NMAX). The FP CCF of the wavelength '
                           'recipes uses CAL.WAVE.CCF.NORD_MAX instead.')

# Allowed input DPRTYPES for input for CCF recipe
CDict.add('ALLOWED_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='Allowed input DPRTYPES for input '
                      'for CCF recipe')

# Valid DPRTYPES for FP in calibration fiber
CDict.add('VALID_FP_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='Valid DPRTYPES for FP in calibration '
                      'fiber')

# Define the KW_OUTPUT types that are valid telluric corrected spectra
CDict.add('CORRECT_TELLU_TYPES', value=None,
          dtype=str, source=__NAME__, group=cgroup,
          description=('Define the KW_OUTPUT types that '
                       'are valid telluric corrected '
                       'spectra'))

# The transmission threshold for removing telluric domain (if and only if
#     we have a telluric corrected input file
CDict.add('TELLU_THRES', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('The transmission threshold for removing '
                       'telluric domain (if and only if we have'
                       ' a telluric corrected input file'))

# The half size (in pixels) of the smoothing box used to calculate what value
#    should replace the NaNs in the E2ds before CCF is calculated
CDict.add('FILL_NAN_KERN_SIZE', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('The half size (in pixels) of the '
                       'smoothing box used to calculate '
                       'what value should replace the '
                       'NaNs in the E2ds before CCF is '
                       'calculated'))

# the step size (in pixels) of the smoothing box used to calculate what value
#   should replace the NaNs in the E2ds before CCF is calculated
CDict.add('FILL_NAN_KERN_RES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description=('the step size (in pixels) of the '
                       'smoothing box used to calculate '
                       'what value should replace the '
                       'NaNs in the E2ds before CCF is '
                       'calculated'))

#  Define the detector noise to use in the ccf
CDict.add('DET_NOISE', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description=('Define the detector noise to use in '
                       'the ccf'))

# Define the fit type for the CCF fit
#     if 0 then we have an absorption line
#     if 1 then we have an emission line
CDict.add('FIT_TYPE', value=None, dtype=int, source=__NAME__,
          options=[0, 1], group=cgroup,
          description=('Define the fit type for the CCF fit if 0 '
                       'then we have an absorption line if 1 then '
                       'we have an emission line'))

# Define the percentile the blaze is normalised by before using in CCF calc
CDict.add('BLAZE_NORM_PTILE', value=None,
          dtype=float, source=__NAME__, minimum=0,
          maximum=100, group=cgroup,
          description=('Define the percentile the '
                       'blaze is normalised by before '
                       'using in CCF calc'),
          long_description=('In every CCF (science and the FP CCF of the '
                            'wavelength recipes) the blaze of each order is '
                            'divided by this percentile of itself before the '
                            'OBJ.CCF.BLAZE_THRES cut, so the cut is relative '
                            'to the order peak whatever the lamp or star '
                            'spectrum.'))

# Minimum normalised blaze for a pixel to be used in the CCF
CDict.add('BLAZE_THRES', value=None, dtype=float,
          source=__NAME__, minimum=0.0, group=cgroup,
          description=('Minimum normalised blaze for a pixel '
                       'to be used in the CCF'),
          long_description=('In every CCF (the science CCF of apero_ccf '
                            'and the FP CCF of the wavelength recipes), the '
                            'blaze of each order is normalised to its '
                            'OBJ.CCF.BLAZE_NORM_PTILE percentile and pixels '
                            'where it is below this value are ignored.'))

# Define the minimum number of sigma the peak CCF must have to be acceptable
CDict.add('NSIG_THRES', value=None, dtype=float,
          source=__NAME__, minimum=0, group=cgroup,
          description='Define the minimum number of sigma the '
                      'peak CCF must have to be acceptable')

# Define the minimum number of sigma the FWHM of CCF must have to be acceptable
CDict.add('FWHM_SIGCUT', value=None, dtype=float,
          source=__NAME__, minimum=0, group=cgroup,
          description='Define the minimum number of sigma the '
                      'FWHM of CCF must have to be acceptable')

# Define the top cut of the bisector cut (percent)
CDict.add('BIS_CUT_TOP', value=None, dtype=float,
          source=__NAME__, minimum=0, group=cgroup,
          description='Define the top cut of the bisector cut '
                      '(percent)',
          long_description=('The bisector span of a CCF (science and FP) is '
                            'the bisector velocity at this depth minus the '
                            'one at OBJ.CCF.BIS_CUT_BOTTOM, both in percent '
                            'of the depth of the fitted CCF. Also written to '
                            'the CCF header.'))

# Define the bottom cut of the bisector cut (percent)
CDict.add('BIS_CUT_BOTTOM', value=None, dtype=float,
          source=__NAME__, minimum=0, group=cgroup,
          description='Define the bottom cut of the bisector'
                      ' cut (percent)',
          long_description=('Lower depth (percent of the fitted CCF depth) of '
                            'the bisector span; see OBJ.CCF.BIS_CUT_TOP.'))

# =============================================================================
# GENERAL POLARISATION SETTINGS
# =============================================================================
cgroup = 'OBJ.POL.GEN'
CDict.add_group(cgroup, description='OBJECT.POLARISATION: '
                                    'OBJECT: POLARISATION SETTINGS')

# Define all possible fibers used for polarimetry
CDict.add('FIBERS', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define all possible fibers used for '
                      'polarimetry')

# Define all possible stokes parameters
CDict.add('STOKES_PARAMS', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Define all possible stokes parameters')

# Whether or not to correct for BERV shift before calculate polarimetry
CDict.add('BERV_CORRECT', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='Whether or not to correct for BERV '
                      'shift before calculate polarimetry')

# Whether or not to correct for SOURCE RV shift before calculate polarimetry
CDict.add('SOURCE_RV_CORRECT', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='Whether or not to correct for '
                      'SOURCE RV shift before calculate '
                      'polarimetry')

#  Define the polarimetry method
#    currently must be either:
#         - Ratio
#         - Difference
CDict.add('METHOD', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the polarimetry method currently '
                      'must be either: - Ratio - Difference')

# Whether or not to interpolate flux values to correct for wavelength
#   shifts between exposures
CDict.add('INTERPOLATE_FLUX', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='Whether or not to interpolate flux '
                      'values to correct for wavelength '
                      'shifts between exposures')

# Select stokes I continuum detection algorithm:
#     'IRAF' or 'MOVING_MEDIAN'
CDict.add('STOKESI_CONT_DET_ALG', value=None,
          dtype=str, source=__NAME__, group=cgroup,
          options=['IRAF', 'MOVING_MEDIAN'],
          description='Select stokes I continuum '
                      'detection algorithm: '
                      'IRAF or MOVING_MEDIAN')

# Select stokes I continuum detection algorithm:
#     'IRAF' or 'MOVING_MEDIAN'
CDict.add('CONT_DEL_ALG', value=None,
          dtype=str, source=__NAME__, group=cgroup,
          options=['IRAF', 'MOVING_MEDIAN'],
          description='Select stokes I continuum '
                      'detection algorithm: '
                      'IRAF or MOVING_MEDIAN')

# Normalize Stokes I (True or False)
CDict.add('NORM_STOKES_I', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='Normalize Stokes I (True or '
                      'False)')

# Remove continuum polarization
CDict.add('REMOVE_CONT', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='Remove continuum polarization')

# Apply polarimetric sigma-clip cleanning (Works better if continuum
#     is removed)
CDict.add('CLEAN_BY_SIGCLIP',
          value=None, dtype=bool, source=__NAME__,
          group=cgroup,
          description='Apply polarimetric sigma-'
                      'clip cleanning (Works '
                      'better if continuum is '
                      'removed)')

# Define number of sigmas within which apply clipping
CDict.add('NSIGCLIP', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define number of sigmas within '
                      'which apply clipping')

# Define the reddest wavelength to use throughout polar code
CDict.add('REDDEST_THRES', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description='Define the reddest wavelength to '
                      'use throughout polar code')

# Define regions where telluric absorption is high
CDict.add('TELLU_BANDS', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='Define regions where telluric '
                      'absorption is high')

# Define regions to select lines in the LSD analysis
CDict.add('GET_LSD_LINE_REGIONS', value=None,
          dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='Define regions to select lines in '
                      'the LSD analysis')

# Define the valid wavelength ranges for each order in SPIrou.
CDict.add('GET_LSD_ORDER_RANGES', value=None,
          dtype=list, dtypei=list,
          source=__NAME__, group=cgroup,
          description='Define the valid wavelength ranges '
                      'for each order in SPIrou.')

# =============================================================================
# POLAR POLY MOVING MEDIAN SETTINGS
# =============================================================================
cgroup = 'OBJ.POL.MMED'
CDict.add_group(cgroup, description='OBJECT.POLAR_POLY_MOVING_MEDIAN: '
                                    'OBJECT: POLAR POLY MOVING MEDIAN SETTINGS')

# Define the polarimetry continuum bin size
CDict.add('CONT_BINSIZE', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Define the polarimetry continuum bin '
                      'size')
# Define the polarimetry continuum overlap size
CDict.add('CONT_OVERLAP', value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='Define the polarimetry continuum '
                      'overlap size')

# Fit polynomial to continuum polarization?
#    If False it will use a cubic interpolation instead of polynomial fit
CDict.add('CONT_POLYFIT', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='Fit polynomial to continuum '
                      'polarization? If False it will '
                      'use a cubic interpolation '
                      'instead of polynomial fit')

# Define degree of polynomial to fit continuum polarization
CDict.add('CONT_POLY_DEG', value=None,
          dtype=int, source=__NAME__, group=cgroup,
          description='Define degree of polynomial to '
                      'fit continuum polarization')

# =============================================================================
# POLAR IRAF SETTINGS
# =============================================================================
cgroup = 'OBJ.POL.IRAF'
CDict.add_group(cgroup, description='OBJECT.POLAR_IRAF: '
                                    'OBJECT: POLAR IRAF SETTINGS')

# function to fit to the stokes I continuum: must be 'polynomial' or
#    'spline3'
CDict.add('CONT_FITFUNC_STOKESI', value=None,
          dtype=str, options=['polynomial', 'spline3'],
          source=__NAME__, group=cgroup,
          description='function to fit to the stokes '
                      'I continuum must be polynomial '
                      'or spline3')

# function to fit to the polar continuum: must be 'polynomial' or 'spline3'
CDict.add('CONT_FITFUNC_POLAR', value=None,
          dtype=str, options=['polynomial', 'spline3'],
          source=__NAME__, group=cgroup,
          description='function to fit to the polar '
                      'continuum: must be polynomial '
                      'or spline3')

# stokes i continuum fit function order: 'polynomial': degree or 'spline3':
#    number of knots
CDict.add('CONT_FUNC_ORDER_STOKESI',
          value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='polar continuum fit function '
                      'order, polynomial: degree, '
                      'spline3: number of knots')

# polar continuum fit function order: 'polynomial': degree or 'spline3':
#    number of knots
CDict.add('CONT_FUNC_ORDER_POLAR',
          value=None, dtype=int,
          source=__NAME__, group=cgroup,
          description='stokes i continuum fit function'
                      ' order, polynomial: degree, '
                      'spline3: number of knots')

# =============================================================================
# POLAR LSD SETTINGS
# =============================================================================
cgroup = 'OBJ.POL.LSD'
CDict.add_group(cgroup, description='OBJECT.POLAR_LSD: '
                                    'OBJECT: POLAR LSD SETTINGS')

#  Define the spectral lsd mask directory for lsd polar calculations
CDict.add('LSD_DIR', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the spectral lsd mask directory for '
                      'lsd polar calculations')

#  Define the file regular expression key to lsd mask files
#  for "marcs_t3000g50_all" this should be:
#     - filekey = 'marcs_t*g
#  for "t4000_g4.0_m0.00" it should be:
#     - filekey = 't*_g'
CDict.add('LSD_FILE_KEY',
          value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the file regular expression key '
                      'to lsd mask files for '
                      'marcs_t3000g50_all this should be: '
                      'filekey = marcs_t*g for '
                      't4000_g4.0_m0.00 it should be: filekey '
                      '= t*_g')

# Define minimum lande of lines to be used in the LSD analyis
CDict.add('LSD_MIN_LANDE', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define minimum lande of lines to be '
                      'used in the LSD analyis')

# Define maximum lande of lines to be used in the LSD analyis
CDict.add('LSD_MAX_LANDE', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define maximum lande of lines to be '
                      'used in the LSD analyis')

# If mask lines are in air-wavelength then they will have to be
#     converted from air to vacuum
CDict.add('LSD_CCFLINES_AIRWAVE', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='If mask lines are in air-'
                      'wavelength then they will '
                      'have to be converted from air '
                      'to vacuum')

# Define minimum line depth to be used in the LSD analyis
CDict.add('LSD_MIN_LINEDEPTH', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description='Define minimum line depth to be '
                      'used in the LSD analyis')

# Define maximum line depth to be used in the LSD analyis
CDict.add('LSD_MAX_LINEDEPTH', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description='Define maximum line depth to be '
                      'used in the LSD analyis')

# Define initial velocity (km/s) for output LSD profile
CDict.add('V0', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='Define initial velocity (km/s) for output '
                      'LSD profile')

#  Define final velocity (km/s) for output LSD profile
CDict.add('VF', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='Define final velocity (km/s) for output LSD '
                      'profile')

# Define number of points for output LSD profile
CDict.add('NP', value=None, dtype=int, source=__NAME__,
          group=cgroup,
          description='Define number of points for output '
                      'LSD profile')

# Renormalize data before LSD analysis
CDict.add('NORMALIZE', value=None, dtype=bool,
          source=__NAME__, group=cgroup,
          description='Renormalize data before LSD analysis')

# Remove edges of LSD profile
CDict.add('REMOVE_EDGES', value=None,
          dtype=bool, source=__NAME__, group=cgroup,
          description='Remove edges of LSD profile')

# Define the guess at the resolving power for lsd profile fit
CDict.add('RES_POWER_GUESS', value=None,
          dtype=float, source=__NAME__, group=cgroup,
          description='Define the guess at the '
                      'resolving power for lsd profile '
                      'fit')

# =============================================================================
# LBL SETTINGS
# =============================================================================
cgroup = 'OBJ.LBL'
CDict.add_group(cgroup, description='OBJECT.LBL: LBL SETTINGS')

# Whether to reset the whole of LBL before processing
CDict.add('RESET', value=False, dtype=bool, source=__NAME__, user=True,
          active=True, group=cgroup,
          description='Whether to completely reset the whole of LBL before '
                      'processing')

# Define the file definition type (DRSOUTID) for LBL input files
CDict.add('FILE_DEFS', value=None, dtype=str, source=__NAME__,
          user=False, active=True, group=cgroup,
          description='Define the file definition type (DRSOUTID) '
                      'for LBL input files')

# Define the dprtype for science files for LBL
CDict.add('DPRTYPES', value=None, dtype=list, dtypei=str,
          source=__NAME__,
          user=False, active=True, group=cgroup,
          description='Define the dprtype for science files for LBL')

# Define the file definition type (DRSOUTID) for lbl input template
CDict.add('TEMPLATE_FILE_DEFS', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, user=False,
          active=True, group=cgroup,
          description='Define the file definition type '
                      '(DRSOUTID) for lbl input template')

# Define the DPRTYPE for simultaneous FP files for lbl input
CDict.add('SIM_FP_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, user=False, active=True,
          group=cgroup,
          description='Define the DPRTYPE for simultaneous '
                      'FP files for lbl input')

# Define whether the LBL directory should use symlinks
CDict.add('SYMLINKS', value=False, dtype=bool, source=__NAME__,
          user=True, active=True, group=cgroup,
          description='Define whether the LBL directory should use '
                      'symlinks')

# Define the dictionary of friend and friend teffs for LBL
CDict.add('FRIENDS', value=None,
          dtype=dict, dtypei=int,
          source=__NAME__,
          user=False, active=True, group=cgroup,
          description='Define the dictionary of friend and friend '
                      'teffs for LBL')

# Define the specific data types (where objname is the data type) for LBL
CDict.add('SPECIFIC_DTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, user=False,
          active=True, group=cgroup,
          description='Define the specific data types '
                      '(where objname is the data type) '
                      'for LBL')

# Define objnames for which we should recalculate template if it doesn't
#   exist (must include FP)
CDict.add('RECAL_TEMPLATES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, user=False, active=True,
          group=cgroup,
          description='Define objnames for which we should '
                      'recalculate template if it doesn\'t '
                      'exist (must include FP)')

# Define which recipes should skip done files
#   e.g. LBL_COMPUTE,LBL_COMPILE,LBL_MASK
CDict.add('SKIP_DONE', value=None,
          dtype=list, dtypei=str,
          source=__NAME__,
          user=False, active=True, group=cgroup,
          description='Define which recipes should skip done files'
                      'e.g.  LBL_COMPUTE,LBL_COMPILE,LBL_MASK')

# Define which object names should be run through LBL compute in parellel
#   i.e. break in to Ncore chunks
CDict.add('MULTI_OBJLIST', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, user=False, active=True,
          group=cgroup,
          description='Define which object names should be '
                      ' run through LBL compute in parellel '
                      ' i.e. break in to Ncore chunks ')

# Define the DTEMP gradient files
CDict.add('DTEMP', value=None,
          dtype=dict, dtypei=str,
          source=__NAME__, user=False, active=True, group=cgroup,
          description='Define the DTEMP gradient files')

# =============================================================================
# POST PROCESS SETTINGS
# =============================================================================
cgroup = 'OBJ.POST'
CDict.add_group(cgroup, description='OBJECT.POST_PROCESS: POST PROCESS SETTINGS')

# Define whether (by deafult) to clear reduced directory
CDict.add('CLEAR_RED', value=False,
          dtype=bool, source=__NAME__, user=True, active=True,
          group=cgroup,
          description='Define whether (by deafult) to '
                      'clear reduced directory')

# Define whether (by default) to overwrite post processed files
CDict.add('OVERWRITE', value=False,
          dtype=bool, source=__NAME__, user=True, active=True,
          group=cgroup,
          description='Define whether (by default) to '
                      'overwrite post processed files')

# Define the header keyword store to insert extension comment after
CDict.add('HDREXT_COMMKEY', value=None,
          dtype=str, source=__NAME__, user=False,
          active=False, group=cgroup,
          description='Define the header keyword store '
                      'to insert extension comment after')


# =============================================================================
# DEBUG OUTPUT FILE SETTINGS
# =============================================================================
cgroup = 'DEBUG.OUTFILE'
CDict.add_group(cgroup, description='DEBUG.OUTPUT_FILE: '
                                    'DEBUG OUTPUT FILE SETTINGS')

# Whether to save background debug file (large 0.5 GB per file)
#   one of these per extraction (lots)
CDict.add('BCKGRD_FILE', value=False,
          dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Whether to save background debug '
                      'file (large 0.5 GB per file) one '
                      'of these per extraction (lots)')

# Whether to save the shape in and out debug files (around 0.1 GB per file)
#   but only one set of these per night
CDict.add('SHAPE_FILES', value=False,
          dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Whether to save the shape in and '
                      'out debug files (around 0.1 GB per '
                      'file) but only one set of these '
                      'per night')

# Whether to save the uncorrected for FP C fiber leak files
#      (around 0.01 GB per file) one of these per fiber
CDict.add('UNCORR_EXT_FILES', value=False,
          dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Whether to save the uncorrected '
                      'for FP C fiber leak files (around '
                      '0.01 GB per file) one of these per '
                      'fiber')

# =============================================================================
# DEBUG PLOT SETTINGS
# =============================================================================
cgroup = 'DEBUG.PLOT'
CDict.add_group(cgroup, description='DEBUG.PLOT: DEBUG PLOT SETTINGS')

# Enable preprocessing ramp-input debug plots.
CDict.add('PP_RAMP', value=None, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Enable ramp-input maps in apero_preprocess.')

# Enable preprocessing detector-correction debug plots.
CDict.add('PP_DETECTOR', value=None, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Enable detector comparisons in apero_preprocess.')

# Enable preprocessing reference and 1/f debug plots.
CDict.add('PP_REFERENCE', value=None, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Enable SPIROU reference and 1/f comparisons.')

# Enable preprocessing cosmic-masking debug plots.
CDict.add('PP_COSMICS', value=None, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Enable SPIROU cosmic-masking comparisons.')

# Enable preprocessing LED-flat debug plots.
CDict.add('PP_LED', value=None, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Enable NIRPS LED-flat division and coverage maps.')

# Enable preprocessing corruption and shift QC debug plots.
CDict.add('PP_QC', value=None, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='Enable corruption and shift QC in apero_preprocess.')

# turn on dark image region debug plot
CDict.add('DARK_IMAGE_REGIONS', value=False,
          dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on dark image region '
                      'debug plot')

# turn on dark histogram debug plot
CDict.add('DARK_HISTOGRAM', value=False, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on dark histogram debug plot')

# turn on badpix map debug plot
CDict.add('BADPIX_MAP', value=False, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on badpix map debug plot')

# turn on localisation the width regions plot
CDict.add('LOC_WIDTH_REGIONS', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on localisation the width '
                      'regions plot')

# turn on localisation fiber doublet paroty plot
CDict.add('LOC_FIBER_DOUBLET_PARITY',
          value=False, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on localisation fiber '
                      'doublet paroty plot')

# turn on localisation gap in orders plot
CDict.add('LOC_GAP_ORDERS', value=False, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on localisation gap in orders '
                      'plot')

# turn on localisation image fit plot
CDict.add('LOC_IMAGE_FIT', value=False, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on localisation image fit plot')

# turn on localisation image corners plot
CDict.add('LOG_IM_CORNER', value=False, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on localisation image corners '
                      'plot')

# turn on localisation image regions plot
CDict.add('LOC_IM_REGIONS', value=False, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on localisation image regions '
                      'plot')

# turn on the shape dx debug plot
CDict.add('SHAPE_DX', value=False, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on the shape dx debug plot')

# turn on the shape angle offset (all orders in loop) debug plot
CDict.add('SHAPE_ANGLE_OFFSET_ALL', value=False,
          dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on the shape angle '
                      'offset (all orders in loop) '
                      'debug plot')

# turn on the shape angle offset (one selected order) debug plot
CDict.add('SHAPE_ANGLE_OFFSET', value=False,
          dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on the shape angle offset '
                      '(one selected order) debug plot')

# turn on the shape local zoom plot
CDict.add('SHAPEL_ZOOM_SHIFT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the shape local zoom plot')

# turn on the shape linear transform params plot
CDict.add('SHAPE_LINEAR_TPARAMS', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the shape linear '
                      'transform params plot')

# turn on the flat order fit edges debug plot (loop)
CDict.add('FLAT_ORDER_FIT_EDGES1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the flat order fit '
                      'edges debug plot (loop)')

# turn on the flat order fit edges debug plot (selected order)
CDict.add('FLAT_ORDER_FIT_EDGES2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the flat order fit '
                      'edges debug plot (selected '
                      'order)')

# turn on the flat blaze order debug plot (loop)
CDict.add('FLAT_BLAZE_ORDER1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the flat blaze order '
                      'debug plot (loop)')

# turn on the flat blaze order debug plot (selected order)
CDict.add('FLAT_BLAZE_ORDER2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the flat blaze order debug '
                      'plot (selected order)')

# turn on the flat edge plot
CDict.add('FLAT_EDGE_ORDERS', value=False, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on the flat edge plot')

# turn on thermal background (in extract) debug plot
CDict.add('THERMAL_BACKGROUND', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on thermal background '
                      '(in extract) debug plot')

# turn on the extraction spectral order debug plot (loop)
CDict.add('EXTRACT_SPECTRAL_ORDER1',
          value=False, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on the extraction '
                      'spectral order debug plot '
                      '(loop)')

# turn on the extraction spectral order debug plot (selected order)
CDict.add('EXTRACT_SPECTRAL_ORDER2',
          value=False, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on the extraction '
                      'spectral order debug plot '
                      '(selected order)')

# turn on the extraction 1d spectrum debug plot
CDict.add('EXTRACT_S1D', value=False, dtype=bool,
          source=__NAME__, user=True, active=False, group=cgroup,
          description='turn on the extraction 1d spectrum'
                      ' debug plot')

# turn on the extraction 1d spectrum weight (before/after) debug plot
CDict.add('EXTRACT_S1D_WEIGHT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the extraction 1d spectrum'
                      ' weight (before/after) debug plot')

# turn on the wave line fiber comparison plot
CDict.add('WAVE_FIBER_COMPARISON', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave line fiber '
                      'comparison plot')

# turn on the wave line fiber comparison plot
CDict.add('WAVE_FIBER_COMP', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave line fiber comparison plot')

# turn on the wave length vs cavity width plot
CDict.add('WAVE_WL_CAV', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave length vs cavity width plot')

# turn on the wave length vs cavity width plot
CDict.add('WL_CAV_PLOT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave length vs cavity '
                      'width plot')

# turn on the wave diff HC histograms plot
CDict.add('WAVE_HC_DIFF_HIST', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave diff HC histograms plot')

# turn on the wave slinky e-width plot
CDict.add('WAVE_SLINKY_EW_COV', value=False, dtype=bool,
          source=__NAME__, user=True, active=False, group=cgroup,
          description='turn on the wave slinky e-width plot')

# turn on the wave slinky fit plot
CDict.add('WAVE_SLINKY_FIT', value=False, dtype=bool,
          source=__NAME__, user=True, active=False, group=cgroup,
          description='turn on the wave slinky fit plot')

# TODO: WAVE plots need sorting

# turn on the wave solution hc guess debug plot (in loop)
CDict.add('WAVE_HC_GUESS', value=False,
          dtype=bool, source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the wave solution hc guess '
                      'debug plot (in loop)')

# turn on the wave solution hc brightest lines debug plot
CDict.add('WAVE_HC_BRIGHTEST_LINES',
          value=False, dtype=bool, source=__NAME__,
          user=True, active=False, group=cgroup,
          description='turn on the wave solution hc '
                      'brightest lines debug plot')

# turn on the wave solution hc triplet fit grid debug plot
CDict.add('WAVE_HC_TFIT_GRID', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution hc '
                      'triplet fit grid debug plot')

# turn on the wave solution hc resolution map debug plot
CDict.add('WAVE_RESMAP', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution hc '
                      'resolution map debug plot')

# turn on the wave solution hc resolution map debug plot
CDict.add('WAVE_HC_RESMAP', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution hc '
                      'resolution map debug plot')

# turn on the wave solution littrow check debug plot
CDict.add('WAVE_LITTROW_CHECK1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution littrow'
                      ' check debug plot')

# turn on the wave solution littrow extrapolation debug plot
CDict.add('WAVE_LITTROW_EXTRAP1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution '
                      'littrow extrapolation '
                      'debug plot')

# turn on the wave solution littrow check debug plot
CDict.add('WAVE_LITTROW_CHECK2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution '
                      'littrow check debug plot')

# turn on the wave solution littrow extrapolation debug plot
CDict.add('WAVE_LITTROW_EXTRAP2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution '
                      'littrow extrapolation debug '
                      'plot')

# turn on the wave solution final fp order debug plot
CDict.add('WAVE_FP_FINAL_ORDER', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution final '
                      'fp order debug plot')

# turn on the wave solution fp local width offset debug plot
CDict.add('WAVE_FP_LWID_OFFSET', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution fp '
                      'local width offset debug plot')

# turn on the wave solution fp wave residual debug plot
CDict.add('WAVE_FP_WAVE_RES', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution fp wave '
                      'residual debug plot')

# turn on the wave solution fp fp_m_x residual debug plot
CDict.add('WAVE_FP_M_X_RES', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution fp '
                      'fp_m_x residual debug plot')

# turn on the wave solution fp interp cavity width 1/m_d hc debug plot
CDict.add('WAVE_FP_IPT_CWID_1MHC', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution fp '
                      'interp cavity width 1/m_d hc '
                      'debug plot')

# turn on the wave solution fp interp cavity width ll hc and fp debug plot
CDict.add('WAVE_FP_IPT_CWID_LLHC', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution fp '
                      'interp cavity width ll hc and '
                      'fp debug plot')

# turn on the wave solution old vs new wavelength difference debug plot
CDict.add('WAVE_FP_LL_DIFF', value=False, dtype=bool,
          source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the wave solution old vs '
                      'new wavelength difference debug plot')

# turn on the wave solution fp multi order debug plot
CDict.add('WAVE_FP_MULTI_ORDER', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution fp '
                      'multi order debug plot')

# turn on the wave solution fp single order debug plot
CDict.add('WAVE_FP_SINGLE_ORDER', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave solution fp '
                      'single order debug plot')

# turn on the wave lines hc/fp expected vs measured debug plot
#  (will plot once for hc once for fp)
CDict.add('WAVEREF_EXPECTED', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave lines hc/fp '
                      'expected vs measured debug plot'
                      '(will plot once for hc once for fp)')

# turn on the wave lines "what went wrong" debug plot (guesses and fits
#  for every order with fewer than 50% of the expected lines found)
CDict.add('WAVE_ORD_BAD', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave lines "what went wrong" debug '
                      'plot (guesses and fits for every order with '
                      'fewer than 50% of the expected lines found)')

# turn on the FP peak-number correction residual debug plot
CDict.add('WAVE_FP_COUNT_CORR', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the FP peak-number correction '
                      'residual debug plot')

# turn on the wave per night iteration debug plot
CDict.add('WAVENIGHT_ITERPLOT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave per night '
                      'iteration debug plot')

# turn on the wave per night hist debug plot
CDict.add('WAVENIGHT_HISTPLOT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the wave per night '
                      'hist debug plot')
# turn on the sky model region plot
CDict.add('TELLU_SKYMODEL_REGION_PLOT',
          value=False, dtype=bool,
          source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the sky model '
                      'region plot')

# turn on the sky model median plot
CDict.add('TELLU_SKYMODEL_MED',
          value=False, dtype=bool,
          source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the sky model '
                      'median plot')

# turn on the sky model median plot
CDict.add('TELLU_SKYMODEL_LINEFIT',
          value=False, dtype=bool,
          source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the sky model '
                      'median plot')

# turn on the sky correction debug plot
CDict.add('TELLU_SKY_CORR_PLOT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the sky correction '
                      'debug plot')

# turn on the telluric pre-cleaning ccf debug plot
CDict.add('TELLUP_MEAN_RES', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the telluric pre-cleaning '
                      'slope mean res debug plot')

# turn on the telluric pre-cleaning ccf debug plot
CDict.add('TELLUP_WAVE_TRANS', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the telluric pre-cleaning '
                      'ccf debug plot')

# turn on the telluric pre-cleaning result debug plot
CDict.add('TELLUP_ABSO_SPEC', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the telluric pre-cleaning '
                      'result debug plot')

# turn on the telluric OH cleaning debug plot
CDict.add('TELLUP_CLEAN_OH', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the telluric OH cleaning '
                      'debug plot')

# turn on the make tellu wave flux debug plot (in loop)
CDict.add('MKTELLU_WAVE_FLUX1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the make tellu wave flux '
                      'debug plot (in loop)')

# turn on the make tellu wave flux debug plot (single order)
CDict.add('MKTELLU_WAVE_FLUX2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the make tellu wave flux '
                      'debug plot (single order)')

# turn on the make tellu model plot
CDict.add('MKTELLU_MODEL', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the make tellu model plot')

# turn on the fit tellu pca component debug plot (in loop)
CDict.add('FTELLU_PCA_COMP1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu pca component'
                      ' debug plot (in loop)')

# turn on the fit tellu pca component debug plot (single order)
CDict.add('FTELLU_PCA_COMP2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu pca component '
                      'debug plot (single order)')

# turn on the fit tellu reconstructed spline debug plot (in loop)
CDict.add('FTELLU_RECON_SPLINE1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu '
                      'reconstructed spline debug '
                      'plot (in loop)')

# turn on the fit tellu reconstructed spline debug plot (single order)
CDict.add('FTELLU_RECON_SPLINE2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu '
                      'reconstructed spline debug '
                      'plot (single order)')

# turn on the fit tellu wave shift debug plot (in loop)
CDict.add('FTELLU_WAVE_SHIFT1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu wave shift'
                      ' debug plot (in loop)')

# turn on the fit tellu wave shift debug plot (single order)
CDict.add('FTELLU_WAVE_SHIFT1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu wave shift '
                      'debug plot (single order)')

# turn on the fit tellu reconstructed absorption debug plot (in loop)
CDict.add('FTELLU_RECON_ABSO1', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu '
                      'reconstructed absorption debug '
                      'plot (in loop)')

# turn on the fit tellu reconstructed absorption debug plot (single order)
CDict.add('FTELLU_RECON_ABSO2', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu '
                      'reconstructed absorption debug '
                      'plot (single order)')

# turn on the fit tellu res model debug plot
CDict.add('FTELLU_RES_MODEL', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the fit tellu res model '
                      'debug plot')

# turn on the finite resolution correction debug plot
CDict.add('TELLU_FINITE_RES_CORR', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the finite resolution '
                      'correction debug plot')

# turn on the berv coverage debug plot
CDict.add('MKTEMP_BERV_COV', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the berv coverage '
                      'debug plot')

# turn on the template s1d deconvolution plot
CDict.add('MKTEMP_S1D_DECONV', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the template s1d '
                      'deconvolution plot')

# turn on the ccf rv fit debug plot (in a loop around orders)
CDict.add('CCF_RV_FIT_LOOP', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the ccf rv fit debug '
                      'plot (in a loop around orders)')

# turn on the ccf rv fit debug plot (for the mean order value)
CDict.add('CCF_RV_FIT', value=False,
          dtype=bool, source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the ccf rv fit debug plot '
                      '(for the mean order value)')

# turn on the ccf spectral order vs wavelength debug plot
CDict.add('CCF_SWAVE_REF', value=False,
          dtype=bool, source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the ccf spectral order vs '
                      'wavelength debug plot')

# turn on the ccf photon uncertainty debug plot
CDict.add('CCF_PHOTON_UNCERT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the ccf photon uncertainty '
                      'debug plot')

# turn on the polar fit continuum plot
CDict.add('POLAR_FIT_CONT', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the polar fit continuum '
                      'plot')

# turn on the polar continuum debug plot
CDict.add('POLAR_CONTINUUM', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the polar continuum '
                      'debug plot')

# turn on the polar results debug plot
CDict.add('POLAR_RESULTS', value=False,
          dtype=bool, source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the polar results debug plot')

# turn on the polar stokes i debug plot
CDict.add('POLAR_STOKES_I', value=False,
          dtype=bool, source=__NAME__, user=True,
          active=False, group=cgroup,
          description='turn on the polar stokes i debug plot')

# turn on the polar lsd debug plot
CDict.add('POLAR_LSD', value=False,
          dtype=bool, source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the polar lsd debug plot')

# turn on the static detector debug plot
CDict.add('STATIC_DET', value=False,
          dtype=bool, source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the static detector debug plot')

# turn on the static wavelength debug plot
CDict.add('STATIC_WAVE', value=False,
          dtype=bool, source=__NAME__, user=True, active=False,
          group=cgroup,
          description='turn on the static wavelength debug plot')

# =============================================================================
# TOOLS REPROCESS SETTINGS
# =============================================================================
cgroup = 'TOOLS.REPROCESS'
CDict.add_group(cgroup, description='TOOLS.REPROCESS: REPROCESS SETTINGS')

# Define which block kinds to reindex (warning can take a long time)
#    only select block kinds that have (or could be) manually changed
CDict.add('REINDEX_BLOCKS', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          user=True, active=True,
          description='Define which block kinds to '
                      'reindex (warning can take a '
                      'long time) only select block '
                      'kinds that have (or could be) '
                      'manually changed')

# Define whether to use multiprocess "pool" or "process" or use "linear"
#     mode when parallelising recipes
CDict.add('MP_TYPE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          user=True, active=True,
          options=['pool', 'process'],
          description='Define whether to use multiprocess '
                      '"pool" or "process" or use "linear" '
                      'mode when parallelising recipes')

# Define whether to use multiprocess "pool" or "process" or use "linear"
#     mode when validating recipes
CDict.add('MP_TYPE_VAL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          user=True, active=True,
          options=['linear', 'pool', 'process', 'pathos'],
          description='Define whether to use multiprocess '
                      '"pool" or "process" or use "linear" '
                      'mode when validating recipes')

# Define whether to use multiprocess "pool" or "process" or use "linear"
#     mode when reading raw headers for the file index
CDict.add('MP_FINDEX', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          user=True, active=True,
          options=['linear', 'pool', 'process', 'pathos'],
          description='Define whether to use multiprocess '
                      '"pool" or "process" or use "linear" '
                      'mode when reading raw headers for the file index')

# Define multiprocessing mode for log database update
CDict.add('MP_LOGDB', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          user=True, active=True,
          options=['linear', 'pool', 'process', 'pathos'],
          description='Define whether to use multiprocess '
                      '"pool" or "process" or use "linear" '
                      'mode when updating log database')

# Define multiprocessing mode for calibration/telluric database update
CDict.add('MP_CALIB', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          user=True, active=True,
          options=['linear', 'pool', 'process', 'pathos'],
          description='Define whether to use multiprocess '
                      '"pool" or "process" or use "linear" '
                      'mode when updating log database')

# Key for use in run files
CDict.add('RUN_KEY', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Key for use in run files')

# Define the obs_dir column name for raw file table
CDict.add('OBSDIR_COL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the obs_dir column name '
                       'for raw file table'))

# Define the KW_OBJTYPE allowed for a science target
CDict.add('OBJECT_TYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define the KW_OBJTYPE allowed for '
                       'a science target'))

# Define the pi name column name for raw file table
CDict.add('PI_NAME_COL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the pi name column name for '
                       'raw file table'))

# Define the modified file column name for raw file table
CDict.add('MODIFIED_COL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the modified file column '
                       'name for raw file table'))

# Define the sort column (from header keywords) for raw file table
CDict.add('SORTCOL_HDRKEY', value=None,
          dtype=str, source=__NAME__, group=cgroup,
          description=('Define the sort column (from '
                       'header keywords) for raw file '
                       'table'))

# Define the raw index filename
CDict.add('RAW_INDEX_FILE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the raw index filename')

# define the sequence (1 of 5, 2 of 5 etc) col for raw file table
CDict.add('SEQ_COL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('define the sequence (1 of 5, 2 of 5 '
                       'etc) col for raw file table'))

# define the time col for raw file table
CDict.add('TIME_COL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('define the time col for raw file '
                       'table'))

# Define the rejection sql query (between identifier and reject list col)
#    must use a valid reject database column and use {identifier} in query
CDict.add('REJECT_SQL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the rejection sql query '
                      '(between identifier and reject '
                      'list col) must use a valid reject '
                      'database column and use {identifier} '
                      'in query')

# Define the number of targets to remove (max) per query
CDict.add('REMOVE_NGROUP', value=20, dtype=int,
          source=__NAME__, group=cgroup,
          description='Define the number of targets to remove (max) per query')

# Define the extra SQL science object select critera
CDict.add('OBJ_SCI_SQL', value='', dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the extra SQL science '
                      'object select critera')


# =============================================================================
# FILE DATE-BASED LOGIC SETTINGS
# =============================================================================
cgroup = 'FILES.DATES'
CDict.add_group(cgroup,
                description='FILES.DATES: DATE-BASED FILE LOGIC SETTINGS')

# Date ranges (MJD) for allowed HC DPRTYPES when filelogic='date'
CDict.add('HCFILES', value=None, dtype=dict, source=__NAME__, group=cgroup,
          description=('Date ranges (MJD) for allowed HC DPRTYPES when '
                       'filelogic="date"'))

# =============================================================================
# TOOLS: GENERAL SETTINGS
# =============================================================================
cgroup = 'TOOLS.GEN'
CDict.add_group(cgroup, description='TOOLS.GENERAL: GENERAL TOOL SETTINGS')

# define the default database to remake
CDict.add('REMAKE_DB_DEFALUT', value='calibration',
          dtype=str, source=__NAME__, group=cgroup,
          description=('define the default database to '
                       'remake'))

# Define whether we try to create a latex summary pdf
#   (turn this off if you have any problems with latex/pdflatex)
CDict.add('SUMMARY_LATEX_PDF', value=True, dtype=bool,
          source=__NAME__, group=cgroup, active=False,
          user=True,
          description='Define whether we try to create a latex '
                      'summary pdf (turn this off if you have '
                      'any problems with latex/pdflatex)')

# Define exposure meter minimum wavelength for mask
CDict.add('EXPMETER_MIN_LAMBDA', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define exposure meter minimum '
                       'wavelength for mask'))

# Define exposure meter maximum wavelength for mask
CDict.add('EXPMETER_MAX_LAMBDA', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define exposure meter maximum '
                       'wavelength for mask'))

# Define exposure meter telluric threshold (minimum tapas transmission)
CDict.add('EXPMETER_TELLU_THRES', value=None, dtype=float,
          source=__NAME__, group=cgroup,
          description=('Define exposure meter telluric '
                       'threshold (minimum tapas '
                       'transmission)'))

# Define the types of file allowed for drift measurement
CDict.add('DRIFT_DPRTYPES', value=None,
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=('Define the types of file allowed for '
                       'drift measurement'))

# Define the fiber dprtype allowed for drift measurement (only FP)
CDict.add('DRIFT_DPR_FIBER_TYPE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the fiber dprtype allowed '
                       'for drift measurement (only FP)'))

# =============================================================================
# ARI SETTINGS
# =============================================================================
cgroup = 'TOOLS.ARI'
CDict.add_group(cgroup, description='TOOLS.ARI: ARI SETTINGS')

# Define the ari instrument (may be different from the apero instrument)
CDict.add('INSTRUMENT', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the ari instrument (may be different'
                      ' from the apero instrument)')
# Define the ari user name
CDict.add('USER', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the ari user name')

# Define the ari number of cores
CDict.add('NCORES', value=None, dtype=int, source=__NAME__,
          group=cgroup,
          description='Define the ari number of cores')

# Define the ari spectrum wavelength ranges in nm
CDict.add('WAVE_RANGES', value=None, dtype=dict,
          source=__NAME__, group=cgroup,
          description='Define the ari spectrum wavelength '
                      'ranges in nm')

# Wavelength range of interest for debug telluric correction map
ARI_TCORR_MAP_WAVE_RANGE = Const('ARI_TCORR_MAP_WAVE_RANGE', value=None,
                                 dtype=list, source=__NAME__, group=cgroup,
                                 description='Wavelength range of interest for '
                                             'debug telluric correction map')

# Define the ari ssh properties to copy the website to
CDict.add('SSH_COPY', value=None, dtype=dict, source=__NAME__,
          group=cgroup,
          description='Define the ari ssh properties to copy the '
                      'website to')

# Define whether to protect the ari pages with a password
CDict.add('PROTECT', value=True, dtype=bool, source=__NAME__,
          group=cgroup,
          description='Whether to protect the ari pages with a password')

# Define the ari group (For login access to pages)
CDict.add('GROUP', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the ari group (For login access to '
                      'pages)')

# Define whether to reset the ari working directory
CDict.add('RESET', value=False, dtype=bool, source=__NAME__,
          group=cgroup,
          description='Define whether to reset the ari working '
                      'directory')

# Define whether to filter by objects
CDict.add('FILTER_OBJECTS', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='Define whether to filter by objects')

# Define the list of objects to filter in ari
CDict.add('FILTER_OBJECTS_LIST', value=None,
          dtype=list, source=__NAME__, group=cgroup,
          description='Define the list of objects to '
                      'filter in ari')

# Define the header key props for ari
CDict.add('HEADER_PROPS', value=None, dtype=dict,
          source=__NAME__, group=cgroup,
          description='Define the header key props for ari')

# Define the finding charts dictionary for ari
CDict.add('FINDING_CHARTS', value=None, dtype=dict,
          source=__NAME__, group=cgroup,
          description='Define the finding charts dictionary '
                      'for ari')

# Define the ARI orders for calib plot
CDict.add('CAL_ORDERS', value=None, dtype=list, dtypei=int,
          source=__NAME__, group=cgroup,
          description='Define the ARI orders for calib plot')

# Define the ARI reset directory (relative paths to copy into the "other"
#   directory on installation/reset)
ari_reset_dict = dict()
ari_reset_dict['sphinx-setup'] = ('tools/resources/ari/working',
                                  'ari')
ari_reset_dict['ari-setup'] = ('tools/resources/ari/ari-config',
                               'ari-config')
ari_reset_dict['ari-home'] = ('tools/resources/ari/ari-home', 'ari-home')
CDict.add('RESET_DICT', value=ari_reset_dict,
          dtype=dict, source=__NAME__, group=cgroup,
          description='Define the ARI reset directory (relative '
                      'paths to copy into the "other" directory '
                      'on installation/reset)')

# =============================================================================
# APERO CHECKS SETTINGS
# =============================================================================
cgroup = 'TOOLS.APERO_CHECK'
# Path relative to PATH.OTHER where the apero check yamls are stored
CDict.add('PATH', value='acheck', dtype=str,
          source=__NAME__, group=cgroup,
          description='Path relative to PATH.OTHER where the apero check '
                      'yamls are stored')

# =============================================================================
# STATIC SETTINGS
# =============================================================================
cgroup = 'TOOLS.STATIC'
CDict.add_group(cgroup, description='TOOLS.STATIC: STATIC SETTINGS')

# Define the sub-directory in PATH.ASSETS to put new static calibrations in
CDict.add('DET_PATH', value='engineering', dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the sub-directory in PATH.ASSETS to put new '
                      'static calibrations in')

# Define the sub-directory in PATH.ASSETS to put new static calibrations in
CDict.add('CAL_PATH', value='calib', dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the sub-directory in PATH.ASSETS to put new '
                      'static calibrations in')

# Define the shortest allowed longest exposure time for the DARKs provided
#    [in s]
CDict.add('SHORTEST_LONG_DARK_EXPTIME', value=600, dtype=float,
          source=__NAME__, group=cgroup,
          description='Define the shortest allowed longest exposure time '
                      'for the DARKs provided [in s]',
          long_description='The detector static step fits the dark current '
                           'of each amplifier pixel against exposure time. '
                           'The longest DARK given must be at least this '
                           'long (in seconds) or the step stops. With two '
                           'or more exposure times they must differ by at '
                           'least a factor of two; with a single exposure '
                           'time the slope is set to zero and the median is '
                           'used as the intercept. The detector settings of '
                           'the static run file can override this value '
                           '(shortest_long_dark_exptime).')

# =============================================================================
# INFO VISUALIZATION SETTINGS
# =============================================================================
cgroup = 'TOOLS.INFO_VISU'

# zoom 1 value for info visu plots
CDict.add('Z1', value=None, dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='(Min, Max) zoom 1 value for info visu plots')

# zoom 2 value for info visu plots
CDict.add('Z2', value=None, dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='(Min, Max) zoom 2 value for info visu plots')

# zoom 3 value for info visu plots
CDict.add('Z3', value=None, dtype=list, dtypei=float,
          source=__NAME__, group=cgroup,
          description='(Min, Max) zoom 3 value for info visu plots')

# Plot order for LBL etc in info plots
CDict.add('EXT_ORDER', value=None, dtype=int, source=__NAME__, group=cgroup,
          description='Plot order for LBL etc in info plots')

# Define whether to use multiprocess "pool" or "process" or use "linear"
#     mode when running visualization info plots
CDict.add('MP_MODE', value='process', dtype=str,
          source=__NAME__, group=cgroup,
          user=True, active=True,
          options=['linear', 'pool', 'process', 'pathos'],
          description='Define whether to use multiprocess '
                      '"pool" or "process" or use "linear" '
                      'mode when running visualization info plots')

# =============================================================================
# Instrument-onboarding core constants
# =============================================================================
CDict.set('BIN_IN_TIME', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('CHECKFP_PERCENTILE', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('CHECK_FP_CENT_SIZE', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('CHECK_FP_THRES', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('CMETRIC1_THRES', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('CMETRIC1_TYPES', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('DAYFRAC', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('DTIME_CHECK', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('FORCE_WAVESOL', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('GROUP_FILE_LIMIT', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('MAX_DTIME', source=__NAME__, group='CAL.GEN',
          onboarding=dict(core=True))
CDict.set('AREL_ADELTA', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('AREL_GSHEET_ACOL', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('AREL_GSHEET_ID', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('AREL_GSHEET_LCOL', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('AREL_GSHEET_URL', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('AREL_LDELTA', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('AREL_RDELTA', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('DATA_ENGINEERING', source=__NAME__, group='DATA',
          onboarding=dict(core=True))
CDict.set('HCFILES', source=__NAME__, group='FILES.DATES',
          onboarding=dict(core=True))
CDict.set('APPLY_LOWER_BOUND', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('APPLY_UPPER_BOUND', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('COMBINE_INPUT', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('EFFGAIN', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('FIBER_TYPES', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('FLIP_INPUT', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('FLIP_METHOD', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('FWHM_PIXEL_LSF', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('PIXEL_SIZE', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('POLAR_RHOMB_POS', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('RAW_PP_ROT', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('RESIZE_IMAGE', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('X_FULL', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('X_HIGH', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('X_LOW', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('Y_FULL', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('Y_HIGH', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('Y_LOW', source=__NAME__, group='IMAGE',
          onboarding=dict(core=True))
CDict.set('FIND_ENDDATE', source=__NAME__, group='REF',
          onboarding=dict(core=True))
CDict.set('FIND_STARTDATE', source=__NAME__, group='REF',
          onboarding=dict(core=True))
CDict.set('FIND_TIMECOL', source=__NAME__, group='REF',
          onboarding=dict(core=True))

# =============================================================================
# Detector setup metadata used by the static YAML editor.
CDict.add('FLAT_BIN_SIZE', value=None, dtype=int, minimum=1,
          source=__NAME__, group='TOOLS.STATIC', onboarding=False,
          description='Number of pixels per bin in the high-pass flat model.',
          long_description='The high-pass flat is the median LED frame '
                           'divided iteratively by a median-binned, '
                           'linearly upsampled copy of itself until the '
                           'binned image changes by less than 1e-4. This is '
                           'the size of a bin in pixels: smaller bins remove '
                           'more large-scale structure (and more of the '
                           'real pixel-to-pixel signal if too small); the '
                           'detector size should be a multiple of it.')
CDict.add('FRAC_FLAT_BAD', value=None, dtype=float, minimum=0, maximum=1,
          source=__NAME__, group='TOOLS.STATIC', onboarding=False,
          description='Maximum fractional flat deviation for good pixels.',
          long_description='After the large-scale structure is removed the '
                           'high-pass flat is centred on 1. Pixels whose '
                           'value differs from 1 by more than this fraction '
                           '(e.g. 0.3 for 30%) are set to NaN in the static '
                           'flat and so become bad pixels.')
CDict.add('DARK_THRESHOLD', value=None, dtype=float, minimum=0,
          source=__NAME__, group='TOOLS.STATIC', onboarding=False,
          description='Dark current threshold used to identify hot pixels.',
          long_description='A pixel is a hot pixel when its value in the '
                           'first DARK file is above this threshold (in the '
                           'units of that file), it is more than three times '
                           'the median of its 3x3 neighbourhood, it is valid '
                           'in the high-pass flat and none of its neighbours '
                           'is also hot. Hot pixels are written to the '
                           'static hot-pixel file with their significance.')
CDict.add('LED_THRESHOLD', value=None, dtype=float, minimum=0,
          source=__NAME__, group='TOOLS.STATIC', onboarding=False,
          description='Minimum flat illumination for valid detector pixels.',
          long_description='Each LED frame is divided by its median before '
                           'the frames are combined, so this threshold is a '
                           'fraction of the median illumination. Pixels of '
                           'the combined LED frame below it (masked or '
                           'unilluminated regions), or more than 3 sigma '
                           'beyond the 16th-84th percentile range, are '
                           'excluded from the flat. Use 0 for a detector '
                           'with no focal-plane mask.')

# =============================================================================
# STATIC WAVELENGTH SETTINGS
# =============================================================================
cgroup = 'TOOLS.STATIC.WAVE'
# the static YAML "wavelength" section (static_wave onboarding stage and
#    apero_static --mode=wavelength): the values live in the static YAML,
#    these entries describe them
CDict.add_group(cgroup, description='TOOLS.STATIC.WAVE: STATIC WAVELENGTH '
                                    'SETTINGS')
CDict.add('WAVE_FIBER', value=None, dtype=str,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Reference fiber, solved first without a known cavity.',
          long_description='The reference fiber is solved blind: the cavity '
                           'length of the Fabry-Perot is searched from its HC '
                           'lines and FP peaks. Every other fiber then starts '
                           'from this cavity (one etalon feeds every fiber), '
                           'unless INDEPENDENT is set. Choose the fiber with '
                           'the best HC and FP signal, usually the science '
                           'fiber (AB for SPIRou, A for NIRPS). It must be one '
                           'of FIBERS.')
CDict.add('FIBERS', value=None, dtype=list, dtypei=str,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Fibers to solve (null: every extracted fiber).',
          long_description='The fibers whose wavelength solution is solved '
                           'from the extracted HC and FP. A fiber needs both '
                           'an HC and an FP extraction. Fibers of the '
                           'instrument that are not solved (e.g. A and B of '
                           'SPIRou) get the solution of the reference fiber '
                           'when the files are written.')
CDict.add('INDEPENDENT', value=None, dtype=bool,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Solve every fiber blind (not from the reference '
                      'cavity).',
          long_description='False (default): the other fibers use the cavity '
                           'of the reference fiber, corrected by a low-order '
                           'polynomial (REF_DEG) of their own, so the cavity '
                           'stays the reference one where a fiber has few '
                           'lines. True: every fiber searches its own cavity, '
                           'which is slower and less robust; use it to check '
                           'that the fibers agree.')
CDict.add('WAVE_DOMAIN', value=None, dtype=list, dtypei=float,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Wavelength range of the instrument (nm): [min, max].',
          long_description='Wavelength of the first extracted pixel of the '
                           'bluest order and of the last pixel of the reddest '
                           'order, roughly. The HC catalogue lines are cut to '
                           'this range (widened by WAVE_APPROX).')
CDict.add('WAVE_APPROX', value=None, dtype=float, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Fractional margin on WAVE_DOMAIN for the HC catalogue.',
          long_description='HC catalogue lines between WAVE_DOMAIN[0] x (1 - '
                           'WAVE_APPROX) and WAVE_DOMAIN[1] x (1 + '
                           'WAVE_APPROX) are kept. Increase it when the domain '
                           'is only known roughly.')
CDict.add('WAVE_FIRST', value=None, dtype=float, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Approximate central wavelength of the first extracted '
                      'order (nm).',
          long_description='With WAVE_LAST, this gives the expected central '
                           'wavelength of every order: 1 / lambda is taken '
                           'linear in the order number between the first and '
                           'the last extracted order. Each order is then '
                           'searched within WAVE_TOL of that wavelength.')
CDict.add('WAVE_LAST', value=None, dtype=float, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Approximate central wavelength of the last extracted '
                      'order (nm).',
          long_description='See WAVE_FIRST: the central wavelength of the last '
                           'extracted order, used for the expected wavelength '
                           'of every order.')
CDict.add('WAVE_TOL', value=None, dtype=float, minimum=0, maximum=1,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Fractional tolerance on the central wavelength of each '
                      'order.',
          long_description='Each order is searched between its expected '
                           'central wavelength x (1 - WAVE_TOL) and x (1 + '
                           'WAVE_TOL). A larger value allows a poorer guess of '
                           'WAVE_FIRST and WAVE_LAST, at the cost of a wider '
                           'search (more chances of a wrong match).')
CDict.add('RESOLUTION', value=None, dtype=float, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Approximate resolving power (null: unknown).',
          long_description='When set, the cavity search only tries cavities '
                           'whose FP peak width is consistent with a resolving '
                           'power between 0.5 and 1.5 times this value, which '
                           'narrows the search. Null: any value from 30 000 to '
                           '250 000 is tried.')
CDict.add('CAVITY_MM', value=None, dtype=list, dtypei=float,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Optional [min, max] range of the FP cavity D = 2nd '
                      '(mm).',
          long_description='The optical cavity of the Fabry-Perot, D = 2 n d '
                           '(twice the gap times the refractive index), in mm. '
                           'When known roughly (e.g. from the etalon '
                           'specification), giving a range makes the cavity '
                           'search faster and safer. Null: the cavity is found '
                           'from the data alone.')
CDict.add('N_HC_SEARCH', value=None, dtype=int, minimum=1,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Brightest HC lines per order used in the searches.',
          long_description='The cavity and integer searches only use the '
                           'brightest HC lines of each order (the probe orders '
                           'are also chosen from them). More lines make the '
                           'searches more robust but slower; too few may not '
                           'constrain an order.')
CDict.add('N_HC_FIT', value=None, dtype=int, minimum=1,
          source=__NAME__, group=cgroup, onboarding=False,
          description='HC lines per order used in the final fit.',
          long_description='The most HC lines of each order detected and '
                           'matched to the catalogue for the final wavelength '
                           'polynomial of the order.')
CDict.add('N_PROBES', value=None, dtype=int, minimum=1,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Orders probed in the cavity search.',
          long_description='The usable orders are split into this many groups '
                           'and the order with the most HC leverage of each '
                           'group is searched for the cavity. More probes are '
                           'safer (they must agree) but slower.')
CDict.add('CAVITY_DEG', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Degree of the cavity D(lambda) (0: chosen from the '
                      'data).',
          long_description='The cavity length varies slowly with wavelength '
                           '(dispersion of the etalon). It is fitted as a '
                           'polynomial of this degree (at most 12 and a third '
                           'of the orders). 0: the degree is chosen from the '
                           'data.')
CDict.add('WAVE_DEG', value=None, dtype=int, minimum=1,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Degree of the wavelength polynomial of each order.',
          long_description='Each order\'s wavelength is a polynomial of the '
                           'pixel of this degree (lower when an order has '
                           'fewer than four times as many lines). It is also '
                           'the degree of the written static solution.')
CDict.add('SIGN', value=None, dtype=int, options=[-1, 0, 1],
          source=__NAME__, group=cgroup, onboarding=False,
          description='Sign of the FP order along the comb (+1/-1; 0: from '
                      'the FP).',
          long_description='Whether the FP interference order increases (+1) '
                           'or decreases (-1) with pixel along an order. 0: '
                           'found from the FP itself. Set it only if the '
                           'automatic choice is wrong.')
CDict.add('MIN_Z', value=None, dtype=float, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Significance for an order\'s own solution.',
          long_description='An order keeps the integer FP order found from '
                           'its own HC lines only if that match is at least '
                           'this significant; other orders get theirs from '
                           'their neighbours (see FILL).')
CDict.add('TOL_SCALE', value=None, dtype=float, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='HC matching tolerance, in HC line half-widths.',
          long_description='An HC line matches a catalogue line when they are '
                           'within this many half-widths (half the measured HC '
                           'FWHM) of each other.')
CDict.add('FILL', value=None, dtype=bool,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Give orders without HC confirmation an integer from '
                      'their neighbours.',
          long_description='True: an order whose own HC match is not '
                           'significant (MIN_Z) gets its integer FP order from '
                           'the trend of its neighbours, so every order with '
                           'an FP comb is solved. False: such orders are left '
                           'unsolved.')
CDict.add('REF_DEG', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Other fibers: degree of their correction to the '
                      'reference cavity.',
          long_description='A fiber solved from the reference cavity fits its '
                           'own cavity as the reference curve times (1 + a '
                           'polynomial of this degree). This absorbs the drift '
                           'between the exposures and the noise of the '
                           'reference.')
CDict.add('WORKERS', value=None, dtype=int, minimum=0,
          source=__NAME__, group=cgroup, onboarding=False,
          description='Processes for the cavity search (0: CPUs - 1).',
          long_description='The probe orders of the cavity search run in '
                           'parallel with at most this many processes. 0: the '
                           'number of CPUs minus one.')

#  End of configuration file
# =============================================================================