"""
APERO constants classes and constant functionality

DRS Import Rules:

- only from apero.lang

Created on 2019-01-17 at 14:09

@author: cook
"""
import copy
import os
import sys
import textwrap
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
from astropy import units as uu
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.scalarstring import PreservedScalarString as PSS
from ruamel.yaml.resolver import Resolver

from aperocore.base import base
from aperocore import drs_lang
from aperocore.core import drs_base_classes as base_class
from aperocore.core import drs_text
from aperocore.core import drs_misc
from aperocore.core import drs_log

# =============================================================================
# Define variables
# =============================================================================
# Define script name
__NAME__ = 'constant_functions.py'
__PACKAGE__ = base.__PACKAGE__
__INSTRUMENT__ = 'None'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
# get the Drs Exceptions
AperoCodedException = drs_log.AperoCodedException
# Get Logging function
WLOG = drs_log.wlog
# get the text entry
textentry = drs_lang.textentry
# get simple types
SIMPLE_TYPES = base.SIMPLE_TYPES
SIMPLE_STYPES = base.SIMPLE_STYPES
VALID_CHARS = base.VALID_CHARS
# get display function
display_func = drs_misc.display_func
OnboardingMetadata = Optional[Union[bool, Dict[str, Any]]]


# =============================================================================
# Define helper functions
# =============================================================================
def _yaml_value(value: Any) -> Any:
    """Convert a Python value to a YAML-friendly representation.

    Lists (or tuples) whose elements are themselves lists/tuples are
    serialised with the inner sequences in flow-style so they appear as::

        outer_key:
        - [0, 0]
        - [0, 0]

    rather than the deeply-nested block form that ruamel.yaml normally produces.
    All other values are returned unchanged.
    """
    if isinstance(value, (list, tuple)):
        if any(isinstance(v, (list, tuple)) for v in value):
            outer = CommentedSeq()
            for item in value:
                if isinstance(item, (list, tuple)):
                    inner = CommentedSeq(list(item))
                    inner.fa.set_flow_style()
                    outer.append(inner)
                else:
                    outer.append(item)
            return outer
    return value


# =============================================================================
# Define classes
# =============================================================================
class Const:
    """
    Constant class - drs constants are instances of this

    e.g. stores information to read and check config/constant file constants

    """
    # set class name
    class_name = 'Const'
    # modes (add to "add") [currently used for soss but could be used for others]
    modes: str = ''

    def __init__(self, name: str, value: Any = None,
                 dtype: Union[None, str, type] = None,
                 dtypei: Union[None, str, type] = None,
                 options: List = None,
                 maximum: Union[int, float, None] = None,
                 minimum: Union[int, float, None] = None,
                 source: Union[str, None] = None,
                 unit: Union[uu.Unit] = None, default: Any = None,
                 datatype: Union[type, None] = None,
                 dataformat: Union[str, None] = None,
                 group: Union[str, None] = None, user: bool = False,
                 active: bool = False, description: Union[str, None] = None,
                 author: Union[str, List[str], None] = None,
                 parent: Union[str, None] = None,
                 output: bool = True, not_none: bool = False,
                 modes: str = '', length: int = None, cmd_arg: str = None,
                 cmd_kwargs: Dict[str, Any] = None,
                 tex_arg: bool = False,
                 long_description: Union[str, None] = None,
                 onboarding: OnboardingMetadata = None) -> None:
        """
        Construct the constant instance

        :param name: str, name of the constant
        :param value: object, value of the constant
        :param dtype: type, data type of the constant
        :param dtypei: type, data type of list/dictionary elements
        :param options: list of objects, the allowed values for the constant
        :param maximum: the maximum value allowed for the constant
        :param minimum: the minimum value allowed for the constant
        :param source: str, the source file of the constant
        :param unit: astropy unit, the units of the constant
        :param default: default value of the constant
        :param datatype: str, an additional datatype i.e. used to pass to
                         another function e.g. a time having data type "MJD"
        :param dataformat: str, an additional data format i.e. used to pass to
                           another function e.g. a time having data format float
        :param group: str, the group this constant belongs to
        :param user: bool, whether the constant is a user constant
        :param active: bool, whether the constant is active in constant files
                       (for user config file generation)
        :param description: str, the description for this constant
        :param author: str, the author of this constant (i.e. who to contact)
        :param parent: str, the parent of this constant (if a constant is
                       related to or comes from another constant)
        :param output: bool if False does not put in parameter output table
        :param not_none: bool, if True the constant is required and prompts
                         may ask for this value if set to None
        :param modes: str, define which modes this constant can be used for
                     (used as a filter so not present in specific instrument
                      setups)
        :param length: int, the length of the constant (if it is a list)
        :param cmd_arg: str, the command line argument to use for this constant
                        can be None if command line arguments are dealt with
                        another way
        :param cmd_kwargs: dict, the command line argument kwargs passed to
                           argparse
        :param long_description: str or None, extended documentation used when
                                 the short description is insufficient
        :param onboarding: True includes this definition in instrument review;
               False excludes it; dict supplies descriptive metadata;
               None leaves selection unclassified

        :returns: None (constructor)
        """
        # set function name
        # func_name = display_func('__init__', __NAME__, self.class_name)
        # set the name of the constant
        self.name = name
        # set the value of the constant
        self.value = value
        # set the data type of the constant
        self.dtype = dtype
        # set the data type of list/dictionary elements
        self.dtypei = dtypei
        # set the allowed values for the constant
        self.options = options
        # set the minimum and maximum values of the constant
        self.maximum, self.minimum = maximum, minimum
        # set the kind (Const or Keyword)
        self.kind = 'Const'
        # set the output parameter table
        self.output = output
        # set the source file of the constant
        if source is None:
            eargs = [self.class_name, self.name]
            # error: {0} Error: must set source for {0}:{1}
            raise AperoCodedException(None, '00-003-00034', targs=eargs)
        else:
            self.source = source
        # set the units of the constant (astropy units)
        self.unit = unit
        # set the default value of the constant
        self.default = default
        # set an additional datatype i.e. used to pass to another function
        #    e.g. a time having data type "MJD"
        self.datatype = datatype
        # set an additional data format i.e. used to pass to another function
        #    e.g. a time having data format float
        self.dataformat = dataformat
        # set the group this constant belongs to
        self.group = group
        # set whether the constant is a user constant
        self.user = user
        # set whether the constant is active in constant files (for users)
        self.active = active
        # set the descriptions for this constant
        self.description = description
        self.long_description = long_description
        # Metadata is descriptive only and does not change validation or YAML.
        # Copy nested containers so definitions never share caller-owned state.
        self.onboarding = copy.deepcopy(onboarding)
        # set the author of this constant (i.e. who to contact)
        self.author = author
        # set the parent of this constant (if a constant is related to or
        #   comes from another constant)
        self.parent = parent
        # set true value
        self.true_value = None
        # set not none
        self.not_none = not_none
        # set modes
        self.modes = modes
        # set length
        self.length = length
        # set command line argument
        self.cmd_arg = cmd_arg
        # set command line argparse kwargs
        self.cmd_kwargs = cmd_kwargs
        # set whether this constant should be a latex argument
        #    (for snapshot table generation)
        self.tex_arg = tex_arg
        # note used for const but used for keyword
        self.comment = None

    def __getstate__(self) -> dict:
        """
        For when we have to pickle the class
        :return:
        """
        # set state to __dict__
        state = dict(self.__dict__)
        # return dictionary state (for pickle)
        return state

    def __setstate__(self, state: dict) -> None:
        """
        For when we have to unpickle the class

        :param state: dictionary from pickle
        :return:
        """
        # update dict with state
        self.__dict__.update(state)

    def __str__(self) -> str:
        """
        Return string represenation of Const class
        :return:
        """
        return 'Const[{0}]'.format(self.name)

    def validate(self, test_value: Any = None, quiet: bool = False,
                 source: Union[str, None] = None) -> Union[bool, Any]:
        """
        Validate a value either from definition (when `test_value` is None)
        or test a new value for this constant instance (`test_value` set).
        Updates `self.true_value`

        :param test_value: object, if set test this value against the defined
                           parameters of this constant instance.
                           If not set uses the value (self.value) and tests
                           this value
        :param quiet: bool, if True logs statements when constant passes or
                      fails, if False may only log in debug mode
        :param source: string, the source code/recipe of the constant (only
                       important if `test_value` is set

        :type test_value: object
        :type quiet: bool
        :type source: Union[str, None]
        :return: If `test_value` was set returns value in correct datatype
                 else if unset returns True if value is valid. If not valid
                 exception is raised.
        :rtype: Union[bool, object]
        :raises AperoCodedException: if value is not valid
        """
        # deal with no test value (use value set at module level)
        if test_value is None:
            value = self.value
        else:
            value = test_value
        # deal with no source
        if source is None:
            source = self.source
        # skip validation if value is None
        if value is None:
            self.true_value = None
            return True
        # get true value (and test test_value)
        vargs = [self.name, self.dtype, value, self.dtypei, self.options,
                 self.maximum, self.minimum]
        vkwargs = dict(quiet=quiet, source=source, ckind='const')
        true_value, source = _validate_value(*vargs, **vkwargs)
        # deal with storing
        if test_value is None:
            self.true_value = true_value
            return True
        else:
            return true_value

    def copy(self, source: Union[str, None] = None) -> 'Const':
        """
        Shallow copy of constant instance

        :param source: str, the code/recipe in which constant instance was
                       copied (required for use)

        :type source: str
        :return: Const, a shallow copy with independent onboarding metadata
        :rtype: Const
        :raises AperoCodedException: if source is None
        """
        # set function name
        func_name = display_func('copy', __NAME__, self.class_name)
        # check that source is valid
        if source is None:
            # error: Must define new source when copying a Constant \n Syntax:
            #     Constant.copy(source) \n where 'source' is a string \n
            #     Function = {0}
            raise AperoCodedException(None, '00-003-00007', targs=[func_name])
        # return new copy of Const
        return Const(self.name, self.value, self.dtype, self.dtypei,
                     self.options, self.maximum, self.minimum, source=source,
                     unit=self.unit, default=self.default,
                     datatype=self.datatype, dataformat=self.dataformat,
                     group=self.group, user=self.user, active=self.active,
                     description=self.description, author=self.author,
                     parent=self.parent, output=self.output,
                     not_none=self.not_none, modes=self.modes,
                     length=self.length, cmd_arg=self.cmd_arg,
                     cmd_kwargs=self.cmd_kwargs, tex_arg=self.tex_arg,
                     long_description=getattr(self, 'long_description', None),
                     onboarding=self.onboarding)

    def write_line(self, value: Any = None, fmt: str = 'ini') -> List[str]:
        """
        Creates the lines required for a config/constant file for this constant

        i.e.
        ```
        # {DESCRIPTION}
        # dtype={DTYPE} default={DEFAULT}
        {NAME} = {VALUE}
        ```

        :param value: object, the value to add as the `value` in a
                      config/constant file.
        :param fmt: str, the format of the output (default='ini')
                       if set to yaml {NAME} = {VALUE} is not added

        :return: A list of strings (lines) to add to config/constant file for
                 this constant

        :rtype: list[str]
        """
        # deal with formatting
        if fmt == 'ini':
            comment = '# '
        else:
            comment = ''
        # set up line list
        lines = ['']
        # deal with value
        if value is None:
            value = self.value
        # ------------------------------------------------------------------
        # add description
        # -------------------------------------------------------------------
        # check if we have a description defined
        if not drs_text.null_text(self.description, ['', 'None']):
            description = self.description.strip().capitalize()
            # wrap long descriptions by words
            wrapdesc = drs_text.textwrap(description, 77)
            # loop around wrapped lines and add as comments
            for wline in wrapdesc:
                # add wrapped line to
                lines.append('{0}{1}'.format(comment, wline))
        # if we don't have descriptions add a default one
        else:
            largs = [comment, self.name]
            lines.append('{0}{1} [DESCRIPTION NEEDED]'.format(*largs))
        # -------------------------------------------------------------------
        # add default set up values
        # -------------------------------------------------------------------
        dline = '{0}\t'.format(comment.strip())
        # add data type
        if self.dtype is not None:
            if self.dtype in [str, 'str']:
                dline += 'dtype=string '
            elif self.dtype in [int, 'int']:
                dline += 'dtype=int '
            elif self.dtype in [float, 'float']:
                dline += 'dtype=float '
            elif self.dtype in [bool, 'bool']:
                dline += 'dtype=bool '
            elif self.dtype == 'path':
                dline += 'dtype=file-path '
        # add maximum / minimum constraints (if present)
        if self.minimum is not None:
            dline += 'min={0} '.format(self.minimum)
        if self.maximum is not None:
            dline += 'max={0} '.format(self.maximum)
        # add default
        if self.dtype != 'path':
            dline += 'default={0} '.format(value)
        # append line to lines
        lines.append(dline.strip())
        # -------------------------------------------------------------------
        # add options if present
        # -------------------------------------------------------------------
        if self.options is not None:
            # make sure options are strings
            stroptions = list(map(lambda x: '{0}'.format(x), self.options))
            # add options string
            oargs = [comment.strip(), ', '.join(stroptions)]
            oline = '{0}\toptions = {1}'.format(*oargs)
            # append line to lines
            lines.append(oline.strip())

        # ------------------------------------------------------------------
        # construct line to add (for user changing)
        # -------------------------------------------------------------------
        if format == 'ini':
            # construct line
            aline = '{0} = {1}'.format(self.name, value)
            # if not active add as comment
            if not self.active:
                aline = '{0}{1}'.format(comment, aline)
            # add to lines
            lines.append(aline)
        # return lines
        return lines

    def argparse_kwargs(self) -> Union[None, Dict[str, Any]]:
        """
        Create the argparse kwargs for this constant
        """
        # storage to return
        kwargs = dict()
        # ------------------------------------------------------------------
        # deal with no arguments needed
        if self.cmd_arg is None:
            return None
        # ------------------------------------------------------------------
        # set the name
        kwargs['dest'] = self.cmd_arg
        kwargs['help'] = self.description
        kwargs['name'] = f'--{self.cmd_arg}'
        # if we have kwargs for the cmd then add them all here
        if self.cmd_kwargs is not None:
            kwargs.update(self.cmd_kwargs)

        else:
            kwargs['action'] = 'store'
            kwargs['type'] = self.dtype
            kwargs['default'] = self.default
            if self.options is not None:
                kwargs['choices'] = self.options

        # TODO: Add action here
        # ------------------------------------------------------------------
        # return the kwargs
        return kwargs


