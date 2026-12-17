#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
APERO base database functionality

The direct interface with SQL

Created on 2023-03-14 at 11:27

@author: cook

# import rules

only from:
    - apero.base.base
    - apero.base.drs_base

"""
from typing import Any, Callable, Dict, List, Literal, Optional, Union
from decimal import Decimal
import re

import time
import random
import numpy as np
import pandas as pd
import sqlalchemy
from astropy.table import Table as AstropyTable
from sqlalchemy import Dialect
from sqlalchemy.exc import IntegrityError, OperationalError, NoSuchTableError
from sqlalchemy.orm import sessionmaker
from sqlalchemy_utils import database_exists, create_database

from aperocore.base import base
from aperocore.base import drs_base

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.base.drs_db.py'
__PACKAGE__ = base.__PACKAGE__
__INSTRUMENT__ = 'None'
__version__ = base.__version__
__authors__ = base.__authors__
__date__ = base.__date__
__release__ = base.__release__
# -----------------------------------------------------------------------------
# unique hash column
UHASH_COL = 'UHASH'
# ReturnType of the update dictionary
UpdateDictReturn = Union[List[Dict[str, Any]], Dict[str, Any]]

DEBUG = True
# define database names
DATABASE_NAMES = ['calib', 'tellu', 'findex', 'log', 'astrom', 'lang',
                  'reject']
# sqlalchemy definitions to use elsewhere
SA_TEXT = sqlalchemy.text
# set max string size
MAX_STR_SIZE = 1024
# wait time for retry operations (in seconds)
WAIT_TIME = 10
# batch size for bulk row updates
SET_ROWS_BATCH_SIZE = 250
# connection pool configuration
POOL_SIZE = 5  # number of connections to maintain in pool
MAX_OVERFLOW = 10  # max additional connections beyond pool_size
POOL_TIMEOUT = 30  # seconds to wait for a connection from pool
POOL_RECYCLE = 1200  # seconds before recycling connections (20 min)


# =============================================================================
# Define helper functions
# =============================================================================
def _is_null_value(value: Any) -> bool:
    """Return whether a database value must be represented as SQL NULL."""
    if value is None or isinstance(value, sqlalchemy.Null):
        return True
    if isinstance(value, (float, np.floating)):
        return not np.isfinite(value)
    if isinstance(value, Decimal):
        return not value.is_finite()
    return False


def _is_transient_table_error(exception: Exception) -> bool:
    """
    Detect transient table-missing errors (MySQL errno 1146).
    
    These are rare race conditions where MySQL briefly reports a table
    doesn't exist despite it actually existing and the same query working
    before/after.
    
    :param exception: Exception instance
    :return: bool, True if this is a transient table error
    """
    error_str = str(exception).lower()
    
    # Check for MySQL errno 1146 (table doesn't exist)
    # Pattern: (1146): Table 'db.table' doesn't exist
    if '1146' in str(exception) or 'no such table' in error_str:
        return True
    
    # Check for sqlalchemy NoSuchTableError
    if exception.__class__.__name__ == 'NoSuchTableError':
        return True
    
    return False


def _retry_operation(func: Callable[[], Any], max_retries: int = 5,
                     retry_delay: Optional[float] = None,
                     retry_transient_table_errors: bool = True) -> Any:
    """
    Retry a database operation with bounded exponential backoff.
    
    Handles:
    1. Connection/network errors (existing behavior)
    2. Transient table-missing errors (errno 1146 / NoSuchTableError)
       - Only if retry_transient_table_errors=True
    
    Backoff strategy for transient table errors:
    - Base delay: 0.05s, exponential growth with cap at 1.0s, random jitter
    - Connection errors use original fixed delays
    
    :param func: callable, the function to execute
    :param max_retries: int, maximum number of retry attempts (default: 5)
    :param retry_delay: float, delay in seconds for connection errors
                        (defaults to WAIT_TIME)
    :param retry_transient_table_errors: bool, retry on transient table errors
    :return: result from func
    :raises: Last exception encountered if all retry attempts fail
    """
    if retry_delay is None:
        retry_delay = WAIT_TIME

    last_exception = None
    
    for attempt in range(max_retries):
        try:
            return func()
        except (OperationalError, OSError) as e:
            last_exception = e
            
            # Check if it's a connection/network error
            error_msg = str(e).lower()
            is_connection_error = any(phrase in error_msg for phrase in [
                'name or service not known',
                "can't connect",
                'connection refused',
                'no route to host',
                'network is unreachable',
                'connection reset',
                'connection timed out'
            ])

            if is_connection_error and attempt < max_retries - 1:
                time.sleep(retry_delay)
            elif attempt < max_retries - 1:
                # For other operational errors, use shorter delay
                time.sleep(2)
            else:
                raise
                
        except Exception as e:
            last_exception = e
            
            # Check if this is a transient table error we should retry
            if (retry_transient_table_errors and 
                _is_transient_table_error(e) and 
                attempt < max_retries - 1):
                
                # Exponential backoff with jitter for transient table errors
                # Base: 0.05s, grows exponentially, capped at 1.0s
                base_delay = 0.05
                exponential_delay = min(base_delay * (2 ** attempt), 1.0)
                # Add small random jitter (0-20% of delay)
                jitter = random.uniform(0, exponential_delay * 0.2)
                sleep_time = exponential_delay + jitter
                
                time.sleep(sleep_time)
            else:
                # For non-transient errors or final attempt, fail fast
                raise


def _create_sqlalchemy_engine(
        url: Union[str, sqlalchemy.engine.URL], verbose: bool,
        connect_args: Optional[Dict[str, Any]] = None
        ) -> sqlalchemy.Engine:
    """Create an APERO engine with driver-appropriate connection options.

    :param url: SQLAlchemy database URL.
    :param verbose: Whether SQLAlchemy emits SQL statements.
    :param connect_args: Driver-specific connection arguments.
    :return: Configured SQLAlchemy engine.
    """
    database_url = sqlalchemy.engine.make_url(url)
    arguments: Dict[str, Any] = dict(echo=verbose, pool_pre_ping=True,
                                     pool_recycle=POOL_RECYCLE)
    driver_args = dict(connect_args or {})
    if database_url.get_backend_name() == 'sqlite':
        driver_args.setdefault('timeout', POOL_TIMEOUT)
    else:
        arguments.update(pool_size=POOL_SIZE, max_overflow=MAX_OVERFLOW,
                         pool_timeout=POOL_TIMEOUT,
                         pool_reset_on_return='rollback')
    arguments['connect_args'] = driver_args
    return sqlalchemy.create_engine(database_url, **arguments)


# =============================================================================
# Define classes
# =============================================================================
class AperoDatabaseException(Exception):
    """
    Database exception
    """
    pass


class AperoDatabaseError(AperoDatabaseException):
    def __init__(self, message: Union[str, None] = None,
                 errorobj: Any = None, url: str = None,
                 func_name: Union[str, None] = None) -> None:
        """
        Construct the Database Error instance

        :param message: str a mesage to pass / print
        :param errorobj: the error instance (or anything else)
        :param url: str, the database URL
        :param func_name: str, the function name where error occured
        """
        self.message = message
        self.errorobj = errorobj
        self.url = url
        self.func_name = func_name
        # call super class
        super().__init__(message)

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
        Standard __str__ return (used in raising as Exception)
        :return:
        """
        emsg = drs_base.BETEXT['00-002-00028']
        if self.url is not None:
            emsg += drs_base.BETEXT['00-002-00029']
        if self.func_name is not None:
            emsg += drs_base.BETEXT['00-002-00030']
        return emsg.format(self.message, self.url, self.func_name)


# Custom type for storing Unix timestamps as floats
class AperoFloat(sqlalchemy.types.TypeDecorator):
    impl = sqlalchemy.Float

    def process_bind_param(self, value: Any,
                           dialect: Dialect) -> Optional[float]:
        """Convert non-null database-bound values to floats."""
        if value is not None:
            return float(value)

    def process_result_value(self, value: Any,
                             dialect: Dialect) -> Optional[float]:
        """Convert non-null database values back to Python floats."""
        if value is not None:
            return float(value)

    def result_processor(
            self, dialect: Dialect, coltype: Any
            ) -> Callable[[Any], Optional[float]]:
        """Return the row-value converter used by SQLAlchemy result rows."""
        def process(value: Any) -> Optional[float]:
            """Convert one non-null result value to a float."""
            if value is not None:
                return float(value)
        return process


_NULL_DATABASE_ROWS: Dict[str, List[dict]] = dict()
_NULL_DATABASE_COLUMNS: Dict[str, List[str]] = dict()


