"""
Default parameters for NO INSTRUMENT

This is the default config file

Created on 2019-01-17

@author: cook
"""
import pytz

from aperocore.base import base
from apero.base import base as apero_base
from aperocore.constants import constant_functions

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.instruments.default.config'
__PACKAGE__ = apero_base.__PACKAGE__
__version__ = apero_base.__version__
__authors__ = apero_base.__authors__
__date__ = apero_base.__date__
__release__ = apero_base.__release__
# Constants definition
Const = constant_functions.Const
CDict = constant_functions.ConstantsDict(__NAME__)

# set the title for output yaml files
CDict.title = CDict.yaml_title('APERO[{INSTRUMENT}] config file',
                               setup_program='apero_setup.py',
                               version=__version__, date=__date__)

# =============================================================================
# global settings
# =============================================================================
cgroup = 'GLOBAL'
CDict.add_group(cgroup, description='GLOBAL: global settings')

# Plotting mode (0-4)
CDict.add('PLOT_MODE', value=0, dtype=int,
          source=__NAME__, user=True,
          active=True, group=cgroup, options=[0, 1, 2, 3, 4],
          description='Plotting mode: '
                      '\n\t0: No plots'
                      '\n\t1: Summary plots only'
                      '\n\t2: Debug plots at the end of the recipe'
                      '\n\t3: Debug plots at creation'
                      '\n\t4: Select debug plots at recipe startup',
          long_description=('The plot mode controls which plots are created '
                            'and when debug plots are displayed. Summary '
                            'plots are saved to disk in modes 1, 2 and 3. '
                            'Mode 4 prompts for a selection and then uses '
                            'mode 3. On an interactive backend, mode 3 '
                            'pauses for debug plots. Set '
                            'APEROCORE_PLOT_STREAM_DIR to stream plots '
                            'separately; the plot mode and switches still '
                            'control which plots are created.'))

# Whether to run in debug mode
CDict.add('DEBUG', value=0, dtype=int, source=__NAME__, user=True,
          active=True, group=cgroup, options=[0, 1, 100, 200],
          description='Debug mode: '
                      '\n\t0: no debug '
                      '\n\t1: some debug output + python debugging '
                      '\n\t100: all in (1) and Language DB codes on '
                      'all text '
                      '\n\t200: all in (100) + function entry '
                      'printouts')

# Language
CDict.add('LANGUAGE', value=base.DEFAULT_LANG, dtype=str,
          options=base.LANGUAGES,
          source=__NAME__, user=True, active=True, group=cgroup,
          description='Language for DRS messages (if translated)')

# Add snapshot parameter table to reduced outputs
CDict.add('PSNAPSHOT', value=True, dtype=bool,
          source=__NAME__, user=True, active=True,
          group=cgroup,
          description='Add snapshot parameter table to '
                      'reduced outputs',
          output=False)

# =============================================================================
# path settings
# =============================================================================
cgroup = 'PATH'
CDict.add_group(cgroup, description='PATH: path settings')

#   Define the root installation directory
CDict.add('ROOT', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./',
          description='Define the root installation directory')

#   Define the directory with the raw data files in  (block directory)
CDict.add('RAW', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./apero-data/raw',
          description='Define the directory with the raw data '
                      'files in  (block directory)')

#   Define an external raw directory to mirror into PATH.RAW (None to
#   disable) - files are linked using IPATH.EXTERNAL_RAW_TYPE
CDict.add('EXTERNAL_RAW', dtype=str, source=__NAME__, user=True,
          active=True, group=cgroup, value=None,
          description='Define an external raw directory to mirror into '
                      'PATH.RAW (None to disable). Sub-directories are '
                      'created in PATH.RAW and files are linked using '
                      'IPATH.EXTERNAL_RAW_TYPE (by apero_processing and '
                      'apero_precheck)')