class ConstantsDict:
    """
    Basic container for constants
    """
    # title for output yaml
    def __init__(self, source: str) -> None:
        """Create an empty constant registry owned by ``source``."""
        # groups for output yaml
        self.title = ' '
        self.groups: Dict[str, str] = dict()
        self.storage: Dict[str, Const] = dict()
        self.source = source

    def add(self, name: str, value: Any = None,
                 dtype: Union[None, str, type] = None,
                 dtypei: Union[None, str, type] = None,
                 options: List = None,
                 maximum: Union[int, float, None] = None,
                 minimum: Union[int, float, None] = None,
                 source: Union[str, None] = None,
                 unit: Union[uu.Unit] = None, default: Any = None,
                 datatype: Union[type, None] = None,
                 dataformat: Union[str, None] = None,
                 group: Union[str, None] = None, user: bool = False,
                 active: bool = False, description: Union[str, None] = None,
                 author: Union[str, List[str], None] = None,
                 parent: Union[str, None] = None,
                 output: bool = True,
                 not_none: bool = False,
                 modes: str = '', length: int = None,
                 cmd_arg: str = None, cmd_kwargs: Dict[str, Any] = None,
                 tex_arg: bool = False,
                 long_description: Union[str, None] = None,
                 onboarding: OnboardingMetadata = None) -> None:
        """
        Add a constant instance to the dict

        :param name: str, name of the constant
        :param value: object, value of the constant
        :param dtype: type, data type of the constant
        :param dtypei: type, data type of list/dictionary elements
        :param options: list of objects, the allowed values for the constant
        :param maximum: the maximum value allowed for the constant
        :param minimum: the minimum value allowed for the constant
        :param source: str, the source file of the constant
        :param unit: astropy unit, the units of the constant
        :param default: default value of the constant
        :param datatype: str, an additional datatype i.e. used to pass to
                         another function e.g. a time having data type "MJD"
        :param dataformat: str, an additional data format i.e. used to pass to
                           another function e.g. a time having data format float
        :param group: str, the group this constant belongs to
        :param user: bool, whether the constant is a user constant
        :param active: bool, whether the constant is active in constant files
                       (for user config file generation)
        :param description: str, the description for this constant
        :param author: str, the author of this constant (i.e. who to contact)
        :param parent: str, the parent of this constant (if a constant is
                       related to or comes from another constant)
        :param output: bool if False does not put in parameter output table
        :param not_none: bool, if True the constant is required and prompts
                         may ask for this value if set to None
        :param modes: str, define which modes this constant can be used for
                      (used as a filter so not present in specific instrument
                        setups)
        :param length: int, the length of the constant (if it is a list)
        :param cmd_arg: str, the command line argument to use for this constant
                        can be None if command line arguments are dealt with
                        another way
        :param cmd_kwargs: dict, the command line argument kwargs passed to
                            argparse
        :param long_description: str or None, extended constant documentation
        :param onboarding: True includes this definition in instrument review;
               False excludes it; dict supplies descriptive metadata;
               None leaves selection unclassified

        :returns: None (constructor)
        """
        # create constant
        constants = Const(name, value, dtype, dtypei, options, maximum, minimum,
                          source, unit, default, datatype, dataformat, group,
                          user, active, description, author, parent, output,
                          not_none, modes, length, cmd_arg, cmd_kwargs, tex_arg,
                          long_description, onboarding)
        # deal with no group
        if group is None:
            self.storage[name] = constants
        else:
            self.storage[f'{group}.{name}'] = constants

    def addc(self, name: str, *args: Any, const_class: type[Const],
             **kwargs: Any) -> None:
        """Construct and add a custom constant using the arguments of add.

        :param name: name of the constant
        :param const_class: Const subclass to construct
        :param args: positional arguments accepted by Const
        :param kwargs: keyword arguments accepted by Const
        """
        constant = const_class(name, *args, **kwargs)
        if constant.group is None:
            self.storage[name] = constant
        else:
            self.storage[f'{constant.group}.{name}'] = constant

    def get(self, key: str) -> Const:
        """Return the constant definition stored under ``key``."""
        return self.storage[key]

    def __getitem__(self, item: str) -> Any:
        """Return a group's storage or a constant's current value."""
        if isinstance(self.storage[item], ConstantsDict):
            return self.storage[item].storage
        else:
            return self.storage[item].value

    def __contains__(self, item: str) -> bool:
        """Return whether the registry contains ``item``."""
        return item in self.storage

    def set(self, name: str, value: Any = None,
            dtype: Union[None, str, type] = None,
            dtypei: Union[None, str, type] = None,
            options: List = None,
            maximum: Union[int, float, None] = None,
            minimum: Union[int, float, None] = None,
            source: Union[str, None] = None,
            unit: Union[uu.Unit] = None, default: Any = None,
            datatype: Union[type, None] = None,
            dataformat: Union[str, None] = None,
            group: Union[str, None] = None, user: bool = None,
            active: bool = False, description: Union[str, None] = None,
            author: Union[str, List[str], None] = None,
            parent: Union[str, None] = None,
            output: bool = True, not_none: bool = False,
            modes: str = None, length: int = None,
            cmd_arg: str = None, cmd_kwargs: Dict[str, Any] = None,
            tex_arg: bool = None,
            long_description: Union[str, None] = None,
            onboarding: OnboardingMetadata = None) -> None:
        """
        Add a constant instance to the dict

        :param name: str, name of the constant
        :param value: object, value of the constant
        :param dtype: type, data type of the constant
        :param dtypei: type, data type of list/dictionary elements
        :param options: list of objects, the allowed values for the constant
        :param maximum: the maximum value allowed for the constant
        :param minimum: the minimum value allowed for the constant
        :param source: str, the source file of the constant
        :param unit: astropy unit, the units of the constant
        :param default: default value of the constant
        :param datatype: str, an additional datatype i.e. used to pass to
                         another function e.g. a time having data type "MJD"
        :param dataformat: str, an additional data format i.e. used to pass to
                           another function e.g. a time having data format float
        :param group: str, the group this constant belongs to
        :param user: bool, whether the constant is a user constant
        :param active: bool, whether the constant is active in constant files
                       (for user config file generation)
        :param description: str, the description for this constant
        :param author: str, the author of this constant (i.e. who to contact)
        :param parent: str, the parent of this constant (if a constant is
                       related to or comes from another constant)
        :param output: bool if False does not put in parameter output table
        :param not_none: bool, if True the constant is required and prompts
                         may ask for this value if set to None
        :param modes: str, define which modes this constant can be used for
                      (used as a filter so not present in specific instrument
                        setups)
        :param length: int, the length of the constant (if it is a list)
        :param cmd_arg: str, the command line argument to use for this constant
                        can be None if command line arguments are dealt with
                        another way
        :param cmd_kwargs: dict, the command line argument kwargs passed to
                            argparse
        :param long_description: str or None, extended constant documentation
        :param onboarding: dict or None, replacement onboarding metadata;
                   None preserves the existing classification
        """
        # deal with not having group on name
        if group is not None:
            if not name.startswith(group + '.'):
                name = f'{group}.{name}'
        # ---------------------------------------------------------------------
        if name not in self.storage:
            emsg = ('Constant "{0}" not found in storage. '
                    'Please add Cdict.add("{0}") to defaults.'
                    ' Group={1}')
            eargs = [name, str(group)]
            raise AperoCodedException(None, targs=eargs,
                                      message=emsg.format(*eargs))
        # ---------------------------------------------------------------------
        # update value
        if value is not None:
            self.storage[name].value = value
        # update dtype
        if dtype is not None:
            self.storage[name].dtype = dtype
        # update dtypei
        if dtypei is not None:
            self.storage[name].dtypei = dtypei
        # update options
        if options is not None:
            self.storage[name].options = options
        # update maximum
        if maximum is not None:
            self.storage[name].maximum = maximum
        # update minimum
        if minimum is not None:
            self.storage[name].minimum = minimum
        # update source (if given)
        if source is not None:
            self.storage[name].source = source
        # update unit (if given)
        if unit is not None:
            self.storage[name].unit = unit
        # update default (if given)
        if default is not None:
            self.storage[name].default = default
        # update datatype (if given)
        if datatype is not None:
            self.storage[name].datatype = datatype
        # update dataformat (if given)
        if dataformat is not None:
            self.storage[name].dataformat = dataformat
        # update group (if given)
        if group is not None:
            self.storage[name].group = group
        # update user (if given)
        if user is not None:
            self.storage[name].user = user
        # update active (if given)
        if active is not None:
            self.storage[name].active = active
        # update description (if given)
        if description is not None:
            self.storage[name].description = description
        if long_description is not None:
            self.storage[name].long_description = long_description
        # An omitted classification must survive instrument-level overrides.
        # An explicit dict replaces it, including an intentionally empty dict.
        if onboarding is not None:
            self.storage[name].onboarding = copy.deepcopy(onboarding)
        # update author (if given)
        if author is not None:
            # if author is in base.AUTHORS use this instead
            if author in base.AUTHORS:
                self.storage[name].author = base.AUTHORS[author]
            # otherwise set the author
            else:
                self.storage[name].author = author
        else:
            self.storage[name].author = base.AUTHORS['NJC']
        # update parent (if given)
        if parent is not None:
            self.storage[name].parent = parent
        # update output (if given)
        if output is not None:
            self.storage[name].output = output
        # update not none
        if not_none is not None:
            self.storage[name].not_none = not_none
        # update modes
        if modes is not None:
            self.storage[name].modes = modes
        # update length
        if length is not None:
            self.storage[name].length = length
        # update cmd_arg
        if cmd_arg is not None:
            self.storage[name].cmd_arg = cmd_arg
        # update cmd_kwargs
        if cmd_kwargs is not None:
            self.storage[name].cmd_kwargs = cmd_kwargs
        # update tex_arg
        if tex_arg is not None:
            self.storage[name].tex_arg = tex_arg

    def copy(self, source: str) -> 'ConstantsDict':
        """Copy all constant definitions with the requested owner source."""
        # create new storage
        new_storage = dict()
        # loop around storage
        for name in self.storage:
            # copy constant
            new_storage[name] = self.storage[name].copy(source=self.source)
            # Custom subclasses may implement copy as a shallow object copy.
            # Isolate metadata even when their copy method does not know it.
            onboarding = self.storage[name].onboarding
            new_storage[name].onboarding = copy.deepcopy(onboarding)
        # create new ConstantsList
        new_constants = ConstantsDict(source)
        # add storage to new storage
        new_constants.storage = new_storage
        # return new constants
        return new_constants

    def unpack(self, values: Dict[str, Any] = None,
               sources: Dict[str, str] = None,
               instances: Dict[str, Union[Const]] = None
               ) -> Tuple[Dict[str, Any], Dict[str, str], Dict[str, Union[Const]]]:
        """
        Unpack the values/sources/instances from storage into dictionaries

        :param values: dict, the values dictionary to update
        :param sources: dict, the sources dictionary to update
        :param instances: dict, the instances dictionary to update

        :return: values, sources, instances (updated and unpacked)
        """
        # create dictionaries if they don't exist
        if values is None:
            values = dict()
        if sources is None:
            sources = dict()
        if instances is None:
            instances = dict()
        # loop around all keys stored in dictionary
        for key in self.storage.keys():
            # do not add keys that are already in values
            if key in values:
                continue
            # if the value itself is a ConstDict then we have to unpack that
            if isinstance(self.storage[key], ConstantsDict):
                uout = self.storage[key].unpack()
                values[key], sources[key], instances[key] = uout
            # otherwise we set the value, source and instance
            else:
                # update value, source, instance based on
                values[key] = self.storage[key].value
                sources[key] = self.storage[key].source
                instances[key] = self.storage[key]
        # return all values
        return values, sources, instances

    def cmd_args_from_clist(self,
                            kwarg_list: Dict[str, Dict[str, Any]] = None,
                            parent: str = None) -> Dict[str, Dict[str, Any]]:
        """
        Get command line arguments from constants list (recursively)

        :param kwarg_list: dict, the dictionary of command line arguments

        :return: dict, the updated dictionary of command line arguments
        """
        # deal with no dictionary provided
        if kwarg_list is None:
            kwarg_list = dict()
        # loop around all keys stored in dictionary
        for key in self.storage:
            # get outkey
            if parent is not None:
                outkey = '{0}.{1}'.format(parent, key)
            else:
                outkey = key
            # if the value itself is a ConstDict then we have to unpack that
            if isinstance(self.storage[key], ConstantsDict):
                # get nested Constants dictionary
                value = self.storage[key]
                # do the same process for the nested dictionary
                kwarg_list = value.cmd_args_from_clist(kwarg_list,
                                                       parent=outkey)
            # otherwise if we have a Const we get the kwargs
            elif isinstance(self.storage[key], Const):
                # get the kwargs
                kwargs = self.storage[key].argparse_kwargs()
                # if we have kwargs add them to the list
                if kwargs is not None:
                    kwarg_list[outkey] = kwargs
        # return the dictionary
        return kwarg_list

    def get_nested(self, key: str) -> 'ConstantsDict':
        """
        Take this constants dictionary and make all entries nested under key

        :param key: str, the key to nest under

        :return: ConstantsDict, the nested constants dictionary
        """
        # start a new constants dictionary
        new_constants = ConstantsDict(self.source)
        # ---------------------------------------------------------------------
        # deal with renaming constants
        # ---------------------------------------------------------------------
        # loop around all keys stored in dictionary
        for name in self.storage:
            # get the constant
            const = self.storage[name]
            # get the new name
            new_name = '{0}.{1}'.format(key, name)
            # add to new constants
            new_const = const.copy(self.source)
            # update the constants group
            new_const.group = '{0}.{1}'.format(key, const.group)
            # add to new constants
            new_constants.storage[new_name] = new_const
        # ---------------------------------------------------------------------
        # deal with renaming groups
        # ---------------------------------------------------------------------
        old_group_names = list(self.groups.keys())
        # deal with all groups
        for group in old_group_names:
            # update the constants group
            new_group = '{0}.{1}'.format(key, group)
            # add the group
            new_constants.groups[new_group] = str(self.groups[group])
        # ---------------------------------------------------------------------
        # add the key as a group as well (top level)
        # ---------------------------------------------------------------------
        if key not in new_constants.groups:
            new_constants.add_group(key, description=self.title)
        # return the new constants
        return new_constants

    @staticmethod
    def merge_configs(configlist: List['ConstantsDict']) -> 'ConstantsDict':
        """
        Merge the configlist Constants Dictionaries into one Constants
        Dictionary

        :param configlist: list of ConstantsDict, the list of ConstantsDict
                           to merge
        """
        # start with the first config list in the list
        new_constants = configlist[0]
        # loop around all keys stored in dictionary
        for cdict in configlist[1:]:
            # loop around all keys stored in dictionary
            for name in cdict.storage:
                # get the constant
                const = cdict.storage[name]
                # add to new constants
                new_constants.storage[name] = const
        # merge groups
        for cdict in configlist[1:]:
            # loop around all keys stored in dictionary
            for group in cdict.groups:
                # get the constant
                desc = cdict.groups[group]
                # add to new constants
                new_constants.groups[group] = desc
        # return the new constants
        return new_constants

    def add_sub_cdict(self, key: str, cdict: 'ConstantsDict',
                      source: str) -> None:
        """
        Take one constants dictionary and push it into this one
        (as a sub-dictionary)

        :param key: str, the key to add as a sub-dictionary
        :param cdict: ConstantsDict, the ConstantsDict to add as a sub-dictionary
        :param source: str, the source to add as a sub-dictionary

        :return: None, updates self.storage
        """
        # loop around all keys in supplied cdict
        for old_key in cdict.storage.keys():
            # define a new key
            new_key = f'{key}.{old_key}'
            # push into storage
            self.storage[new_key] = cdict.storage[old_key].copy(source)

    # -------------------------------------------------------------------------
    # yaml functionality
    # -------------------------------------------------------------------------
    def save_yaml(self, params: Any = None, log: bool = True,
                  outpath: str = None, mode: str = None,
                  title_args: Dict[str, Any] = None) -> str:
        """
        Create a yaml file from input parameters
    
        :param params: Dict[str, Any], the input parameters
        :param log: bool, if True print log messages
        :param outpath: str, the output path for the yaml file
        :param mode: str, the mode to use (if None uses all)
        :param title_args: Dict[str, Any], the arguments to pass to the title
                           set to None if none passed
    
        :return: None writes yaml file
        """
        # ---------------------------------------------------------------------
        # deal with no parameters
        if params is None:
            params = dict()
        # ---------------------------------------------------------------------
        # create a commented map instance
        data = CommentedMap()
        # deal with title
        if self.title is None:
            title = 'YAML file'
        elif title_args is None:
            title = self.title
        else:
            title = self.title.format(**title_args)
        # add the start comment
        data.yaml_set_start_comment(_comment_wrap(title))
        # now we add the values / comments
        #   This is in a sub-method as we may have to do this recursively
        data = self.add_to_yaml(data, params, mode=mode)
        # ---------------------------------------------------------------------
        # print message
        if log:
            msg = '\tWriting yaml file: {0}'
            margs = [outpath]
            drs_text.cprint(msg.format(*margs), colour='g')
        # initialize YAML object
        yaml_inst = YAML(typ='rt')
        base.enable_scientific_floats(yaml_inst)
        # set the yaml width to a large number so we don't get line breaks
        yaml_inst.width = 4096
        # remove the yaml if it already exists
        if os.path.exists(outpath) and os.path.isfile(outpath):
            os.remove(outpath)
        # write files
        with open(outpath, 'w') as y_file:
            yaml_inst.dump(data, y_file)
        # ---------------------------------------------------------------------
        # return the yaml file path
        return outpath

    def add_to_yaml(self, data: CommentedMap, params: Any,
                    mode: str = None) -> CommentedMap:
        """Add this registry's active constants to a round-trip YAML map.

        :param data: YAML mapping receiving the constants
        :param params: parameter values used to resolve output values
        :param mode: optional output mode used to filter constants
        :return: updated YAML mapping
        """
        # loop around stored constants so user-active defaults are exported
        # even when they are not explicitly present in params.
        for it, key in enumerate(self.storage.keys()):
            # -----------------------------------------------------------------
            # get the constant associated with this key
            const = self.storage[key]
            # -----------------------------------------------------------------
            # if we don't have a constant we have a problem
            if not isinstance(const, Const):
                # TODO: Add to language database
                emsg = 'Key "{0}" is not a constant instance'
                eargs = [key]
                raise AperoCodedException(None, None,
                                          message=emsg.format((eargs)))
            # get comment
            comment = self.storage[key].description
            # if this is not a user constant skip
            if not self.storage[key].user:
                continue
            # -----------------------------------------------------------------
            # deal with no comment (description can be None)
            if comment is None:
                comment = ''
            # remove new lines at start/end of comment
            if not comment.startswith('\n\n'):
                comment = comment.strip('\n')
            # -----------------------------------------------------------------
            # add the default value to the comment (if given)
            #  do not add Constants Dicts default value
            comment += '\n\tDefault value={0}'.format(str(self.storage[key].value))
            # ---------------------------------------------------------------------
            # get active
            active = self.storage[key].active
            # if the constant is not active skip
            if not active:
                continue
            # -----------------------------------------------------------------
            # get modes
            modes = self.storage[key].modes
            # deal with no mode
            if modes is None or mode is None:
                in_mode = True
            elif len(modes) == 0:
                in_mode = True
            else:
                in_mode = mode in modes
            # if we are not in the correct mode skip
            if not in_mode:
                continue
            # -----------------------------------------------------------------
            # push into params
            if key in params:
                value = params[key]
            else:
                value = const.value

            # -----------------------------------------------------------------
            # get the nested levels
            nested_levels = key.split('.')
            # set the sub data to data to start with
            sub_data = data

            # loop around levels
            for n_it, nested_key in enumerate(nested_levels):
                # if we are at the last level then set the value
                if nested_key == nested_levels[-1]:
                    # custom constants may define their own yaml form
                    #   (e.g. FileObjectConst writes a mapping)
                    if hasattr(const, 'yaml_value'):
                        value = const.yaml_value(value)
                    sub_data[nested_key] = _yaml_value(value)
                    # ---------------------------------------------------------
                    # add the comment (if present)
                    if comment is not None:
                        ckwargs = dict(key=nested_key,
                                       before=_comment_wrap(comment),
                                       indent=2 * n_it)
                        sub_data.yaml_set_comment_before_after_key(**ckwargs)

                else:
                    # if the nested key is not in the sub data add it
                    if nested_key not in sub_data:
                        sub_data[nested_key] = CommentedMap()
                        # get group key
                        group_key = '.'.join(nested_levels[:n_it + 1])
                        # get group description
                        if group_key in self.groups:
                            group_desc = self.groups[group_key]
                            # modify the comment
                            gcomment = self.add_yaml_section(group_desc)
                        else:
                            gcomment = None

                        gkwargs = dict(key=nested_key,
                                       before=_comment_wrap(gcomment),
                                       indent=2 * n_it)
                        # add the comment
                        sub_data.yaml_set_comment_before_after_key(**gkwargs)
                    # switch to the sub data
                    sub_data = sub_data[nested_key]
        # Return the commented map
        return data

    @staticmethod
    def yaml_title(name: str, setup_program: Union[str, None], version: str,
                   date: str) -> str:
        """
        Create the title for the yaml file

        :param name: str, the name of the program
        :param setup_program: str, the name of the setup program
        :param version: str, the version of the program
        :param date: str, the date of the program

        :return: str, the title for the yaml file
        """
        comment = '#' * 77 + '\n' + name + '\n' + '#' * 77 + '\n'
        comment += f'    Version = {version}\n'
        comment += f'    Version Date    = {date}\n\n'
        if setup_program is not None:
            comment += (f'If using a different version it is recommended to \n'
                        f'run {setup_program} to generate a new yaml file.\n\n')
        return comment

    @staticmethod
    def add_yaml_section(section_title: str) -> str:
        """
        Add a section to the yaml file

        :param section_title: str, the title of the section

        :return: str, the section comment
        """
        comment = '\n\n' + '=' * 77 + '\n' + section_title
        comment += '\n' + '=' * 77 + '\n'
        return comment

    def add_group(self, groupname: str, description: str,
                  source: Optional[str] = None, user: bool = False,
                  active: bool = False) -> None:
        """
        Add a group for the yaml file

        :param groupname: str, the name of the group
        :param description: str, the description of the group

        :return: None, updates self.groups
        """
        # finally add the full group and description to groups
        self.groups[groupname] = description