class NullAperoDatabase:
    """Provide a no-op database for profiles configured with TYPE NULL."""

    def __init__(self, tablename: Optional[str] = None) -> None:
        """Create an inert database bound to the requested table name.

        :param tablename: Logical APERO table name.
        :return: None.
        """
        self.tablename = tablename or 'null'
        _NULL_DATABASE_ROWS.setdefault(self.tablename, [])
        _NULL_DATABASE_COLUMNS.setdefault(self.tablename, [])

    def _rows(self) -> list[dict]:
        """Return the process-local rows for this logical table.

        :return: Mutable row list.
        """
        return _NULL_DATABASE_ROWS.setdefault(self.tablename, [])

    def _matches(self, row: dict, condition: Optional[str]) -> bool:
        """Evaluate the simple equality conditions emitted by APERO.

        :param row: Candidate in-memory row.
        :param condition: SQL-like equality condition or None.
        :return: Whether the row matches the condition.
        """
        if not condition:
            return True
        for group in condition.split(' OR '):
            matched = True
            for column, value in re.findall(
                    r'([A-Z_]+)\s*=\s*[\"\']([^\"\']*)[\"\']', group):
                current = row.get(column)
                if isinstance(current, str):
                    equal = current.casefold() == value.casefold()
                else:
                    equal = str(current) == value
                if not equal:
                    matched = False
                    break
            if matched:
                return True
        return False

    def get(self, columns: str, *args: Any, **kwargs: Any) -> Any:
        """Return an empty result in the requested NULL query shape.

        :param columns: Requested columns.
        :param args: Unused query arguments.
        :param kwargs: Result-shape query arguments.
        :return: Empty list, array, or DataFrame as requested.
        """
        if columns == '*':
            names = list(self._rows()[0]) if self._rows() else []
        else:
            names = self.colnames(columns)
        condition = kwargs.get('condition')
        rows = [row for row in self._rows() if self._matches(row, condition)]
        max_rows = kwargs.get('max_rows')
        if max_rows is not None:
            rows = rows[:int(max_rows)]
        if kwargs.get('return_pandas'):
            return pd.DataFrame([{name: row.get(name) for name in names}
                                 for row in rows], columns=names)
        if kwargs.get('return_array'):
            return np.array([[row.get(name) for name in names]
                             for row in rows], dtype=object)
        if kwargs.get('return_table'):
            return AstropyTable.from_pandas(pd.DataFrame(
                [{name: row.get(name) for name in names} for row in rows],
                columns=names))
        return [tuple(row.get(name) for name in names) for row in rows]

    def colnames(self, columns: str, *args: Any, **kwargs: Any) -> list:
        """Return parsed requested column names for NULL queries.

        :param columns: Comma-separated requested column list.
        :param args: Unused query arguments.
        :param kwargs: Unused query arguments.
        :return: Parsed column names.
        """
        if columns == '*':
            return list(_NULL_DATABASE_COLUMNS[self.tablename])
        return [name.strip() for name in columns.split(',') if name.strip()]

    def add_table(self, tablename: str, columns: Any, *args: Any,
                  **kwargs: Any) -> None:
        """Define one process-local NULL table schema.

        :param tablename: Logical APERO table name.
        :param columns: Column definition mapping or sequence.
        :param args: Unused table arguments.
        :param kwargs: Unused table arguments.
        :return: None.
        """
        if hasattr(columns, 'keys'):
            names = list(columns.keys())
        else:
            names = [str(item) for item in columns]
        _NULL_DATABASE_COLUMNS[tablename] = names
        _NULL_DATABASE_ROWS[tablename] = []

    def delete_table(self, tablename: str) -> None:
        """Delete one process-local NULL table and recreate an empty one.

        :param tablename: Logical APERO table name.
        :return: None.
        """
        _NULL_DATABASE_ROWS[tablename] = []
        _NULL_DATABASE_COLUMNS.setdefault(tablename, [])

    def unique(self, column: str, *args: Any, **kwargs: Any) -> list:
        """Return unique values from matching process-local rows.

        :param column: Requested column.
        :param args: Unused query arguments.
        :param kwargs: Optional APERO SQL condition.
        :return: Ordered unique values.
        """
        condition = kwargs.get('condition')
        values = []
        for row in self._rows():
            if not self._matches(row, condition):
                continue
            value = row.get(column)
            if value not in values:
                values.append(value)
        return values

    def count(self, *args: Any, **kwargs: Any) -> int:
        """Count matching process-local NULL rows.

        :param args: Unused query arguments.
        :param kwargs: Optional APERO SQL condition.
        :return: Number of matching rows.
        """
        condition = kwargs.get('condition')
        return sum(self._matches(row, condition) for row in self._rows())

    def has_table(self, *args: Any, **kwargs: Any) -> bool:
        """Report that NULL profiles do not expose physical tables.

        :param args: Unused query arguments.
        :param kwargs: Unused query arguments.
        :return: False.
        """
        return False

    def get_tables(self) -> list:
        """Return configured in-memory NULL tables.

        :return: Table names containing or assigned for NULL mode.
        """
        return list(_NULL_DATABASE_ROWS)

    def add_row(self, values: Any = None, insert_dict: Optional[dict] = None,
                **kwargs: Any) -> None:
        """Add one row to the process-local NULL table.

        :param values: Unused positional values.
        :param insert_dict: APERO column/value mapping.
        :param kwargs: Unused operation arguments.
        :return: None.
        """
        if type(insert_dict) is dict:
            self._rows().append(dict(insert_dict))

    def add_rows(self, insert_dicts: list, **kwargs: Any) -> None:
        """Add multiple rows to the process-local NULL table.

        :param insert_dicts: APERO column/value mappings.
        :param kwargs: Unused operation arguments.
        :return: None.
        """
        self._rows().extend(dict(item) for item in insert_dicts)

    def set_row(self, columns: Any = None, values: Any = None,
                tablename: Optional[str] = None,
                condition: Optional[str] = None,
                update_dict: Optional[dict] = None,
                **kwargs: Any) -> None:
        """Update matching process-local NULL rows.

        :param columns: Column name or names.
        :param values: Replacement value or values.
        :param tablename: Optional logical table override.
        :param condition: SQL-like equality condition.
        :param update_dict: Explicit replacement mapping.
        :param kwargs: Unused operation arguments.
        :return: None.
        """
        changes = dict(update_dict or {})
        if not changes:
            if isinstance(columns, str):
                names = [columns]
            else:
                names = list(columns or [])
            replacements = ([values] if not isinstance(values, list)
                            else values)
            changes = dict(zip(names, replacements))
        for row in self._rows():
            if self._matches(row, condition):
                row.update(changes)

    def delete_rows(self, condition: Optional[str] = None,
                    **kwargs: Any) -> None:
        """Delete matching process-local NULL rows.

        :param condition: SQL-like equality condition.
        :param kwargs: Unused operation arguments.
        :return: None.
        """
        _NULL_DATABASE_ROWS[self.tablename] = [
            row for row in self._rows()
            if not self._matches(row, condition)]

    def __getattr__(self, name: str) -> Callable[..., Any]:
        """Treat all remaining writes and maintenance calls as no-ops.

        :param name: Database method or attribute name.
        :return: No-op callable.
        """
        def noop(*args: Any, **kwargs: Any) -> None:
            """Ignore a NULL database operation.

            :param args: Unused operation arguments.
            :param kwargs: Unused operation arguments.
            :return: None.
            """
        return noop


