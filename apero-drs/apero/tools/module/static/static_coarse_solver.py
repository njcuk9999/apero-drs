#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Static wavelength: a wavelength solution from one FP and one HC exposure,
cavity unknown.

The arithmetic
--------------
An FP peak of interference order m sits at lambda = D(lambda) / m, D being
the effective cavity (2 n d, slowly chromatic). Along one extracted order
the peaks are counted (k, static_coarse_features.FPComb) and every HC line
gets its fractional comb index kappa. With an integer M_o per order and a
sign s common to all orders,

    m(kappa) = M_o + s * kappa,        lambda = D / m.

So the FP fixes the whole shape of the dispersion of an order and only M_o
and D are left. The steps:

1. sign: the FP period in pixels grows toward the red end of an echelle
   order, so s is read from the FP alone.
2. links: where adjacent orders overlap, the same HC lines appear in both
   at the same m; their kappa differ by an exact integer, which gives
   M_{o+1} - M_o without any wavelength (after Brandt et al. 2020, AJ 160,
   25, who use duplicated features to fix the shape of the echelle
   solution).
3. probe: on a few orders, a 2D search over M (grid) and ln D (histogram
   of catalogue-implied values: for a trial M the cavity only shifts
   ln lambda). The search range in M comes from the cavity range given, or
   from the resolving power: m = R * FWHM_kappa, the HC line width counted
   in FP periods. Each probe gives a score profile over ln D; the cavity is
   the peak of their sum, since all orders share it.
4. narrow: every order is searched again with D near that peak; this pins
   its wavelengths (lambda_ref at the median kappa of its lines) but leaves
   M_o uncertain by a few units (the shape of one order is a weak lever on
   M).
5. assign: integers M_o from the smoothness of D(lambda) across orders,
   propagating outward from the best order: one unit of M moves D by
   lambda (~1e-4 relative), far more than the chromatic change between
   neighbouring orders. Links are checked against the result.
6. fit: all HC lines matched to the catalogue give D = m * lambda_cat; a
   polynomial D(lambda) gives every FP peak its wavelength and each order a
   polynomial lambda(x). The absolute m is degenerate with the linear term
   of D(lambda) (Bauer et al. 2015, A&A 581, A117): the integer offset kept
   is the one with the flattest D(lambda), which leaves the wavelengths
   unchanged.
7. continuity: by the grating equation, lambda(x, o) * p_o is smooth across
   orders at a fixed pixel (p_o the echelle order number), and so is the FP
   order m(x, o). Each order is predicted from its neighbours (to ~0.001 FP
   order, ~10 m/s on the test instruments): this corrects wrong integers,
   gives orders without HC lines their integer, and extends combs that
   cover only part of an order (water bands); grating_check then reports
   how far each order's wavelengths are from its neighbours'.

Only used by the static wavelength calibration (static_wavelength.py). The
solver takes plain arrays and settings (no parameter dictionary): messages
go through a log function as language codes, failures raise
CoarseSolverError, which the caller turns into an APERO error.

Ported from the coarsewave package (coarse_wavelength, E. Artigau).

Created on 2026-12-19

@author: artigau, cook
"""
import dataclasses
import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from aperocore import drs_lang
from aperocore import math as mp
from aperocore.base import physics

from apero.tools.module.static import static_coarse_features as features

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.static.static_coarse_solver.py'
# Get the text types
textentry = drs_lang.textentry
# speed of light (m/s)
C_MS = physics.speed_of_light_ms
# shorter names for the feature classes
FPComb = features.FPComb
HCLines = features.HCLines
robust_polyfit = features.robust_polyfit
# order statuses
STATUS_PENDING = 'pending'
STATUS_SOLVED = 'solved'
STATUS_FILLED = 'filled'
STATUS_FAILED = 'failed'
STATUS_EXCLUDED = 'excluded'
# the log function: (level, language code, arguments), level 'info' or
#    'warning'
LogFunc = Callable[[str, str, List[Any]], None]


# =============================================================================
# Define classes
# =============================================================================
class CoarseSolverError(Exception):
    """The solver cannot go on (language code and its arguments)."""

    def __init__(self, code: str, args: Optional[List[Any]] = None):
        """Store the language code and its arguments.

        :param code: Language code of the error message.
        :param args: Arguments of the message.
        """
        self.code = code
        self.targs = list(args or [])
        super().__init__(str(textentry(code, args=self.targs)))


@dataclasses.dataclass
class LineList:
    """Catalogue lines (vacuum wavelengths in nm, sorted).

    :param wave: Vacuum wavelength (nm), sorted.
    :param flux: Relative flux.
    :param ion: Species.
    """
    wave: np.ndarray
    flux: np.ndarray
    ion: np.ndarray

    @property
    def lnwave(self) -> np.ndarray:
        """Natural log of the wavelengths.

        :return: ln(wave).
        """
        return np.log(self.wave)

    def select(self, ions: Tuple[str, ...] = ('UI', 'UII'),
               wmin: Optional[float] = None, wmax: Optional[float] = None,
               min_flux: Optional[float] = None) -> 'LineList':
        """Lines of some species within a wavelength range.

        :param ions: Species kept.
        :param wmin: Shortest wavelength (nm, exclusive).
        :param wmax: Longest wavelength (nm, exclusive).
        :param min_flux: Faintest relative flux kept.
        :return: The selected lines.
        """
        keep = np.isin(self.ion, list(ions))
        if wmin is not None:
            keep &= self.wave > wmin
        if wmax is not None:
            keep &= self.wave < wmax
        if min_flux is not None:
            keep &= self.flux >= min_flux
        return LineList(self.wave[keep], self.flux[keep], self.ion[keep])

    def __len__(self) -> int:
        """Number of lines.

        :return: Line count.
        """
        return len(self.wave)

    @classmethod
    def from_arrays(cls, wave: np.ndarray, flux: np.ndarray,
                    ion: np.ndarray) -> 'LineList':
        """Line list sorted by wavelength (species stripped of blanks).

        :param wave: Vacuum wavelengths (nm).
        :param flux: Relative fluxes (NaN where unknown).
        :param ion: Species.
        :return: The sorted line list.
        """
        wave = np.array(wave, dtype=float)
        flux = np.array(flux, dtype=float)
        ion = np.char.strip(np.array(ion, dtype=str))
        order = np.argsort(wave)
        return cls(wave[order], flux[order], ion[order])


@dataclasses.dataclass
class Settings:
    """What the solver is told about the instrument and the user's fixes.

    :param wave_first: Approximate central wavelength of order 0 (nm).
    :param wave_last: Approximate central wavelength of the last order (nm).
    :param wave_tol: Fractional tolerance on those (per order).
    :param resolution: Approximate resolving power.
    :param cavity_mm: Prior range on D = 2nd (mm).
    :param ions: Catalogue species used.
    :param n_hc_search: Brightest HC lines used in the searches.
    :param n_hc_fit: HC lines per order used in the final fit.
    :param n_probes: Orders probed for the cavity.
    :param cavity_deg: Degree of D(lambda); 0: chosen from the data.
    :param wave_deg: Degree of lambda(x) per order.
    :param sign: +1/-1, 0: from the FP.
    :param min_z: Significance for an order's own solution.
    :param oversamp: Oversampling of the M grid.
    :param tol_scale: Matching tolerance in HC half-widths.
    :param narrow_window: +- relative window on D, first narrow pass.
    :param narrow_window2: +- relative window on D, second narrow pass.
    :param fill: Unsolved orders get an integer from the trend (filled).
    :param ref_deg: Other fibers: degree of their correction to the
                    reference cavity.
    :param excluded: Orders left out by the user.
    :param forced_m: User's M_o per order.
    :param cavity_override: User's choice of D (nm) for the narrow search.
    :param workers: Most processes for the cavity probes (0: CPUs - 1).
    """
    wave_first: float
    wave_last: float
    wave_tol: float = 0.05
    resolution: Optional[float] = None
    cavity_mm: Optional[Tuple[float, float]] = None
    ions: Tuple[str, ...] = ('UI', 'UII')
    n_hc_search: int = 60
    n_hc_fit: int = 400
    n_probes: int = 6
    cavity_deg: int = 0
    wave_deg: int = 5
    sign: int = 0
    min_z: float = 5.0
    oversamp: float = 1.5
    tol_scale: float = 1.0
    narrow_window: float = 2e-3
    narrow_window2: float = 4e-4
    fill: bool = True
    ref_deg: int = 3
    excluded: Tuple[int, ...] = ()
    forced_m: Dict[int, int] = dataclasses.field(default_factory=dict)
    cavity_override: Optional[float] = None
    workers: int = 0

    def lam_prior(self, order_num: int, norders: int) -> float:
        """Prior central wavelength of an order (linear in 1 / lambda).

        :param order_num: Order index.
        :param norders: Number of orders.
        :return: Central wavelength (nm).
        """
        if norders <= 1:
            return 0.5 * (self.wave_first + self.wave_last)
        inv = np.interp(order_num, [0, norders - 1],
                        [1 / self.wave_first, 1 / self.wave_last])
        return 1 / inv


@dataclasses.dataclass
class OrderState:
    """Everything known about one order.

    :param o: Order index.
    :param comb: FP comb of the order.
    :param hc: HC lines of the order (those within the comb).
    :param lam_prior: Prior central wavelength (nm).
    """
    o: int
    comb: FPComb
    hc: HCLines
    lam_prior: float
    # fractional FP index of the HC lines
    kappa: np.ndarray = dataclasses.field(
        default_factory=lambda: np.zeros(0))
    # HC FWHM in FP periods
    fwhm_k: float = np.nan
    # median kappa of the search lines
    kref: float = np.nan
    probe: Optional[dict] = None
    narrow: Optional[dict] = None
    pin: Optional[dict] = None
    # wavelength at kref, from the order's own HC lines
    lam_ref: float = np.nan
    # assigned: m = M + s * kappa
    M: Optional[int] = None
    # how M was found
    source: str = ''
    # D residual in units of lambda (rungs)
    rung: float = np.nan
    status: str = STATUS_PENDING
    note: str = ''
    # candidates for M disagreed
    disagree: bool = False
    # final products
    wave: Optional[np.ndarray] = None
    fp_wave: Optional[np.ndarray] = None
    hc_x: np.ndarray = dataclasses.field(default_factory=lambda: np.zeros(0))
    hc_cat: np.ndarray = dataclasses.field(
        default_factory=lambda: np.zeros(0))
    hc_res: np.ndarray = dataclasses.field(
        default_factory=lambda: np.zeros(0))
    hc_amp: np.ndarray = dataclasses.field(
        default_factory=lambda: np.zeros(0))
    rms: float = np.nan
    cheb: Optional[np.ndarray] = None
    # continuity with the neighbouring orders
    # every HC line, also those beyond the comb
    hc_all: Optional[HCLines] = None
    # comb (lo, hi) and kappa's new range
    extended: Optional[Tuple[float, float, float, float]] = None
    # neighbours' FP order minus this order's (FP orders)
    cont: float = np.nan
    # comb does not follow the neighbours
    cont_bad: bool = False
    # echelle order number (grating equation)
    p: int = 0
    # neighbours' wavelengths against this order's (m/s)
    nb_v: float = np.nan

    @property
    def usable(self) -> bool:
        """Whether the order has a comb and at least 5 HC lines.

        :return: True if usable.
        """
        return self.comb.ok and self.hc.n >= 5


# =============================================================================
# Define functions
# =============================================================================
def velocity(ratio: Any) -> np.ndarray:
    """Relativistic velocity (m/s) of a wavelength ratio.

    :param ratio: Wavelength ratio(s).
    :return: Velocity (m/s).
    """
    r2 = np.array(ratio, float) ** 2
    return C_MS * (r2 - 1) / (r2 + 1)


def print_log(level: str, code: str, args: List[Any]) -> None:
    """Default log function: print the message.

    :param level: 'info' or 'warning'.
    :param code: Language code.
    :param args: Message arguments.
    :return: None.
    """
    print('{0}: {1}'.format(level, textentry(code, args=args)))


def vote(kc: np.ndarray, sign: int, ms: np.ndarray, lo: np.ndarray,
         hi: np.ndarray, tau_k: float, lnlines: np.ndarray, chunk: int = 24,
         profile: Optional[dict] = None
         ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Best number of coincidences per trial M.

    For trial M the HC line i and catalogue line j agree when
    ln D = ln lambda_j + ln(M + s * kc_i); the votes are binned with a width
    of tau_k / M (the matching tolerance in ln lambda) between lo and hi
    (per-trial bounds on ln D).

    :param kc: Kappa of the HC lines (relative to kref).
    :param sign: s.
    :param ms: Trial M values.
    :param lo: Lower bound on ln D per trial.
    :param hi: Upper bound on ln D per trial.
    :param tau_k: Matching tolerance (FP periods).
    :param lnlines: ln of the catalogue wavelengths (sorted).
    :param chunk: Trials per vectorised block.
    :param profile: dict with g0, step and val: updated with the best
                    significance per global ln D bin.
    :return: (best count, its ln D, its significance) per trial.
    """
    ntrial = len(ms)
    best = np.zeros(ntrial)
    best_lnd = np.full(ntrial, np.nan)
    best_sig = np.zeros(ntrial)
    nlines = len(lnlines)
    if nlines == 0 or len(kc) == 0:
        return best, best_lnd, best_sig
    for start in range(0, ntrial, chunk):
        mvals = ms[start:start + chunk]
        nt = len(mvals)
        lo_t = lo[start:start + chunk]
        hi_t = hi[start:start + chunk]
        arg = mvals[:, None] + sign * kc[None, :]
        lnm = np.log(np.where(arg > 0, arg, np.nan))
        umax = np.nanmax(lnm, axis=1)
        umin = np.nanmin(lnm, axis=1)
        i0 = np.searchsorted(lnlines, lo_t - umax)
        i1 = np.searchsorted(lnlines, hi_t - umin)
        width = int(np.max(i1 - i0)) if nt else 0
        if width <= 0:
            continue
        idx = i0[:, None] + np.arange(width)[None, :]
        cvalid = idx < i1[:, None]
        idx = np.minimum(idx, nlines - 1)
        cat = lnlines[idx]
        beta = tau_k / mvals
        nbin = np.ceil((hi_t - lo_t) / beta).astype(np.int64) + 2
        nbmax = int(nbin.max()) + 1
        bins = np.floor((cat[:, None, :] + lnm[:, :, None]
                         - lo_t[:, None, None]) / beta[:, None, None])
        ok = (cvalid[:, None, :] & np.isfinite(bins) & (bins >= 0)
              & (bins < nbin[:, None, None] - 1))
        flat = (np.arange(nt)[:, None, None] * nbmax
                + np.where(ok, bins, 0).astype(np.int64))[ok]
        cnt = np.bincount(flat, minlength=nt * nbmax).reshape(nt, nbmax)
        cnt2 = cnt[:, :-1] + cnt[:, 1:]
        ibest = np.argmax(cnt2, axis=1)
        best[start:start + nt] = cnt2[np.arange(nt), ibest]
        best_lnd[start:start + nt] = lo_t + (ibest + 1) * beta
        # chance coincidences expected per (double) bin in this trial: the
        # tolerance in ln(lambda) is tau_k / M, so small M (short cavities)
        # collect more of them; the significance makes trials comparable
        lam_bg = 2.0 * ok.sum(axis=(1, 2)) / (nbin - 1)
        best_sig[start:start + nt] = ((best[start:start + nt] - lam_bg)
                                      / np.sqrt(lam_bg + 1.0))
        if profile is not None:
            g0, gstep, val = profile['g0'], profile['step'], profile['val']
            ngrid = len(val)
            centers = (lo_t[:, None]
                       + (np.arange(nbmax - 1)[None, :] + 1) * beta[:, None])
            gbin = np.floor((centers - g0) / gstep).astype(np.int64)
            gbin = np.clip(gbin, 0, ngrid - 1)
            gflat = (np.arange(nt)[:, None] * ngrid + gbin).ravel()
            starts = np.flatnonzero(np.r_[True, np.diff(gflat) != 0])
            sig2 = ((cnt2 - lam_bg[:, None])
                    / np.sqrt(lam_bg[:, None] + 1.0))
            vals = np.maximum.reduceat(sig2.ravel(), starts)
            np.maximum.at(val, gflat[starts] % ngrid, vals)
    return best, best_lnd, best_sig