#   Define the directory that the reduced data should be saved to/read from
CDict.add('RED', dtype='path', source=__NAME__,
          user=True,
          active=True, group=cgroup, value='./apero-data/reduced',
          description='Define the directory that the reduced data '
                      'should be saved to/read from')

#   Define the directory that the post processed data should be saved to
CDict.add('OUT', dtype='path', source=__NAME__,
          user=True, active=True, group=cgroup,
          value='./apero-data/out',
          description='Define the directory that the post processed'
                      ' data should be saved to')

#   Define the directory that the calibration files should be saved to/read from
CDict.add('CALIB', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./apero-data/calibDB',
          description='Define the directory that the calibration '
                      'files should be saved to/read from')

#   Define the directory that the calibration files should be saved to/read from
CDict.add('TELLU', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./apero-data/telluDB',
          description='Define the directory that the calibration '
                      'files should be saved to/read from')

#   Define the directory that the log messages are stored in
CDict.add('LOG', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./apero-data/msg',
          description='Define the directory that the log messages '
                      'are stored in')

#   Define the full data message path (set after group name known)
CDict.add('LOG_FULL', dtype='path', source=__NAME__,
          user=False, group=cgroup, value=None,
          description=('Define the full data message path '
                       '(set after group name known)'))

#   Define the working directory
CDict.add('PP', dtype='path', source=__NAME__,
          user=True, active=True, group=cgroup,
          value='./apero-data/working',
          description='Define the working directory')

#   Define the plotting directory
CDict.add('PLOT', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./apero-data/plot',
          description='Define the plotting directory')

#   Define the run directory
CDict.add('RUN', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./apero-data/runs',
          description='Define the run directory')

#   Define the assets directory
CDict.add('ASSETS', dtype='path', source=__NAME__,
          user=True, active=True, group=cgroup,
          value='./apero-data/assets',
          description='Define the assets directory')

#   Define the other directory
CDict.add('OTHER', dtype='path', source=__NAME__,
          user=True, active=True, group=cgroup,
          value='./apero-data/other',
          description='Define the other directory')

#   Define the LBL directory
CDict.add('LBL', dtype='path', source=__NAME__, user=True,
          active=True, group=cgroup, value='./apero-data/lbldata',
          description='Define the LBL directory')

# =============================================================================
# =============================================================================
# Internal configuration (These should probably not change per instrument)
# =============================================================================
# =============================================================================

# =============================================================================
# INTERNAL: General properites
# =============================================================================
cgroup = 'DRS'
CDict.add_group(cgroup, description='DRS.INTERNAL: General properites')

# Version
CDict.add('VERSION', value=__version__, dtype=str,
          source=__NAME__, group=cgroup, description='Version')

# Authors
CDict.add('AUTHORS', value=__authors__,
          dtype=list, dtypei=str, source=__NAME__, group=cgroup,
          description='Authors', output=False)

# Release version
CDict.add('RELEASE', value=__release__, dtype=str,
          source=__NAME__, group=cgroup,
          description='Release version')

# Date
CDict.add('DATE', value=__date__, dtype=str, source=__NAME__,
          group=cgroup, description='Date')

#   The top-level package name (i.e. import PACKAGE)
CDict.add('PACKAGE', value=__PACKAGE__, dtype=str,
          source=__NAME__, group=cgroup,
          description=('The top-level package name (i.e. '
                       'import PACKAGE)'), output=False)

#   User-config environmental variable name
CDict.add('USERENV', value=base.USER_ENV, dtype=str,
          source=__NAME__, group=cgroup,
          description='User-config environmental variable')

#   User-defined program name (overwrite logging program)
CDict.add('USERPROG', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('User-defined program name (overwrite '
                       'logging program)'), output=False)

# whether to be in ipython return mode (always exits to ipdb via pdbrc)
CDict.add('IPYTHON_RETURN', value=False, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('whether to be in ipython return mode '
                       '(always exits to ipdb via pdbrc)'),
          output=False)