class AperoDatabase:
    def __init__(self, url: Union[str, sqlalchemy.engine.URL],
                 tablename: Optional[str],
                 verbose: bool = False,
                 connect_args: Optional[Dict[str, Any]] = None) -> None:
        """
        APERO Database class
        """
        # set the class name
        self.classname = 'AperoDatabase'
        # store the uri used
        self.url = url
        # store verboseness
        self.verbose = verbose
        # deal with no connect args
        self.connect_args = dict(connect_args or {})
        # define the engine to use with retry on OperationalError
        def _create_engine() -> sqlalchemy.Engine:
            """Build the SQLAlchemy engine configured for this database."""
            return _create_sqlalchemy_engine(url, verbose, self.connect_args)
        self.engine = _retry_operation(_create_engine, max_retries=5)
        # define the table name
        self.tablename = tablename
        # define backup path
        self.backup_path = None
        # metadata cache to avoid repeated reflection (improves performance)
        self._metadata_cache = {}
        self._metadata_cache_timestamp = {}
        # derived caches (invalidated together with metadata cache)
        # - _table_cache avoids re-constructing sqlalchemy.Table on every call
        # - _unique_cols_cache avoids re-querying information_schema for
        #   unique constraints on every write
        self._table_cache = {}
        self._unique_cols_cache = {}

    def __getstate__(self) -> dict:
        """
        For when we have to pickle the class
        :return:
        """
        # what to exclude from state
        exclude = ['engine', '_metadata_cache', '_metadata_cache_timestamp',
                   '_table_cache', '_unique_cols_cache']
        # need a dictionary for pickle
        state = dict()
        for key, item in self.__dict__.items():
            if key not in exclude:
                state[key] = item
        # return dictionary state
        return state

    def __setstate__(self, state: dict) -> None:
        """
        For when we have to unpickle the class

        :param state: dictionary from pickle
        :return:
        """
        # set function name
        _ = __NAME__ + 'Database.__setstate__()'
        # update dict with state
        self.__dict__.update(state)
        # re-create engine after pickle with retry on OperationalError
        def _create_engine() -> sqlalchemy.Engine:
            """Rebuild the SQLAlchemy engine after unpickling."""
            arguments = getattr(self, 'connect_args', {})
            return _create_sqlalchemy_engine(self.url, self.verbose, arguments)
        self.engine = _retry_operation(_create_engine, max_retries=5)
        # reinitialize metadata cache and derived caches
        self._metadata_cache = {}
        self._metadata_cache_timestamp = {}
        self._table_cache = {}
        self._unique_cols_cache = {}

    def __str__(self) -> str:
        """
        Standard string return
        :return:
        """
        return 'Database[{0}]'.format(self.url)

    def __repr__(self) -> str:
        """
        Standard string representation
        :return:
        """
        return self.__str__()

    def _get_metadata(self, tablename: Optional[str] = None,
                      force_refresh: bool = False) -> sqlalchemy.MetaData:
        """
        Get metadata for a table, using cache when possible to avoid
        repeated database queries

        :param tablename: str, the name of the table (None for all tables)
        :param force_refresh: bool, if True, bypass cache and refresh from DB
        :return: sqlalchemy.MetaData instance
        """
        cache_key = tablename if tablename is not None else '__all__'
        current_time = time.time()

        # Check if we have a cached version that's less than 5 minutes old
        if (not force_refresh and
            cache_key in self._metadata_cache and
            cache_key in self._metadata_cache_timestamp and
            (current_time - self._metadata_cache_timestamp[cache_key]) < 300):
            return self._metadata_cache[cache_key]

        # Refresh metadata from database with retry on transient errors
        def _reflect_metadata() -> sqlalchemy.MetaData:
            """Reflect the requested table or all tables from the database."""
            metadata = sqlalchemy.MetaData()
            if tablename is not None:
                # Reflect specific table only
                # Use only=[tablename] to avoid reflecting all tables
                metadata.reflect(bind=self.engine, only=[tablename])
            else:
                # Reflect all tables
                metadata.reflect(bind=self.engine)
            return metadata
        
        # Try to reflect with retries on transient table errors
        # Use max 7 retries for metadata reflection (slightly higher than
        # normal operations since this is a critical path)
        try:
            metadata = _retry_operation(_reflect_metadata, max_retries=7,
                                       retry_transient_table_errors=True)
        except NoSuchTableError as e:
            # If table definitively doesn't exist after retries,
            # just return empty metadata (allows operations to fail gracefully
            # at point of use rather than during metadata fetch)
            metadata = sqlalchemy.MetaData()
        except Exception as e:
            # For any other exception during metadata reflection, fail fast
            raise

        # Cache the result
        self._metadata_cache[cache_key] = metadata
        self._metadata_cache_timestamp[cache_key] = current_time
        # Invalidate derived caches for this key. The reflected MetaData is a
        # brand-new object so any previously cached Table objects reference
        # stale metadata and must be dropped.
        if cache_key == '__all__':
            self._table_cache.clear()
            self._unique_cols_cache.clear()
        else:
            self._table_cache.pop(cache_key, None)
            self._unique_cols_cache.pop(cache_key, None)

        return metadata

    def _get_table(self, tablename: Optional[str] = None) -> sqlalchemy.Table:
        """
        Return a cached sqlalchemy.Table object for tablename.

        This avoids re-constructing the Table (and re-checking the metadata)
        on every DB call. The cached object is invalidated automatically
        whenever _get_metadata refreshes the underlying reflection.

        :param tablename: str, the name of the table (defaults to
                          self.tablename)
        :return: sqlalchemy.Table
        """
        # infer the tablename
        _tablename = tablename if tablename is not None else self.tablename
        # fast path - cached Table object
        cached = self._table_cache.get(_tablename)
        if cached is not None:
            return cached
        # slow path - reflect metadata and construct Table
        metadata = self._get_metadata(tablename=_tablename)
        sqltable = sqlalchemy.Table(_tablename, metadata)
        self._table_cache[_tablename] = sqltable
        return sqltable

    def clear_metadata_cache(self, tablename: Optional[str] = None) -> None:
        """
        Clear the metadata cache for a specific table or all tables

        :param tablename: str, the name of the table (None to clear all)
        """
        if tablename is not None:
            cache_key = tablename
            if cache_key in self._metadata_cache:
                del self._metadata_cache[cache_key]
            if cache_key in self._metadata_cache_timestamp:
                del self._metadata_cache_timestamp[cache_key]
            self._table_cache.pop(cache_key, None)
            self._unique_cols_cache.pop(cache_key, None)
        else:
            self._metadata_cache.clear()
            self._metadata_cache_timestamp.clear()
            self._table_cache.clear()
            self._unique_cols_cache.clear()

    def add_database(self) -> None:
        """Create the configured database when it does not already exist."""
        def _check_and_create() -> None:
            """Create the database only when it is not present."""
            if not database_exists(self.engine.url):
                create_database(self.engine.url)
        _retry_operation(_check_and_create, max_retries=5)

    def add_table(self, tablename: str,
                  columns: List[sqlalchemy.Column],
                  indexes: List[sqlalchemy.Index] = None,
                  uniques: List[str] = None) -> None:
        """
        Add a table to the database

        :param tablename: str, the name of the table
        :param columns: list of sqlalchemy.Column instances
        :param indexes: Optional, list of sqlalchemy.Index instances
        :param uniques: Optional, list of sqlalchemy.UniqueConstraint instances

        :return:
        """

        # ----------------------------------------------------------------------
        # Normalize uniques early so downstream list operations are always safe.
        # This avoids TypeError when callers pass uniques=None.
        _uniques = [] if uniques is None else list(uniques)
        # ----------------------------------------------------------------------
        # re-create the columns (just name and type)
        new_columns = []
        is_sqlite = self.engine.url.get_backend_name() == 'sqlite'
        for col in columns:
            # SQLite uses case-sensitive text equality by default. Match
            # APERO's MySQL collation so existing uppercase conditions work.
            column_type: Any = col.type
            if is_sqlite and isinstance(column_type, sqlalchemy.String):
                column_type = column_type.copy()
                column_type.collation = 'NOCASE'
            unique_arg = col.unique
            new_columns.append(sqlalchemy.Column(col.name, column_type,
                                                 unique=unique_arg))
        # ----------------------------------------------------------------------
        # re-create the indexes (just name and columns)
        if indexes is not None:
            new_indexes = []
            for old_index in indexes:
                index_columns = []
                for expression in old_index.expressions:
                    if isinstance(expression, str):
                        index_columns.append(expression)
                    else:
                        index_columns.append(expression.name)
                index_name = old_index.name
                if self.engine.url.get_backend_name() == 'sqlite':
                    index_name = '{0}_{1}'.format(tablename, index_name)
                new_index = sqlalchemy.Index(index_name, *index_columns)
                new_indexes.append(new_index)
        else:
            new_indexes = None
        # ----------------------------------------------------------------------
        # deal with uniques
        if len(_uniques) == 0:
            new_uniques = []
        else:
            constraint_name = 'uq_' + '_'.join(_uniques)
            new_uniques = [sqlalchemy.UniqueConstraint(*_uniques,
                                                       name=constraint_name)]
        # ----------------------------------------------------------------------
        # get a list of unique columns
        unique_cols = self._unique_cols(columns=new_columns)
        # add the columsn from uniques
        unique_cols = list(set(unique_cols + _uniques))
        # deal with adding the hash columns
        if len(unique_cols) > 0:
            # create a hash column
            hash_col = sqlalchemy.Column(UHASH_COL, sqlalchemy.String(64),
                                         unique=True)
            # add the hash columns to columns
            new_columns.append(hash_col)
        # ----------------------------------------------------------------------
        # deal with indexes being None
        if new_indexes is None:
            new_indexes = []

        # ----------------------------------------------------------------------
        # check to see if table name exists in database and create with retry
        def _create_table() -> None:
            """Replace and create the table using the prepared schema."""
            inspector = sqlalchemy.inspect(self.engine)
            # remove current table if adding a table
            if inspector.has_table(tablename):
                self.delete_table(tablename)
            # define the meta data
            metadata = sqlalchemy.MetaData()
            # create the table
            _ = sqlalchemy.Table(tablename, metadata, *new_columns, *new_indexes,
                                 *new_uniques)
            # create table
            metadata.create_all(self.engine)
        _retry_operation(_create_table, max_retries=5)
        # invalidate any cached metadata/Table/unique_cols for this table
        # so a subsequent read reflects the newly-created schema
        self.clear_metadata_cache(tablename)

    def get_tables(self) -> List[str]:
        """
        Get a list of tables in the database

        :return:
        """
        # get inspector with retry
        def _get_table_names() -> List[str]:
            """Read table names from the configured database."""
            inspector = sqlalchemy.inspect(self.engine)
            # get table names
            return inspector.get_table_names()
        return _retry_operation(_get_table_names, max_retries=5)

    def has_table(self, tablename: str) -> bool:
        """
        Check if a table exists in the database

        :param tablename: str, the name of the table

        :return: bool, True if table exists, False otherwise
        """
        # check if table exists with retry
        def _check_table_exists() -> bool:
            """Check the requested table through SQLAlchemy's inspector."""
            inspector = sqlalchemy.inspect(self.engine)
            # check if table exists
            return inspector.has_table(tablename)
        return _retry_operation(_check_table_exists, max_retries=5, retry_delay=2)

    def count(self, tablename: Optional[str] = None,
              condition: Optional[str] = None) -> int:
        """
        Counts the number of rows in table. If condition is set
        counts just these rows

        :param tablename: A str which specifies which table within the
                   database to retrieve data from.  If there is only one
                   table to pick from, this may be left as None to use it
                   automatically.
        :param condition: Filter results using a SQL conditions string
                       -- see examples, and possibly this
                       useful tutorial:
                           https://www.sqlitetutorial.net/sqlite-where/.
                       If None, no results will be filtered out.

        :return: int, the count
        """
        # define the meta data
        def _execute_count() -> int:
            """Run the count query for the selected table and condition."""
            # get the table name
            _tablename = tablename if tablename is not None else self.tablename
            # Build raw SQL to bypass the SQLAlchemy expression-language
            # overhead (see apero-drs performance notes).
            sql = 'SELECT COUNT(*) FROM {0}'.format(_tablename)
            if condition is not None:
                sql += ' WHERE {0}'.format(condition)
            # exec_driver_sql skips SQLAlchemy's text-parsing (~35us/call)
            with self.engine.begin() as conn:
                query_kwargs = dict(execution_options=dict(no_parameters=True))
                count = conn.exec_driver_sql(sql, **query_kwargs).scalar()
            return count
        # return the count with retry
        return _retry_operation(_execute_count, max_retries=5, retry_delay=2)

    def unique(self, column: str, tablename: Optional[str] = None,
               condition: Optional[str] = None) -> np.ndarray:
        """
        Get the unique values for a column (with condition if set)

        :param column: a string containing the comma-separated columns to
             retrieve from the database.  You may also apply basic
             math functions and aggregators to the columns
             ( see examples below).
             "*" retrieves all available columns.
        :param tablename: A str which specifies which table within the database to
                   retrieve data from.  If there is only one table to pick
                   from, this may be left as None to use it automatically.
        :param condition: Filter results using a SQL conditions string
                       -- see examples, and possibly this
                       useful tutorial:
                           https://www.sqlitetutorial.net/sqlite-where/.
                       If None, no results will be filtered out.

        :return:
        """
        # define the meta data
        def _execute_unique() -> np.ndarray:
            """Query, flatten, and deduplicate the selected column values."""
            # get the table name
            _tablename = tablename if tablename is not None else self.tablename
            # Build raw SQL to bypass the SQLAlchemy expression-language
            # overhead. column and condition are already free-form SQL
            # strings supplied by the caller.
            sql = 'SELECT DISTINCT {0} FROM {1}'.format(column, _tablename)
            if condition is not None:
                sql += ' WHERE {0}'.format(condition)
            # exec_driver_sql skips SQLAlchemy's text-parsing (~35us/call)
            with self.engine.begin() as conn:
                query_kwargs = dict(execution_options=dict(no_parameters=True))
                result = conn.exec_driver_sql(sql, **query_kwargs).fetchall()
            # flatten result
            items = [item for sublist in result for item in sublist]
            # remove None from items
            items = [item for item in items if item is not None]
            # return unique result
            return np.array(list(set(items)))
        # execute with retry
        return _retry_operation(_execute_unique, max_retries=5, retry_delay=2)

    def get(self, columns: str, tablename: Optional[str] = None,
            condition: Optional[str] = None,
            sort_by: Optional[Union[List[str], str]] = None,
            sort_descending: bool = True, max_rows: Optional[int] = None,
            return_array: bool = False, return_table: bool = False,
            return_pandas: bool = False, groupby: Optional[str] = None
            ) -> Union[tuple, pd.DataFrame, np.ndarray, AstropyTable]:
        """
        Retrieves data from the database with a variety of options.

        :param columns: a string containing the comma-separated columns to
                     retrieve from the database.  You may also apply basic
                     math functions and aggregators to the columns
                     ( see examples below).
                     "*" retrieves all available columns.
        :param tablename: A str which specifies which table within the
                          database to retrieve data from.  If there is only
                          one table to pick from, this may be left as None to
                          use it automatically.
        :param condition: Filter results using a SQL conditions string
                       -- see examples, and possibly this
                       useful tutorial:
                           https://www.sqlitetutorial.net/sqlite-where/.
                       If None, no results will be filtered out.
        :param sort_by: A str to sort the results by, which may be a column name
                    or simple functions thereof.  If None, the results are not
                    sorted.
        :param sort_descending: Whether to sort the outputs ascending or
                               descending.  This has no effect if sortBy is
                               set to None.
        :param max_rows: The number of rows to truncate the output to.
                        If this is None, all matching rows are returned.
        :param return_array: Whether to transform the results into a numpy array.
                        This works well only when the outputs all have the
                        same type, so it is off by default. Takes slightly
                        longer than default return
        :param return_table: Whether to transform the results into astropy
                             table - takes slightly longer than return_array
        :param return_pandas: Whether to transform the results into a pandas
                              table - takes slightly longer than return_array
        :param groupby: str or None, if set sets the group by sql criteria

        :returns:
            The requested data (if any) filtered, sorted, and truncated
            according to the arguments. The format is a list of rows containing
            a tuple of columns, unless returnArray is True, in which case the
            output is a numpy array.

        Examples:
            # Returns the entire table (if there is only one)
            db.get()
            # Returns the planet density, sorted descending by radius.
            db.get("mass / (radius*radius*radius)", sortBy="radius")
            # Returns the full row of the largest planet.
            db.get(sortBy="radius", maxRows=1)
            # Returns all planets of sufficient mass and radius.
            db.get(condition="mass > 1 and radius > 1")
            # Returns the names of the five largest planets.
            db.get("name", sortBy="radius", maxRows=5)
        """
        # define the meta data
        def _execute_get() -> Union[list, pd.DataFrame, np.ndarray,
                                   AstropyTable]:
            """Execute the query and format rows as requested by the caller."""
            # get the table name
            _tablename = tablename if tablename is not None else self.tablename
            # Build raw SQL to bypass the SQLAlchemy expression-language
            # overhead. columns/condition/sort_by/groupby are already
            # free-form SQL strings supplied by the caller.
            if columns == '*':
                col_sql = '*'
            else:
                # normalize whitespace between comma-separated names
                col_sql = ','.join(c.strip() for c in columns.split(','))
            sql = 'SELECT {0} FROM {1}'.format(col_sql, _tablename)
            # add condition
            if condition is not None:
                sql += ' WHERE {0}'.format(condition)
            # add the group by statement
            if groupby is not None:
                sql += ' GROUP BY {0}'.format(groupby)
            # deal with sort by
            if sort_by is not None:
                order = 'DESC' if sort_descending else 'ASC'
                if isinstance(sort_by, list):
                    sb = ', '.join('{0} {1}'.format(s, order) for s in sort_by)
                else:
                    sb = '{0} {1}'.format(sort_by, order)
                sql += ' ORDER BY {0}'.format(sb)
            # deal with max rows
            if max_rows is not None:
                sql += ' LIMIT {0}'.format(int(max_rows))
            # execute the query
            # exec_driver_sql skips SQLAlchemy's text-parsing (~35us/call)
            with self.engine.begin() as conn:
                query_kwargs = dict(execution_options=dict(no_parameters=True))
                result = conn.exec_driver_sql(sql, **query_kwargs)
                # capture column keys before Result is exhausted
                keys = list(result.keys())
                # Get column types from table metadata for NULL->NaN
                # conversion
                column_types = None
                if columns == '*':
                    # When selecting all columns, get types from table
                    try:
                        sqltable = self._get_table(_tablename)
                        column_types = [
                            sqltable.columns[key].type for key in keys
                        ]
                    except (KeyError, AttributeError):
                        # If we can't get types, _process_rows handles it
                        pass
                # annoying hack to avoid decimal types (cast to floats)
                prows = _process_rows(result.fetchall(),
                                      column_types=column_types)
                # get the results as a list
                if return_pandas:
                    rows = pd.DataFrame(prows, columns=keys)
                elif return_table:
                    rows = pd.DataFrame(prows, columns=keys)
                    rows = AstropyTable.from_pandas(rows)
                elif return_array:
                    rows = np.array(prows)
                else:
                    rows = prows
            return rows
        # execute with retry
        return _retry_operation(_execute_get, max_retries=5, retry_delay=2)

    def set_row(self, columns: Optional[Union[str, List[str]]] = None,
                values: Optional[Union[str, List[str]]] = None,
                tablename: Optional[str] = None, condition: Optional[str] = None,
                update_dict: Optional[UpdateDictReturn] = None) -> None:
        """
        Changes the data in existing rows.

        :param columns: The names of the columns to be changed, as a list of
                        strings.  If there is only one column to change, it
                        can just be a string.
        :param values: The values to set the columns to as a list. This must be
                       the same length as columns, and can consist either of a
                       str, float or int.  Alternatively, a bytestring can be
                       given to set the value to the result of a SQL statement
                       given by the bytestring.  If there is only one value,
                       putting in a list is optional.
        :param condition: An SQL condition string to identify the rows to be
                          modified.  This may be set to None to apply the
                          modification to all rows.
        :param tablename: A str which specifies which table within the
                          database to retrieve data from.  If there is only
                          one table to pick from, this may be left as None
                          to use it automatically.
        :param update_dict: A dictionary of column names and values to set
                            them to.  This is an alternative to using "values"

        Examples:
            # Sets the mass of a particular row identified by name.
            db.set('mass', 1., 'name="HD 80606 b"')
            # Increments the value of 'counts' for all rows
            db.set('counts', b'counts+1', None)
            # Resets all mass and radius values to null
            db.set(['mass', 'radius'], [b'null', b'null'], None)
        """
        # define the meta data and execute with retry
        def _execute_set_row() -> None:
            """Update matching rows using the normalized values."""
            # get the table name
            _tablename = tablename if tablename is not None else self.tablename
            # ---------------------------------------------------------------------
            # get a list of the unique columns
            unique_cols = self._unique_cols(_tablename)
            # ---------------------------------------------------------------------
            # create a dictionary of the columns and values
            _columns = columns
            if _columns is None:
                _columns = list(update_dict.keys())
            if _columns == '*':
                # cached Table only needed for the '*' column expansion
                sqltable = self._get_table(_tablename)
                # noinspection PyUnresolvedReferences
                _columns = [col.name for col in sqltable.columns]
            # ---------------------------------------------------------------------
            # make the update dictionary
            _update_dict = update_dict
            if _update_dict is None and values is not None:
                _update_dict = {col: val for col, val in zip(_columns, values)}
            # ---------------------------------------------------------------------
            # deal with NaN/None/Null values
            if _update_dict is not None:
                for key, value in _update_dict.items():
                    if _is_null_value(value):
                        _update_dict[key] = None
                    elif isinstance(value, str):
                        if value.lower() in ['null', 'none', 'nan']:
                            _update_dict[key] = None
            # ---------------------------------------------------------------------
            # add the hash column
            _condition = condition
            if len(unique_cols) > 0:
                _update_dict = _hash_col(_update_dict, unique_cols)
                # condition based on only on unique_col
                _condition = '{0}="{1}"'.format(UHASH_COL, _update_dict[UHASH_COL])
            # ---------------------------------------------------------------------
            # Build raw SQL UPDATE with indexed bind parameters (avoids
            # SQLAlchemy expression-language overhead).
            set_parts = []
            params = {}
            for i, (col, val) in enumerate(_update_dict.items()):
                pname = '_v{0}'.format(i)
                set_parts.append('{0} = :{1}'.format(col, pname))
                params[pname] = val
            sql = 'UPDATE {0} SET {1}'.format(_tablename, ', '.join(set_parts))
            if _condition is not None:
                sql += ' WHERE {0}'.format(_condition)
            # execute the query
            with self.engine.begin() as conn:
                conn.execute(sqlalchemy.text(sql), params)
        _retry_operation(_execute_set_row, max_retries=5)

    def add_row(self, values: Optional[List[object]] = None,
                tablename: Optional[str] = None,
                columns: Union[str, List[str]] = "*",
                insert_dict: Optional[UpdateDictReturn] = None) -> None:
        """
        Changes the data in existing rows.

        :param columns: The names of the columns to be changed, as a list of
                        strings.  If there is only one column to change, it
                        can just be a string.
        :param values: The values to set the columns to as a list. This must be
                       the same length as columns, and can consist either of a
                       str, float or int.  Alternatively, a bytestring can be
                       given to set the value to the result of a SQL statement
                       given by the bytestring.  If there is only one value,
                       putting in a list is optional.
        :param tablename: A str which specifies which table within the
                          database to retrieve data from.  If there is only
                          one table to pick from, this may be left as None to
                          use it automatically.
        :param insert_dict: A dictionary of column names and values to set
                            them to.  This is an alternative to using "values"

        Examples:
            # Sets the mass of a particular row identified by name.
            db.set('mass', 1., 'name="HD 80606 b"')
            # Increments the value of 'counts' for all rows
            db.set('counts', b'counts+1', None)
            # Resets all mass and radius values to null
            db.set(['mass', 'radius'], [b'null', b'null'], None)
        """
        # define the meta data
        # get the table name
        if tablename is None:
            tablename = self.tablename
        # ---------------------------------------------------------------------
        # get a list of the unique columns
        unique_cols = self._unique_cols(tablename)
        # ---------------------------------------------------------------------
        # create a dictionary of the columns and values
        if columns is None:
            if isinstance(insert_dict, list):
                columns = list(insert_dict[0].keys())
                values = [list(d.values()) for d in insert_dict]
            else:
                columns = list(insert_dict.keys())
        if columns == '*':
            # cached Table only needed for the '*' column expansion
            sqltable = self._get_table(tablename)
            # noinspection PyUnresolvedReferences
            columns = [col.name for col in sqltable.columns]
        # ---------------------------------------------------------------------
        # make the update dictionary
        if insert_dict is None and values is not None:
            insert_dict = {col: val for col, val in zip(columns, values)}
        # ---------------------------------------------------------------------
        # deal with NaN/None/Null values
        if insert_dict is not None:
            for key, value in insert_dict.items():
                try:
                    # pd.isna handles NaN/None/pd.NA consistently
                    if pd.isna(value):
                        insert_dict[key] = None
                    elif isinstance(value, str):
                        # Normalize string null markers
                        if value.lower() in ['null', 'none', 'nan']:
                            insert_dict[key] = None
                except (TypeError, ValueError):
                    # Some objects not compatible with pd.isna
                    if isinstance(value, str):
                        if value.lower() in ['null', 'none', 'nan']:
                            insert_dict[key] = None
        # ---------------------------------------------------------------------
        # add the hash column
        if len(unique_cols) > 0:
            insert_dict = _hash_col(insert_dict, unique_cols)
        # ---------------------------------------------------------------------
        # Build raw SQL INSERT with column-name bind parameters (avoids
        # SQLAlchemy expression-language overhead). APERO column names
        # are valid bind-parameter identifiers.
        col_names = list(insert_dict.keys())
        placeholders = ','.join(':{0}'.format(c) for c in col_names)
        sql = 'INSERT INTO {0} ({1}) VALUES ({2})'.format(
            tablename, ','.join(col_names), placeholders)
        # execute the query
        try:
            with self.engine.begin() as conn:
                conn.execute(sqlalchemy.text(sql), insert_dict)
        except IntegrityError:
            # need to deal with insert_dict being a list
            #   in this case we have to add each row individually
            #   then check each of those rows to see if they exist
            if isinstance(insert_dict, list):
                for insert_dict_it in insert_dict:
                    self.add_row(insert_dict=insert_dict_it)
            # otherwise we set the row based on the hash. There should be
            #    no cases where we have unique columns and no HASH column
            else:
                # if the row already exists, update it
                self.set_row(update_dict=insert_dict, condition=None)

    def add_rows(self, insert_dicts: List[dict],
                 tablename: Optional[str] = None) -> None:
        """
        Add multiple rows to a database table. Works across SQLAlchemy engines.
        If duplicates exist, falls back to row-by-row insertion that can update
        existing rows (using add_row).
        """
        if not insert_dicts:
            return  # nothing to insert
        # ---------------------------------------------------------------------
        # Get table name first
        if tablename is None:
            tablename = self.tablename
        # get cached sqlalchemy.Table (metadata reflected once, then reused)
        sqltable = self._get_table(tablename)
        # ---------------------------------------------------------------------
        # Unique columns (for hash, duplicate detection)
        unique_cols = self._unique_cols(tablename)
        # ---------------------------------------------------------------------
        # Clean and normalize all rows
        cleaned_rows = []
        for insert_dict in insert_dicts:
            row = dict(insert_dict)
            # loop around rows
            for key, value in row.items():
                # deal with None and np.nan values
                if _is_null_value(value):
                    row[key] = None
                # deal with null string values
                elif isinstance(value, str):
                    if value.lower() in ['null', 'none', 'nan']:
                        row[key] = None
            if unique_cols:
                row = _hash_col(row, unique_cols)
            cleaned_rows.append(row)

        insert_query = sqlalchemy.insert(sqltable)
        # ---------------------------------------------------------------------
        # bulk insert with fallback for duplicates (with retry)
        def _execute_bulk_insert() -> None:
            """Insert the prepared rows, updating duplicates individually."""
            try:
                # Try bulk insert first
                with self.engine.begin() as conn:
                    conn.execute(insert_query, cleaned_rows)
            except IntegrityError:
                # Fallback — handle duplicates via existing add_row (update)
                for row in cleaned_rows:
                    self.add_row(insert_dict=row, tablename=tablename)
        _retry_operation(_execute_bulk_insert, max_retries=5)

    def set_rows(self,
                 update_dicts: List[dict],
                 tablename: Optional[str] = None) -> None:
        """
        Changes the data in multiple existing rows.

        :param update_dicts: List of dictionaries, each defining columns to update.
                             Each dict must contain either:
                               - a unique key (used to identify the row), or
                               - a 'condition' key giving an SQL WHERE clause.
        :param tablename: Optional name of the table to update.
        """
        if not update_dicts:
            return

        # Get table name
        if tablename is None:
            tablename = self.tablename
        # get cached sqlalchemy.Table (metadata reflected once, then reused)
        sqltable = self._get_table(tablename)

        # Get unique columns
        unique_cols = self._unique_cols(tablename)
        # Flatten any comma-separated unique definitions to a plain column list.
        # (Defensive; _unique_cols() usually returns simple names already.)
        expanded_unique_cols = []
        for unique_col in unique_cols:
            for col in str(unique_col).split(','):
                col = col.strip()
                if len(col) > 0:
                    expanded_unique_cols.append(col)
        unique_cols = sorted(set(expanded_unique_cols))

        def _normalize_update_row(
            update_dict: dict
            ) -> tuple[dict, Optional[str], bool, Optional[str]]:
            """
            Normalize a single update row without mutating caller state.

            Returns:
                row_update: normalized update payload (columns to SET)
                fallback_condition: SQL condition for non-batch execution
                is_batchable: True when we can safely include this row in a
                              UHASH-keyed executemany batch
                where_uhash: identity hash used in WHERE clause for batch path
            """
            # Work on a shallow copy so caller-provided dict is never mutated.
            row_update = dict(update_dict)
            # Extract explicit SQL condition (if present); it is not a data column.
            explicit_condition = row_update.pop('condition', None)
            # Track whether caller explicitly provided UHASH in payload.
            # If not provided, we do not inject/update UHASH unless needed.
            caller_provided_uhash = UHASH_COL in row_update

            # Normalize null-like values to Python None for DB portability.
            for key, value in row_update.items():
                try:
                    # pd.isna handles NaN/None/pd.NA consistently.
                    if pd.isna(value):
                        row_update[key] = None
                    elif isinstance(value, str):
                        # Normalize string null markers used by upstream code.
                        if value.lower() in ['null', 'none', 'nan']:
                            row_update[key] = None
                except (TypeError, ValueError):
                    # Some objects are not compatible with pd.isna; keep fallback.
                    if isinstance(value, str):
                        if value.lower() in ['null', 'none', 'nan']:
                            row_update[key] = None

            # Determine whether we can safely recompute UHASH from this payload.
            # We only do this when ALL unique columns are present in the row.
            has_all_unique_cols = len(unique_cols) > 0
            if has_all_unique_cols:
                for unique_col in unique_cols:
                    if unique_col not in row_update:
                        has_all_unique_cols = False
                        break

            # Start without inferred identity; fill this only when safe.
            where_uhash = None

            # If caller gave explicit condition, respect it as the row selector.
            # We still allow row_update payload, but we do not force recompute hash
            # from partial unique data (this caused historical collisions).
            if explicit_condition is not None:
                if caller_provided_uhash:
                    where_uhash = row_update.get(UHASH_COL)
            else:
                # No explicit condition: we must infer row identity safely.
                # Priority 1: caller-supplied UHASH if present.
                if caller_provided_uhash:
                    where_uhash = row_update.get(UHASH_COL)
                # Priority 2: recompute UHASH only when unique key set is complete.
                elif has_all_unique_cols:
                    where_uhash = _hash_col(dict(row_update), unique_cols,
                                            return_string=True)
                # If table has unique keys but payload is partial and no condition,
                # updating would be ambiguous; fail fast instead of touching wrong rows.
                elif len(unique_cols) > 0:
                    emsg = ('set_rows requires either condition, explicit UHASH, '
                            'or all unique columns to identify target row')
                    raise AperoDatabaseError(message=emsg)

            # Build fallback SQL condition used by non-batch execution path.
            fallback_condition = explicit_condition
            if fallback_condition is None and where_uhash is not None:
                fallback_condition = f'{UHASH_COL}="{where_uhash}"'

            # Batch only rows with inferred UHASH identity and no custom condition.
            is_batchable = explicit_condition is None and where_uhash is not None
            return row_update, fallback_condition, is_batchable, where_uhash

        def _execute_row_update(row_update: dict,
                                condition: Optional[str]) -> None:
            """Apply one update using its optional SQL condition."""
            # Build single-row UPDATE payload from normalized row dictionary.
            update_query = sqlalchemy.update(sqltable).values(row_update)
            # Apply WHERE clause only when supplied.
            if condition is not None:
                update_query = update_query.where(sqlalchemy.text(condition))
            # Execute in its own transaction block for safety on fallback path.
            with self.engine.begin() as conn:
                conn.execute(update_query)

        def _execute_batch_chunk(update_columns: List[str],
                                 rows: List[dict]) -> None:
            """Execute one batch of updates sharing the same columns."""
            # Build bindparam mapping for the SET clause once per chunk shape.
            update_values = dict()
            for column in update_columns:
                update_values[column] = sqlalchemy.bindparam(column)

            # Build one UPDATE statement keyed by UHASH in WHERE clause.
            update_query = sqlalchemy.update(sqltable)
            update_query = update_query.where(
                sqltable.c[UHASH_COL] == sqlalchemy.bindparam('_where_uhash')
            )
            update_query = update_query.values(update_values)

            # Expand each row payload with a dedicated WHERE identity bind.
            # This enables SQLAlchemy executemany() for the whole chunk.
            batch_params = []
            for rowinfo in rows:
                # rowinfo stores payload columns separately from row identity.
                params = dict(rowinfo['row_update'])
                params['_where_uhash'] = rowinfo['where_uhash']
                batch_params.append(params)

            # Execute the full chunk in a single transactional operation.
            with self.engine.begin() as conn:
                conn.execute(update_query, batch_params)

        def _execute_set_rows() -> None:
            """Group updates by shape and execute batch or fallback paths."""
            # Group rows by identical payload column shape.
            # executemany requires one SQL statement shape per batch.
            batch_groups = dict()
            # Keep non-batchable rows here (explicit conditions, ambiguous identity,
            # or any row shape that should stay on conservative single-row path).
            fallback_rows = []

            # Normalize all rows first so we can separate batch/fallback paths.
            for update_dict in update_dicts:
                row_update, condition, is_batchable, where_uhash = (
                    _normalize_update_row(update_dict)
                )
                if is_batchable:
                    # Group by deterministic column ordering so rows share one SQL.
                    update_columns = tuple(sorted(row_update.keys()))
                    if update_columns not in batch_groups:
                        batch_groups[update_columns] = []
                    # Keep WHERE identity separate so auto-inferred UHASH does
                    # not need to be written back into the row payload.
                    batch_groups[update_columns].append(dict(
                        row_update=row_update,
                        where_uhash=where_uhash
                    ))
                else:
                    # Non-batchable rows retain exact per-row condition semantics.
                    fallback_rows.append((row_update, condition))

            # Execute each batch group in chunks to avoid oversized transactions.
            for update_columns, grouped_rows in batch_groups.items():
                for start in range(0, len(grouped_rows), SET_ROWS_BATCH_SIZE):
                    # Slice a bounded chunk for one executemany operation.
                    chunk_rows = grouped_rows[start:start + SET_ROWS_BATCH_SIZE]
                    try:
                        # Fast path: one SQL statement shape for many row params.
                        _execute_batch_chunk(list(update_columns), chunk_rows)
                    except Exception:
                        # Fallback path: if chunk-level batch fails, retry each row
                        # independently so one bad row does not lose entire chunk.
                        for rowinfo in chunk_rows:
                            _execute_row_update(
                                rowinfo['row_update'],
                                f'{UHASH_COL}="{rowinfo["where_uhash"]}"'
                            )

            # Execute explicit-condition / non-batch rows individually.
            for row_update, condition in fallback_rows:
                _execute_row_update(row_update, condition)
        _retry_operation(_execute_set_rows, max_retries=5)

    def delete_rows(self, tablename: Optional[str] = None,
                    condition: Optional[str] = None) -> None:
        """
        Delete a row from the table

        :param tablename: A str which specifies which table within the database
                          to retrieve data from.  If there is only one table to
                          pick from, this may be left as None to use it
                          automatically
        :param condition: An SQL condition string to identify the rows to be
                          modified.  This may be set to None to apply the
                          modification to all rows.

        :return: None removes row(s) from table
        """
        # define the meta data
        # get the table name
        if tablename is None:
            tablename = self.tablename
        # get cached sqlalchemy.Table (metadata reflected once, then reused)
        sqltable = self._get_table(tablename)
        # ---------------------------------------------------------------------
        # set up a delete query
        delete_query = sqlalchemy.delete(sqltable)
        # ---------------------------------------------------------------------
        # add condition
        if condition is not None:
            delete_query = delete_query.where(sqlalchemy.text(condition))
        # ---------------------------------------------------------------------
        # execute the query with retry
        def _execute_delete() -> None:
            """Delete rows selected by the prepared SQL expression."""
            with self.engine.begin() as conn:
                conn.execute(delete_query)
        _retry_operation(_execute_delete, max_retries=5)

    def delete_table(self, tablename: str) -> None:
        """
        Deletes a table from the database, erasing all contained data
        permenantly!

        :param tablename: The name of the table to be deleted.
                          See Database.tables for a list of eligible tables.
        """
        func_name = __NAME__ + '.Database.delete_table()'
        # make sure table is a string
        if not isinstance(tablename, str):
            # log error: table 'name' must be a string
            ecode = '00-002-00039'
            emsg = drs_base.BETEXT[ecode]
            eargs = [self.url, tablename, func_name]
            # log base error
            raise drs_base.base_error(ecode, emsg, 'error', args=eargs,
                                      exceptionname='DatabaseError',
                                      exception=func_name)
        # ---------------------------------------------------------------------
        # check to see if table name exists in database and delete with retry
        def _delete_table() -> None:
            """Drop the table if present before invalidating cached metadata."""
            inspector = sqlalchemy.inspect(self.engine)
            # cannot delete if table does not exist
            if not inspector.has_table(tablename):
                return
            # get the table name
            _tablename = tablename if tablename is not None else self.tablename
            # get cached sqlalchemy.Table (metadata reflected once, then reused)
            sqltable = self._get_table(_tablename)
            # execute the query
            with self.engine.begin() as _:
                sqltable.drop(self.engine)
        _retry_operation(_delete_table, max_retries=5)
        # invalidate caches for the dropped table
        self.clear_metadata_cache(tablename)

    def rename_table(self, old_name: str, new_name: str) -> None:
        """
        Renames a table.

        :param old_name: The name of the table to be deleted. See
                         Database.tables for a list of eligible tables.
        :param new_name: The new name of the table. This must not be already
                         taken or an SQL keyword.
        """
        # ---------------------------------------------------------------------
        # define command
        # TODO: Question: Does this work with all SQL dialects?
        # noinspection SqlDialectInspection,SqlNoDataSourceInspection
        command = 'ALTER TABLE {} RENAME TO {}'.format(old_name, new_name)
        # ---------------------------------------------------------------------
        # execute the query with retry
        def _execute_rename() -> None:
            """Run the prepared table rename statement."""
            with self.engine.begin() as conn:
                conn.execute(sqlalchemy.text(command))
        _retry_operation(_execute_rename, max_retries=5)
        # invalidate cached metadata/Table/unique_cols for both names
        self.clear_metadata_cache(old_name)
        self.clear_metadata_cache(new_name)
        # ---------------------------------------------------------------------
        # if old_name is the current tablename then change it the new_name
        if old_name == self.tablename:
            self.tablename = new_name

    def colnames(self, columns: str,
                 tablename: Optional[str] = None) -> List[str]:
        """
        Get the column names from table (i.e. deal with * or columns separated
        by commas)

        :param columns: str, comma separate set of column names or *
        :param tablename: str, the name of the Table

        :return: list of strings, the column names
        """
        # define the meta data
        # get the table name
        if tablename is None:
            tablename = self.tablename
        # get cached sqlalchemy.Table (metadata reflected once, then reused)
        sqltable = self._get_table(tablename)
        # ---------------------------------------------------------------------
        # create a dictionary of the columns and values
        if columns == '*':
            # noinspection PyTypeChecker
            columns = [col.name for col in sqltable.columns]
        else:
            columns = columns.split(',')
        # ---------------------------------------------------------------------
        return columns

    def add_from_pandas(self, dataframe: pd.DataFrame,
                        tablename: Optional[str] = None,
                        if_exists: Literal["fail", "replace", "append"] = 'append',
                        index: bool = False) -> None:
        """
        Use pandas to add rows to database

        :param dataframe: pandas dataframe, the pandas dataframe to add to
                          the database
        :param tablename: A str which specifies which table within the database
                          to retrieve data from.  If there is only one table to
                          pick from, this may be left as None to use it
                          automatically.
        :param if_exists: how to behave if the table already exists in database
                          valid responses are 'fail', 'replace' or 'append'
                          * fail: Raise a ValueError.
                          * replace: Drop the table before inserting new values.
                          * append: Insert new values to the existing table.
        :param index: whether to include an index column in database

        :return:
        """
        # set function name
        func_name = __NAME__ + '.Database.add_from_pandas()'
        # deal with no table name
        if tablename is None:
            tablename = self.tablename
        # ---------------------------------------------------------------------
        # deal with empty unique column list
        # get a list of the unique columns
        unique_cols = self._unique_cols(tablename)
        # need to add uhash column
        if len(unique_cols) > 0:
            dataframe = _hash_df(dataframe, unique_cols)
        # ---------------------------------------------------------------------
        # try to add pandas dataframe to table with retry
        def _execute_add_from_pandas() -> None:
            """Write the dataframe with pandas using the selected policy."""
            with self.engine.begin() as conn:
                try:
                    dataframe.to_sql(tablename, conn, if_exists=if_exists,
                                     index=index)
                except Exception as e:
                    # log error: Pandas.to_sql
                    ecode = '00-002-00047'
                    emsg = drs_base.BETEXT[ecode]
                    eargs = [type(e), str(e), func_name, self.url, tablename,
                             func_name]
                    # log base error
                    raise drs_base.base_error(ecode, emsg, 'error', args=eargs,
                                              exceptionname='AperoDatabaseError',
                                              exception=AperoDatabaseError)
        _retry_operation(_execute_add_from_pandas, max_retries=5)

    def backup(self) -> None:
        """
        Backup the database to a csv file
        """
        # construct backup path
        if self.backup_path is None:
            return
        # get the full database
        full_dataframe = self.get(columns='*', return_pandas=True)
        # save as csv to backup path
        full_dataframe.to_csv(self.backup_path, index=False)

    def reload_from_backup(self) -> None:
        """
        Reload the database from a csv file
        """
        # construct backup path
        if self.backup_path is None:
            return
        # load csv using pandas
        full_dataframe = pd.read_csv(self.backup_path)
        # add to database
        self.add_from_pandas(full_dataframe, if_exists='replace')

    def duplicate(self, old_database: 'AperoDatabase') -> None:
        """
        Duplicate the database from another database

        :param old_database: Database, the old database to duplicate
        :return:
        """
        # TODO: Test this (from 0.7.289) - UNTESTED
        # remove the current new table
        self.delete_table(self.tablename)
        # define the meta data
        # get metadata for only the old table
        metadata = self._get_metadata(tablename=old_database.tablename)
        # create a new table like the original table
        old_table = sqlalchemy.Table(old_database.tablename, metadata,
                                     autoload=True)
        new_table = old_table.tometadata(metadata)
        new_table.metadata = metadata
        # create table
        metadata.create_all(self.engine)
        # copy data from old table to new table with retry
        def _execute_copy() -> None:
            """Copy all rows from the source table to the new table."""
            with self.engine.begin() as conn:
                conn.execute(new_table.insert().from_select('*', old_table.select()))
        _retry_operation(_execute_copy, max_retries=5)

    def replace_paths(self, oldpath: str, newpath: str,
                      colname: str) -> None:
        """Replace values beginning with ``oldpath`` in the selected column."""
        # TODO: Test this (from 0.7.289) - UNTESTED
        # define the meta data
        # get metadata for only this specific table
        metadata = self._get_metadata(tablename=self.tablename)
        # create a new table like the original table
        table = sqlalchemy.Table(self.tablename, metadata, autoload=True)
        # set up the update dictionary
        udict = dict()
        udict[colname] = (sqlalchemy.update(table.c[colname])
                          .corresponding_column.with_variant(newpath, type_=None))
        # create the update statement
        update_cmd = sqlalchemy.update(table).values(udict)
        # execute the update with retry
        def _execute_replace_paths() -> None:
            """Apply the prepared prefix-matching update."""
            with self.engine.begin() as conn:
                conn.execute(update_cmd.where(table.c[colname].like(f'{oldpath}%')))
        _retry_operation(_execute_replace_paths, max_retries=5)

    # -------------------------------------------------------------------------
    # Private Methods
    # -------------------------------------------------------------------------
    def _infer_table_(self, tablename: Optional[str] = None) -> str:
        """
        Infer the table from the database

        :param tablename: str, the name of the table

        :return: sqlalchemy.Table
        """
        # set function name
        func_name = '{0}.{1}.{2}()'.format(__NAME__, self.classname,
                                           '_infer_table_')
        # ---------------------------------------------------------------------
        # use an inspector to get a list of table names with retry
        def _get_table_names() -> List[str]:
            """Read table names for table inference."""
            inspector = sqlalchemy.inspect(self.engine)
            return inspector.get_table_names()
        table_names = _retry_operation(_get_table_names, max_retries=5)
        # ---------------------------------------------------------------------
        # if we have a tablename set the return this
        if self.tablename is not None:
            if self.tablename in table_names:
                return self.tablename
        # if the argument tablename is a string return this
        if isinstance(tablename, str):
            if tablename in table_names:
                return tablename
        # ---------------------------------------------------------------------
        if len(table_names) != 1:
            # log error: pick one -- table cannot be None
            ecode = '00-002-00041'
            emsg = drs_base.BETEXT[ecode]
            # get string list of tables
            strtables = ''
            for _table in table_names:
                strtables += '\n\t\t- ' + _table
            # add error args
            eargs = [self.url, strtables, func_name]
            # log base error
            raise drs_base.base_error(ecode, emsg, 'error', args=eargs,
                                      exceptionname='AperoDatabaseError',
                                      exception=AperoDatabaseError)
        return table_names[0]

    def _unique_cols(self, tablename: Optional[str] = None,
                     columns: Optional[List[sqlalchemy.Column]] = None
                     ) -> List[str]:
        """
        Get the unique columns from the table

        :return: list of strings
        """
        # ---------------------------------------------------------------------
        # deal with having columns
        if columns is not None:
            # find all unique columns
            unique_cols = []
            for _col in columns:
                if _col.unique:
                    # do not add uhash column to unique columns
                    if _col == UHASH_COL:
                        continue
                    unique_cols.append(_col.name)
            # return a list of unique columns
            return unique_cols
        # ---------------------------------------------------------------------
        # get tablename
        if tablename is None:
            tablename = self._infer_table_()
        # ---------------------------------------------------------------------
        # fast path - return cached list if available. The
        # get_unique_constraints call below runs a round-trip against
        # information_schema (MySQL) which is expensive when done on
        # every write.
        cached = self._unique_cols_cache.get(tablename)
        if cached is not None:
            return list(cached)
        # ---------------------------------------------------------------------
        # define an inspector and get unique constraints with retry
        def _get_unique_constraints() -> List[dict]:
            """Read the table's unique constraints from the database."""
            inspector = sqlalchemy.inspect(self.engine)
            return inspector.get_unique_constraints(tablename)
        unique_constraints = _retry_operation(_get_unique_constraints, max_retries=5)
        # find all unique columns
        unique_cols = set()
        for _entry in unique_constraints:
            for _col in _entry['column_names']:
                # do not have uhash column to unique columns
                if _col == UHASH_COL:
                    continue
                unique_cols.add(_col)
        # cache result (invalidated together with metadata cache)
        cached_list = list(unique_cols)
        self._unique_cols_cache[tablename] = cached_list
        # return a list of unique columns
        return list(cached_list)