def probe_job(args: tuple) -> tuple:
    """One probe's vote (top level so that a process pool can run it).

    :param args: (kc, s, Ms, lo, hi, tau, lnL, g0, gstep, ng).
    :return: (best, best ln D, significance, ln D profile).
    """
    kc, sign, ms, lo, hi, tau, lnlines, g0, gstep, ngrid = args
    prof = dict(g0=g0, step=gstep, val=np.full(ngrid, -np.inf))
    best, best_lnd, sig = vote(kc, sign, ms, lo, hi, tau, lnlines,
                               profile=prof)
    return best, best_lnd, sig, prof['val']


def zscore(values: np.ndarray, at: float) -> float:
    """Robust significance of one value among others.

    :param values: Values.
    :param at: Value tested.
    :return: (at - median) / (1.4826 MAD); NaN if fewer than 5 values.
    """
    vals = np.array(values, float)
    vals = vals[np.isfinite(vals)]
    if len(vals) < 5:
        return np.nan
    med = mp.median(vals)
    mad = 1.4826 * mp.median(np.abs(vals - med))
    if mad <= 0:
        mad = max(np.std(vals), 1.0)
    return (at - med) / mad


def _order_list(orders: List[int]) -> str:
    """Orders as text for the log.

    :param orders: Order indices.
    :return: Comma separated orders.
    """
    return ', '.join(str(order) for order in orders)