class Keyword(Const):
    """
    Keyword class - drs keywords are instances of this

    e.g. stores information for writing to the header:

        key  value // comment

    """
    # set class name
    class_name = 'Keyword'

    def __init__(self, name: str, key: Union[str, None] = None,
                 value: Any = None, dtype: Union[None, str, type] = None,
                 comment: Union[str, None] = None,
                 options: List = None,
                 maximum: Union[int, float, None] = None,
                 minimum: Union[int, float, None] = None,
                 source: Union[str, None] = None,
                 unit: Union[uu.Unit] = None, default: Any = None,
                 datatype: Union[type, None] = None,
                 dataformat: Union[str, None] = None,
                 group: Union[str, None] = None,
                 author: Union[str, List[str], None] = None,
                 parent: Union[str, None] = None,
                 combine_method: Union[str, None] = None,
                 description: Union[str, None] = None,
                 post_exclude: bool = False,
                 user: bool = False, active: bool = False,
                 long_description: Union[str, None] = None,
                 onboarding: OnboardingMetadata = None) -> None:
        """
        Construct the keyword instance

        :param name: str, name of the keyword
        :param key: str, the FITS HEADER key for the keyword
        :param value: str, the FITS HEADER value for the keyword
        :param dtype: str, the data type for the keyword value
        :param comment: str, the FITS HEADER comment for the keyword
        :param options: list of objects, the allowed values for the keyword
        :param maximum: the maximum value allowed for the keyword value
        :param minimum: the minimum value allowed for the keyword value
        :param source: str, the source file of the keyword
        :param unit: astropy unit, the units of the keyword value
        :param default: default value of the keyword value
        :param datatype: str, an additional datatype i.e. used to pass to
                         another function e.g. a time having data type "MJD"
        :param dataformat: str, an additional data format i.e. used to pass to
                           another function e.g. a time having data format float
        :param group: str, the group this constant belongs to
        :param author: str, the author of this constant (i.e. who to contact)
        :param parent: Const, the parent of this constant (if a constant is
                       related to or comes from another constant)
        :param combine_method: str, the method to combine keyword (if we are
                               combining images)
        :param description: str or None, if set this is the description of the
                            constants
        :param post_exclude: bool, if True flags that keyword can be removed
                             in post processing files
        :param onboarding: dict or None, plain keyword origin and conditional
                   raw requirement metadata; None is unclassified

        :returns: None (constructor)
        """
        # set function name
        func_name = display_func('__init__', __NAME__, self.class_name)
        # set the name
        self.name = name
        # set the source file of the Keyword
        if source is None:
            eargs = [self.class_name, self.name]
            # error: {0} Error: must set source for {0}:{1}
            raise AperoCodedException(None, '00-003-00034', targs=eargs)
        else:
            self.source = source
        # Initialize the constant parameters (super)
        Const.__init__(self, name, value, dtype, None, options, maximum,
                       minimum, source, unit, default, datatype, dataformat,
                       group, user=user, active=active,
                       description=description, author=author, parent=parent,
                       output=False, long_description=long_description,
                       onboarding=onboarding)
        # set the header key associated with this keyword (8 characters only)
        self.key = key
        # set the header comment associated with this keyword
        self.comment = comment
        # set the kind (Const or Keyword)
        self.kind = 'Keyword'
        # set the units of the Keyword (for use when reading and converting)
        self.unit = unit
        # set the default value of this constant
        self.default = default
        # set an additional datatype i.e. used to pass to another function
        #    e.g. a time having data type "MJD"
        self.datatype = datatype
        # set an additional data format i.e. used to pass to another function
        #    e.g. a time having data format float
        self.dataformat = dataformat
        # set the group this keyword belongs to
        self.group = group
        # set the author of this keyword (i.e. who to contact)
        self.author = author
        # set the parent of this keyword (if a constant/keyword is related to
        #   or comes from another constant/keyword)
        self.parent = parent
        # set the combine method
        self.combine_method = combine_method
        # set the post processing exclude key flag
        self.post_exclude = post_exclude

    def __getstate__(self) -> dict:
        """
        For when we have to pickle the class
        :return:
        """
        # set state to __dict__
        state = dict(self.__dict__)
        # return dictionary state (for pickle)
        return state

    def __setstate__(self, state: dict) -> None:
        """
        For when we have to unpickle the class

        :param state: dictionary from pickle
        :return:
        """
        # update dict with state
        self.__dict__.update(state)

    def __str__(self) -> str:
        """
        Return string represenation of Const class
        :return:
        """
        return 'Const[{0}]'.format(self.name)

    def set(self, key: str = None, value: Any = None,
            dtype: Union[None, str, type] = None,
            comment: Union[str, None] = None,
            options: List = None,
            maximum: Union[int, float, None] = None,
            minimum: Union[int, float, None] = None,
            source: Union[str, None] = None,
            unit: Union[uu.Unit] = None, default: Any = None,
            datatype: Union[type, None] = None,
            dataformat: Union[str, None] = None,
            group: Union[str, None] = None,
            author: Union[str, List[str], None] = None,
            parent: Union[str, None] = None,
            combine_method: Union[str, None] = None,
            post_exclude: Union[bool, None] = None) -> None:
        """
        Set attributes of the Keyword instance

        :param key: str, the FITS HEADER key for the keyword
        :param value: str, the FITS HEADER value for the keyword
        :param dtype: str, the data type for the keyword value
        :param comment: str, the FITS HEADER comment for the keyword
        :param options: list of objects, the allowed values for the keyword
        :param maximum: the maximum value allowed for the keyword value
        :param minimum: the minimum value allowed for the keyword value
        :param source: str, the source file of the keyword
        :param unit: astropy unit, the units of the keyword value
        :param default: default value of the keyword value
        :param datatype: str, an additional datatype i.e. used to pass to
                         another function e.g. a time having data type "MJD"
        :param dataformat: str, an additional data format i.e. used to pass to
                           another function e.g. a time having data format float
        :param group: str, the group this constant belongs to
        :param author: str, the author of this constant (i.e. who to contact)
        :param parent: Const, the parent of this constant (if a constant is
                       related to or comes from another constant)
        :param combine_method: str, the method used to combine this keyword
                               when combining two or more files
        :param post_exclude: bool, whether to exclude from post processing

        :returns: None
        """
        # set the header key associated with this keyword
        if key is not None:
            self.key = key
        # set the header value associated with this keyword
        if value is not None:
            self.value = value
        # set the data type associated with this keyword
        if dtype is not None:
            self.dtype = dtype
        # set the header comment associated with this keyword
        if comment is not None:
            self.comment = comment
        # set the allowed values for tis keyword
        if options is not None:
            self.options = options
        # set the units for this keyword
        if unit is not None:
            self.unit = unit
        # set the maximum value for this keyword
        if maximum is not None:
            self.maximum = maximum
        # set the minimum value for this keyword
        if minimum is not None:
            self.minimum = minimum
        # set the default value for this keyword
        if default is not None:
            self.default = default
        # set an additional datatype i.e. used to pass to another function
        #    e.g. a time having data type "MJD"
        if datatype is not None:
            self.datatype = datatype
        # set an additional data format i.e. used to pass to another function
        #    e.g. a time having data format float
        if dataformat is not None:
            self.dataformat = dataformat
        # set the source for this keyword
        if source is not None:
            self.source = source
        # set the group this constant belongs to
        if group is not None:
            self.group = group
        # set the author of this constant (i.e. who to contact)
        if author is not None:
            self.author = author
        # set the parent of this constant (if a constant is related to or
        #   comes from another constant)
        if parent is not None:
            self.parent = parent
        # set the combine method for this keyword
        if combine_method is not None:
            self.combine_method = combine_method
        # set the post processing exclude key
        if post_exclude is not None:
            self.post_exclude = post_exclude

    def validate(self, test_value: Any = None, quiet: bool = False,
                 source: Union[str, None] = None) -> Union[bool, Any]:
        """
        Validate a value either from definition (when `test_value` is None)
        or test a new value for this keyword instance (`test_value` set).
        Updates `self.true_value`

        `true_value` is a keyword store i.e.:

        `[key, value, comment]`

        for use in FITS HEADERS

        :param test_value: object, if set test this value against the defined
                           parameters of this keyword instance.
                           If not set uses the value (self.value) and tests
                           this value
        :param quiet: bool, if True logs statements when keyword passes or
                      fails, if False may only log in debug mode
        :param source: string, the source code/recipe of the keyword (only
                       important if `test_value` is set

        :type test_value: object
        :type quiet: bool
        :type source: Union[str, None]
        :return: If `test_value` was set returns keyword store
                 else if unset returns True if value is valid. If not valid
                 exception is raised.
        :rtype: Union[bool, object]
        :raises AperoCodedException: if value is not valid
        """
        # set function name
        func_name = display_func('validate', __NAME__, self.class_name)
        # deal with no test value (use value set at module level)
        if test_value is None:
            value = self.value
        else:
            value = test_value
        # deal with no source
        if source is None:
            source = self.source
        # get true value (and test test_value)
        vargs = [self.name, self.dtype, value, self.dtypei, self.options,
                 self.maximum, self.minimum]
        vkwargs = dict(quiet=quiet, source=source, ckind='keyword')
        true_value, source = _validate_value(*vargs, **vkwargs)
        # update parameters based on validate value
        self.key, key_value, self.comment = true_value
        # deal with no comment
        if self.comment is None:
            self.comment = ''
        # need a key
        if self.key is None:
            # error: Keyword instance '{0}' must have parameter 'key' set
            raise AperoCodedException(None, '00-003-00035', targs=[self.name])
        # construct true value as keyword store
        true_value = [self.key, key_value, self.comment]
        # deal with storing
        if test_value is None:
            self.true_value = true_value
            return True
        else:
            return true_value

    def copy(self, source: Union[str, None] = None) -> 'Keyword':
        """
        Shallow copy of keyword instance

        :param source: str, the code/recipe in which keyword instance was
                       copied (required for use)

        :type source: str
        :return: Keyword, a shallow copy with independent onboarding metadata
        :rtype: Keyword
        :raises AperoCodedException: if source is None
        """
        # set function name
        func_name = display_func('copy', __NAME__, self.class_name)
        # check that source is valid
        if source is None:
            # error: User config defined but directory = '{0}' has not config
            #     files \n Valid config files: {1}
            raise AperoCodedException(None, '00-003-00036', targs=[func_name])
        # return new copy of Const
        return Keyword(self.name, self.key, self.value, self.dtype,
                       self.comment, self.options, self.maximum,
                       self.minimum, source=source, unit=self.unit,
                       default=self.default, datatype=self.datatype,
                       dataformat=self.dataformat, group=self.group,
                       author=self.author, parent=self.parent,
                       combine_method=self.combine_method,
                       description=self.description,
                       post_exclude=self.post_exclude, active=self.active,
                       user=self.user,
                       long_description=getattr(self, 'long_description', None),
                       onboarding=self.onboarding)