class AperoDatabaseColumns:
    def __init__(self, name_prefix: Optional[str] = None) -> None:
        """
        SQL database columns definition

        """
        self.names = []
        self.datatypes = []

        self.name_prefix = name_prefix
        self.altnames = []
        self.comments = []

        self.columns: List[sqlalchemy.Column] = []
        self.indexes: List[sqlalchemy.Index] = []
        self.uniques: List[str] = []

    def __getstate__(self) -> dict:
        """
        For when we have to pickle the class
        :return:
        """
        # set state to __dict__
        state = dict(self.__dict__)
        # return dictionary state
        return state

    def __setstate__(self, state: dict) -> None:
        """
        For when we have to unpickle the class

        :param state: dictionary from pickle
        :return:
        """
        # update dict with state
        self.__dict__.update(state)

    def add(self, name: str, datatype: Any, is_unique: bool = False,
            is_index: bool = False,
            comment: Optional[str] = None) -> None:
        """
        Add a column to the database

        :param name: str, the name of the column
        :param datatype: str, the sql data type e.g. FLOAT, REAL, INT, CHAR,
                         VARCHAR, TEXT, BLOB
        :param is_unique: bool, if True this column is flagged as unique
        :param is_index: bool, if True this column is indexed
        :param comment: str (optional), if set this is the comment associated
                        with this column

        :return: None
        """
        self.names.append(name)
        self.comments.append(comment)
        if self.name_prefix is not None:
            self.altnames.append('{0}{1}'.format(self.name_prefix, name))
        # add sqlalchemy column
        self.columns.append(sqlalchemy.Column(name, datatype))
        # deal with being an index
        if is_index:
            self.indexes.append(sqlalchemy.Index(f'idx_{name}', name))
        # deal with being unique
        if is_unique:
            self.uniques.append(name)

    def __add__(self, other: 'AperoDatabaseColumns'
               ) -> 'AperoDatabaseColumns':
        """
        Add one Database Column list to another

        :param other: DatabaseColumns instance to be added to self

        :return: None
        """
        new = AperoDatabaseColumns(name_prefix=self.name_prefix)
        # add to names
        new.names = self.names + other.names
        new.datatypes = self.datatypes + other.datatypes

        new.comments = self.comments + other.comments
        new.altnames = self.altnames + other.altnames

        new.columns = self.columns + other.columns
        new.indexes = self.indexes + other.indexes

        # return the new
        return new

    def get_datatype(self, column: str) -> Any:
        """
        Get the datatype for a column

        :param column: str, the name of the column

        :return: Any, the datatype for the column
        """
        # do not bother if we don't have this column name
        if column not in self.names:
            return None
        # get index
        index = self.names.index(column)
        # get the sqlalchemy datatype
        stype = self.columns[index].type
        # test strings
        if isinstance(stype, (sqlalchemy.String, sqlalchemy.Text)):
            return str
        # test integers
        if isinstance(stype, sqlalchemy.Integer):
            return int
        # test floats
        if isinstance(stype, (sqlalchemy.Float, sqlalchemy.Double)):
            return float
        # test apero float
        if isinstance(stype, AperoFloat):
            return float
        # test boolean
        if isinstance(stype, sqlalchemy.Boolean):
            return bool
        # if we get here return None
        raise ValueError('Datatype not understood')


