.. _installation:

************************************************************************************
Installation
************************************************************************************

.. only:: html

  Below is the guide for first time installation and upgrade

  * :ref:`installation-download`
  * :ref:`installation-prerequisites`
  * :ref:`installation-setup`
  * :ref:`installation-update`


Once you have installed APERO you can read about running APERO
:ref:`here <using_apero_default>`.

.. note:: A Guide for installing python can be found :ref:`here <python-installation>`

.. _installation-download:

====================================================================================
Download from GitHub
====================================================================================

Change to your desired installation directory (from now on this is referred to
as :term:`DRS_ROOT`) e.g. :file:`/home/user/bin/`


Clone
-------------------------------------------------------------------------------------------

Clone APERO from `github <https://github.com/njcuk9999/apero-drs>`_

    .. code-block:: bash

        git clone git@github.com:njcuk9999/apero-drs.git -b v0.8.running

The repository holds several python packages: `apero-core`, `apero-drs`,
`apero-ri` and `apero-test`.

If you want to develop LBL alongside APERO also clone LBL (otherwise it is
installed from github by pip, see :ref:`installation-prerequisites`)

    .. code-block:: bash

        git clone git@github.com:njcuk9999/lbl.git -b developer


.. _installation-choose-branch:

Choose branch
-------------------------------------------------------------------------------------------

Change to the `{DRS_ROOT}/apero-drs` directory

The recommended branch for version 0.8 is `v0.8.running`

    .. code-block:: bash

        git checkout v0.8.running
        git pull origin v0.8.running

Other `v0.8.*` branches are development branches and have not been tested
for stability - use at own risk.


.. only:: html

  :ref:`Back to top <installation>`

.. _installation-prerequisites:

====================================================================================
Prerequisites
====================================================================================

APERO 0.8 requires `python 3.12 <https://www.python.org/downloads/>`_
(python 3.13 and later are not yet supported).

We recommend installing into a new, clean environment (conda or venv) to avoid
module conflicts, e.g. with conda

.. code-block:: bash

    conda create --name apero-env-08 python=3.12
    conda activate apero-env-08

All required modules (with their exact versions) are defined in the
`pyproject.toml` file of each package and are installed by pip.

Full mode
-------------------------------------------------------------------------------------------

From `{DRS_ROOT}/apero-drs` run

.. code-block:: bash

    pip install -U -e ./apero-drs[full]

This installs apero-drs in editable mode, and apero-core and LBL from github.

Developer mode
-------------------------------------------------------------------------------------------

To have apero-core, LBL and apero-drs all in editable mode (with the
developer tools, e.g. pytest and ruff), from `{DRS_ROOT}` run

.. code-block:: bash

    pip install -U -e ./apero-drs/apero-core -e ./lbl -e ./apero-drs/apero-drs[dev]

The reduction interface (apero-ri) is optional, to install it also run

.. code-block:: bash

    pip install -U -e ./apero-drs/apero-ri[dev]


Alliance (Compute Canada) clusters
-------------------------------------------------------------------------------------------

On Alliance clusters use the system modules and a virtualenv instead of conda

.. code-block:: bash

    module load StdEnv/2023 python/3.12 hdf5 cmake/3.31.0 gcc opencv/4.13.0
    virtualenv apero-env-08
    source apero-env-08/bin/activate
    pip install --no-index --upgrade pip
    pip install -U -e ./apero-drs/apero-core -e ./lbl -e ./apero-drs/apero-drs[dev]

The `module load` and `source apero-env-08/bin/activate` lines must be run
every time before using APERO.


.. warning:: Please make sure you are in the correct environment (especially if
             using conda). If using conda it is worth doing a `which pip` to
             make sure your pip is installing the python modules to the
             correct environment (and not, for example, your base or system
             environment).


.. only:: html

  :ref:`Back to top <installation>`



.. _installation-setup:

====================================================================================
Setup
====================================================================================

Run the setup script
-------------------------------------------------------------------------------------------

The pip installation adds `apero_setup.py` to your path. Run it with

    .. code-block:: bash

        apero_setup.py --name={PROFILE}

    where {:term:`PROFILE`} is a short descriptive name for a setup (you can have multiple
    profiles with one installation)

    e.g.

    .. code-block:: bash

        apero_setup.py --name=spirou_offline

To use a browser interface instead of the command line questions use

    .. code-block:: bash

        apero_setup.py --gui