class KeywordDict:
    """
    Basic container for constants
    """
    def __init__(self, source: str) -> None:
        """Create an empty keyword registry owned by ``source``."""
        self.title = ' '
        self.groups: Dict[str, str] = dict()
        self.storage: Dict[str, Keyword] = dict()
        self.source = source

    def __getitem__(self, item: str) -> Any:
        """Return the current header-key value for ``item``."""
        return self.storage[item].value

    def add(self, name: str, key: Union[str, None] = None,
            value: Any = None, dtype: Union[None, str, type] = None,
            comment: Union[str, None] = None,
            options: List = None,
            maximum: Union[int, float, None] = None,
            minimum: Union[int, float, None] = None,
            source: Union[str, None] = None,
            unit: Union[uu.Unit] = None, default: Any = None,
            datatype: Union[type, None] = None,
            dataformat: Union[str, None] = None,
            group: Union[str, None] = None,
            author: Union[str, List[str], None] = None,
            parent: Union[str, None] = None,
            combine_method: Union[str, None] = None,
            description: Union[str, None] = None,
            post_exclude: bool = False,
            user: bool = False, active: bool = False,
            long_description: Union[str, None] = None,
            onboarding: OnboardingMetadata = None) -> None:
        """
        Construct the keyword instance

        :param name: str, name of the keyword
        :param key: str, the FITS HEADER key for the keyword
        :param value: str, the FITS HEADER value for the keyword
        :param dtype: str, the data type for the keyword value
        :param comment: str, the FITS HEADER comment for the keyword
        :param options: list of objects, the allowed values for the keyword
        :param maximum: the maximum value allowed for the keyword value
        :param minimum: the minimum value allowed for the keyword value
        :param source: str, the source file of the keyword
        :param unit: astropy unit, the units of the keyword value
        :param default: default value of the keyword value
        :param datatype: str, an additional datatype i.e. used to pass to
                         another function e.g. a time having data type "MJD"
        :param dataformat: str, an additional data format i.e. used to pass to
                           another function e.g. a time having data format float
        :param group: str, the group this constant belongs to
        :param author: str, the author of this constant (i.e. who to contact)
        :param parent: Const, the parent of this constant (if a constant is
                       related to or comes from another constant)
        :param combine_method: str, the method to combine keyword (if we are
                               combining images)
        :param description: str or None, if set this is the description of the
                            constants
        :param post_exclude: bool, if True flags that keyword can be removed
                             in post processing files
        :param onboarding: dict or None, plain keyword origin and conditional
                   raw requirement metadata; None is unclassified

        :returns: None (constructor)
        """
        # we should not override these
        if name in self.storage:
            emsg = ('Constant "{0}" already exists in storage. '
                    'Please fix in defaults.').format(name)
            eargs = [name]
            raise AperoCodedException(None, message=emsg.format(*eargs),
                                      targs=eargs)
        # set the value to a tuple (done in validation for user defined)
        true_value = [key, value, comment]
        # get global source if not set
        if source is None:
            source = self.source
        # create constant
        constants = Keyword(name, key, true_value, dtype, comment, options,
                            maximum, minimum, source, unit, default, datatype,
                            dataformat, group, author, parent, combine_method,
                            description, post_exclude, user, active,
                            long_description, onboarding)
        # add to storage
        self.storage[name] = constants

    def get(self, key: str) -> Keyword:
        """Return the keyword definition stored under ``key``."""
        return self.storage[key]

    def set(self, name: str, key: str = None, value: Any = None,
            dtype: Union[None, str, type] = None,
            comment: Union[str, None] = None,
            options: List = None,
            maximum: Union[int, float, None] = None,
            minimum: Union[int, float, None] = None,
            source: Union[str, None] = None,
            unit: Union[uu.Unit] = None, default: Any = None,
            datatype: Union[type, None] = None,
            dataformat: Union[str, None] = None,
            group: Union[str, None] = None,
            author: Union[str, List[str], None] = None,
            parent: Union[str, None] = None,
            combine_method: Union[str, None] = None,
            description: Union[str, None] = None,
            post_exclude: Union[bool, None] = None,
            user: bool = None, active: bool = None,
            long_description: Union[str, None] = None,
            onboarding: OnboardingMetadata = None) -> None:
        """
        Set attributes of the Keyword instance

        :param key: str, the FITS HEADER key for the keyword
        :param value: str, the FITS HEADER value for the keyword
        :param dtype: str, the data type for the keyword value
        :param comment: str, the FITS HEADER comment for the keyword
        :param options: list of objects, the allowed values for the keyword
        :param maximum: the maximum value allowed for the keyword value
        :param minimum: the minimum value allowed for the keyword value
        :param source: str, the source file of the keyword
        :param unit: astropy unit, the units of the keyword value
        :param default: default value of the keyword value
        :param datatype: str, an additional datatype i.e. used to pass to
                         another function e.g. a time having data type "MJD"
        :param dataformat: str, an additional data format i.e. used to pass to
                           another function e.g. a time having data format float
        :param group: str, the group this constant belongs to
        :param author: str, the author of this constant (i.e. who to contact)
        :param parent: Const, the parent of this constant (if a constant is
                       related to or comes from another constant)
        :param combine_method: str, the method used to combine this keyword
                               when combining two or more files
        :param description: str or None, if set this is the description of the
                            constants
        :param post_exclude: bool, whether to exclude from post processing
        :param onboarding: dict or None, replacement onboarding metadata;
                   None preserves the existing classification

        :returns: None
        """
        if name not in self.storage:
            emsg = ('Keyword "{0}" not found in storage. '
                    'Please add KDict.add("{0}") to defaults.').format(name)
            eargs = [name]
            raise AperoCodedException(None, message=emsg.format(*eargs),
                                      targs=eargs)
        # get global source if not set
        if source is None:
            source = self.source
        # update key
        if key is not None:
            self.storage[name].key = key
        # update value
        if key is not None or comment is not None:
            if comment is None:
                comment = ''
            # set the value to a tuple (done in validation for user defined)
            true_value = [key, value, comment]
            self.storage[name].value = true_value
        # update dtype
        if dtype is not None:
            self.storage[name].dtype = dtype
        # update comment
        if comment is not None:
            self.storage[name].comment = comment
        # update options
        if options is not None:
            self.storage[name].options = options
        # update maximum
        if maximum is not None:
            self.storage[name].maximum = maximum
        # update minimum
        if minimum is not None:
            self.storage[name].minimum = minimum
        # update source
        if source is not None:
            self.storage[name].source = source
        # update unit
        if unit is not None:
            self.storage[name].unit = unit
        # update default
        if default is not None:
            self.storage[name].default = default
        # update datatype
        if datatype is not None:
            self.storage[name].datatype = datatype
        # update dataformat
        if dataformat is not None:
            self.storage[name].dataformat = dataformat
        # update group
        if group is not None:
            self.storage[name].group = group
        # update author (if given)
        if author is not None:
            # if author is in base.AUTHORS use this instead
            if author in base.AUTHORS:
                self.storage[name].author = base.AUTHORS[author]
            # otherwise set the author
            else:
                self.storage[name].author = author
        else:
            self.storage[name].author = base.AUTHORS['NJC']
        # update parent
        if parent is not None:
            self.storage[name].parent = parent
        # update combine method
        if combine_method is not None:
            self.storage[name].combine_method = combine_method
        # update descriptions
        if description is not None:
            self.storage[name].description = description
        if long_description is not None:
            self.storage[name].long_description = long_description
        # Instrument overrides may change a FITS key without reclassifying it.
        # Explicit metadata is independent of the caller's nested containers.
        if onboarding is not None:
            self.storage[name].onboarding = copy.deepcopy(onboarding)
        # update post_exclude
        if post_exclude is not None:
            self.storage[name].post_exclude = post_exclude
        # deal with user and active
        if user is not None:
            self.storage[name].user = user
        if active is not None:
            self.storage[name].active = active

    def copy(self, source: str) -> 'KeywordDict':
        """Copy all keyword definitions with the requested owner source."""
        # create new storage
        new_storage = dict()
        # loop around storage
        for name in self.storage:
            # copy constant
            new_storage[name] = self.storage[name].copy(source=self.source)
            # Preserve isolation for custom keyword copy implementations too.
            onboarding = getattr(self.storage[name], 'onboarding', None)
            new_storage[name].onboarding = copy.deepcopy(onboarding)
        # create new ConstantsList
        new_keywords = KeywordDict(source)
        # add storage to new storage
        new_keywords.storage = new_storage
        # return new constants
        return new_keywords

    def unpack(self, values: Dict[str, Any], sources: Dict[str, str],
               instances: Dict[str, Union[Keyword]]) -> Tuple[
                   Dict[str, Any], Dict[str, str], Dict[str, Union[Keyword]]]:
        """Fill value, source, and instance mappings from this registry.

        Existing keys in ``values`` are preserved.
        """
        # loop around all keys stored in dictionary
        for key in self.storage.keys():
            # do not add keys that are already in values
            if key in values:
                continue
            # if the value itself is a ConstDict then we have to unpack that
            if isinstance(self.storage[key], KeywordDict):
                uout = self.unpack(values, sources, instances)
                values[key], sources[key], instances[key] = uout
            # otherwise we set the value, source and instance
            else:
                # update value, source, instance based on
                values[key] = self.storage[key].value
                sources[key] = self.storage[key].source
                instances[key] = self.storage[key]
        # return all values
        return values, sources, instances

    # -------------------------------------------------------------------------
    # yaml functionality
    # -------------------------------------------------------------------------
    def save_yaml(self, params: Any = None, log: bool = True,
                  outpath: str = None, mode: str = None,
                  title_args: Dict[str, Any] = None) -> str:
        """
        Create a yaml file from input parameters

        :param params: Dict[str, Any], the input parameters
        :param log: bool, if True print log messages
        :param outpath: str, the output path for the yaml file
        :param mode: str, the mode to use (if None uses all)
        :param title_args: Dict[str, Any], the arguments to pass to the title
                           set to None if none passed

        :return: None writes yaml file
        """
        # ---------------------------------------------------------------------
        # deal with no parameters
        if params is None:
            params = dict()
        # ---------------------------------------------------------------------
        # create a commented map instance
        data = CommentedMap()
        # deal with title
        if self.title is None:
            title = 'YAML file'
        elif title_args is None:
            title = self.title
        else:
            title = self.title.format(**title_args)
        # add the start comment
        data.yaml_set_start_comment(_comment_wrap(title))
        # now we add the values / comments
        #   This is in a sub-method as we may have to do this recursively
        data = self.add_to_yaml(data, params, mode=mode)
        # ---------------------------------------------------------------------
        # print message
        if log:
            msg = '\tWriting yaml file: {0}'
            margs = [outpath]
            drs_text.cprint(msg.format(*margs), colour='g')
        # initialize YAML object
        yaml_inst = YAML(typ='rt')
        base.enable_scientific_floats(yaml_inst)
        # set the yaml width to a large number so we don't get line breaks
        yaml_inst.width = 4096
        # remove the yaml if it already exists
        if os.path.exists(outpath):
            os.remove(outpath)
        # write files
        with open(outpath, 'w') as y_file:
            yaml_inst.dump(data, y_file)
        # ---------------------------------------------------------------------
        # return the yaml file path
        return outpath

    def add_to_yaml(self, data: CommentedMap, params: Any,
                    mode: str = None) -> CommentedMap:
        """Add this registry's active keywords to a round-trip YAML map.

        :param data: YAML mapping receiving the keywords
        :param params: parameter values used to resolve output values
        :param mode: optional output mode used to filter keywords
        :return: updated YAML mapping
        """
        # loop around stored constants so user-active defaults are exported
        # even when they are not explicitly present in params.
        for it, key in enumerate(self.storage.keys()):
            # -----------------------------------------------------------------
            # get the constant associated with this key
            const = self.storage[key]
            # -----------------------------------------------------------------
            # if we don't have a constant we have a problem
            if not isinstance(const, Keyword):
                # TODO: Add to language database
                emsg = 'Key "{0}" is not a keyword instance'
                eargs = [key]
                raise AperoCodedException(None, None,
                                          message=emsg.format((eargs)))
            # get comment
            comment = self.storage[key].description
            # if this is not a user constant skip
            if not self.storage[key].user:
                continue
            # -----------------------------------------------------------------
            # deal with no comment (description can be None)
            if comment is None:
                comment = ''
            # remove new lines at start/end of comment
            if not comment.startswith('\n\n'):
                comment = comment.strip('\n')
            # -----------------------------------------------------------------
            # add the default value to the comment (if given)
            #  do not add Constants Dicts default value
            comment += '\n\tDefault value={0}'.format('[key, None, comment]')
            # ---------------------------------------------------------------------
            # get active
            active = self.storage[key].active
            # if the constant is not active skip
            if not active:
                continue
            # -----------------------------------------------------------------
            # get modes
            modes = self.storage[key].modes
            # deal with no mode
            if modes is None or mode is None:
                in_mode = True
            else:
                in_mode = mode in modes
            # if we are not in the correct mode skip
            if not in_mode:
                continue
            # -----------------------------------------------------------------
            # push into params
            if key in params:
                value = params[key]
            else:
                value = const.value

            # -----------------------------------------------------------------
            # get the nested levels
            nested_levels = key.split('.')
            # set the sub data to data to start with
            sub_data = data

            # loop around levels
            for n_it, nested_key in enumerate(nested_levels):
                # if we are at the last level then set the value
                if nested_key == nested_levels[-1]:
                    # custom constants may define their own yaml form
                    #   (e.g. FileObjectConst writes a mapping)
                    if hasattr(const, 'yaml_value'):
                        value = const.yaml_value(value)
                    sub_data[nested_key] = _yaml_value(value)
                    # ---------------------------------------------------------
                    # add the comment (if present)
                    if comment is not None:
                        ckwargs = dict(key=nested_key,
                                       before=_comment_wrap(comment),
                                       indent=2 * n_it)
                        sub_data.yaml_set_comment_before_after_key(**ckwargs)

                else:
                    # if the nested key is not in the sub data add it
                    if nested_key not in sub_data:
                        sub_data[nested_key] = CommentedMap()
                        # get group key
                        group_key = '.'.join(nested_levels[:n_it + 1])
                        # get group description
                        if group_key in self.groups:
                            group_desc = self.groups[group_key]
                            # modify the comment
                            gcomment = self.add_yaml_section(group_desc)
                        else:
                            gcomment = None

                        gkwargs = dict(key=nested_key,
                                       before=_comment_wrap(gcomment),
                                       indent=2 * n_it)
                        # add the comment
                        sub_data.yaml_set_comment_before_after_key(**gkwargs)
                    # switch to the sub data
                    sub_data = sub_data[nested_key]
        # Return the commented map
        return data

    @staticmethod
    def yaml_title(name: str, setup_program: Union[str, None], version: str,
                   date: str) -> str:
        """
        Create the title for the yaml file

        :param name: str, the name of the program
        :param setup_program: str, the name of the setup program
        :param version: str, the version of the program
        :param date: str, the date of the program

        :return: str, the title for the yaml file
        """
        comment = '#' * 77 + '\n' + name + '\n' + '#' * 77 + '\n'
        comment += f'    Version = {version}\n'
        comment += f'    Version Date    = {date}\n\n'
        if setup_program is not None:
            comment += (f'If using a different version it is recommended to \n'
                        f'run {setup_program} to generate a new yaml file.\n\n')
        return comment

    @staticmethod
    def add_yaml_section(section_title: str) -> str:
        """
        Add a section to the yaml file

        :param section_title: str, the title of the section

        :return: str, the section comment
        """
        comment = '\n\n' + '=' * 77 + '\n' + section_title
        comment += '\n' + '=' * 77 + '\n'
        return comment

    def add_group(self, groupname: str, description: str,
                  source: str = None, user: bool = False,
                  active: bool = False) -> None:
        """
        Add a group for the yaml file

        :param groupname: str, the name of the group
        :param description: str, the description of the group

        :return: None, updates self.groups
        """
        # finally add the full group and description to groups
        self.groups[groupname] = description