class Solver:
    """Holds one fiber's data and every intermediate result."""

    def __init__(self, fp: np.ndarray, hc: np.ndarray, settings: Settings,
                 lines: LineList, label: str = '',
                 log: Optional[LogFunc] = None):
        """Set up a solver for one fiber.

        :param fp: Extracted FP (orders x pixels).
        :param hc: Extracted HC (orders x pixels).
        :param settings: Solver settings.
        :param lines: Catalogue line list.
        :param label: Fiber name (for the log).
        :param log: Log function (level, code, args); prints if None.
        """
        self.fp = np.array(fp, float)
        self.hc = np.array(hc, float)
        self.settings = settings
        self.all_lines = lines
        self.label = label
        self.log = print_log if log is None else log
        self.norders, self.npix = self.fp.shape
        self.orders: List[OrderState] = []
        self.s = 0
        self.links: Dict[int, dict] = {}
        self.cavity_profile: Optional[dict] = None
        # cavity from the probes (nm)
        self.D0: float = np.nan
        # cavity from the narrow pass (nm)
        self.D1: float = np.nan
        # fiber whose cavity started this one, and that cavity (fit, scale)
        self.ref_label: str = ''
        self.ref_cav: Optional[Tuple[np.ndarray, Tuple[float, float]]] = None
        # continuity: FP order scatter between orders
        self.cont_noise: float = np.nan
        # the continuity check could run
        self.cont_ran: bool = False
        # fraction of orders agreeing on the sign
        self.sign_vote: float = 1.0
        self.sign_check: Optional[dict] = None
        # D(lambda), polyval in x = (lam - l0) / ls
        self.cav_fit: Optional[np.ndarray] = None
        self.cav_scale: Tuple[float, float] = (1.0, 1.0)
        self.cav_points: Optional[dict] = None
        self.offset_applied: int = 0
        self.cav_degree: int = 0
        self.cav_degree_scan: dict = {}
        self.summary: dict = {}
        self.timing: dict = {}
        # what the solver is doing
        self.stage: str = ''

    # -------------------------------------------------------------------------
    # small helpers
    # -------------------------------------------------------------------------
    def _log(self, level: str, code: str, *args: Any) -> None:
        """Log one message with the fiber label as first argument.

        :param level: 'info' or 'warning'.
        :param code: Language code.
        :param args: Further message arguments.
        :return: None.
        """
        self.log(level, code, [self.label] + list(args))

    def _lines(self, wmin: Optional[float] = None,
               wmax: Optional[float] = None) -> LineList:
        """Catalogue lines of the settings' species in a range.

        :param wmin: Shortest wavelength (nm).
        :param wmax: Longest wavelength (nm).
        :return: The lines.
        """
        return self.all_lines.select(self.settings.ions, wmin, wmax)

    def cavity(self, lam: Any) -> np.ndarray:
        """Cavity D(lambda) (nm) of the current fit.

        :param lam: Wavelengths (nm).
        :return: Cavity (nm).
        """
        l0, ls = self.cav_scale
        return np.polyval(self.cav_fit, (np.array(lam, float) - l0) / ls)

    def _tau(self, od: OrderState) -> float:
        """Matching tolerance of an order (FP periods).

        :param od: Order.
        :return: Half the HC FWHM in FP periods, times tol_scale.
        """
        return 0.5 * od.fwhm_k * self.settings.tol_scale

    # -------------------------------------------------------------------------
    # step 0: features
    # -------------------------------------------------------------------------
    def extract(self) -> None:
        """FP combs and HC lines of every order.

        :return: None.
        """
        t0 = time.time()
        st = self.settings
        self.orders = []
        for o in range(self.norders):
            comb = features.find_fp_peaks(self.fp[o])
            hc = features.find_hc_lines(self.hc[o], nmax=st.n_hc_fit)
            od = OrderState(o=o, comb=comb, hc=hc,
                            lam_prior=st.lam_prior(o, self.norders))
            if comb.ok and hc.n:
                # HC lines beyond the comb would get an extrapolated kappa
                # (water bands kill the FP over part of an order): kept
                # aside, used once the comb is extended from the neighbours
                per = float(mp.median(np.diff(comb.x) / np.diff(comb.k)))
                inside = ((hc.x >= comb.x.min() - per)
                          & (hc.x <= comb.x.max() + per))
                if not inside.all():
                    od.hc_all = hc
                    hc = dataclasses.replace(hc, x=hc.x[inside],
                                             amp=hc.amp[inside],
                                             fwhm=hc.fwhm[inside],
                                             snr=hc.snr[inside])
                    od.hc = hc
                od.kappa = comb.kappa(hc.x)
                fwhm_k = hc.fwhm * comb.dkdx(hc.x)
                if np.any(fwhm_k > 0):
                    od.fwhm_k = float(mp.nanmedian(fwhm_k[fwhm_k > 0]))
                else:
                    od.fwhm_k = np.nan
                nsearch = min(st.n_hc_search, hc.n)
                od.kref = float(mp.median(od.kappa[:nsearch]))
            if o in st.excluded:
                od.status = STATUS_EXCLUDED
            elif not od.usable:
                od.status = STATUS_FAILED
                if not comb.ok:
                    od.note = comb.note
                else:
                    # note: too few HC lines
                    od.note = str(textentry('40-518-01040'))
            self.orders.append(od)
        good = [od for od in self.orders if od.usable]
        # log: [{0}] features: {1}/{2} orders with an FP comb and HC lines
        self._log('info', '40-518-01011', len(good), self.norders)
        if good:
            nfp = float(mp.median(np.array([od.comb.n for od in good])))
            nhc = float(mp.median(np.array([od.hc.n for od in good])))
            fwk = float(mp.nanmedian(np.array([od.fwhm_k for od in good])))
            # log: [{0}] median per order: {1:.0f} FP peaks, {2:.0f} HC
            #      lines, HC FWHM {3:.3f} FP periods
            self._log('info', '40-518-01012', nfp, nhc, fwk)
        self.timing['extract'] = time.time() - t0

    # -------------------------------------------------------------------------
    # step 1: sign
    # -------------------------------------------------------------------------
    def find_sign(self) -> int:
        """Sign s from the FP period along the orders.

        :return: s.
        """
        if self.settings.sign in (1, -1):
            self.s = int(self.settings.sign)
            # log: [{0}] sign set by the user: s = {1:+d}
            self._log('info', '40-518-01013', self.s)
            return self.s
        votes = []
        for od in self.orders:
            if not od.comb.ok:
                continue
            xs = np.linspace(od.comb.x.min(), od.comb.x.max(), 50)
            per = 1 / od.comb.dkdx(xs)
            votes.append(np.sign(np.polyfit(xs, per, 1)[0]))
        votes = np.array(votes)
        up = int(np.sum(votes > 0))
        # period growing with x: wavelength grows with x, m decreases: s=-1
        self.s = -1 if up >= len(votes) / 2 else 1
        self.sign_vote = max(up, len(votes) - up) / max(1, len(votes))
        if self.s < 0:
            # log: [{0}] FP period grows with pixel in {1}/{2} orders:
            #      wavelength increases along x (s = {3:+d})
            self._log('info', '40-518-01014', up, len(votes), self.s)
        else:
            # log: [{0}] FP period grows with pixel in {1}/{2} orders:
            #      wavelength decreases along x (s = {3:+d})
            self._log('info', '40-518-01015', up, len(votes), self.s)
        return self.s

    # -------------------------------------------------------------------------
    # step 2: links
    # -------------------------------------------------------------------------
    def find_links(self) -> None:
        """Integer kappa offset between adjacent orders from shared HC lines.

        :return: None.
        """
        t0 = time.time()
        self.links = {}
        for o in range(self.norders - 1):
            oda, odb = self.orders[o], self.orders[o + 1]
            if not (oda.usable and odb.usable):
                continue
            tol = 0.25 * mp.nanmedian(np.array([oda.fwhm_k, odb.fwhm_k]))
            diff = oda.kappa[:, None] - odb.kappa[None, :]
            n_all = np.round(diff)
            ok = np.abs(diff - n_all) < tol
            if not ok.any():
                continue
            vals = n_all[ok].astype(int)
            lo = int(vals.min())
            counts = np.bincount(vals - lo)
            ibest = int(np.argmax(counts))
            nval, count = ibest + lo, int(counts[ibest])
            others = np.delete(counts, ibest)
            second = int(others.max()) if len(others) else 0
            # random coincidences per integer: pairs * 2 tol / (range of d)
            span = max(1.0, diff.max() - diff.min())
            expect = ok.size * 2 * tol / span
            sig = (count - expect) / np.sqrt(max(expect, 1.0))
            accepted = bool(count >= 4 and count >= 1.5 * second + 1
                            and sig > 5)
            self.links[o] = dict(n=nval, count=count, second=second,
                                 expect=expect, sig=sig, accepted=accepted)
        acc = [o for o, link in self.links.items() if link['accepted']]
        if acc:
            # log: [{0}] order overlaps: {1}/{2} adjacent pairs linked by
            #      shared HC lines
            self._log('info', '40-518-01016', len(acc), self.norders - 1)
        else:
            # warning: [{0}] order overlaps: {1}/{2} adjacent pairs linked
            #          by shared HC lines
            self._log('warning', '10-518-00101', len(acc),
                      self.norders - 1)
        self.timing['links'] = time.time() - t0

    # -------------------------------------------------------------------------
    # step 3: probes
    # -------------------------------------------------------------------------
    def _m_range(self, od: OrderState) -> Tuple[float, float]:
        """Range of M searched for one order.

        :param od: Order.
        :return: (lowest, highest) M.
        """
        st = self.settings
        lam_lo = od.lam_prior * (1 - st.wave_tol)
        lam_hi = od.lam_prior * (1 + st.wave_tol)
        if st.cavity_override is not None:
            dval = st.cavity_override
            return (dval * (1 - st.narrow_window) / lam_hi,
                    dval * (1 + st.narrow_window) / lam_lo)
        rng = []
        if st.cavity_mm is not None:
            rng.append((st.cavity_mm[0] * 1e6 / lam_hi,
                        st.cavity_mm[1] * 1e6 / lam_lo))
        if st.resolution:
            rng.append((0.5 * st.resolution * od.fwhm_k,
                        1.5 * st.resolution * od.fwhm_k))
        if not rng:
            # nothing known: any high-resolution spectrograph
            # (m = R * FWHM_kappa)
            rng.append((3e4 * od.fwhm_k, 2.5e5 * od.fwhm_k))
        lo = max(r[0] for r in rng)
        hi = min(r[1] for r in rng)
        # the two priors disagree: take their union
        if hi <= lo:
            lo = min(r[0] for r in rng)
            hi = max(r[1] for r in rng)
        span = np.ptp(od.kappa) if len(od.kappa) else 0
        return max(lo, 2 * span + 10), hi

    def _grid(self, od: OrderState, m_lo: float, m_hi: float,
              nsearch: int) -> np.ndarray:
        """Trial M (log spaced, one step moves the lines by a tolerance).

        :param od: Order.
        :param m_lo: Lowest M.
        :param m_hi: Highest M.
        :param nsearch: Number of search lines.
        :return: Trial M values.
        """
        span = max(np.ptp(od.kappa[:nsearch]), 1.0)
        step = 2 * self._tau(od) / span / self.settings.oversamp
        return np.exp(np.arange(np.log(m_lo), np.log(m_hi) + step, step))

    def _probe_args(self, od: OrderState, g0: float, gstep: float,
                    ngrid: int) -> tuple:
        """Arguments of probe_job for one order.

        :param od: Order.
        :param g0: Start of the global ln D grid.
        :param gstep: Step of the global ln D grid.
        :param ngrid: Size of the global ln D grid.
        :return: probe_job arguments.
        """
        st = self.settings
        nsearch = min(st.n_hc_search, od.hc.n)
        kc = od.kappa[:nsearch] - od.kref
        lam_lo = od.lam_prior * (1 - st.wave_tol)
        lam_hi = od.lam_prior * (1 + st.wave_tol)
        m_lo, m_hi = self._m_range(od)
        ms = self._grid(od, m_lo, m_hi, nsearch)
        lnlines = self._lines(lam_lo * 0.9, lam_hi * 1.1).lnwave
        return (kc, self.s, ms, np.log(ms * lam_lo), np.log(ms * lam_hi),
                self._tau(od), lnlines, g0, gstep, ngrid)

    def _probe_result(self, od: OrderState, ms: np.ndarray,
                      best: np.ndarray, best_lnd: np.ndarray,
                      sig: np.ndarray, val: np.ndarray) -> dict:
        """Store one probe's result on its order.

        :param od: Order.
        :param ms: Trial M values.
        :param best: Best count per trial.
        :param best_lnd: Its ln D per trial.
        :param sig: Its significance per trial.
        :param val: ln D profile.
        :return: The probe result.
        """
        ibest = int(np.argmax(sig))
        visited = np.isfinite(val)
        zprof = np.full(len(val), np.nan)
        if visited.sum() > 10:
            vals = val[visited]
            med = mp.median(vals)
            mad = 1.4826 * mp.median(np.abs(vals - med)) or 1.0
            zprof[visited] = (vals - med) / mad
        res = dict(Ms=ms, score=best, sig=sig, lnD=best_lnd,
                   M=float(ms[ibest]), D=float(np.exp(best_lnd[ibest])),
                   best=float(best[ibest]), z=zscore(sig, sig[ibest]),
                   profile=val, zprofile=zprof, ntrial=len(ms))
        od.probe = res
        return res

    def choose_probes(self) -> List[int]:
        """Orders probed: the best spread of lines in each group of orders.

        :return: Order indices.
        """
        st = self.settings
        good = [od for od in self.orders
                if od.usable and od.status != STATUS_EXCLUDED]
        if not good:
            return []
        nprobe = min(st.n_probes, len(good))
        groups = np.array_split(np.array([od.o for od in good]), nprobe)
        picks = []

        def leverage(od: OrderState) -> float:
            return (min(od.hc.n, st.n_hc_search)
                    * np.ptp(od.kappa[:st.n_hc_search]))

        for group in groups:
            if len(group) == 0:
                continue
            cand = [self.orders[o] for o in group]
            picks.append(max(cand, key=leverage).o)
        return picks

    def _workers(self, njobs: int) -> int:
        """Processes for the probes.

        :param njobs: Number of jobs.
        :return: Number of processes.
        """
        limit = self.settings.workers
        if limit <= 0:
            limit = max(1, (os.cpu_count() or 2) - 1)
        return int(min(njobs, limit))

    def find_cavity(self, probes: Optional[List[int]] = None,
                    check_sign: bool = False) -> float:
        """Probe orders, sum their ln D profiles, keep the peak.

        :param probes: Orders probed (chosen if None).
        :param check_sign: Also probe the best order with the other sign.
        :return: D0 (nm).
        """
        t0 = time.time()
        st = self.settings
        if st.cavity_override is not None:
            self.D0 = float(st.cavity_override)
            # log: [{0}] cavity set by the user: D = {1:.5f} mm
            self._log('info', '40-518-01017', self.D0 / 1e6)
            return self.D0
        if probes is None:
            probes = self.choose_probes()
        if not probes:
            # error: [{0}] no order usable for the cavity search
            raise CoarseSolverError('09-518-00101', [self.label])
        # global ln D grid: bins of 2e-4
        rngs = []
        for o in probes:
            od = self.orders[o]
            m_lo, m_hi = self._m_range(od)
            rngs.append((np.log(m_lo * od.lam_prior * (1 - st.wave_tol)),
                         np.log(m_hi * od.lam_prior * (1 + st.wave_tol))))
        g0 = min(r[0] for r in rngs) - 1e-3
        g1 = max(r[1] for r in rngs) + 1e-3
        gstep = 2e-4
        ngrid = int((g1 - g0) / gstep) + 1
        total = np.zeros(ngrid)
        per = {}
        jobs = {o: self._probe_args(self.orders[o], g0, gstep, ngrid)
                for o in probes}
        # one more probe with the other sign, run alongside: the FP period
        # gives the sign for echelles, this catches a format where it lies
        flip_key = None
        if check_sign:
            o_chk = max(probes, key=lambda o: self.orders[o].hc.n)
            args = list(jobs[o_chk])
            args[1] = -self.s
            flip_key = ('flip', o_chk)
            jobs[flip_key] = tuple(args)
        keys = list(jobs)
        results = {}
        nwork = self._workers(len(keys))
        t1 = time.time()
        if nwork > 1:
            try:
                ctx = multiprocessing.get_context('spawn')
                with ProcessPoolExecutor(max_workers=nwork,
                                         mp_context=ctx) as pool:
                    futs = {pool.submit(probe_job, jobs[key]): key
                            for key in keys}
                    for fut in as_completed(futs):
                        results[futs[fut]] = fut.result()
            except Exception as exc:
                # warning: [{0}] parallel probes failed ({1}); running them
                #          in turn
                self._log('warning', '10-518-00102', str(exc))
                results = {}
        for key in keys:
            if key not in results:
                results[key] = probe_job(jobs[key])
        self.sign_check = None
        if flip_key is not None:
            o_chk = flip_key[1]
            sig_same = np.max(results[o_chk][2])
            sig_flip = np.max(results[flip_key][2])
            self.sign_check = dict(order=o_chk, same=float(sig_same),
                                   flip=float(sig_flip))
        for o in probes:
            od = self.orders[o]
            best, best_lnd, sig, val = results[o]
            res = self._probe_result(od, jobs[o][2], best, best_lnd, sig, val)
            zprof = np.nan_to_num(res['zprofile'], nan=0.0)
            # a wide bin: the cavity of one order is uncertain by the few
            # units of M its shape cannot fix
            zprof = np.maximum.reduce([np.roll(zprof, k)
                                       for k in range(-3, 4)])
            total += zprof
            per[o] = zprof
            # log: [{0}] probe order {1}: {2} trial M, best {3:.0f}
            #      coincidences (z = {4:.1f}) at D = {5:.4f} mm
            self._log('info', '40-518-01018', o, res['ntrial'], res['best'],
                      res['z'], res['D'] / 1e6)
        # log: [{0}] {1} probes in {2:.1f} s ({3} processes)
        self._log('info', '40-518-01019', len(probes), time.time() - t1,
                  nwork)
        lnd = g0 + (np.arange(ngrid) + 0.5) * gstep
        ipk = int(np.argmax(total))
        self.D0 = float(np.exp(lnd[ipk]))
        # second peak, away from the first
        away = np.abs(lnd - lnd[ipk]) > 3e-3
        second = float(np.max(total[away])) if away.any() else np.nan
        noise = 1.4826 * mp.median(np.abs(total - mp.median(total))) or 1.0
        self.cavity_profile = dict(lnD=lnd, total=total, per=per,
                                   probes=list(probes), peak=self.D0,
                                   second=second, noise=float(noise))
        # log: [{0}] cavity from {1} probes: D = {2:.4f} mm (summed z
        #      {3:.0f}, next peak {4:.0f}, noise {5:.1f})
        self._log('info', '40-518-01020', len(probes), self.D0 / 1e6,
                  total[ipk], second, noise)
        if np.isfinite(second) and total[ipk] < 1.5 * second:
            # warning: [{0}] the cavity peak is not clearly above the next
            #          one; check the cavity search plot
            self._log('warning', '10-518-00103')
        self.timing['cavity'] = time.time() - t0
        return self.D0

    # -------------------------------------------------------------------------
    # step 4: narrow search on every order
    # -------------------------------------------------------------------------
    def narrow_order(self, od: OrderState, dval: float,
                     window: Optional[float] = None) -> Optional[dict]:
        """Search one order with D within a window around dval.

        :param od: Order.
        :param dval: Cavity (nm).
        :param window: Relative window (narrow_window if None).
        :return: The search result (None if the order is not usable).
        """
        st = self.settings
        if not od.usable:
            return None
        nsearch = min(st.n_hc_search, od.hc.n)
        kc = od.kappa[:nsearch] - od.kref
        window = st.narrow_window if window is None else window
        lam_lo = od.lam_prior * (1 - st.wave_tol)
        lam_hi = od.lam_prior * (1 + st.wave_tol)
        m_lo = dval * (1 - window) / lam_hi
        m_hi = dval * (1 + window) / lam_lo
        ms = self._grid(od, m_lo, m_hi, nsearch)
        lnlines = self._lines(lam_lo * 0.95, lam_hi * 1.05).lnwave
        lo = np.full(len(ms), np.log(dval * (1 - window)))
        hi = np.full(len(ms), np.log(dval * (1 + window)))
        best, best_lnd, _ = vote(kc, self.s, ms, lo, hi, self._tau(od),
                                 lnlines)
        ibest = int(np.argmax(best))
        zval = zscore(best, best[ibest])
        res = dict(Ms=ms, score=best, lnD=best_lnd, M=float(ms[ibest]),
                   D=float(np.exp(best_lnd[ibest])),
                   best=float(best[ibest]), z=zval)
        od.narrow = res
        od.lam_ref = res['D'] / res['M']
        return res

    def narrow_all(self) -> None:
        """Two passes: every order near the probes' cavity, then the cavity
        is the median of the well pinned orders and the window shrinks. One
        order's shape only weakly fixes M, so within a wide window it may
        slide along its M-D ridge; a tight window keeps every order (and the
        seed) on the cavity all orders agree on.

        :return: None.
        """
        t0 = time.time()
        st = self.settings
        live = [od for od in self.orders
                if od.status not in (STATUS_EXCLUDED, STATUS_FAILED)
                and od.usable]
        for od in live:
            self.narrow_order(od, self.D0, st.narrow_window)
        good = [od for od in live if od.narrow['z'] >= st.min_z]
        if len(good) >= 3:
            dvals = np.array([od.narrow['D'] for od in good])
            d1 = float(mp.median(dvals))
            spread = 1.4826 * mp.median(np.abs(dvals / d1 - 1))
            # log: [{0}] narrow pass 1: {1} orders pinned, cavity {2:.5f} mm
            #      (order to order spread {3:.1e})
            self._log('info', '40-518-01021', len(good), d1 / 1e6, spread)
            self.D1 = d1
            for od in live:
                self.narrow_order(od, d1, st.narrow_window2)
        else:
            self.D1 = self.D0
        n_ok = sum(od.narrow is not None and od.narrow['z'] >= st.min_z
                   for od in live)
        # log: [{0}] narrow search: {1} orders pinned on their own
        #      (z >= {2:.0f})
        self._log('info', '40-518-01022', n_ok, st.min_z)
        self.timing['narrow'] = time.time() - t0

    # -------------------------------------------------------------------------
    # matching and per-order refinement
    # -------------------------------------------------------------------------
    def match(self, od: OrderState, mval: int, dfunc: Callable,
              nlines: Optional[int] = None, tol_scale: float = 1.0
              ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """HC lines of an order matched to the catalogue for integer M.

        :param od: Order.
        :param mval: Integer M.
        :param dfunc: Cavity function D(lambda).
        :param nlines: Brightest lines used (all if None).
        :param tol_scale: Tolerance in units of the order's tolerance.
        :return: (indices of matched lines, catalogue wavelengths, relative
                 residuals in ln lambda).
        """
        nuse = od.hc.n if nlines is None else min(nlines, od.hc.n)
        mvals = mval + self.s * od.kappa[:nuse]
        lam = np.full(nuse, np.nan)
        good = mvals > 0
        if np.isfinite(od.lam_ref):
            lam_start = od.lam_ref
        else:
            lam_start = od.lam_prior
        lam[good] = dfunc(np.full(good.sum(), lam_start)) / mvals[good]
        for _ in range(3):
            lam[good] = dfunc(lam[good]) / mvals[good]
        cat = self._lines(np.nanmin(lam) * 0.999, np.nanmax(lam) * 1.001)
        if len(cat) == 0:
            return np.zeros(0, int), np.zeros(0), np.zeros(0)
        jpos = np.clip(np.searchsorted(cat.wave, lam), 1, len(cat) - 1)
        left, right = cat.wave[jpos - 1], cat.wave[jpos]
        near = np.where(np.abs(left - lam) < np.abs(right - lam), left, right)
        dln = np.log(lam / near)
        tol = tol_scale * self._tau(od) / np.where(good, mvals, np.nan)
        ok = np.isfinite(dln) & (np.abs(dln) < tol)
        idx = np.where(ok)[0]
        return idx, near[idx], dln[idx]

    def score_m(self, od: OrderState, mval: int, dfunc: Callable,
                nlines: Optional[int] = None) -> int:
        """Number of lines matched for integer M.

        :param od: Order.
        :param mval: Integer M.
        :param dfunc: Cavity function.
        :param nlines: Brightest lines used (all if None).
        :return: Number of matches.
        """
        idx, _, _ = self.match(od, mval, dfunc, nlines)
        return len(idx)

    def refine_D(self, od: OrderState, mval: int, dval: float
                 ) -> Tuple[float, int]:
        """Best constant D for an order with M fixed (robust mean).

        :param od: Order.
        :param mval: Integer M.
        :param dval: Starting cavity (nm).
        :return: (cavity, number of lines matched).
        """
        nuse = min(self.settings.n_hc_search * 2, od.hc.n)
        idx = np.zeros(0, int)
        for tol in (3.0, 2.0, 1.0, 1.0):
            idx, cat, _ = self.match(od, mval,
                                     lambda lam: np.full_like(lam, dval),
                                     nuse, tol)
            if len(idx) < 3:
                return dval, len(idx)
            mvals = mval + self.s * od.kappa[idx]
            dval = float(mp.median(mvals * cat))
        return dval, len(idx)

    def integer_M(self, od: OrderState, m_grid: float, dval: float
                  ) -> Tuple[int, float]:
        """Integer M (FP order of the comb's first peak) from a search's M
        at kref, with D rescaled so that the wavelengths stay where they
        were.

        :param od: Order.
        :param m_grid: M of the search (at kref).
        :param dval: Cavity of the search (nm).
        :return: (integer M, cavity).
        """
        mval = int(round(m_grid - self.s * od.kref))
        return mval, dval * (mval + self.s * od.kref) / m_grid

    # -------------------------------------------------------------------------
    # step 5: integer assignment
    # -------------------------------------------------------------------------
    @staticmethod
    def _dmodel(pts: List[Tuple[float, float]], deg_max: int = 2
                ) -> Callable:
        """D(lambda) through the solved orders, as a function.

        :param pts: (lambda, D) of the solved orders.
        :param deg_max: Highest polynomial degree.
        :return: Cavity function.
        """
        xvals = np.array([pt[0] for pt in pts])
        yvals = np.array([pt[1] for pt in pts])
        if len(xvals) == 1:
            return lambda lam: np.full_like(np.array(lam, float), yvals[0])
        deg = int(min(deg_max, len(xvals) - 1))
        l0 = float(np.mean(xvals))
        ls = float(max(np.ptp(xvals), 1.0))
        if len(xvals) >= 5:
            fit, _ = robust_polyfit((xvals - l0) / ls, yvals, deg, nsig=5)
        else:
            fit = np.polyfit((xvals - l0) / ls, yvals, deg)
        return lambda lam: np.polyval(fit, (np.array(lam, float) - l0) / ls)

    def pin_order(self, od: OrderState, dfunc: Callable,
                  half_rungs: float = 0.6, wave_tol: Optional[float] = None,
                  around: Optional[int] = None, span: int = 40
                  ) -> Optional[dict]:
        """Integer M over the whole prior wavelength range, cavity known.

        For each integer M the cavity may only move by half_rungs FP orders
        from dfunc: one integer step moves the order by a whole FP period,
        so the background of the search stays low and its peak is the
        order's integer directly.

        :param od: Order.
        :param dfunc: Cavity function.
        :param half_rungs: Freedom of the cavity (FP orders).
        :param wave_tol: Fractional wavelength tolerance (settings if None).
        :param around: Search only around this M.
        :param span: Half width of the search around 'around'.
        :return: The pin result (None if the order is not usable).
        """
        st = self.settings
        if not od.usable:
            return None
        wtol = st.wave_tol if wave_tol is None else wave_tol
        nsearch = min(2 * st.n_hc_search, od.hc.n)
        kc = od.kappa[:nsearch] - od.kref
        lam_lo = od.lam_prior * (1 - wtol)
        lam_hi = od.lam_prior * (1 + wtol)
        dcen = float(dfunc(od.lam_prior))
        i0 = int(np.floor(dcen / lam_hi - self.s * od.kref))
        i1 = int(np.ceil(dcen / lam_lo - self.s * od.kref))
        if around is not None:
            i0, i1 = around - span, around + span
        mint = np.arange(i0, i1 + 1)
        mref = (mint + self.s * od.kref).astype(float)
        lam_t = dcen / mref
        for _ in range(2):
            lam_t = dfunc(lam_t) / mref
        lndt = np.log(dfunc(lam_t))
        lo = lndt - half_rungs / mref
        hi = lndt + half_rungs / mref
        lnlines = self._lines(lam_lo * 0.97, lam_hi * 1.03).lnwave
        best, best_lnd, _ = vote(kc, self.s, mref, lo, hi, self._tau(od),
                                 lnlines)
        ibest = int(np.argmax(best))
        far = np.abs(mint - mint[ibest]) > 1
        second = float(best[far].max()) if far.any() else 0.0
        res = dict(Ms=mint, score=best, lnD=best_lnd, M=int(mint[ibest]),
                   D=float(np.exp(best_lnd[ibest])), best=float(best[ibest]),
                   second=second, z=zscore(best, best[ibest]))
        od.pin = res
        return res

    def choose_M(self, od: OrderState, dfunc: Callable,
                 solved: List[OrderState]
                 ) -> Tuple[Optional[int], float, str, str]:
        """See _choose_M; near the trend first, over the whole range if that
        fails.

        :param od: Order.
        :param dfunc: Cavity function.
        :param solved: Orders already solved.
        :return: (M, D, source, note).
        """
        mtrend = self._trend_M(od, solved)
        if mtrend is not None:
            res = self._choose_M(od, dfunc, solved, around=mtrend)
            if res[0] is not None:
                return res
        return self._choose_M(od, dfunc, solved)

    def _choose_M(self, od: OrderState, dfunc: Callable,
                  solved: List[OrderState], around: Optional[int] = None
                  ) -> Tuple[Optional[int], float, str, str]:
        """The integer of an order, cavity known (dfunc).

        Every candidate (the best of the full-range pin, the integer
        predicted by the trend of the solved orders +-2, links, the order's
        own narrow search) is scored by the pin: lines matched with the
        cavity tied to the curve within half an FP order. A wrong integer
        moves the whole order by one FP period, so the right one is a spike
        over its neighbours.

        :param od: Order.
        :param dfunc: Cavity function.
        :param solved: Orders already solved.
        :param around: Pin only around this M.
        :return: (M, D, source, note); M is None when no integer is clear.
        """
        st = self.settings
        od.disagree = False
        pin = self.pin_order(od, dfunc, around=around)
        if pin is None:
            # note: no pin
            return None, np.nan, '', str(textentry('40-518-01041'))
        score = dict(zip(pin['Ms'].tolist(), pin['score'].tolist()))
        lnd = dict(zip(pin['Ms'].tolist(), pin['lnD'].tolist()))
        cands = {}
        if od.o in st.forced_m:
            mval = int(st.forced_m[od.o])
            dstart = float(np.exp(lnd.get(mval,
                                          np.log(dfunc(od.lam_prior)))))
            dval, _ = self.refine_D(od, mval, dstart)
            return mval, dval, 'manual', ''
        if self._pin_ok(pin):
            cands['pin'] = pin['M']
        mtrend = self._trend_M(od, solved)
        if mtrend is not None:
            cands['trend'] = mtrend
        if od.narrow is not None and od.narrow['z'] >= st.min_z:
            lam_ref = od.narrow['D'] / od.narrow['M']
            cands['cavity'] = int(round(float(dfunc(lam_ref)) / lam_ref
                                        - self.s * od.kref))
        sol_o = {q.o: q for q in solved}
        for nb in (od.o - 1, od.o + 1):
            if nb in sol_o and sol_o[nb].M is not None:
                link = self.links.get(min(od.o, nb))
                if link and link['accepted']:
                    nval = link['n'] if nb < od.o else -link['n']
                    cands['link'] = sol_o[nb].M + self.s * nval
        if not cands:
            # note: no candidate
            return None, np.nan, '', str(textentry('40-518-01042'))

        def spike(mval: int) -> Tuple[float, float]:
            """score at M over the best of its +-2 neighbours"""
            nbrs = [score.get(mval + k, 0.0) for k in (-2, -1, 1, 2)]
            return score.get(mval, 0.0), max(nbrs)

        best_m, best_src, best_val = None, '', -1
        for src, mval in cands.items():
            sc, _ = spike(mval)
            if sc > best_val:
                best_m, best_src, best_val = mval, src, sc
        # around a trend or link prediction, the spike may sit one or two
        # away
        for src in ('trend', 'link', 'cavity'):
            if src in cands:
                for k in (-2, -1, 1, 2):
                    mval = cands[src] + k
                    sc, _ = spike(mval)
                    if sc > best_val:
                        best_m, best_val = mval, sc
                        best_src = '{0}{1:+d}'.format(src, k)
        sc, nbv = spike(best_m)
        ok_pin = best_m == pin['M'] and self._pin_ok(pin)
        z_m = zscore(pin['score'], sc)
        ok_spike = sc >= 5 and (sc >= 2.0 * nbv
                                or (z_m >= st.min_z and sc >= nbv + 4))
        if not (ok_pin or ok_spike):
            # note: no clear integer: best {0} ({1:.0f} lines, neighbours
            #       {2:.0f}, pin z {3:.1f})
            note = textentry('40-518-01043', args=[best_m, sc, nbv, pin['z']])
            return None, np.nan, '', str(note)
        srcs = [k for k, v in cands.items() if v == best_m] or [best_src]
        note = ''
        strong = {k: v for k, v in cands.items()
                  if k in ('pin', 'link', 'cavity')}
        if len(set(strong.values()) | {best_m}) > 1:
            od.disagree = True
            text = ', '.join('{0} {1} ({2:.0f})'.format(k, v, score.get(v, 0))
                             for k, v in cands.items())
            # note: candidates: {0}
            note = str(textentry('40-518-01044', args=[text]))
        dval, _ = self.refine_D(od, best_m, float(np.exp(lnd[best_m])))
        return int(best_m), dval, '+'.join(srcs), note

    def _pin_ok(self, pin: Optional[dict]) -> bool:
        """Whether a pin is clear on its own.

        :param pin: Pin result.
        :return: True if significant and well above the next integer.
        """
        return (pin is not None and pin['z'] >= self.settings.min_z
                and pin['best'] >= 5 and pin['best'] >= 1.3 * pin['second'])

    def m_centre(self, od: OrderState) -> float:
        """FP order at the centre pixel of an order (needs od.M).

        :param od: Order.
        :return: FP order.
        """
        return od.M + self.s * float(od.comb.kappa(0.5 * (self.npix - 1)))

    def _trend_M(self, od: OrderState, solved: List[OrderState]
                 ) -> Optional[int]:
        """Integer M predicted from the FP order at one pixel of the
        nearest solved orders (smooth across orders: about D / lambda).

        :param od: Order.
        :param solved: Orders already solved.
        :return: Predicted M (None with fewer than 3 solved orders).
        """
        if len(solved) < 3 or not od.comb.ok:
            return None
        # a pixel inside this order's own comb: its kappa is not
        # extrapolated
        x_ref = float(mp.median(od.comb.x))
        cover = [q for q in solved
                 if q.comb.ok and q.comb.x.min() < x_ref < q.comb.x.max()]
        if len(cover) < 3:
            cover = solved
        near = sorted(cover, key=lambda q: abs(q.o - od.o))[:8]
        onum = np.array([q.o for q in near], float)
        mx = np.array([q.M + self.s * float(q.comb.kappa(x_ref))
                       for q in near])
        deg = 2 if len(near) >= 5 else 1
        pred = np.polyval(np.polyfit(onum, mx, deg), od.o)
        return int(round(pred - self.s * float(od.comb.kappa(x_ref))))

    def assign(self) -> None:
        """Integer M per order, outward from the best order.

        :return: None.
        """
        t0 = time.time()
        st = self.settings
        cand = [od for od in self.orders if od.narrow is not None
                and od.status not in (STATUS_EXCLUDED, STATUS_FAILED)]
        if not cand:
            # error: [{0}] no order could be pinned
            raise CoarseSolverError('09-518-00102', [self.label])
        for od in self.orders:
            if od.status != STATUS_EXCLUDED and od.usable:
                od.M, od.status, od.source, od.note = (None, STATUS_PENDING,
                                                       '', '')
                od.disagree = False
            elif od.status == STATUS_FILLED:
                od.M, od.status = None, STATUS_FAILED
        # the seed: well pinned, with lines spread along the order (its
        # shape is then the strongest lever on M)
        spread = {od.o: float(np.std(od.kappa[:st.n_hc_search]))
                  for od in cand}
        ref = mp.median(np.array(list(spread.values()))) or 1.0
        strong = [od for od in cand if od.narrow['z'] >= st.min_z] or cand
        seed = max(strong, key=lambda od: (od.narrow['z']
                                           * min(1.5, spread[od.o] / ref)))
        if seed.narrow['z'] < st.min_z:
            # warning: [{0}] best order {1} has z = {2:.1f} only; the
            #          solution may be wrong
            self._log('warning', '10-518-00104', seed.o, seed.narrow['z'])
        mseed, dstart = self.integer_M(seed, seed.narrow['M'],
                                       seed.narrow['D'])
        if seed.o in st.forced_m:
            mseed = int(st.forced_m[seed.o])
            dstart = seed.lam_ref * (mseed + self.s * seed.kref)
        dseed, nmatch = self.refine_D(seed, mseed, dstart)
        seed.M, seed.source, seed.status = mseed, 'seed', STATUS_SOLVED
        seed.lam_ref = dseed / (mseed + self.s * seed.kref)
        pts = {seed.o: (seed.lam_ref, dseed)}
        # log: [{0}] seed order {1}: M = {2}, {3} lines matched,
        #      D = {4:.6f} mm
        self._log('info', '40-518-01023', seed.o, mseed, nmatch,
                  dseed / 1e6)
        sequence = []
        for step in range(1, self.norders):
            for o in (seed.o + step, seed.o - step):
                if 0 <= o < self.norders:
                    sequence.append(o)
        for o in sequence:
            od = self.orders[o]
            if od.status != STATUS_PENDING:
                continue
            dfunc = self._dmodel(list(pts.values()))
            out = self.choose_M(od, dfunc, [self.orders[k] for k in pts])
            mval, d_o, src, note = out
            od.note = note
            if mval is None:
                od.status = STATUS_FAILED
                continue
            od.M, od.source, od.status = mval, src, STATUS_SOLVED
            od.lam_ref = d_o / (mval + self.s * od.kref)
            od.rung = float((d_o - float(dfunc(od.lam_ref))) / od.lam_ref)
            pts[o] = (od.lam_ref, d_o)
        nsol = sum(od.status == STATUS_SOLVED for od in self.orders)
        # log: [{0}] integers assigned for {1} orders
        self._log('info', '40-518-01024', nsol)
        bad = [od.o for od in self.orders if od.disagree]
        if bad:
            # warning: [{0}] candidates disagreed in orders {1} (kept the
            #          clearest spike)
            self._log('warning', '10-518-00105', _order_list(bad))
        self.timing['assign'] = time.time() - t0

    # -------------------------------------------------------------------------
    # step 6: global fit
    # -------------------------------------------------------------------------
    def _collect(self, solved: List[OrderState], tol: float
                 ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Catalogue wavelength and D = m * lambda of every matched line.

        :param solved: Orders used.
        :param tol: Matching tolerance (order tolerances).
        :return: (lambda, D, order) of the matched lines.
        """
        lam_all, d_all, o_all = [], [], []
        for od in solved:
            # the order's own offset from the curve first (wide tolerance):
            # at the ends of the range, where the polynomial is least held,
            # an offset of a fraction of a line width would leave most of
            # the order's lines out of the fit that could correct it
            idx, cat, dln = self.match(od, od.M, self.cavity, None, 3.0)
            shift = float(mp.median(dln)) if len(idx) >= 5 else 0.0

            def dfunc(lam, factor=np.exp(-shift)):
                return self.cavity(lam) * factor

            idx, cat, dln = self.match(od, od.M, dfunc, None, tol)
            mvals = od.M + self.s * od.kappa[idx]
            lam_all.append(cat)
            d_all.append(mvals * cat)
            o_all.append(np.full(len(idx), od.o))
        return (np.concatenate(lam_all), np.concatenate(d_all),
                np.concatenate(o_all))

    def _fit_cavity(self, lam: np.ndarray, dvals: np.ndarray,
                    orders: np.ndarray) -> Tuple[np.ndarray, np.ndarray, int]:
        """Polynomial D(lambda); degree from the settings or the lowest
        within 5 % of the best scatter.

        :param lam: Wavelengths (nm).
        :param dvals: Cavity values (nm).
        :param orders: Order of each point.
        :return: (polyval coefficients, points kept, degree).
        """
        st = self.settings
        l0, ls = self.cav_scale
        xvals = (lam - l0) / ls
        if self.ref_cav is not None:
            # one etalon feeds every fiber: the reference fiber's curve
            # times a low-order correction of this fiber's own (drift
            # between the exposures, and the reference's own noise), so that
            # where this fiber has few lines (ends of the range) the curve
            # stays the reference's instead of wandering
            ref_fit = self.ref_cav[0]
            ratio = dvals / np.polyval(ref_fit, xvals) - 1
            corr, keep = robust_polyfit(xvals, ratio, st.ref_deg, nsig=4)
            corr = np.array(corr, float)
            corr[-1] += 1.0
            fit = np.polymul(ref_fit, corr)
            return fit, keep, len(fit) - 1
        nord = len(np.unique(orders))
        dmax = int(max(0, min(12, nord // 3, nord - 1)))
        if st.cavity_deg > 0:
            deg = int(min(st.cavity_deg, dmax))
            fit, keep = robust_polyfit(xvals, dvals, deg, nsig=4)
            return fit, keep, deg
        trials = {}
        for deg in range(min(1, dmax), dmax + 1):
            fit, keep = robust_polyfit(xvals, dvals, deg, nsig=4)
            res = dvals - np.polyval(fit, xvals)
            rms = 1.4826 * mp.median(np.abs(res[keep]))
            trials[deg] = (rms, fit, keep)
        best = min(trial[0] for trial in trials.values())
        deg = min(d for d, trial in trials.items()
                  if trial[0] <= 1.05 * best)
        self.cav_degree_scan = {d: float(trial[0])
                                for d, trial in trials.items()}
        return trials[deg][1], trials[deg][2], deg

    def fit(self, niter: int = 3) -> None:
        """Global D(lambda), continuity, integer offset, wavelengths.

        :param niter: Verification iterations.
        :return: None.
        """
        t0 = time.time()
        self.stage = 'cavity fit'
        solved = [od for od in self.orders if od.status == STATUS_SOLVED]
        if len(solved) == 0:
            # error: [{0}] no order solved
            raise CoarseSolverError('09-518-00103', [self.label])
        pts = np.array([(od.lam_ref, od.lam_ref * (od.M + self.s * od.kref))
                        for od in solved])
        if self.ref_cav is not None:
            # same etalon as the reference fiber: start from its curve
            self.cav_fit = self.ref_cav[0].copy()
            self.cav_scale = self.ref_cav[1]
            l0, ls = self.cav_scale
        else:
            l0 = 0.5 * (pts[:, 0].min() + pts[:, 0].max())
            ls = max(0.5 * (pts[:, 0].max() - pts[:, 0].min()), 1.0)
            self.cav_scale = (float(l0), float(ls))
            deg0 = int(min(2, max(0, len(solved) - 1)))
            self.cav_fit = np.polyfit((pts[:, 0] - l0) / ls, pts[:, 1], deg0)
        for it in range(niter + 1):
            if it > 0 and len(solved) >= 4:
                self._verify(solved, rescue=(it == niter))
                solved = [od for od in self.orders
                          if od.status == STATUS_SOLVED]
            tol = 2.0 if it == 0 else 1.0
            lam_all, d_all, o_all = self._collect(solved, tol)
            fit, keep, deg = self._fit_cavity(lam_all, d_all, o_all)
            self.cav_fit = fit
            for od in solved:
                sel = keep & (o_all == od.o)
                if sel.sum() >= 3:
                    m_ref = od.M + self.s * od.kref
                    resid = mp.median(d_all[sel]
                                      - self.cavity(lam_all[sel]))
                    od.lam_ref = float((self.cavity(od.lam_ref) + resid)
                                       / m_ref)
                    od.rung = float(resid / od.lam_ref)
        # continuity with the neighbouring orders: wrong integers corrected,
        # orders without HC confirmation filled, partial combs extended
        # (their HC lines beyond the comb join in); then the cavity once
        # more
        self.stage = 'continuity'
        self.continuity()
        # orders filled by continuity have a sure integer: their HC lines,
        # however few, hold the cavity where the others do not reach
        solved = [od for od in self.orders
                  if od.status in (STATUS_SOLVED, STATUS_FILLED)]
        lam_all, d_all, o_all = self._collect(solved, 1.0)
        self.cav_fit, keep, deg = self._fit_cavity(lam_all, d_all, o_all)
        # global integer offset: the flattest D(lambda) (wavelengths
        # unchanged); a fiber started from another's cavity keeps that
        # fiber's convention
        slope = np.polyfit(lam_all - l0, d_all, 1)[0]
        delta = 0 if self.ref_label else -int(round(slope))
        if delta != 0:
            self._shift_integers(delta)
            d_all = d_all + delta * lam_all
            self.cav_fit, keep, deg = self._fit_cavity(lam_all, d_all, o_all)
            self.offset_applied += delta
        self.cav_points = dict(lam=lam_all, D=d_all, order=o_all, keep=keep)
        self.cav_degree = deg
        dres = d_all - self.cavity(lam_all)
        scatter = velocity(1 + 1.4826 * mp.median(np.abs(dres[keep]))
                           / mp.median(d_all))
        # log: [{0}] cavity D(lambda): degree {1}, {2} HC lines,
        #      D = {3:.6f} mm at {4:.0f} nm, scatter {5:.0f} m/s
        self._log('info', '40-518-01025', deg, int(keep.sum()),
                  float(self.cavity(l0)) / 1e6, l0, float(scatter))
        self.fill_unsolved()
        self.stage = 'wavelengths'
        self.solve_orders()
        self.grating_check()
        self.stage = 'done'
        self.timing['fit'] = time.time() - t0

    def _shift_integers(self, delta: int) -> None:
        """Renumber every integer by delta (wavelengths unchanged).

        :param delta: Integer offset.
        :return: None.
        """
        for od in self.orders:
            if od.M is not None:
                od.M += delta
        for od in self.orders:
            # stored searches follow the new numbering, wavelengths kept:
            # M -> M + delta and D -> D (M + delta) / M
            if od.pin is not None:
                pin = od.pin
                mref = pin['Ms'] + self.s * od.kref
                mbest = pin['M'] + self.s * od.kref
                od.pin = dict(pin, Ms=pin['Ms'] + delta, M=pin['M'] + delta,
                              lnD=pin['lnD'] + np.log((mref + delta) / mref),
                              D=pin['D'] * (mbest + delta) / mbest)
            if od.narrow is not None:
                nar = od.narrow
                ratio = (nar['Ms'] + delta) / nar['Ms']
                od.narrow = dict(nar, Ms=nar['Ms'] + delta,
                                 M=nar['M'] + delta,
                                 lnD=nar['lnD'] + np.log(ratio),
                                 D=nar['D'] * (nar['M'] + delta) / nar['M'])
        for key in list(self.settings.forced_m):
            self.settings.forced_m[key] += delta

    def fill_unsolved(self) -> None:
        """Fallback for when the continuity step could not run (too few
        solved orders, or an instrument whose orders do not follow each
        other): orders with an FP comb but no HC confirmation get the
        integer the trend of the solved orders predicts at one pixel
        (filled). Once continuity has run, an order it could not reach
        stays failed.

        :return: None.
        """
        if not self.settings.fill or self.cont_ran:
            return
        solved = [od for od in self.orders if od.status == STATUS_SOLVED]
        filled = []
        for od in self.orders:
            if (od.status == STATUS_FAILED and od.comb.ok
                    and not od.cont_bad):
                mval = self._trend_M(od, solved)
                if mval is None:
                    continue
                od.M, od.status, od.source = mval, STATUS_FILLED, 'trend'
                if np.isfinite(od.kref):
                    od.lam_ref = (float(self.cavity(od.lam_prior))
                                  / (mval + self.s * od.kref))
                else:
                    od.lam_ref = od.lam_prior
                filled.append(od.o)
        if filled:
            # warning: [{0}] orders {1} filled from the trend of the
            #          integers (no HC confirmation)
            self._log('warning', '10-518-00106', _order_list(filled))

    def _verify(self, solved: List[OrderState], rescue: bool = False
                ) -> None:
        """Every order chosen again with the global cavity; with rescue,
        failed orders too.

        :param solved: Orders solved.
        :param rescue: Also try the failed orders.
        :return: None.
        """
        st = self.settings
        moved, rescued = [], []
        for od in self.orders:
            if (od.status == STATUS_EXCLUDED or not od.usable
                    or od.o in st.forced_m):
                continue
            if od.status != STATUS_SOLVED and not rescue:
                continue
            others = [q for q in solved if q.o != od.o]
            mval, dval, src, note = self.choose_M(od, self.cavity, others)
            if mval is None:
                continue
            if od.status == STATUS_SOLVED:
                if mval != od.M:
                    od.M, od.source, od.note = mval, src + '+verify', note
                    od.lam_ref = dval / (mval + self.s * od.kref)
                    moved.append(od.o)
            else:
                od.M, od.source = mval, src + '+rescue'
                od.status, od.note = STATUS_SOLVED, note
                od.lam_ref = dval / (mval + self.s * od.kref)
                rescued.append(od.o)
        if moved:
            # warning: [{0}] orders {1} moved to the integer that fits the
            #          cavity curve
            self._log('warning', '10-518-00107', _order_list(moved))
        if rescued:
            # log: [{0}] orders {1} solved with the global cavity
            self._log('info', '40-518-01026', _order_list(rescued))

    def solve_orders(self) -> None:
        """FP peak wavelengths from the cavity, then lambda(x) per order.

        :return: None.
        """
        st = self.settings
        x_all = np.arange(self.npix)
        rms_all = []
        cheb = None
        for od in self.orders:
            od.wave = None
            od.hc_x = od.hc_cat = od.hc_res = od.hc_amp = np.zeros(0)
            od.rms = np.nan
            if od.status not in (STATUS_SOLVED, STATUS_FILLED):
                continue
            mvals = od.M + self.s * od.comb.k
            xfit = od.comb.x
            if od.extended is not None:
                # beyond the comb: kappa(x) extended from the neighbours
                lo, hi, xa, xb = od.extended
                xgrid = np.arange(np.ceil(xa), xb + 1, 8.0)
                xgrid = xgrid[(xgrid < lo) | (xgrid > hi)]
                xfit = np.concatenate([xfit, xgrid])
                mvals = np.concatenate([mvals, od.M + self.s
                                        * od.comb.kappa(xgrid)])
            lam0 = od.lam_ref if np.isfinite(od.lam_ref) else od.lam_prior
            lam = self.cavity(np.full(len(mvals), lam0)) / mvals
            for _ in range(4):
                lam = self.cavity(lam) / mvals
            od.fp_wave = lam[:od.comb.n]
            xc = 2 * xfit / (self.npix - 1) - 1
            deg = int(min(st.wave_deg, max(1, len(xc) // 4)))
            keep = np.ones(len(xc), bool)
            for _ in range(3):
                cheb = np.polynomial.chebyshev.chebfit(xc[keep], lam[keep],
                                                       deg)
                res = lam - np.polynomial.chebyshev.chebval(xc, cheb)
                sig = 1.4826 * mp.median(np.abs(res[keep]))
                if sig == 0:
                    break
                keep = np.abs(res) < 5 * sig
            od.cheb = cheb
            od.wave = np.polynomial.chebyshev.chebval(
                2 * x_all / (self.npix - 1) - 1, cheb)
            # HC residuals against this solution
            nuse = min(st.n_hc_fit, od.hc.n)
            lam_hc = np.interp(od.hc.x[:nuse], x_all, od.wave)
            cat = self._lines(np.nanmin(od.wave) * 0.999,
                              np.nanmax(od.wave) * 1.001)
            if len(cat) == 0:
                continue
            jpos = np.clip(np.searchsorted(cat.wave, lam_hc), 1, len(cat) - 1)
            near = np.where(np.abs(cat.wave[jpos - 1] - lam_hc)
                            < np.abs(cat.wave[jpos] - lam_hc),
                            cat.wave[jpos - 1], cat.wave[jpos])
            vel = velocity(lam_hc / near)
            mlocal = od.M + self.s * od.kappa[:nuse]
            tol_v = velocity(1 + self._tau(od) / mp.median(mlocal))
            ok = np.abs(vel) < tol_v
            od.hc_x = od.hc.x[:nuse][ok]
            od.hc_cat = near[ok]
            od.hc_res = vel[ok]
            od.hc_amp = od.hc.amp[:nuse][ok]
            if ok.sum() >= 3:
                vok = vel[ok]
                od.rms = float(1.4826 * mp.median(np.abs(vok
                                                         - mp.median(vok))))
                if od.status == STATUS_SOLVED:
                    rms_all.append(vok)
        if rms_all:
            vel = np.concatenate(rms_all)
            nsol = sum(od.status == STATUS_SOLVED for od in self.orders)
            med = float(mp.median(vel))
            rms = float(1.4826 * mp.median(np.abs(vel - med)))
            # log: [{0}] solution: {1}/{2} orders, {3} HC lines, residual
            #      {4:.0f} m/s (robust rms), median {5:+.0f} m/s
            self._log('info', '40-518-01027', nsol, self.norders, len(vel),
                      rms, med)
            self.summary = dict(n_orders=nsol, n_lines=int(len(vel)),
                                rms=rms, median=med,
                                D_ref=float(self.cavity(self.cav_scale[0])),
                                lam_ref=float(self.cav_scale[0]))

    # -------------------------------------------------------------------------
    # step 7: continuity across orders (grating equation)
    # -------------------------------------------------------------------------
    # By the grating equation, lambda(x, o) * p_o is smooth across orders at
    # a fixed pixel x (p the echelle order number), and so is the FP order
    # m(x, o) = D / lambda = M_o + s kappa_o(x). On the four test
    # instruments an order's m(x) is predicted from its neighbours to about
    # 0.001 FP order, its wavelengths to about 10 m/s: far tighter than one
    # integer (an FP order, ~20 km/s) and than one order's own HC lines.
    def _xgrid(self) -> np.ndarray:
        """Pixel grid for the continuity checks (every 16 pixels or so:
        short combs, a few hundred pixels in water bands, still get enough
        points).

        :return: Pixel positions.
        """
        return np.linspace(0.0, self.npix - 1.0, int(self.npix // 16) + 1)

    def _m_map(self, xs: np.ndarray) -> np.ndarray:
        """m(x) = M + s kappa(x) of every order with an integer, on the
        grid xs, where the order's own comb reaches (NaN elsewhere).

        :param xs: Pixel grid.
        :return: FP orders (orders x grid).
        """
        mmap = np.full((self.norders, len(xs)), np.nan)
        for od in self.orders:
            if (od.M is None or not od.comb.ok
                    or od.status not in (STATUS_SOLVED, STATUS_FILLED)):
                continue
            sel = (xs >= od.comb.x.min()) & (xs <= od.comb.x.max())
            mmap[od.o, sel] = od.M + self.s * od.comb.kappa(xs[sel])
        return mmap

    @staticmethod
    def _predict(yvals: np.ndarray, pool: List[int], target: int,
                 width: int = 6, deg: int = 3) -> np.ndarray:
        """Row target of yvals (orders x grid) from the rows of pool within
        width orders: at each column a polynomial across orders, evaluated
        at target. NaN where fewer than 4 orders reach, or where target
        would be extrapolated by more than 2 orders.

        :param yvals: Values (orders x grid).
        :param pool: Orders that may be used.
        :param target: Order predicted.
        :param width: Most orders away.
        :param deg: Polynomial degree across orders.
        :return: Prediction along the grid.
        """
        ncol = yvals.shape[1]
        out = np.full(ncol, np.nan)
        nbs = np.array([q for q in pool
                        if q != target and abs(q - target) <= width], int)
        if len(nbs) < 4:
            return out
        ynb = yvals[nbs]
        okm = np.isfinite(ynb)
        groups: Dict[bytes, List[int]] = {}
        for icol in range(ncol):
            groups.setdefault(okm[:, icol].tobytes(), []).append(icol)
        for cols in groups.values():
            ok = okm[:, cols[0]]
            qvals = nbs[ok]
            if len(qvals) < 4:
                continue
            both = qvals.min() < target < qvals.max()
            if not both and np.min(np.abs(qvals - target)) > 2:
                continue
            dval = min(deg if both else 2, len(qvals) - 2)
            coeffs = np.polyfit(qvals - target, ynb[np.ix_(ok, cols)], dval)
            out[cols] = coeffs[-1]
        return out

    def _lam_at(self, od: OrderState, kap: float) -> float:
        """Wavelength at one kappa of an order (needs od.M).

        :param od: Order.
        :param kap: Kappa.
        :return: Wavelength (nm).
        """
        mval = od.M + self.s * kap
        lam = float(self.cavity(od.lam_prior)) / mval
        for _ in range(4):
            lam = float(self.cavity(lam)) / mval
        return lam

    def continuity(self) -> bool:
        """Every order's FP order m(x) against what its neighbours predict.

        The solved orders that agree with each other (within 0.25 FP order,
        worst dropped first) form the reference. An order off by a whole
        number has a wrong integer and is corrected; an order with an FP
        comb but no HC confirmation gets its integer this way (filled); a
        comb that does not follow the neighbours at all is flagged. Combs
        that cover only part of their order are then extended over the rest
        of it.

        :return: Whether an integer changed.
        """
        st = self.settings
        for od in self.orders:
            od.cont, od.cont_bad = np.nan, False
        self.cont_noise = np.nan
        self.cont_ran = False
        xs = self._xgrid()
        mmap = self._m_map(xs)
        clean = sorted(od.o for od in self.orders
                       if od.status == STATUS_SOLVED
                       and np.isfinite(mmap[od.o]).any())
        if len(clean) < 6:
            return False
        score: Dict[int, float] = {}
        signed: Dict[int, float] = {}
        while True:
            score, signed = {}, {}
            for target in clean:
                res = self._predict(mmap, clean, target) - mmap[target]
                res = res[np.isfinite(res)]
                if len(res) >= 3:
                    score[target] = float(mp.median(np.abs(res)))
                    signed[target] = float(mp.median(res))
            if not score:
                return False
            worst = max(score, key=score.get)
            if score[worst] < 0.25 or len(clean) <= 6:
                break
            clean.remove(worst)
        noise = float(mp.median(np.array(list(score.values()))))
        self.cont_noise = noise
        if noise > 0.05:
            # warning: [{0}] the FP orders of neighbouring orders do not
            #          follow a smooth curve (scatter {1:.3f} FP order): no
            #          continuity check
            self._log('warning', '10-518-00108', noise)
            return False
        self.cont_ran = True
        for target, val in signed.items():
            self.orders[target].cont = val
        # log: [{0}] continuity: an order's FP order is predicted by its
        #      neighbours to {1:.4f} (median; a wrong integer is off by 1)
        self._log('info', '40-518-01028', noise)
        changed = False
        moved, filled, bad = [], [], []
        for od in self.orders:
            if (od.o in clean or od.status == STATUS_EXCLUDED
                    or not od.comb.ok):
                continue
            pred = self._predict(mmap, clean, od.o, width=8)
            sel = (np.isfinite(pred) & (xs >= od.comb.x.min())
                   & (xs <= od.comb.x.max()))
            if sel.sum() < 3:
                continue
            # integer implied at each x
            mx = pred[sel] - self.s * od.comb.kappa(xs[sel])
            mcen = float(mp.median(mx))
            mnear = int(round(mcen))
            spread = float(np.percentile(np.abs(mx - mcen), 90))
            if abs(mcen - mnear) > 0.15 or spread > 0.15:
                od.cont_bad = True
                # note: FP comb does not follow the neighbours (off by
                #       {0:+.2f}, spread {1:.2f} FP order)
                od.note = str(textentry('40-518-01045',
                                        args=[mcen - mnear, spread]))
                bad.append(od.o)
                continue
            od.cont = mcen - mnear
            if od.o in st.forced_m:
                if mnear != od.M:
                    # note: the neighbours' FP orders give M = {0}
                    od.note = str(textentry('40-518-01046', args=[mnear]))
                continue
            if od.status == STATUS_SOLVED and od.M is not None:
                if mnear == od.M:
                    continue
                n_old = self.score_m(od, od.M, self.cavity)
                n_new = self.score_m(od, mnear, self.cavity)
                # note: moved from M = {0} by continuity with the neighbours
                #       ({1} -> {2} HC lines)
                od.note = str(textentry('40-518-01047',
                                        args=[od.M, n_old, n_new]))
                od.M = mnear
                od.source = (od.source + '+continuity').lstrip('+')
                if n_new < 5:
                    od.status = STATUS_FILLED
                moved.append(od.o)
            elif od.status == STATUS_FAILED and st.fill:
                od.M, od.status, od.source = (mnear, STATUS_FILLED,
                                              'continuity')
                # note: no HC confirmation: integer from the neighbours' FP
                #       orders
                od.note = str(textentry('40-518-01048'))
                filled.append(od.o)
            else:
                continue
            changed = True
            if np.isfinite(od.kref):
                od.lam_ref = self._lam_at(od, od.kref)
            else:
                od.lam_ref = od.lam_prior
        if moved:
            # warning: [{0}] orders {1}: integer corrected by continuity
            #          with the neighbouring orders
            self._log('warning', '10-518-00109', _order_list(moved))
        if filled:
            # log: [{0}] orders {1}: integer from the neighbours' FP orders
            #      (no HC confirmation)
            self._log('info', '40-518-01029', _order_list(filled))
        if bad:
            # warning: [{0}] orders {1}: FP comb does not follow the
            #          neighbours
            self._log('warning', '10-518-00110', _order_list(bad))
        self._extend(mmap, clean)
        return changed

    def _extend(self, mmap: np.ndarray, clean: List[int]) -> None:
        """Orders whose comb covers part of the order (water bands, faint
        ends): kappa(x) beyond the comb from the neighbours' FP orders, so
        that the whole order gets wavelengths and its HC lines there a
        kappa.

        :param mmap: FP orders (orders x grid).
        :param clean: Orders that agree with each other.
        :return: None.
        """
        xs = self._xgrid()
        done = []
        for od in self.orders:
            if (od.M is None or not od.comb.ok
                    or od.status not in (STATUS_SOLVED, STATUS_FILLED)):
                continue
            lo, hi = float(od.comb.x.min()), float(od.comb.x.max())
            per = float(mp.median(np.diff(od.comb.x) / np.diff(od.comb.k)))
            out = (xs < lo - 2 * per) | (xs > hi + 2 * per)
            if not out.any():
                continue
            pred = self._predict(mmap, clean, od.o, width=8)
            ins = np.isfinite(pred) & (xs >= lo) & (xs <= hi)
            use = out & np.isfinite(pred)
            if ins.sum() < 3 or not use.any():
                continue
            off = float(mp.median(od.M + self.s * od.comb.kappa(xs[ins])
                                  - pred[ins]))
            if abs(off) > 0.15:
                continue
            x_all = np.concatenate([od.comb.x, xs[use]])
            k_all = np.concatenate([od.comb.k.astype(float),
                                    self.s * (pred[use] + off - od.M)])
            x0, xsc = od.comb.kscale
            kfit = np.polyfit((x_all - x0) / xsc, k_all, 5)
            res = od.comb.k - np.polyval(kfit, (od.comb.x - x0) / xsc)
            if (1.4826 * mp.median(np.abs(res)) > 0.02
                    or np.max(np.abs(res)) > 0.15):
                continue
            od.comb = dataclasses.replace(od.comb, kfit=kfit)
            od.extended = (lo, hi, float(x_all.min()), float(x_all.max()))
            if od.hc_all is not None and od.hc_all.n > od.hc.n:
                od.hc = od.hc_all
                od.kappa = od.comb.kappa(od.hc.x)
            done.append(od.o)
        if done:
            # log: [{0}] orders {1}: FP comb extended from the neighbours
            #      where it is too faint
            self._log('info', '40-518-01030', _order_list(done))

    def grating_check(self) -> None:
        """Each order's wavelengths against those its neighbours predict
        (nb_v, m/s): lambda(x, o) * p_o is smooth across orders, p being
        the echelle order number, taken as the one that makes it smoothest.
        Independent of the order's own HC lines.

        :return: None.
        """
        for od in self.orders:
            od.p, od.nb_v = 0, np.nan
        good = [od for od in self.orders
                if od.status == STATUS_SOLVED and od.wave is not None]
        if len(good) < 6:
            return
        npix = self.npix
        onum = np.array([od.o for od in good], float)
        lcen = np.array([od.wave[npix // 2] for od in good])
        direction = -1 if np.polyfit(onum, lcen, 1)[0] > 0 else 1
        p0min = self.norders if direction < 0 else 1
        best = None
        for p0 in range(p0min, p0min + 2000):
            gval = lcen * (p0 + direction * onum)
            gfit = np.polyval(np.polyfit(onum, gval, 3), onum)
            rms = float(np.std(gval / gfit - 1))
            if best is None or rms < best[0]:
                best = (rms, p0)
        pnum = best[1] + direction * np.arange(self.norders)
        xs = np.arange(16, npix - 16, 32)
        gmap = np.full((self.norders, len(xs)), np.nan)
        for od in self.orders:
            if (od.wave is not None
                    and od.status in (STATUS_SOLVED, STATUS_FILLED)):
                gmap[od.o] = od.wave[xs] * pnum[od.o]

        def offset(target: int, pool: List[int]) -> float:
            pred = self._predict(gmap, pool, target)
            if not np.isfinite(pred).all():
                return np.nan
            return float(mp.median(velocity(pred / gmap[target])))

        clean = [od.o for od in good]
        while len(clean) > 6:
            vals = {t: offset(t, clean) for t in clean}
            vals = {t: v for t, v in vals.items() if np.isfinite(v)}
            if not vals:
                break
            worst = max(vals, key=lambda key: abs(vals[key]))
            if abs(vals[worst]) < 1000:
                break
            clean.remove(worst)
        for od in self.orders:
            od.p = int(pnum[od.o])
            if (od.status in (STATUS_SOLVED, STATUS_FILLED)
                    and od.wave is not None):
                od.nb_v = offset(od.o, clean)
        vals = np.array([od.nb_v for od in good if np.isfinite(od.nb_v)])
        if not len(vals):
            return
        med = float(mp.median(np.abs(vals)))
        self.summary.update(grating_offset=med, p_first=int(pnum[0]),
                            p_last=int(pnum[-1]), cont_noise=self.cont_noise)
        # log: [{0}] grating equation: echelle orders {1} to {2}; an order's
        #      wavelengths against its neighbours' prediction: median
        #      {3:.0f} m/s
        self._log('info', '40-518-01031', int(pnum[0]), int(pnum[-1]), med)
        far = [od.o for od in self.orders
               if np.isfinite(od.nb_v) and abs(od.nb_v) > 300]
        if far:
            # warning: [{0}] orders {1}: more than 300 m/s from what their
            #          neighbours predict
            self._log('warning', '10-518-00111', _order_list(far))

    # -------------------------------------------------------------------------
    # the whole thing (in parts, so that a caller can stop between them)
    # -------------------------------------------------------------------------
    def prepare(self) -> None:
        """Features, sign and links (fast; repeated on every resume).

        :return: None.
        """
        self.stage = 'features'
        self.extract()
        self.stage = 'sign'
        self.find_sign()
        self.stage = 'overlaps'
        self.find_links()

    def search_cavity(self) -> None:
        """The cavity search (slow), with the sign checked or probed both
        ways. Needs prepare().

        :return: None.
        """
        self.stage = 'cavity search'
        both = False
        if self.settings.sign not in (1, -1):
            if self.sign_vote < 0.9:
                # warning: [{0}] the FP period does not give the sign
                #          clearly ({1:.0f}% of orders agree): probing both
                self._log('warning', '10-518-00112', 100 * self.sign_vote)
                both = True
            else:
                self.find_cavity(check_sign=True)
                chk = self.sign_check
                if chk is not None and chk['flip'] > chk['same'] + 1.0:
                    # warning: [{0}] order {1} fits better with the other
                    #          sign ({2:.1f} vs {3:.1f}): probing both
                    self._log('warning', '10-518-00113', chk['order'],
                              chk['flip'], chk['same'])
                    both = True
        if both:
            best = None
            for sign in (-1, 1):
                self.s = sign
                self.find_cavity()
                prof = self.cavity_profile
                score = float(np.max(prof['total'])) / max(prof['noise'],
                                                           1e-3)
                # log: [{0}] sign {1:+d}: cavity peak {2:.1f} x noise
                self._log('info', '40-518-01032', sign, score)
                if best is None or score > best[0]:
                    probes = {o: self.orders[o].probe
                              for o in prof['probes']}
                    best = (score, sign, self.D0, prof, probes)
            _, self.s, self.D0, self.cavity_profile, probes = best
            for o, probe in probes.items():
                self.orders[o].probe = probe
            # log: [{0}] sign kept: s = {1:+d}
            self._log('info', '40-518-01033', self.s)
        elif self.settings.sign in (1, -1):
            self.find_cavity()

    def solve(self) -> None:
        """Narrow search, integers and fit (needs prepare() and the cavity
        search, or restore_search()).

        :return: None.
        """
        self.stage = 'narrow search'
        self.narrow_all()
        self.stage = 'integers'
        self.assign()
        self.fit()
        self.stage = 'done'

    def run(self, until: str = 'fit') -> None:
        """Solve this fiber blind.

        :param until: 'links', 'cavity' or 'fit': where to stop.
        :return: None.
        """
        t0 = time.time()
        self.prepare()
        if until == 'links':
            return
        self.search_cavity()
        if until == 'cavity':
            return
        self.solve()
        # log: [{0}] done in {1:.1f} s
        self._log('info', '40-518-01034', time.time() - t0)

    def search_state(self) -> dict:
        """What the cavity search found (enough to resume after it).

        :return: dict of D0, s, sign_vote, sign_check, cavity_profile and
                 the probes' results.
        """
        probes = {o: self.orders[o].probe for o in range(self.norders)
                  if self.orders[o].probe is not None}
        return dict(D0=self.D0, s=self.s, sign_vote=self.sign_vote,
                    sign_check=self.sign_check,
                    cavity_profile=self.cavity_profile, probes=probes)

    def restore_search(self, state: dict) -> None:
        """Resume after the cavity search (prepare() must have run).

        A user cavity (settings.cavity_override) replaces the cavity found.

        :param state: Output of search_state().
        :return: None.
        """
        self.s = int(state['s'])
        self.sign_vote = float(state['sign_vote'])
        self.sign_check = state.get('sign_check')
        self.cavity_profile = state.get('cavity_profile')
        for o, probe in (state.get('probes') or {}).items():
            self.orders[int(o)].probe = probe
        if self.settings.cavity_override is not None:
            self.D0 = float(self.settings.cavity_override)
            # log: [{0}] cavity set by the user: D = {1:.5f} mm
            self._log('info', '40-518-01017', self.D0 / 1e6)
        else:
            self.D0 = float(state['D0'])

    def reference_cavity(self) -> dict:
        """This fiber's cavity, for the other fibers.

        :return: dict of label, s, cav_fit and cav_scale.
        """
        return dict(label=self.label, s=self.s,
                    cav_fit=np.array(self.cav_fit, float),
                    cav_scale=tuple(float(v) for v in self.cav_scale))

    def run_with_reference(self, ref: dict) -> None:
        """Another fiber of the same instrument: same etalon, so its cavity
        D(lambda) is taken as a start and only the integers are searched
        (pinned order by order, outward from the centre), then the cavity
        is fitted again on this fiber's own HC lines.

        :param ref: The reference fiber's reference_cavity().
        :return: None.
        """
        t0 = time.time()
        self.stage = 'features'
        self.extract()
        if self.settings.sign not in (1, -1):
            self.s = int(ref['s'])
            # log: [{0}] sign from {1}: s = {2:+d}
            self._log('info', '40-518-01035', ref['label'], self.s)
        else:
            self.find_sign()
        self.find_links()
        self.cav_fit = np.array(ref['cav_fit'], float)
        self.cav_scale = tuple(ref['cav_scale'])
        self.ref_cav = (self.cav_fit.copy(), self.cav_scale)
        dref = float(self.cavity(self.cav_scale[0]))
        self.D0 = self.D1 = dref
        self.ref_label = ref['label']
        self.stage = 'integers'
        self.assign_from_cavity()
        self.fit()
        self.stage = 'done'
        # log: [{0}] done in {1:.1f} s
        self._log('info', '40-518-01034', time.time() - t0)

    def assign_from_cavity(self) -> None:
        """Integers of every order with the reference fiber's cavity, pinned
        order by order outward from the centre.

        :return: None.
        """
        t0 = time.time()
        self.cav_fit = self.ref_cav[0].copy()
        self.cav_scale = self.ref_cav[1]
        for od in self.orders:
            if od.status == STATUS_FILLED:
                od.M, od.status = None, STATUS_FAILED
        live = [od for od in self.orders
                if od.status != STATUS_EXCLUDED and od.usable]
        centre = self.norders // 2
        live.sort(key=lambda od: abs(od.o - centre))
        solved: List[OrderState] = []
        for od in live:
            od.M, od.status, od.source, od.note = (None, STATUS_PENDING,
                                                   '', '')
            mval, dval, src, note = self.choose_M(od, self.cavity, solved)
            od.note = note
            if mval is None:
                od.status = STATUS_FAILED
                continue
            od.M, od.source, od.status = mval, src + '+ref', STATUS_SOLVED
            od.lam_ref = dval / (mval + self.s * od.kref)
            solved.append(od)
        # log: [{0}] integers from the cavity of fiber {1}: {2} orders
        self._log('info', '40-518-01036', self.ref_label, len(solved))
        self.timing['assign'] = time.time() - t0


def compare_fibers(solutions: Dict[str, Dict[str, Any]], ref: str,
                   log: Optional[LogFunc] = None) -> Dict[str, float]:
    """Cavities of the fibers should agree (one etalon).

    :param solutions: Solution values (solution_values()) per fiber.
    :param ref: Reference fiber.
    :param log: Log function (prints if None).
    :return: Median velocity offset (m/s) of each other fiber's cavity.
    """
    log = print_log if log is None else log
    out = dict()
    if len(solutions) < 2 or ref not in solutions:
        return out
    l0, ls = solutions[ref]['cav_scale']
    lam = np.linspace(l0 - 0.8 * ls, l0 + 0.8 * ls, 50)
    dref = cavity_from_values(solutions[ref], lam)
    for fiber, values in solutions.items():
        if fiber == ref:
            continue
        dv = velocity(cavity_from_values(values, lam) / dref)
        out[fiber] = float(mp.median(dv))
        # log: cavity of fiber {0} vs {1}: {2:+.0f} m/s (range {3:.0f} m/s
        #      over {4:.0f}-{5:.0f} nm)
        log('info', '40-518-01037', [fiber, ref, out[fiber], np.ptp(dv),
                                     lam[0], lam[-1]])
    return out


# =============================================================================
# Define state functions (flat values for checkpoints and products)
# =============================================================================
def add_prefix(values: Dict[str, Any], prefix: str) -> Dict[str, Any]:
    """Prefix every key of a flat dict.

    :param values: Flat dict (arrays and JSON values).
    :param prefix: Prefix (an identifier).
    :return: dict with keys prefix + '_' + key.
    """
    return {'{0}_{1}'.format(prefix, key): value
            for key, value in values.items()}


def take_prefix(state: Dict[str, Any], prefix: str) -> Dict[str, Any]:
    """The values of a state stored under a prefix.

    :param state: Checkpoint state.
    :param prefix: Prefix used by add_prefix.
    :return: dict without the prefix.
    """
    start = prefix + '_'
    return {key[len(start):]: value for key, value in state.items()
            if key.startswith(start)}


def search_values(sol: Solver) -> Dict[str, Any]:
    """The cavity search of a solver as flat values.

    :param sol: Solver after search_cavity().
    :return: Flat dict (arrays and JSON values).
    """
    out = dict(D0=float(sol.D0), s=int(sol.s),
               sign_vote=float(sol.sign_vote), sign_check=sol.sign_check)
    prof = sol.cavity_profile
    out['has_profile'] = prof is not None
    if prof is not None:
        probes = [int(o) for o in prof['probes']]
        out['lnD'] = np.array(prof['lnD'], float)
        out['total'] = np.array(prof['total'], float)
        out['per'] = np.array([prof['per'][o] for o in probes], float)
        out['probes'] = probes
        out['peak'] = float(prof['peak'])
        out['second'] = float(prof['second'])
        out['noise'] = float(prof['noise'])
    return out


def search_from_values(values: Dict[str, Any]) -> dict:
    """Rebuild search_state() input from flat values.

    :param values: Output of search_values().
    :return: dict for Solver.restore_search().
    """
    out = dict(D0=values['D0'], s=values['s'],
               sign_vote=values['sign_vote'],
               sign_check=values.get('sign_check'), cavity_profile=None)
    if values.get('has_profile'):
        probes = [int(o) for o in values['probes']]
        per = {o: np.array(values['per'][it], float)
               for it, o in enumerate(probes)}
        out['cavity_profile'] = dict(lnD=np.array(values['lnD'], float),
                                     total=np.array(values['total'], float),
                                     per=per, probes=probes,
                                     peak=values['peak'],
                                     second=values['second'],
                                     noise=values['noise'])
    return out


def _concat(parts: List[np.ndarray], dtype: Any = float) -> np.ndarray:
    """Concatenate arrays (empty array when there are none).

    :param parts: Arrays.
    :param dtype: Output type.
    :return: One array.
    """
    if not parts:
        return np.zeros(0, dtype=dtype)
    return np.concatenate(parts).astype(dtype)


def solution_values(sol: Solver) -> Dict[str, Any]:
    """Everything the products and plots need from a solved fiber.

    :param sol: Solver after fit().
    :return: Flat dict (arrays and JSON values).
    """
    st = sol.settings
    norders, npix = sol.norders, sol.npix
    wave = np.full((norders, npix), np.nan)
    ncoeff = st.wave_deg + 1
    cheb = np.full((norders, ncoeff), np.nan)
    for od in sol.orders:
        if od.wave is not None:
            wave[od.o] = od.wave
            if od.cheb is not None:
                cheb[od.o, :len(od.cheb)] = od.cheb
                cheb[od.o, len(od.cheb):] = 0.0
    out = dict(label=sol.label, ref_label=sol.ref_label, s=int(sol.s),
               norders=int(norders), npix=int(npix),
               offset_applied=int(sol.offset_applied),
               cav_degree=int(sol.cav_degree),
               cav_scale=[float(v) for v in sol.cav_scale],
               summary=dict(sol.summary),
               timing={k: float(v) for k, v in sol.timing.items()},
               forced_m={str(k): int(v) for k, v in st.forced_m.items()},
               excluded=[int(o) for o in st.excluded],
               cavity_override=st.cavity_override, D0=float(sol.D0))
    out['wave'] = wave
    out['cheb'] = cheb
    out['cav_fit'] = np.array(sol.cav_fit, float)
    # per order
    out['status'] = [od.status for od in sol.orders]
    out['source'] = [od.source for od in sol.orders]
    out['note'] = [od.note for od in sol.orders]
    out['order_m'] = np.array([-1 if od.M is None else int(od.M)
                               for od in sol.orders], int)
    out['n_fp'] = np.array([od.comb.n for od in sol.orders], int)
    out['n_hc'] = np.array([od.hc.n for od in sol.orders], int)
    out['n_match'] = np.array([len(od.hc_res) for od in sol.orders], int)
    out['rms'] = np.array([od.rms for od in sol.orders], float)
    out['echelle'] = np.array([od.p for od in sol.orders], int)
    out['nb_v'] = np.array([od.nb_v for od in sol.orders], float)
    out['cont'] = np.array([od.cont for od in sol.orders], float)
    out['lam_prior'] = np.array([od.lam_prior for od in sol.orders], float)
    # FP peaks and matched HC lines of the orders with a solution
    fp_parts = [[], [], [], []]
    hc_parts = [[], [], [], [], []]
    for od in sol.orders:
        if od.fp_wave is not None and od.wave is not None:
            fp_parts[0].append(np.full(od.comb.n, od.o))
            fp_parts[1].append(od.comb.x)
            fp_parts[2].append(od.M + sol.s * od.comb.k)
            fp_parts[3].append(od.fp_wave)
        if len(od.hc_res):
            hc_parts[0].append(np.full(len(od.hc_res), od.o))
            hc_parts[1].append(od.hc_x)
            hc_parts[2].append(od.hc_cat)
            hc_parts[3].append(od.hc_res)
            hc_parts[4].append(od.hc_amp)
    out['fp_order'] = _concat(fp_parts[0], int)
    out['fp_x'] = _concat(fp_parts[1])
    out['fp_m'] = _concat(fp_parts[2], int)
    out['fp_wave'] = _concat(fp_parts[3])
    out['hc_order'] = _concat(hc_parts[0], int)
    out['hc_x'] = _concat(hc_parts[1])
    out['hc_cat'] = _concat(hc_parts[2])
    out['hc_res'] = _concat(hc_parts[3])
    out['hc_amp'] = _concat(hc_parts[4])
    # the HC lines behind the cavity fit
    points = sol.cav_points or dict(lam=[], D=[], order=[], keep=[])
    out['cav_lam'] = np.array(points['lam'], float)
    out['cav_d'] = np.array(points['D'], float)
    out['cav_order'] = np.array(points['order'], int)
    out['cav_keep'] = np.array(points['keep'], bool)
    return out


def reference_from_values(values: Dict[str, Any]) -> dict:
    """The reference cavity (see Solver.reference_cavity) of a solution.

    :param values: Output of solution_values().
    :return: dict of label, s, cav_fit and cav_scale.
    """
    return dict(label=values['label'], s=int(values['s']),
                cav_fit=np.array(values['cav_fit'], float),
                cav_scale=tuple(float(v) for v in values['cav_scale']))


def cavity_from_values(values: Dict[str, Any], lam: Any) -> np.ndarray:
    """Cavity D(lambda) (nm) of a solution.

    :param values: Output of solution_values().
    :param lam: Wavelengths (nm).
    :return: Cavity (nm).
    """
    l0, ls = values['cav_scale']
    return np.polyval(np.array(values['cav_fit'], float),
                      (np.array(lam, float) - l0) / ls)


def cavity_poly_lambda(values: Dict[str, Any],
                       deg: Optional[int] = None) -> np.ndarray:
    """D(lambda) as a polynomial of wavelength in nm (polyval order).

    :param values: Output of solution_values().
    :param deg: Degree (that of the solution if None).
    :return: Coefficients, highest power first.
    """
    l0, ls = values['cav_scale']
    lam = np.linspace(l0 - ls, l0 + ls, 400)
    dval = cavity_from_values(values, lam)
    if deg is None:
        deg = len(values['cav_fit']) - 1
    return np.polyfit(lam, dval, deg)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
