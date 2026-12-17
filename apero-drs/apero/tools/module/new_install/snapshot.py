#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Persist and revalidate raw-header review evidence."""

import json
import math
from typing import Any, List

from apero.tools.module.new_install import raw

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'apero.tools.module.new_install.snapshot'

# =============================================================================
# Define classes
# =============================================================================

# =============================================================================
# Define functions
# =============================================================================
def create_raw_snapshot(root: str, cards: List[str], max_files: int,
                        max_depth: int, max_header_bytes: int,
                        identity_cards: List[str] | None = None) -> dict:
    """Scan raw observations and return a revalidation-ready snapshot.

    The snapshot is deliberately descriptive. It does not infer DPRTYPE,
    fiber assignments or calibration requirements from filenames.

    :param root: Existing raw-data directory.
    :param cards: Primary FITS header cards to record.
    :param max_files: Maximum FITS candidates to inspect.
    :param max_depth: Maximum directory traversal depth.
    :param max_header_bytes: Maximum complete primary-header byte count.
    :param identity_cards: Selected cards that distinguish file types.
    :return: Strict JSON snapshot containing the scan and its arguments.
    """
    if type(cards) is not list or not cards:
        raise ValueError('At least one header card is required')
    if identity_cards is None:
        identity_cards = cards
    if type(identity_cards) is not list or not identity_cards:
        raise ValueError('At least one identity header card is required')
    if any(card not in cards for card in identity_cards):
        raise ValueError('Identity headers must be selected for reading')
    if len(set(identity_cards)) != len(identity_cards):
        raise ValueError('Duplicate identity header cards')
    observations = raw.scan_raw(root, cards, max_files, max_depth,
                                max_header_bytes)
    snapshot = dict(root=str(root), cards=list(cards),
                    identity_cards=list(identity_cards),
                    observations=observations)
    if not json.dumps(snapshot, allow_nan=False):
        raise ValueError('Raw snapshot is not serializable')
    return snapshot


def snapshot_matches(saved: dict, current: dict) -> bool:
    """Require identical reviewed observations for later workflow stages.

    :param saved: Persisted raw snapshot.
    :param current: A newly scanned snapshot with the same limits and cards.
    :return: True only when every raw observation remains identical.
    """
    if type(saved) is not dict or type(current) is not dict:
        return False
    if set(saved) != set(current):
        return False
    return saved == current


def revalidate(root: str, saved: dict, max_files: int,
               max_depth: int, max_header_bytes: int) -> dict:
    """Rescan and compare a persisted raw snapshot.

    :param root: Existing raw-data directory.
    :param saved: Previously persisted raw snapshot.
    :param max_files: Maximum FITS candidates from the original review.
    :param max_depth: Maximum directory traversal depth from the review.
    :param max_header_bytes: Maximum header size from the original review.
    :return: Mapping containing equal, saved and current observations.
    """
    if type(saved) is not dict:
        raise ValueError('Invalid saved raw snapshot')
    cards = saved.get('cards')
    if type(cards) is not list or not cards:
        raise ValueError('Saved snapshot has no reviewed cards')
    identity_cards = saved.get('identity_cards', cards)
    current = create_raw_snapshot(root, cards, max_files, max_depth,
                                  max_header_bytes, identity_cards)
    equal = snapshot_matches(saved, current)
    return dict(equal=equal, saved=saved, current=current)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