class CKCaseINSDict(base_class.CaseInsensitiveDict):
    def __init__(self, *arg: Any, **kw: Any) -> None:
        """
        Construct the Const/Keyword elements case insensitive dictionary class
        :param arg: arguments passed to dict
        :param kw: keyword arguments passed to dict
        """
        # set class name
        self.class_name = 'CKCaseINSDict'
        # the print format
        self.pfmt = '\t{0:30s}{1:45s}'
        # super from dict
        super(CKCaseINSDict, self).__init__(*arg, **kw)

    def __getitem__(self, key: str) -> Union[None, Const, Keyword]:
        """
        Method used to get the value of an item using "key"
        used as x.__getitem__(y) <==> x[y]
        where key is case insensitive

        :param key: string, the key for the value returned (case insensitive)

        :type key: str

        :return value: list, the value stored at position "key"
        """
        # return from supers dictionary storage
        # noinspection PyTypeChecker
        return super(CKCaseINSDict, self).__getitem__(key)

    def __setitem__(self, key: str,
                    value: Union[None, Const, Keyword]) -> None:
        """
        Sets an item wrapper for self[key] = value
        :param key: string, the key to set for the parameter
        :param value: object, the object to set (as in dictionary) for the
                      parameter

        :type key: str
        :type value: list

        :return: None
        """
        # then do the normal dictionary setting
        super(CKCaseINSDict, self).__setitem__(key, value)

    def __repr__(self) -> str:
        """
        Return the string representation of the class
        :return: str, the string representation
        """
        return self.__str__()