Run `apero_setup.py --help` for all options: every question below can also be
given as a command line argument (e.g. `--instrument`, `--config`, `--datadir`,
`--database-host`, `--plotmode`, `--clean`).


Step-by-step guide
-------------------------------------------------------------------------------------------

The setup asks for anything not given on the command line:

* A: User configuration path

    This is the path where the configuration of this profile is saved (`--config`).
    (This will be referred to as :term:`DRS_UCONFIG` from now on)

* B: Instrument

    The instrument this profile reduces (`--instrument`). One profile is one instrument.

* C: Data directory

    One data directory (`--datadir`) under which all folders (raw, tmp, red, calib,
    tellu, out, lbldata, log, plot, run, assets, other) are created. Leave it blank to
    set each directory separately.

* D: Database

    The MySQL database host, user, password and database name (`--database-host`,
    `--database-user`, `--database-pass`, `--database-name`). Table names can
    optionally be edited (`--edit-table-names`).

* E: Plot mode

    The plot mode (`--plotmode`): 0 no plots, 1 summary plots only, 2 debug plots
    at the end of the recipe, 3 debug plots at creation, 4 select debug plots at
    recipe startup.

* F: Clean install

    If `[Y]es` (`--clean`) the directories are reset, i.e. any previous data in these
    directories is removed. You are prompted before anything is deleted.

.. warning:: Resetting a directory will remove all files/sub-directories from within these folders

At the end of the setup you are offered to start from demo data (e.g. a mini data set).

Using an external raw directory
-------------------------------------------------------------------------------------------

When doing a full reduction it may be useful to have a static raw directory
(e.g. if a raw directory has files coming in from observations / synced to other servers).
For a static full reduction it is preferable not to add new raw files during processing
(i.e. it requires time to update database, templates could need to change with new observations etc)

For this the setup can link the files of an existing raw directory into the profile's
raw directory instead of using it directly

    .. code-block:: bash

        apero_setup.py --name={PROFILE} --use-external-raw --external-raw=/path/to/full/raw/dir

By default symbolic links are created (`--external-raw-type`). The external directory
must already exist; the setup never creates it.

.. only:: html

  :ref:`Back to top <installation>`


.. _installation-activate:

====================================================================================
Activating the APERO profile
====================================================================================

Every profile created by `apero_setup.py` is registered in :file:`~/.apero/profiles.ini`.

To activate a profile in Linux/Mac (bash)

    .. code-block:: bash

        source apero_profile.sh {PROFILE}

and in Windows

    .. code-block::

        apero_profile.bat {PROFILE}

Running `apero_profile.sh` without a profile name lists the available profiles.

We strongly recommend setting up an alias for this, e.g. in :file:`~/.bashrc`

    .. code-block:: bash

        alias {PROFILE}="conda activate apero-env-08 && source apero_profile.sh {PROFILE}"


.. note:: This must be done every time one wishes to use APERO and must be
          done after one activates the environment APERO is installed in

          `conda activate apero-env-08`


Following on from typing this command you should see a splash screen validating the
installation and letting you know everything is good to run APERO recipes and tools.

.. image:: ../../_static/images/apero_splash.png

For details about the splash screen click :ref:`here <startup_splash>`.


.. _installation-update:

====================================================================================
Updating from github
====================================================================================

The cleanest way to update is to create a new environment and install
as above, however this will require a complete re-reduction (recommended but
could take a long time), therefore you can use the following steps to update
your current environment and APERO installation.


1. Update the branch (pull from github), from `{DRS_ROOT}/apero-drs`

    .. code-block:: bash

        git pull origin v0.8.running

2. Update the installed modules (this also picks up any change of the
   required module versions in the `pyproject.toml` files)

    .. code-block:: bash

        pip install -U -e ./apero-drs[full]

    or if you are working in developer mode (from `{DRS_ROOT}`, after a
    `git pull` in `{DRS_ROOT}/lbl` as well)

    .. code-block:: bash

        pip install -U -e ./apero-drs/apero-core -e ./lbl -e ./apero-drs/apero-drs[dev]

3. Activate the APERO profile

    .. code-block:: bash

        source apero_profile.sh {PROFILE}

4. Update the profile using the setup script

    .. code-block:: bash

        apero_setup.py --name={PROFILE} --update

This will use all current settings of the active profile and update the
profile with the new version of APERO.