# whether to allow break points
CDict.add('ALLOW_BREAKPOINTS', value=False, dtype=bool,
          source=__NAME__, group=cgroup,
          description='whether to allow break points',
          output=False)

# Currently supported instruments
CDict.add('INSTRUMENTS',
          value=apero_base.INSTRUMENTS,
          dtype=list, source=__NAME__, group=cgroup,
          description='Currently supported instruments')

# The group this target is set as (set in drs_setup)
CDict.add('GROUP', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description=('The group this target is set as '
                       '(set in drs_setup)'))
CDict.add('GROUP_PATH', value=None, dtype=str, source=__NAME__,
          group=cgroup,
          description=('The group path this target is set as '
                       '(set in drs_setup)'))

# The recipe kind that this parameter dictionary is associated with
#   (i.e. reference-calib, night-calib, obj-science, obj-tellu)
CDict.add('RECIPE_KIND', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('The recipe kind that this parameter '
                       'dictionary is associated with (i.e. '
                       'reference-calib, night-calib, obj-science, '
                       'obj-tellu)'))

# The recipe type that this parameter dictionary is associated with
#   (i.e. recipe, tool, processing)
CDict.add('DRS.RECIPE_TYPE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('The recipe type that this parameter '
                       'dictionary is associated with  '
                       '(i.e. recipe, tool, processing)'))

# Flag for ref recipe associated with this param set
CDict.add('IS_REF', value=False, dtype=bool, source=__NAME__,
          group=cgroup,
          description=('Flag for reference recipe associated with '
                       'this param set'))