# =============================================================================
# Define complex type returns
# =============================================================================
GenConsts = Tuple[List[str], Union[List[Const], List[Keyword]]]


# =============================================================================
# Define functions
# =============================================================================
def generate_consts(modulepath: str) -> GenConsts:
    """
    Get all Const and Keyword instances from a module - basically load
    constants from a python file

    :param modulepath: str, the module name and location

    :type modulepath: str

    :return: the keys (Const/Keyword names) and their respective instances
    :rtype: tuple[list[str], list[Const, Keyword]]
    :raises AperoCodedException: if module name is not valid
    """
    # set function name
    func_name = display_func('generate_consts', __NAME__)
    # get the import module class
    module = import_module(func_name, modulepath)
    # get the correct module for this class
    mod = module.get()
    # get keys and values
    keys, values = list(mod.__dict__.keys()), list(mod.__dict__.values())
    # storage for all values
    all_list, new_keys, new_values = [], [], []
    # loop around keys
    for it in range(len(keys)):
        # get this iterations values
        key, value = keys[it], values[it]
        # skip any that do not have a "kind" attribute
        if not hasattr(value, "kind"):
            continue
        # check the value of "kind"
        if value.kind not in ['Const', 'Keyword']:
            continue
        # now append to list
        new_keys.append(key)
        new_values.append(value)
    # return
    return new_keys, new_values