# =============================================================================
# Define base databases
# =============================================================================
class DatabaseManager:
    """
    Apero Database Manager class (basically abstract)
    """
    # define attribute types
    database: Union[AperoDatabase, None]

    def __init__(self, params: Any = None, pconst: Any = None) -> None:
        """
        Construct the Database Manager

        :param params: ParamDict, parameter dictionary of constants
        :param pconst: Psuedo constants class for instrument
        """
        # save class name
        self.classname = 'DatabaseManager'
        # set function
        # _ = display_func('__init__', __NAME__, self.classname)
        # save params for use throughout
        self.params = params
        self.pconst = pconst
        self.instrument = base.IPARAMS['OBS.INSTRUMENT']
        # set name
        self.name = 'DatabaseManager'
        self.kind = 'None'
        self.dbtype = None
        self.columns = None
        self.colnames = []
        # set parameters
        self.dbhost = None
        self.dbuser = None
        self.dbpath = None
        self.dbtable = None
        self.dbpass = None
        self.dbname = None
        self.dbport = None
        self.connect_args = dict()
        # sqlalchemy URL
        self.dburl = None
        # set unloaded database
        self.database = None

    def load_db(self, check: bool = False,
                dparams: Optional[dict] = None) -> None:
        """
        Load the database class and connect to SQL database

        :param check: if True will reload the database even if already defined
                      else if we Database.database is set this function does
                      nothing
        :param dparams: dict, the database yaml dictionary

        :return:
        """
        # set function
        # _ = display_func('load_db', __NAME__, self.classname)
        # if we already have database do nothing
        if (self.database is not None) and (not check):
            return
        # deal with no instrument
        if self.instrument == 'None':
            return
        # update the database parameters
        self.database_settings(self.kind, dparams)
        if str(self.dbtype).upper() == 'NULL':
            self.database = NullAperoDatabase(self.dbtable)
            if self.columns is not None:
                names = list(self.columns.names)
                if self.columns.uniques and UHASH_COL not in names:
                    names.append(UHASH_COL)
                _NULL_DATABASE_COLUMNS[self.dbtable] = names
            return
        # load database
        self.database = AperoDatabase(self.dburl, tablename=self.dbtable,
                                      connect_args=self.connect_args)
        if (sqlalchemy.engine.make_url(self.dburl).get_backend_name() ==
                'sqlite' and self.columns is not None and
                not self.database.has_table(self.dbtable)):
            self.database.add_table(self.dbtable, self.columns.columns,
                                    self.columns.indexes, self.columns.uniques)

    def __setstate__(self, state: dict) -> None:
        """Restore saved fields and reset the parameter-constant reference."""
        # update dict with state
        self.__dict__.update(state)
        # read attributes not in state
        self.pconst = None

    def __getstate__(self) -> dict:
        """
        For when we have to pickle the class
        :return:
        """
        # what to exclude from state
        exclude = ['pconst']
        # need a dictionary for pickle
        state = dict()
        for key, item in self.__dict__.items():
            if key not in exclude:
                state[key] = item
        # return dictionary state
        return state

    def __str__(self) -> str:
        """
        Return the string representation of the class
        :return:
        """
        # set function
        # _ = display_func('__str__', __NAME__, self.classname)
        # return string representation
        return '{0}[{1}]'.format(self.classname, self.dburl)

    def __repr__(self) -> str:
        """
        Return the string representation of the class
        :return:
        """
        # set function
        # _ = display_func('__repr__', __NAME__, self.classname)
        # return string representation
        return self.__str__()

    def database_settings(self, kind: Optional[str] = None,
                          dparams: Optional[dict] = None) -> None:
        """
        Load the initial database settings
        :param kind: str, the database kind (mysql or sqlite3)
        :param dparams: dict, the database yaml dictionary

        :return: None updates database settings
        """
        # deal with no instrument (i.e. no database)
        if self.instrument == 'None':
            return
        # load database yaml file
        if dparams is None:
            ddict = base.DPARAMS
        else:
            ddict = dict(dparams)
        # get correct sub-dictionary
        self.dbtype = ddict['TYPE']
        self.dbhost = ddict['HOST']
        self.dbuser = ddict['USER']
        self.dbpass = ddict['PASSWD']
        self.dbname = ddict['DATABASE']
        # ---------------------------------------------------------------------
        # deal with advanced connection parameters
        self.connect_args = dict()
        sqlite_types = ('sqlite', 'sqlite3', 'sqlite+pysqlite')
        if str(self.dbtype).lower() not in sqlite_types and 'USE_SSL' in ddict:
            self.connect_args['ssl_disabled'] = not ddict['USE_SSL']
        # ---------------------------------------------------------------------
        if 'PORT' in ddict:
            self.dbport = ddict['PORT']
        else:
            self.dbport = base.DEFAULT_DATABASE_PORT
        # kind must be one of the following
        if kind is not None:
            if kind.lower() not in DATABASE_NAMES:
                raise ValueError('kind=={0} invalid'.format(kind))
            # for yaml kind is uppercase
            ykind = kind.upper()
            # set table name
            dbname = ddict[ykind]['NAME']
            tablename = ddict[ykind]['TABLE']
            if dbname.endswith('_db'):
                self.dbtable = dbname
            else:
                self.dbtable = tablename
        # set url
        self.set_dburl()

    def set_dburl(self) -> None:
        """Build the connection URL from the configured database fields."""
        database_type = str(self.dbtype).lower()
        if database_type == 'null':
            self.dburl = None
            return
        if database_type in ('sqlite', 'sqlite3', 'sqlite+pysqlite'):
            self.dburl = sqlalchemy.engine.URL.create(
                drivername='sqlite', database=str(self.dbname))
            return
        self.dburl = (f'{self.dbtype}://{self.dbuser}:{self.dbpass}'
                      f'@{self.dbhost}:{self.dbport}/{self.dbname}')

    def check_columns(self, dictionary: dict) -> None:
        """
        Check the columns all exist in the database (based on pconst definition)

        :raises: drs_db.AperoDatabaseException, if a column is not found
        :param dictionary: dict, the dictionary to check (will be used as
                           index_dict or update_dict in drs_db)
        :return: None
        """
        # deal with no columns set
        if self.columns is None:
            return
        if len(self.colnames) == 0:
            return
        # look through all dictionary keys and compare to self.colnames
        for key in dictionary:
            if key not in self.colnames:
                emsg = 'Column "{0}" not in database columns for {1}'
                eargs = [key, self.classname]
                raise AperoDatabaseError(message=emsg.format(*eargs))