# Flag the name of the user defined yamls to use
CDict.add('USER_SCRIPTS',
          value=['user_config.yaml', 'user_constants.yaml',
                 'user_keywords.yaml'],
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Flag the name of the user defined yamls to use')

# =============================================================================
# Instrument/Observatory Constants
# =============================================================================
cgroup = 'OBS'
CDict.add_group(cgroup,
                description='OBS: Instrument/Observatory Constants')

# Instrument Name
CDict.add('INSTRUMENT', value='None', dtype=str,
          options=CDict.get('DRS.INSTRUMENTS').value,
          source=__NAME__, group=cgroup,
          description='Instrument Name')

# The instrument a new instrument was onboarded from (apero_new_inst): code
#    that depends on the detector family (e.g. the preprocessing steps) uses
#    it; None for an instrument that is not based on another one
CDict.add('INSTRUMENT_BASE', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description='The instrument a new instrument was onboarded from '
                      '(None for an original instrument)')

# Defines the longitude West is negative
CDict.add('LONG', value=None, dtype=float, source=__NAME__,
          group=cgroup,
          description='Defines the longitude West is negative')

#  Defines the latitude North (deg)
CDict.add('LAT', value=None, dtype=float, source=__NAME__,
          group=cgroup, description='Defines the latitude North (deg)')

#  Defines the CFHT altitude (m)
CDict.add('ALT', value=None, dtype=float, source=__NAME__,
          group=cgroup, description='Defines the CFHT altitude (m)')

#  Define the telescopes time zone (from pytz.all_timezones)
CDict.add('TIMEZONE', value='UTC', dtype=str, source=__NAME__,
          group=cgroup, options=list(pytz.all_timezones),
          description='Define the telescopes time zone '
                      '(from pytz.all_timezones)')

# Define which twilight to use as the definition of a night observation
#    ("CIVIL", "NAUTICAL", "ASTRONOMICAL")
CDict.add('NIGHT_DEFINITION', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          options=['CIVIL', 'NAUTICAL', 'ASTRONOMICAL'],
          description='Define which twilight to use as the '
                      'definition of a night observation'
                      '("CIVIL", "NAUTICAL", "ASTRONOMICAL")')

# =============================================================================
# DRS INTERNAL PATHS
# =============================================================================
cgroup = 'IPATH'
CDict.add_group(cgroup, description='IPATH: DRS INTERNAL PATHS')

#  where the bad pixel data are stored (within assets directory)
CDict.add('BADPIX', dtype=str, source=__NAME__,
          group=cgroup,
          description=('where the bad pixel data are stored '
                       '(within assets directory)'),
          output=False)

# where the calibration data are stored (within assets directory)
CDict.add('CALIB', dtype=str, source=__NAME__,
          group=cgroup,
          description=('where the calibration data are stored '
                       '(within assets directory)'),
          output=False)

# where the wave data are stored (within assets directory)
CDict.add('WAVE', dtype=str, source=__NAME__, group=cgroup,
          description='where the wave data are stored '
                      '(within assets directory)',
          output=False)

# where the assets directory is (relative to apero module)
# TODO: remove and replace with online link / user link
CDict.add('RESET_ASSETS', dtype=str,
          source=__NAME__, group=cgroup,
          description=('where the assets directory is '
                       '(relative to apero module)'),
          output=False)

# where the checksum and critica data (git managed) are stored
CDict.add('CDATA', dtype=str,
          source=__NAME__, group=cgroup,
          description=('where the checksum and critica '
                       'data (git managed) are stored'),
          output=False)

# where the reset data are stored (within assets directory)
# for calibDB (within assets directory)
CDict.add('RESET_CALIB', dtype=str,
          source=__NAME__, group=cgroup,
          description=('where the reset data are stored '
                       '(within assets directory) for '
                       'calibDB (within assets '
                       'directory)'),
          output=False)
# for telluDB (within assets directory)
CDict.add('RESET_TELLU', dtype=str,
          source=__NAME__, group=cgroup,
          description=('for telluDB (within assets '
                       'directory)'),
          output=False)
# for run files (within assets directory)
CDict.add('RESET_RUN', dtype=str, source=__NAME__,
          group=cgroup,
          description=('for run files (within assets '
                       'directory)'),
          output=False)

# How files in PATH.EXTERNAL_RAW are linked into PATH.RAW
#   'symlink' = symbolic link per file
#   'hardlink' = hard link per file (copies if on a different filesystem)
CDict.add('EXTERNAL_RAW_TYPE', value=None, dtype=str,
          options=['symlink', 'hardlink'], source=__NAME__,
          user=True, active=True, group=cgroup,
          description=('How files in PATH.EXTERNAL_RAW are linked into '
                       'PATH.RAW: "symlink" = symbolic link per file, '
                       '"hardlink" = hard link per file (copies the '
                       'file if on a different filesystem)'))

# =============================================================================
# DRS ASSETS URLS
# =============================================================================
cgroup = 'AURLS'
CDict.add_group(cgroup, description='DRS.ASSETS_URLS: DRS ASSETS URLS')

# where the assets tar file can be downloaded from (will be stored in the
#   yaml file as well - this just controls where the developers upload it to)
#   links must be publically accessible, separate links with a comma
CDict.add('URLS',
          value=['http://206.12.93.77/ari/data/data/apero/assets/',
                 'https://nas9999.ddns.net/share/ari/data/apero/assets/'],
          dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description=(' where the assets tar file can be '
                       'downloaded from (will be stored in the '
                       'yaml file as well - this just controls '
                       'where the developers upload it to) '
                       'links must be publically accessible, '
                       'separate links with a comma'),
          output=False)

# Define the ssh options (ssh -oport={port})
CDict.add('SSH_OPTIONS', value='ssh -oport=5822',
          dtype=str, source=__NAME__, group=cgroup,
          description=('Define the ssh options (ssh '
                       '-oport={port})'),
          output=False)

# Define the ssh user (e.g. cook)
CDict.add('SSH_USER', value='cook', dtype=str, source=__NAME__,
          group=cgroup,
          description='Define the ssh user (e.g. cook)',
          output=False)

# Define the ssh host (e.g. venus.astro.umontreal.ca)
CDict.add('SSH_HOST', value='venus.astro.umontreal.ca',
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the ssh host (e.g. '
                      'venus.astro.umontreal.ca)',
          output=False)

# Define the ssh website path
CDict.add('SSH_WEBPATH',
          value='/export/www/home/cook/www/apero-drs/',
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the ssh website path',
          output=False)

# Define the ssh assets path
CDict.add('SSH_ASSETSPATH',
          value='/export/www/home/cook/www/apero-drs/assets/',
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the ssh assets path',
          output=False)

# Define how apero_assets.py update-remote uploads the assets tar file
#   'ssh' = legacy rsync over ssh (uses SSH_* constants)
#   'ari' = push through the APERO RI API (uses ARI_URL and an admin
#           API token in the APERO_ARI_TOKEN environment variable)
CDict.add('UPLOAD_MODE', value='ssh', dtype=str, options=['ssh', 'ari'],
          source=__NAME__, group=cgroup,
          description=('Define how apero_assets.py update-remote uploads '
                       'the assets tar file: "ssh" = legacy rsync over ssh '
                       '(uses SSH_* constants), "ari" = push through the '
                       'APERO RI API (uses ARI_URL and an admin API token '
                       'in the APERO_ARI_TOKEN environment variable)'),
          output=False)

# Define how apero_assets.py update-local downloads the assets tar file
#   'url' = public urls listed in the checksum yaml (AURLS.URLS plus the
#           APERO RI public url when uploaded with UPLOAD_MODE = 'ari')
#   'ari' = through the APERO RI API (uses ARI_URL and an API token in the
#           APERO_ARI_TOKEN environment variable)
CDict.add('DOWNLOAD_MODE', value='url', dtype=str, options=['url', 'ari'],
          source=__NAME__, group=cgroup,
          description=('Define how apero_assets.py update-local downloads '
                       'the assets tar file: "url" = public urls listed in '
                       'the checksum yaml (AURLS.URLS plus the APERO RI '
                       'public url when uploaded with UPLOAD_MODE = "ari"), '
                       '"ari" = through the APERO RI API (uses ARI_URL and '
                       'an API token in the APERO_ARI_TOKEN environment '
                       'variable)'),
          output=False)

# Define the base url/domain of the APERO RI server that hosts the assets
#   (e.g. https://ari.example.com) - used when UPLOAD_MODE or
#   DOWNLOAD_MODE = 'ari'
CDict.add('ARI_URL', value=None, dtype=str,
          source=__NAME__, group=cgroup,
          description=('Define the base url/domain of the APERO RI server '
                       'that hosts the assets (e.g. '
                       'https://ari.example.com) - used when UPLOAD_MODE '
                       'or DOWNLOAD_MODE = "ari"'),
          output=False)

# =============================================================================
# DATABASE SETTINGS
# =============================================================================
cgroup = 'DB'
CDict.add_group(cgroup, description='DRS.DATABASE: DATABASE SETTINGS')

# Define database directory (relative to assets directory)
CDict.add('DIR', dtype=str, value='databases/',
          source=__NAME__, group=cgroup,
          description=('Define database directory '
                       '(relative to assets directory)'),
          output=False)

#   Define the match type for calibDB files
#         match = 'older'  when more than one file for each key will
#                          select the newest file that is OLDER than
#                          time in fitsfilename
#         match = 'closest'  when more than on efile for each key will
#                            select the file that is closest to time in
#                            fitsfilename
#    if two files match with keys and time the key lower in the
#         calibDB file will be used
CDict.add('CALIB_MATCH', dtype=str, source=__NAME__,
          value='closest', options=['closest', 'newer', 'older'],
          group=cgroup,
          description=('Define the match type for calibDB files'
                       '\n\tmatch = older when more than one file '
                       'for each key will select the newest file '
                       'that is OLDER than time in fitsfilename '
                       '\n\tmatch = closest when more than on '
                       'efile for each key will select the file '
                       'that is closest to time in fitsfilename '
                       '\n\n\tif two files match with keys and '
                       'time the key lower in the calibDB file '
                       'will be used'))

#   Define the match type for telluDB files
#         match = 'older'  when more than one file for each key will
#                          select the newest file that is OLDER than
#                          time in fitsfilename
#         match = 'closest'  when more than on efile for each key will
#                            select the file that is closest to time in
#                            fitsfilename
#    if two files match with keys and time the key lower in the
#         calibDB file will be used
CDict.add('TELLU_MATCH', dtype=str, source=__NAME__,
          value='closest', group=cgroup,
          description=('Define the match type for telluDB files '
                       '\n\tmatch = older when more than one '
                       'file for each key will select the newest '
                       'file that is OLDER than time in '
                       'fitsfilename '
                       '\n\tmatch = closest when more than on '
                       'efile for each key will select the file '
                       'that is closest to time in fitsfilename '
                       '\n\n\tif two files match with keys and '
                       'time the key lower in the calibDB file '
                       'will be used'))

#   Define whether to use batch database queries
CDict.add('BATCH_QUERIES', dtype=bool, source=__NAME__,
          value=True, group=cgroup,
          description='Define whether to use batch database queries')


#   Define the path (relative to PATHS.OTHER) where the pending database
#   entries should be stored
CDict.add('PENDING_PATH', dtype=str, source=__NAME__,
          value='db_pending', group=cgroup,
          description='Define the path (relative to PATHS.OTHER) where '
                      'the pending database entries should be stored')


# =============================================================================
# QUEUE SETTINGS
# =============================================================================
cgroup = 'QUEUE'
CDict.add_group(cgroup, description='QUEUE: processing queue settings')

# Define whether apero_processing should run in queue mode (jobs are added
#   to the queue instead of being processed directly)
CDict.add('MODE', dtype=bool, value=False, source=__NAME__,
          user=True, active=True, group=cgroup,
          description='Define whether apero_processing should run in '
                      'queue mode (jobs are added to the queue instead '
                      'of being processed directly)')

# Define the queue directory - if a relative path is given the queue
#   directory is placed inside PATH.OTHER (i.e. PATH.OTHER/{QUEUE.PATH}),
#   if an absolute path is given the absolute path is used directly
#   (without the PATH.OTHER sub-directory)
CDict.add('PATH', dtype=str, value='queue', source=__NAME__,
          user=True, active=True, group=cgroup,
          description='Define the queue directory - if a relative path '
                      'is given the queue directory is placed inside '
                      'PATH.OTHER (i.e. PATH.OTHER/{QUEUE.PATH}), if an '
                      'absolute path is given the absolute path is used '
                      'directly (without the PATH.OTHER sub-directory)')


# =============================================================================
# DISPLAY/LOGGING SETTINGS
# =============================================================================
cgroup = 'LOG'
CDict.add_group(cgroup, description='LOG: DISPLAY/LOGGING SETTINGS')

# dictionary of all the levels of logging available (values are the key)
CDict.add('STORAGE_KEYS',
          value=dict(all='LOGGER_ALL', error='LOGGER_ERROR',
                        warning='LOGGER_WARNING',
                        info='LOGGER_INFO', graph='LOGGER_ALL',
                        debug='LOGGER_DEBUG'),
          dtype=dict, source=__NAME__, group=cgroup,
          description=('dictionary of all the levels of logging '
                       'available (values are the key)'))

# Defines a reference switch, whether to report warnings that are caught in
CDict.add('CAUGHT_WARNINGS', value=True, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('Defines a reference switch, whether to '
                         'report warnings that are caught in'))

# The log trigger key characters to use in log. Keys must be the same as
#  WRITE_LEVELS()
CDict.add('TRIG_KEYS',
          value=dict(all='  ', error='!!', warning='@@',
                     info='**', graph='~~', debug='++'),
          dtype=dict, source=__NAME__, group=cgroup,
          description=('The log trigger key characters to use in log. '
                         'Keys must be the same as WRITE_LEVELS()'))

# The write levels. Keys must be the same as LOG_TRIG_KEYS()
# The write levels define which levels are logged and printed (based on
# constants "PRINT_LEVEL" and "LOG_LEVEL" in the primary config file
CDict.add('WRITE_LEVELS',
          value=dict(error=3, warning=2, info=1,
                     graph=0, all=0, debug=0),
          dtype=dict, source=__NAME__, group=cgroup,
          description=('The write levels. Keys must be the same as '
                       'LOG_TRIG_KEYS() '
                       'The write levels define which levels are logged '
                       'and printed (based on constants "PRINT_LEVEL" '
                       'and "LOG_LEVEL" in the primary config file'))

# The report levels. Keys must be the same as spirouConst.LOG_TRIG_KEYS()
# If True then the input code is printed (used for errors /warning/debug)
# if False just the message is printed
CDict.add('REPORT_KEYS',
          value=dict(error=True, warning=True, info=False, graph=False,
                     all=False, debug=False),
          dtype=dict, source=__NAME__, group=cgroup,
          description=('The report levels. Keys must be the same as '
                       'spirouConst.LOG_TRIG_KEYS() '
                       'If True then the input code is printed '
                       '(used for errors /warning/debug) '
                       'if False just the message is printed'))

# Define the sublevel divider point (number below this will be set to
#     SUBLEVEL_DIV_CHAR[LOW] and above to SUBLEVEL_DIV_CHAR[HIGH])
CDict.add('SUBLEVEL_DIV', value=5, dtype=int,
          source=__NAME__, group=cgroup,
          description='Define the sublevel divider point (number below this '
                      'will be set to SUBLEVEL_DIV_CHAR[LOW] and above to '
                      'SUBLEVEL_DIV_CHAR[HIGH])')

# Define the sublevel divider characters for DRS_LOG_SUBLEVEL_DIV
CDict.add('SUBLEVEL_DIV_CHAR', value=dict(LOW='$', HIGH='!'),
          dtype=dict, dtypei=str, source=__NAME__, group=cgroup,
          description='Define the sublevel divider characters for '
                      'SUBLEVEL_DIV')

#   Level at which to print, values can be:
#       'all' - to print all events
#       'info' - to print info/warning/error events
#       'warning' - to print warning/error events
#       'error' - to print only error events
CDict.add('PLEVEL', value='all', dtype=str,
          options=['all', 'info', 'warning', 'error'],
          source=__NAME__, group=cgroup,
          description=('Level at which to print, values can be: '
                       '\n\tall - to print all events '
                       '\n\tinfo - to print info/warning/error '
                       'events '
                       '\n\twarning - to print warning/error '
                       'events '
                       '\n\terror - to print only error events'),
          output=False)

#   Level at which to log in log file, values can be:
#       'all' - to print all events
#       'info' - to print info/warning/error events
#       'warning' - to print warning/error events
#       'error' - to print only error events
CDict.add('LLEVEL', value='all', dtype=str,
          options=['all', 'info', 'majorwarn', 'minorwarn', 'error'],
          source=__NAME__, group=cgroup,
          description=('Level at which to log in log file, '
                       'values can be: '
                       '\n\tall - to print all events '
                       '\n\tinfo - to print info/warning/error '
                       'events '
                       '\n\twarning - to print warning/error events'
                       '\n\terror - to print only error events'),
          output=False)

#  Get character length for log
CDict.add('CHAR_LEN', value=80, dtype=int, source=__NAME__,
          group=cgroup, description='Get character length for log',
          output=False)

#   Coloured logging to standard output (console)
CDict.add('COLOURED', value=True, dtype=bool,
          source=__NAME__, group=cgroup,
          description=('Coloured logging to standard output '
                       '(console)'),
          output=False)

# Maximum display limit for files/directory when argument error raise
CDict.add('MAX_IO_DISPLAY_LIMIT', value=15,
          dtype=int, source=__NAME__, group=cgroup,
          description=('Maximum display limit for '
                       'files/directory when argument '
                       'error raise'),
          output=False)

# DRS Header string
CDict.add('HEADER', value=(' ' + '*' * 75), dtype=str,
          source=__NAME__, group=cgroup,
          description='DRS Header string',
          output=False)

# Defines how python exits, when an exit is required after logging, string
#     input fed into spirouConst.EXIT()
#     if 'sys' exits via sys.exit   - soft exit (ipython Exception)
#     if 'os' exits via os._exit    - hard exit (complete exit)
CDict.add('EXIT_TYPE', value='sys', dtype=str,
          options=['os', 'sys'], source=__NAME__, group=cgroup,
          description=('Defines how python exits, when an '
                       'exit is required after logging, string '
                       'input fed into spirouConst.EXIT() '
                       '\n\tif sys exits via sys.exit '
                       '- soft exit (ipython Exception) '
                       '\n\tif os exits via os._exit - '
                       'hard exit (complete exit)'),
          output=False)

# Define the log fits file name
CDict.add('FITS_NAME', value='log.fits', dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the log fits file name',
          output=False)

# Define the email address to send emails from
CDict.add('EMAIL', value='apero.drs@gmail.com', dtype=str,
          source=__NAME__, group=cgroup,
          description='Define the email address to send emails '
                      'from',
          output=False)

# Define the relative path of the log email oauth file
CDict.add('EMAIL_AUTH_PATH',
          value='data/core',
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the relative path of the '
                      'log email oauth file',
          output=False)

# Define the filename of the log email oauth file
CDict.add('EMAIL_AUTH', value='apero.drs.oauth2.json',
          dtype=str, source=__NAME__, group=cgroup,
          description='Define the filename of the log email '
                      'oauth file',
          output=False)

# =============================================================================
# PLOT SETTINGS
# =============================================================================
cgroup = 'PLOT.CORE'
CDict.add_group(cgroup, description='DRS.PLOT_CORE: CORE PLOT SETTINGS')

# Set the default font family for all graphs
#     (i.e. monospace) "None" for not set
CDict.add('FONT_FAMILY', value='None', dtype=str,
          source=__NAME__, group=cgroup,
          description=('Set the default font family for all '
                       'graphs (i.e. monospace) "None" '
                       'for not set'),
          output=False)

# Set the default font weight for all graphs
#     (i.e. bold/normal) "None" for not set
CDict.add('FONT_WEIGHT', value='None', dtype=str,
          source=__NAME__, group=cgroup,
          description=('Set the default font weight for all '
                       'graphs (i.e. bold/normal) "None" '
                       'for not set'),
          output=False)

# Set the default font size for all graphs (-1 for not set)
CDict.add('FONT_SIZE', value=-1, dtype=int,
          source=__NAME__, group=cgroup,
          description=('Set the default font size for all '
                       'graphs (-1 for not set)'),
          output=False)

# Set the default plotting style
#     (i.e. seaborn or dark_background) "None" for not set
CDict.add('PLOT_STYLE', value='None', dtype=str,
          source=__NAME__, group=cgroup,
          description=('Set the default plotting style (i.e. '
                       'seaborn or dark_background) "None" '
                       'for not set'),
          output=False)

# Set the plot file extension
CDict.add('PLOT_EXT', value=['png', 'pdf'], dtype=list, dtypei=str,
          source=__NAME__, group=cgroup,
          description='Set the plot file extension',
          output=False)

# =============================================================================
#  End of configuration file
# =============================================================================