def import_module(func: str, modulepath: str, full: bool = False,
                  quiet: bool = False) -> base_class.ImportModule:
    """
    Import a module given a module path

    :param func: str, the function where import_module was called
    :param modulepath: str, the
    :param full: bool, if True, assumes modulepath is the full path
    :param quiet: bool, if True raises a ValueError instead of a
                  AperoCodedException

    :type func: str
    :type modulepath: str
    :type full: bool
    :type quiet: bool

    :raises: AperoCodedException - if module path is not valid (and quiet=False)
    :raises: ValueError - if module path is not valid (and quiet=True)

    :return: the imported module instance
    """
    # set function name (cannot break here --> no access to inputs)
    if func is None:
        # set function name
        func_name = display_func('import_module', __NAME__)
    else:
        func_name = str(func)
    # deal with getting module
    if full:
        modfile = modulepath
        moddir = ''
    else:
        # get module name and directory
        modfile = os.path.basename(modulepath).replace('.py', '')
        moddir = os.path.dirname(modulepath)
    # import module
    try:
        if modfile in sys.modules:
            del sys.modules[modfile]
        if not full:
            sys.path.insert(0, moddir)
        # get name for import module class
        name = modfile.split('.')[-1]
        # construct class and get module
        mod = base_class.ImportModule(name, modfile)
        mod.get()
        # remove mod directory from sys.path (if not full)
        if not full:
            sys.path.remove(moddir)
        # return
        return mod
    except Exception as e:
        string_trackback = traceback.format_exc()
        # report error
        eargs = [modfile, moddir, func_name, type(e), e, str(string_trackback)]
        # deal with quiet return vs normal return
        if quiet:
            # error: Cannot import module '{0}' from '{1}' \n Function = {2} \n
            #     Error {3}: {4} \n \n Traceback: \n \n {5}
            raise ValueError(textentry('00-000-00003', args=eargs))
        else:
            # error: Cannot import module '{0}' from '{1}' \n Function = {2} \n
            #     Error {3}: {4} \n \n Traceback: \n \n {5}
            raise AperoCodedException(None, '00-000-00003', targs=eargs)


def get_constants_from_file(filename: str) -> Tuple[List[str], List[str]]:
    """
    Read config file and convert to key, value pairs
        comments have a '#' at the start
        format of variables:   key = value

    :param filename: string, the filename (+ absolute path) of file to open

    :type: str

    :return keys: list of strings, upper case strings for each variable
    :return values: list of strings, value of each key

    :raises AperoCodedException: if there is a profile read constants from file
    """
    # first try to reformat text file to avoid weird characters
    #   (like mac smart quotes)
    _validate_text_file(filename)
    # read raw config file as strings
    raw = drs_text.load_text_file(filename, comments='#', delimiter='=')
    # check that we have lines in config file
    if len(raw) == 0:
        return [], []
    elif len(raw.shape) == 1:
        single = True
    else:
        single = False
    # check that we have opened config file correctly
    try:
        # check how many rows we have
        lraw = raw.shape[0]
    except TypeError:
        return [], []
    # loop around each variable (key and value pairs)
    if single:
        key = str(raw[0]).strip().strip("'").strip('"')
        value = str(raw[1]).strip().strip("'").strip('"')
        keys = [key]
        values = [value]
    else:
        keys, values = [], []
        for row in range(lraw):
            # remove whitespaces and quotation marks from start/end
            key = str(raw[row, 0]).strip().strip("'").strip('"')
            value = str(raw[row, 1]).strip().strip("'").strip('"')
            # add key.upper() to keys
            keys.append(key.upper())
            # add value to values
            values.append(value)
    # return keys and values
    return keys, values


def update_file(filename: str, dictionary: dict) -> None:
    """
    Updates a config/constants file with key/value pairs in the `dictionary`
    If key not found in config/constants file does not add key/value to file

    :param filename: str, the config/constants file (absolute path)
    :param dictionary: dict, the dictionary containing the key/value pairs
                       to update in the config/constants file

    :type filename: str
    :type dictionary: dict
    :return: None
    :raises AperoCodedException: if we cannot read filename
    """
    # set function name (cannot break here --> no access to inputs)
    func_name = str(__NAME__) + '.update_file()'
    # open file
    try:
        # read the lines
        with open(filename, 'r') as f:
            lines = f.readlines()
    except Exception as e:
        eargs = [filename, func_name, type(e), e]
        # error: File '{0}' cannot be read by {1} \n Error {2}: {3}
        raise AperoCodedException(None, '00-004-00003', targs=eargs)
    # convert lines to char array
    clines = np.char.array(lines).strip()
    # loop through keys in dictionary
    for key in dictionary:
        # get value
        value = dictionary[key]
        # create replacement string
        rstring = '{0} = {1}\n'.format(key, value)
        # find any line that starts with
        mask = clines.startswith(key + ' = ')
        # if we have this entry update it
        if np.sum(mask) > 0:
            # get line numbers
            linenumbers = np.where(mask)[0]
            # loop around line numbers and replace
            for linenumber in linenumbers:
                lines[linenumber] = rstring
    # open file
    try:
        # write the lines
        with open(filename, 'w') as f:
            f.writelines(lines)
    except Exception as e:
        eargs = [filename, func_name, type(e), e]
        # error: File '{0}' cannot be written by {1} \n Error {2}: {3}
        raise AperoCodedException(None, '00-004-00004', targs=eargs)


def minimal_params(params: Any, dict_class: Optional[Any] = None,
                   func_name: str = None) -> Any:
    """
    We set the minimal parameters for the log class

    These are either taken from user input or from default values

    :param params: Any, the parameters to get the log class for
    :param dict_class: Any, the dictionary class to use (default None uses
                       dict(), but ParamDict can be used and returned)

    :return: dict, the minimal parameters for the log class
    """
    # define function name
    if func_name is None:
        func_name = display_func('minimal_params', __NAME__)
    # if we don't have any parameters at all set them all from yaml file
    if params is None:
        # storage for dparams (set at end to avoid errors)
        if dict_class is not None:
            dparams = dict_class()
        else:
            dparams = dict()
        for key in drs_log.MPARAMS:
            dparams[key] = drs_log.MPARAMS[key]
        # return dparams
        return dparams
    # else we try to set them from params first
    else:
        # loop around minimal params
        for key in drs_log.MPARAMS:
            if key not in params:
                params.set(key, drs_log.MPARAMS[key], source=func_name)
        # return dparams
        return params