# =============================================================================
# Working functions
# =============================================================================
def get_table_kind(table_name: str, dparams: Dict[str, Any] = None) -> str:
    """Return the configured database kind for a table, or ``'unknown'``."""
    # load database yaml file
    if dparams is None:
        ddict = base.DPARAMS
    else:
        ddict = dict(dparams)
    # loop around kinds and find table that matches
    for kind, settings in ddict.items():
        if type(settings) is not dict or 'TABLE' not in settings:
            continue
        if settings['TABLE'] == table_name:
            return kind.lower()
    return 'unknown'


def _hash_col(insert_dict: UpdateDictReturn,
              unique_cols: List[str],
              return_string: bool = False
              ) -> Union[UpdateDictReturn, str, List[str]]:
    """
    Generate a hash from a list of unique columns

    :param insert_dict: the insert dictionary (or list of dictionaries)
    :param unique_cols: list of column names to construct the hash
    :param return_string: bool, if True return a string else returns the
                          updated insert_dict

    :return: either a str or list of strings (if return_string is True) or a
             an insert dict (dictionary or list of dictionaries)
    """
    # store the positions in values of unique columns
    hash_strings = []
    # -------------------------------------------------------------------------
    # deal with insert dict as dictionary (not a list)
    if isinstance(insert_dict, dict):
        is_dict = True
        insert_dict = [insert_dict]
    else:
        is_dict = False
    # -------------------------------------------------------------------------
    # loop around entries in insert_Dict
    for it in range(len(insert_dict)):
        # reset the values going into the hash
        hash_value = ''
        # store a list of columns (only use columns once)
        used_cols = []
        # get the columns and values from dict
        columns = list(insert_dict[it].keys())
        values = list(insert_dict[it].values())
        # loop around unique columns
        for unique_col in set(unique_cols):
            # they may be lists
            cols = unique_col.split(',')
            # loop around these
            for col in cols:
                # find the col in columns
                if col in columns:
                    # get the position in columns where the value is
                    pos = np.where(np.array(columns) == col)[0][0]
                    # generate the hash value
                    hash_value += str(values[pos])
                    # add column to used columns
                    used_cols.append(col)
        # generate hash from string combination of values
        hash_strings.append(drs_base.generate_hash(hash_value, 32))
    # -------------------------------------------------------------------------
    # if return string return hash
    if return_string:
        if is_dict:
            return hash_strings[0]
        else:
            return hash_strings
    # -------------------------------------------------------------------------
    # add to the values
    if is_dict:
        # we want to return a dictionary
        insert_dict = insert_dict[0]
        # add the hash column (or overwrite it if it exists)
        insert_dict[UHASH_COL] = hash_strings[0]
        # return the insert_dict as a dictionary
        return insert_dict
    else:
        # loop around insert dictionary
        for it in range(len(insert_dict)):
            # add the hash column to each insert dictionary
            insert_dict[it][UHASH_COL] = hash_strings[it]
        # return insert dictionary
        return insert_dict