# =============================================================================
# Define private functions
# =============================================================================
def _test_dtype(name: str, invalue: Any, dtype: Union[str, type],
                source: str, quiet: bool = False) -> Any:
    """
    Test the data type of a variable `invalue`

    :param name: str, the name of the variable to test
    :param invalue: str, the value of the variable to test
    :param dtype: str, the data type to test of the
    :param source: str, the source of the variable
    :param quiet: bool, if True raises exceptions if there is an error

    :type name: str
    :type invalue: object
    :type dtype: Union[str, type]
    :type source: str
    :type quiet: bool

    :return: returns the value in the input dtype (if valid) if invalid
             returns input value (unless quiet=True then exception raised)
    :rtype: Any
    :raises AperoCodedException: if quiet=True and type invalid
    """
    # set function name (cannot break here --> no access to inputs)
    func_name = str(__NAME__) + '._test_dtype()'
    # if we don't have a value (i.e. it is None) don't test
    if invalue is None:
        return None
    # check paths (must be strings and must exist)
    if dtype == 'path':
        if not isinstance(invalue, str):
            if not quiet:
                eargs = [name, type(invalue), invalue, source, func_name]
                # error: Parameter '{0}' must be a string. \n Type: '{1}' \n
                #     Value: '{2}' \n Config File = '{3}' \n Function = {4}
                raise AperoCodedException(None, '00-003-00009', targs=eargs)
        if not os.path.exists(invalue):
            if not quiet:
                eargs = [name, invalue, func_name]
                # error: Const validate error - Key {0}: Path does not exist
                #     '{1}' \n Function = {2}
                raise AperoCodedException(None, '00-003-00010', targs=eargs)
        return str(invalue)
    # deal with casting a string into a list
    if (dtype is list) and isinstance(invalue, str):
        if not quiet:
            eargs = [name, invalue, source, func_name]
            # error: Parameter '{0}' should be a list not a string. \n Value =
            #     {1} \n Config File = '{2}' \n Function = {3}
            raise AperoCodedException(None, '00-003-00011', targs=eargs)
    # now try to cast value
    try:
        outvalue = dtype(invalue)
    except Exception as e:
        if not quiet:
            eargs = [name, dtype, invalue, type(invalue), type(e), e,
                     source, func_name]
            # error: Parameter '{0}' dtype is incorrect. Expected '{1}'
            #     value='{2}' (dtype={3}) \n Error {4}: {5} \n Config File = {6}
            #     \n Function = {7}
            raise AperoCodedException(None, '00-003-00012', targs=eargs)
        outvalue = invalue
    # return out value
    return outvalue


def _validate_value(name: str, dtype: Union[str, type, None],
                    value: Any, dtypei: Union[str, type, None],
                    options: list, maximum: Union[int, float, None],
                    minimum: Union[int, float, None], quiet: bool = False,
                    source: Union[None, str] = None,
                    ckind: str = 'const') -> Tuple[Any, str]:
    """
    Checks whether a variable `value` is valid based on the specifications given

    :param name: str, the name of the variable
    :param dtype: str, the required data type of the variable
    :param value: object, the value of the variable
    :param dtypei: type, the required data type of
    :param options: list of objects, the allowed values for the keyword
    :param maximum: the maximum value allowed for the keyword value
    :param minimum: the minimum value allowed for the keyword value
    :param quiet: bool, if True raises exceptions if there is an error
    :param source: str, the source file of the keyword

    :type name: str
    :type dtype: Union[str, type]
    :type dtypei: Union[str, type]
    :type value: object
    :type options: list[object]
    :type quiet: bool
    :type source: str

    :return: returns the value in the input dtype and the source of that
             value
    :rtype: tuple[object, str]
    :raises AperoCodedException: if quiet=True and type invalid
    """
    # set function name (cannot break here --> no access to inputs)
    func_name = str(__NAME__) + '._validate_value()'
    # deal with no source
    if source is None:
        source = 'Unknown ({0})'.format(func_name)
    # ---------------------------------------------------------------------
    # deal with ckind == keyword
    if ckind == 'keyword':
        # deal with keyword value not being a tuple/list
        if not isinstance(value, (list, tuple)):
            # TODO: Add to language database
            emsg = ('Keyword Error: Keyword {0}={1} constant from {2} '
                    'must be a tuple/list (key, value, comment)'
                    '\n\tfunction = {2}')
            eargs = [name, value, source, func_name]
            if not quiet:
                raise AperoCodedException(None, message=emsg.format(*eargs),
                                          targs=eargs)
            else:
                return (name, value, 'No comment given.'), source
        # deal with keyword value not being a length 3 tuple/list
        if len(value) != 3:
            # TODO: Add to language database
            emsg = ('Keyword Error: Keyword {0}={1} constant from {2} '
                    'must be a length 3 tuple/list (key, value, comment)'
                    '\n\tfunction = {2}')
            eargs = [name, value, source, func_name]
            if not quiet:
                raise AperoCodedException(None, message=emsg.format(*eargs),
                                          targs=eargs)
            else:
                return (name, value, 'No comment given.'), source
        return value, source
    # ---------------------------------------------------------------------
    # check that we only have simple dtype
    if dtype is None:
        if not quiet:
            eargs = [name, source, func_name]
            # error: Parameter '{0}' dtype not set \n Config File = {1} \n
            #     Function = {2}
            raise AperoCodedException(None, '00-003-00013', targs=eargs)
    if (dtype not in SIMPLE_TYPES) and (dtype != 'path'):
        if not quiet:
            eargs = [name, ', '.join(SIMPLE_STYPES), source, func_name]
            # error: Parameter '{0}' dtype is incorrect. Must be one of the
            #     following: \n {1} \n Config file: {2} \n function = {3}
            raise AperoCodedException(None, '00-003-00014', targs=eargs)
    # ---------------------------------------------------------------------
    # Check value is not None
    if value is None:
        if not quiet:
            eargs = [name, source, func_name]
            # error: Parameter '{0}' value is not set. \n Config file = '{1}' \n
            #     Function = {2}
            raise AperoCodedException(None, '00-003-00015', targs=eargs)
    # ---------------------------------------------------------------------
    # check bools
    if dtype is bool:
        if isinstance(value, str):
            if value.lower() in ['1', 'true']:
                value = True
            elif value.lower() in ['0', 'false']:
                value = False
        if value not in [True, 1, False, 0]:
            if not quiet:
                eargs = [name, value, source, func_name]
                # error: Parameter '{0}' must be True or False or 1 or 0 \n
                #     Current value: '{1}' \n Config file: {2} \n Function = {3}
                raise AperoCodedException(None, '00-003-00016', targs=eargs)
    # ---------------------------------------------------------------------
    # Check if dtype is correct
    true_value = _test_dtype(name, value, dtype, source, quiet=quiet)
    # ---------------------------------------------------------------------
    # check dtypei if list
    if dtype == list:
        if dtypei is not None:
            newvalues = []
            for value in true_value:
                newvalues.append(_test_dtype(name, value, dtypei, source))
            true_value = newvalues
        # return true value
        return true_value, source
    # ---------------------------------------------------------------------
    # check dtypei if dict
    if dtype == dict:
        if dtypei is not None:
            newvalues = dict()
            for key in true_value:
                newvalues[key] = _test_dtype(name, true_value[key], dtypei,
                                             source)
            true_value = newvalues
        # return true value
        return true_value, source
    # ---------------------------------------------------------------------
    # check options if not a list
    if dtype in [str, int, float] and options is not None:
        if true_value not in options:
            if not quiet:
                stroptions = ['"{0}"'.format(opt) for opt in options]
                eargs = [name, ', '.join(stroptions), true_value, source,
                         func_name]
                # error: Parameter '{0}' value is incorrect. \n Options are: {1}
                #     \n Current value: '{2}' \n Config File = {3} \n Function =
                #     {4}
                raise AperoCodedException(None, '00-003-00017', targs=eargs)
    # if we have a str we are done
    if dtype == str:
        return true_value, source
    # ---------------------------------------------------------------------
    # check limits if not a list or str or bool
    if dtype in [int, float]:
        if maximum is not None:
            if true_value > maximum:
                if not quiet:
                    eargs = [name, maximum, true_value, source, func_name]
                    # error: Parameter '{0}' too large. \n Value must be less
                    #     than {1} \n Current value: {2} \n Config File = {3} \n
                    #     Function = {4}
                    raise AperoCodedException(None, '00-003-00018', targs=eargs)
        if minimum is not None:
            if true_value < minimum:
                if not quiet:
                    eargs = [name, minimum, true_value, source, func_name]
                    # error: Parameter '{0}' too small. \n Value must be greater
                    #     than {1} \n Current value: {2} \n Config File = {3} \n
                    #     Function = {4}
                    raise AperoCodedException(None, '00-003-00019', targs=eargs)
    # return true value
    return true_value, source


def _validate_text_file(filename: Union[str, Path],
                        comments: str = '#') -> None:
    """
    Validation on any text file, makes sure all non commented lines have
    valid characters (i.e. are either letters, digits, punctuation or
    whitespaces as defined by string.ascii_letters, string.digits,
    string.punctuation and string.whitespace.

    A ConfigException is raised if invalid character(s) found

    :param filename: string, name and location of the text file to open
    :param comments: char (string), the character that defines a comment line

    :type filename: str
    :type comments: str

    :return None:
    :raises AperoCodedException: If text file is invalid
    """
    # set function name (cannot break here --> no access to inputs)
    func_name = str(__NAME__) + '._validate_text_file()'
    # read the lines
    with open(filename, 'r') as f:
        lines = f.readlines()
    # loop around each line in text file
    for l_it, line in enumerate(lines):
        # ignore blank lines
        if len(line.strip()) == 0:
            continue
        # ignore comment lines (don't care about characters in comments)
        if line.strip()[0] == comments:
            continue
        # loop through each character in line and check if it is a valid
        # character
        eargs = [filename, func_name]
        # text: Invalid character(s) found in file = {0} \n Function = {1}
        emsg = textentry('00-003-00020', args=eargs)
        invalid = False
        for char in line:
            if char not in VALID_CHARS:
                invalid = True
                # text: Line {0}: character = '{1}'
                emsg += textentry('00-003-00021', args=[char, l_it + 1])
        # only raise an error if invalid is True (if we found bad characters)
        if invalid:
            # error: Invalid character(s) found in file = {0} \n Function = {1}
            raise AperoCodedException(None, '00-003-00020', message=emsg)


def _comment_wrap(comment: Optional[str], width: int = 4096) -> str:
    """
    Wrap the comment to the width provided
    """
    # deal with no comment
    if comment is None:
        return ''
    # wrap the text
    wrapped = textwrap.wrap(comment, width=width,
                            replace_whitespace=False)
    # return the wrapped text (on new lines)
    return '\n'.join(wrapped)


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------
    # print 'Hello World!'
    print("Hello World!")

# =============================================================================
# End of code
# =============================================================================