def _hash_df(dataframe: pd.DataFrame, unique_cols: List[str]) -> pd.DataFrame:
    """
    Produce a hash for a data frame (if hash column not present)

    :param dataframe: pandas dataframe (to be added to the database)
    :param unique_cols: list of strings, the unique columns to add

    :return: the update dataframe (only if hash column was not found)
    """
    # check if hash column present
    if UHASH_COL in dataframe:
        return dataframe
    # get column names from pandas table
    columns = list(np.array(dataframe.columns).astype(str))
    # store hash strings
    hash_strings = []
    # loop around all rows
    for row in range(len(dataframe)):
        # get values for this row
        values = list(dataframe.iloc[row].values)
        # create the insert dictionary
        insert_dict = {col: val for col, val in zip(columns, values)}
        # generate hash string for this row
        hash_string = _hash_col(insert_dict, unique_cols,
                                return_string=True)
        # append to storage
        hash_strings.append(hash_string)
    # -------------------------------------------------------------------------
    # push column into dataframe
    dataframe[UHASH_COL] = hash_strings
    # -------------------------------------------------------------------------
    # return dataframe
    return dataframe


def deal_with_null(value: Any = None) -> Any:
    """
    Deal with null values in entry to database

    :param value: str, the value to check
    :return:
    """
    # deal with None directly
    if value is None:
        return 'None'
    # deal with other nulls
    if value in ['None', 'Null', '']:
        return 'None'
    # deal with strings that are way too long
    if isinstance(value, str):
        if len(value) > MAX_STR_SIZE:
            value = value[:MAX_STR_SIZE] + '...'
    # otherwise return value
    return value


def _process_rows(rows: List[tuple],
                  column_types: Optional[List[Any]] = None
                  ) -> List[List[Any]]:
    """
    Process rows returned from database:
    - Convert Decimal instances to float
    - Convert NULL values to np.nan for float columns

    :param rows: List of row tuples from database
    :param column_types: Optional list mapping column index to SQLAlchemy
                         column type. If provided, None values in float
                         columns are converted to np.nan.
    """
    processed_rows = []
    for row in rows:
        processed_row = []
        for i, value in enumerate(row):
            # Check if the value is a Decimal instance
            if isinstance(value, Decimal):
                processed_row.append(float(value))
            # Convert None to np.nan for float columns
            elif (value is None and column_types is not None and
                  i < len(column_types)):
                col_type = column_types[i]
                # Check if column is numeric (Float, Integer, Numeric, etc)
                if col_type is not None:
                    col_type_str = str(col_type)
                    if any(
                        t in col_type_str.upper()
                        for t in ['FLOAT', 'DOUBLE', 'REAL', 'DECIMAL',
                                  'NUMERIC']
                    ):
                        processed_row.append(np.nan)
                    else:
                        processed_row.append(value)
                else:
                    processed_row.append(value)
            else:
                processed_row.append(value)
        processed_rows.append(processed_row)
    return processed_rows


# =============================================================================
# Start of code
# =============================================================================
# Main code here
if __name__ == "__main__":
    # ----------------------------------------------------------------------

    _db_uri = 'mysql+pymysql://spirou:Covid19!@rali:3306/test'

    _database = AperoDatabase(_db_uri, verbose=DEBUG, tablename=None,
                              connect_args=dict())

    _database.add_database()

    _columns = [sqlalchemy.Column('name', sqlalchemy.String(128), unique=True),
                sqlalchemy.Column('age', sqlalchemy.Integer),
                sqlalchemy.Column('weight',
                                  sqlalchemy.Float(precision=32,
                                                   asdecimal=False))]
    _indexes = [sqlalchemy.Index('idx_users_name_age', 'name', 'age')]

    _database.delete_table('users')
    _database.delete_table('users2')
    _database.add_table('users', _columns, _indexes)

    _database.tablename = 'users'

    _database.add_row(insert_dict=[{'name': 'test1', 'age': 11},
                                   {'name': 'test2', 'age': 22},
                                   {'name': 'test3', 'age': 33}])

    _database.add_row(insert_dict={'name': 'test4', 'age': 44, 'weight': 10})

    _rows = _database.get(columns='name,age')

    # create a pandas dataframe
    _df = pd.DataFrame()
    # add id, name, age columns and add test values
    _df['name'] = ['test101', 'test102', 'test103', 'test104']
    _df['age'] = [110, 220, 330, 440]

    # test the add from pandas functionality
    _database.add_row(insert_dict=dict(name='test1', age=89))
    _database.add_row(insert_dict=dict(name='test5', age=5))

# =============================================================================
# End of code
# =============================================================================
