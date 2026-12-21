#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Static wavelength: what one extracted order holds (FP peaks and HC lines)

Nothing here knows a wavelength. The FP peaks of an order are counted with
consecutive integers k (gaps in the comb are bridged with the local period),
and every HC line gets its fractional FP index kappa: the position of the
line along the comb. Within an order, the FP order of a line is then
m = M_o + s * kappa for an integer M_o and a sign s common to all orders,
which static_coarse_solver finds.

Only used by the static wavelength calibration (apero_static.py); it takes
and returns plain numpy arrays.

Ported from the coarsewave package (coarse_wavelength, E. Artigau).

Created on 2026-12-19

@author: artigau, cook
"""
import dataclasses
from typing import Optional, Tuple

import numpy as np
from scipy import ndimage

from aperocore import drs_lang
from aperocore import math as mp

# =============================================================================
# Define variables
# =============================================================================
__NAME__ = 'tools.module.static.static_coarse_features.py'
# Get the text types
textentry = drs_lang.textentry
# fewest FP peaks an order must have
MIN_FP_PEAKS = 10
# fewest valid pixels an order needs for HC lines
MIN_HC_PIXELS = 100


# =============================================================================
# Define classes
# =============================================================================
@dataclasses.dataclass
class FPComb:
    """The FP peaks of one order, counted along the comb.

    :param x: Peak positions (pixels).
    :param k: Running integer index, increasing with x.
    :param amp: Peak amplitudes.
    :param fwhm: Peak FWHM (pixels).
    :param period_fit: polyval coefficients of the local period P(x).
    :param kfit: polyval coefficients of k(x), x scaled (see kscale).
    :param kscale: (x0, xs): k(x) = polyval(kfit, (x - x0) / xs).
    :param npix: Number of pixels in the order.
    :param ok: Whether a comb was found.
    :param note: What was found (or why nothing was).
    """
    x: np.ndarray
    k: np.ndarray
    amp: np.ndarray
    fwhm: np.ndarray
    period_fit: np.ndarray
    kfit: np.ndarray
    kscale: Tuple[float, float]
    npix: int
    ok: bool = True
    note: str = ''

    def kappa(self, x: np.ndarray) -> np.ndarray:
        """Fractional FP index at pixel x (smooth model of the comb).

        :param x: Pixel positions.
        :return: Fractional FP index at each position.
        """
        x0, xs = self.kscale
        return np.polyval(self.kfit, (np.array(x, float) - x0) / xs)

    def dkdx(self, x: np.ndarray) -> np.ndarray:
        """Derivative of the FP index with pixel.

        :param x: Pixel positions.
        :return: dk/dx at each position.
        """
        x0, xs = self.kscale
        xn = (np.array(x, float) - x0) / xs
        return np.polyval(np.polyder(self.kfit), xn) / xs

    @property
    def n(self) -> int:
        """Number of FP peaks.

        :return: Peak count.
        """
        return len(self.x)


@dataclasses.dataclass
class HCLines:
    """The emission lines of one order.

    :param x: Line positions (pixels).
    :param amp: Amplitudes above the background.
    :param fwhm: FWHM (pixels).
    :param snr: Peak over noise.
    :param noise: Noise of the order.
    :param ok: Whether lines were found.
    :param note: What was found (or why nothing was).
    """
    x: np.ndarray
    amp: np.ndarray
    fwhm: np.ndarray
    snr: np.ndarray
    noise: float = np.nan
    ok: bool = True
    note: str = ''

    @property
    def n(self) -> int:
        """Number of lines.

        :return: Line count.
        """
        return len(self.x)


# =============================================================================
# Define functions
# =============================================================================
def robust_polyfit(x: np.ndarray, y: np.ndarray, deg: int,
                   nsig: float = 4.0, niter: int = 10,
                   w: Optional[np.ndarray] = None
                   ) -> Tuple[np.ndarray, np.ndarray]:
    """Polynomial fit with iterative (MAD based) rejection.

    :param x: Abscissa.
    :param y: Values.
    :param deg: Polynomial degree.
    :param nsig: Rejection threshold in robust sigmas.
    :param niter: Most rejection iterations.
    :param w: Optional weights (numpy.polyfit convention).
    :return: (polyval coefficients for the raw x, mask of points kept).
    """
    x = np.array(x, float)
    y = np.array(y, float)
    keep = np.isfinite(x) & np.isfinite(y)
    if w is not None:
        keep &= np.isfinite(w)
    if keep.sum() <= deg:
        return np.full(deg + 1, np.nan), keep
    for _ in range(niter):
        fit = np.polyfit(x[keep], y[keep], deg,
                         w=None if w is None else w[keep])
        res = y - np.polyval(fit, x)
        sig = 1.4826 * mp.nanmedian(np.abs(res[keep]))
        if not np.isfinite(sig) or sig == 0:
            break
        new = np.isfinite(res) & (np.abs(res) < nsig * sig)
        if w is not None:
            new &= np.isfinite(w)
        # stop when too few points are left or nothing changed
        if new.sum() <= deg or np.array_equal(new, keep):
            keep = new if new.sum() > deg else keep
            break
        keep = new
    fit = np.polyfit(x[keep], y[keep], deg, w=None if w is None else w[keep])
    return fit, keep


def fill_nans(sp: np.ndarray) -> np.ndarray:
    """Linear interpolation across NaNs (edges get the nearest value).

    :param sp: Spectrum.
    :return: Copy of the spectrum without NaNs (zeros if < 2 valid).
    """
    sp = np.array(sp, float)
    good = np.isfinite(sp)
    if good.sum() < 2:
        return np.zeros_like(sp)
    idx = np.arange(len(sp))
    sp[~good] = np.interp(idx[~good], idx[good], sp[good])
    return sp


def subpixel_peaks(sp: np.ndarray, pix: np.ndarray, half: int = 1
                   ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Gaussian centroid of peaks: weighted parabola on the log flux.

    Uses 2 * half + 1 points around each integer peak, weighted by flux**2
    (the log of a Gaussian is a parabola).

    :param sp: Spectrum with the background removed (peaks positive).
    :param pix: Integer positions of local maxima.
    :param half: Half width of the fit (pixels).
    :return: (position, FWHM in pixels, amplitude); NaN where it fails.
    """
    pix = np.array(pix, int)
    n = len(sp)
    offs = np.arange(-half, half + 1)
    idx = pix[:, None] + offs[None, :]
    valid = (idx >= 0) & (idx < n)
    idx = np.clip(idx, 0, n - 1)
    flux = sp[idx]
    ok = valid & (flux > 0)
    flux = np.where(ok, flux, np.nan)
    lflux = np.log(flux)
    weight = np.where(ok, flux ** 2, 0.0)
    xx = offs[None, :].astype(float)
    # weighted least squares for a + b x + c x^2, in closed form
    s0 = np.nansum(weight, axis=1)
    s1 = np.nansum(weight * xx, axis=1)
    s2 = np.nansum(weight * xx ** 2, axis=1)
    s3 = np.nansum(weight * xx ** 3, axis=1)
    s4 = np.nansum(weight * xx ** 4, axis=1)
    t0 = np.nansum(np.where(ok, weight * lflux, 0), axis=1)
    t1 = np.nansum(np.where(ok, weight * lflux * xx, 0), axis=1)
    t2 = np.nansum(np.where(ok, weight * lflux * xx ** 2, 0), axis=1)
    mat = np.stack([np.stack([s0, s1, s2], -1),
                    np.stack([s1, s2, s3], -1),
                    np.stack([s2, s3, s4], -1)], -2)
    rhs = np.stack([t0, t1, t2], -1)
    pos = np.full(len(pix), np.nan)
    fwhm = np.full(len(pix), np.nan)
    amp = np.full(len(pix), np.nan)
    good = ok.sum(axis=1) >= 3
    if good.any():
        det = np.linalg.det(mat[good])
        good2 = np.where(good)[0][np.abs(det) > 1e-12]
        if len(good2):
            sol = np.linalg.solve(mat[good2], rhs[good2][..., None])[..., 0]
            a, b, c = sol[:, 0], sol[:, 1], sol[:, 2]
            # a peak: the parabola opens downwards, vertex inside the window
            fine = c < 0
            dx = np.where(fine, -b / (2 * c), np.nan)
            fine &= np.abs(dx) < half + 0.5
            pos[good2[fine]] = pix[good2[fine]] + dx[fine]
            sig = np.sqrt(-1 / (2 * c[fine]))
            fwhm[good2[fine]] = 2.3548 * sig
            amp[good2[fine]] = np.exp(a[fine] - b[fine] ** 2 / (4 * c[fine]))
    return pos, fwhm, amp


def running_floor(sp: np.ndarray, width: int) -> np.ndarray:
    """Low envelope of a spectrum: running minimum, then smoothed.

    :param sp: Spectrum (no NaNs).
    :param width: Window width (pixels, made odd).
    :return: Low envelope.
    """
    width = max(3, int(width) | 1)
    low = ndimage.minimum_filter1d(sp, width, mode='nearest')
    return ndimage.uniform_filter1d(low, width, mode='nearest')


def dominant_period(sp: np.ndarray) -> float:
    """Period of the comb (pixels) from the autocorrelation of the order.

    :param sp: FP spectrum of one order.
    :return: Period in pixels (NaN when none is found).
    """
    good = np.isfinite(sp)
    if good.sum() < 50:
        return np.nan
    spec = fill_nans(sp)
    spec = spec - ndimage.uniform_filter1d(spec, 101, mode='nearest')
    spec[~good] = 0
    n = len(spec)
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    fspec = np.fft.rfft(spec, nfft)
    acorr = np.fft.irfft(np.abs(fspec) ** 2, nfft)[: n // 4]
    acorr /= acorr[0] if acorr[0] != 0 else 1
    # the first local maximum that is at least half the strongest one (a
    # comb sampled at a non-integer period beats at twice its period)
    diff = np.diff(acorr)
    start = np.argmax(diff > 0) if np.any(diff > 0) else 1
    if start >= len(acorr) - 2:
        return np.nan
    peaks = np.where((acorr[1:-1] > acorr[:-2])
                     & (acorr[1:-1] >= acorr[2:]))[0] + 1
    peaks = peaks[peaks >= start]
    if len(peaks) == 0:
        return np.nan
    strong = peaks[acorr[peaks] > 0.5 * acorr[peaks].max()]
    lag = int(strong[0])
    if lag <= 1 or lag >= len(acorr) - 1:
        return np.nan
    # parabolic refinement of the lag
    y0, y1, y2 = acorr[lag - 1], acorr[lag], acorr[lag + 1]
    den = y0 - 2 * y1 + y2
    frac = 0.5 * (y0 - y2) / den if den != 0 else 0.0
    return lag + frac


def _empty_comb(npix: int, key: str) -> FPComb:
    """An order without a usable comb.

    :param npix: Number of pixels in the order.
    :param key: Language entry explaining why.
    :return: FPComb with ok=False.
    """
    return FPComb(np.zeros(0), np.zeros(0, int), np.zeros(0), np.zeros(0),
                  np.array([np.nan]), np.array([np.nan]), (0.0, 1.0), npix,
                  ok=False, note=str(textentry(key)))


def find_fp_peaks(sp: np.ndarray, kdeg: int = 5) -> FPComb:
    """Detect the FP peaks of one order and count them along the comb.

    :param sp: FP spectrum of one order.
    :param kdeg: Highest degree of the k(x) model.
    :return: The counted comb (ok=False with a note when none is found).
    """
    sp = np.array(sp, float)
    npix = len(sp)
    period = dominant_period(sp)
    if not np.isfinite(period) or period < 2.5:
        # note: no comb period found
        return _empty_comb(npix, '40-518-01001')
    good = np.isfinite(sp)
    spec = fill_nans(sp)
    background = running_floor(spec, int(2 * period) + 1)
    spec = spec - background
    spec[~good] = 0
    smooth = ndimage.gaussian_filter1d(spec, max(0.5, period / 10))
    # local maxima that are the highest within +-0.45 period
    win = max(3, int(0.9 * period) | 1)
    local_max = ndimage.maximum_filter1d(smooth, win, mode='nearest')
    cand = np.where((smooth == local_max) & (smooth > 0))[0]
    cand = cand[(cand > 1) & (cand < npix - 2)]
    if len(cand) < MIN_FP_PEAKS:
        # note: fewer than 10 FP peaks
        return _empty_comb(npix, '40-518-01002')
    # reject peaks far below their neighbours (noise between real peaks)
    env = ndimage.maximum_filter1d(smooth, int(6 * period) | 1,
                                   mode='nearest')
    cand = cand[smooth[cand] > 0.15 * env[cand]]
    # also reject peaks next to NaNs (truncated)
    near_nan = ndimage.binary_dilation(~good,
                                       iterations=max(2, int(period / 2)))
    cand = cand[~near_nan[cand]]
    if len(cand) < MIN_FP_PEAKS:
        # note: fewer than 10 FP peaks
        return _empty_comb(npix, '40-518-01002')
    # centroids: half-width of the fit from the line width (FWHM ~ P/2 for
    # a low-finesse etalon, a few pixels for a high-finesse one)
    half = 1
    pos, fwhm, amp = subpixel_peaks(spec, cand, half)
    fw_med = mp.nanmedian(fwhm)
    if np.isfinite(fw_med) and fw_med > 4:
        half = int(min(np.floor(period / 4), max(1, round(fw_med / 2.5))))
        pos, fwhm, amp = subpixel_peaks(spec, cand, half)
    keep = np.isfinite(pos) & np.isfinite(amp) & (amp > 0)
    x, fw, amp = pos[keep], fwhm[keep], amp[keep]
    order = np.argsort(x)
    x, fw, amp = x[order], fw[order], amp[order]
    # local period P(x), then remove extra peaks that break the count (one
    # at a time; noise where the FP fades out can give many)
    for _ in range(len(x)):
        if len(x) < MIN_FP_PEAKS:
            # note: fewer than 10 FP peaks after cleaning
            return _empty_comb(npix, '40-518-01003')
        diff = np.diff(x)
        xmid = 0.5 * (x[1:] + x[:-1])
        sel = (diff > 0.6 * period) & (diff < 1.4 * period)
        if sel.sum() < 5:
            # note: comb spacing irregular
            return _empty_comb(npix, '40-518-01004')
        pdeg = 2 if sel.sum() > 30 else 0
        pfit, _ = robust_polyfit(xmid[sel], diff[sel], pdeg, nsig=4)
        ploc = np.polyval(pfit, xmid)
        ratio = diff / ploc
        nstep = np.round(ratio).astype(int)
        bad = (np.abs(ratio - nstep) > 0.3) | (nstep < 1)
        if not bad.any():
            break
        # the worst gap: drop the weaker peak of the pair
        jbad = np.argmax(np.abs(ratio - nstep) * bad + (nstep < 1))
        drop = jbad if amp[jbad] < amp[jbad + 1] else jbad + 1
        x = np.delete(x, drop)
        fw = np.delete(fw, drop)
        amp = np.delete(amp, drop)
    else:
        # note: comb spacing irregular
        return _empty_comb(npix, '40-518-01004')
    # runs of consecutive peaks (steps of at most 2 periods): where the FP
    # fades out (water bands), noise peaks pass the spacing test by chance,
    # but one by one; real peaks come in runs. Then the steps between the
    # runs kept, counted again; a step whose count is unsure splits the
    # comb and the larger part is kept (the neighbouring orders carry the
    # comb over the rest, solver continuity step)
    breaks = np.where(nstep > 2)[0]
    keep = np.zeros(len(x), bool)
    for start, end in zip(np.r_[0, breaks + 1], np.r_[breaks, len(x) - 1]):
        if end - start + 1 >= 5:
            keep[start:end + 1] = True
    x, fw, amp = x[keep], fw[keep], amp[keep]
    while True:
        if len(x) < MIN_FP_PEAKS:
            # note: fewer than 10 FP peaks in runs
            return _empty_comb(npix, '40-518-01005')
        diff = np.diff(x)
        ratio = diff / np.polyval(pfit, 0.5 * (x[1:] + x[:-1]))
        nstep = np.round(ratio).astype(int)
        unsure = np.where((np.abs(ratio - nstep) > 0.3) | (nstep < 1))[0]
        if not len(unsure):
            break
        jbad = unsure[0]
        if jbad + 1 >= len(x) - jbad - 1:
            part = slice(0, jbad + 1)
        else:
            part = slice(jbad + 1, None)
        x, fw, amp = x[part], fw[part], amp[part]
    k = np.concatenate([[0], np.cumsum(nstep)])
    # smooth model k(x); reject peaks that do not follow it
    x0, xs = 0.5 * npix, 0.5 * npix
    deg = int(min(kdeg, max(1, len(x) // 10)))
    kfit, keep = robust_polyfit((x - x0) / xs, k, deg, nsig=5)
    res = k - np.polyval(kfit, (x - x0) / xs)
    keep &= np.abs(res) < 0.15
    if keep.sum() < MIN_FP_PEAKS:
        # note: comb count inconsistent
        return _empty_comb(npix, '40-518-01006')
    x, k, amp, fw = x[keep], k[keep], amp[keep], fw[keep]
    k = k - k[0]
    kfit = np.polyfit((x - x0) / xs, k, deg)
    period_px = mp.nanmedian(np.diff(x) / np.diff(k))
    # note: {0} peaks, period {1:.2f} px
    note = str(textentry('40-518-01007', args=[len(x), period_px]))
    return FPComb(x=x, k=k, amp=amp, fwhm=fw, period_fit=pfit, kfit=kfit,
                  kscale=(x0, xs), npix=npix, ok=True, note=note)


def _empty_lines(key: str, noise: float = np.nan) -> HCLines:
    """An order without HC lines.

    :param key: Language entry explaining why.
    :param noise: Noise of the order, when known.
    :return: HCLines with ok=False.
    """
    empty = np.zeros(0)
    return HCLines(empty, empty, empty, empty, noise=noise, ok=False,
                   note=str(textentry(key)))


def find_hc_lines(sp: np.ndarray, nmax: int = 150, nsig: float = 8.0,
                  width_hint: Optional[float] = None) -> HCLines:
    """Emission lines of one order: position, amplitude, width.

    The background is a running median; the noise a MAD of what is left
    once lines are masked. Lines must be nsig above the noise and have a
    width consistent with the order's median; they are sorted by
    amplitude, brightest first (nmax at most).

    :param sp: HC spectrum of one order.
    :param nmax: Most lines kept.
    :param nsig: Detection threshold (noise units).
    :param width_hint: Expected FWHM (pixels) for the background window.
    :return: The lines (ok=False with a note when none is found).
    """
    sp = np.array(sp, float)
    npix = len(sp)
    good = np.isfinite(sp)
    if good.sum() < MIN_HC_PIXELS:
        # note: no valid pixels
        return _empty_lines('40-518-01008')
    spec = fill_nans(sp)
    if width_hint is None:
        wbg = 31
    else:
        wbg = int(max(15, 8 * width_hint)) | 1
    background = ndimage.median_filter(spec, wbg, mode='nearest')
    background = ndimage.uniform_filter1d(background, wbg, mode='nearest')
    hpass = spec - background
    hpass[~good] = 0
    # noise from the pixels that are not in lines
    mad = mp.nanmedian(np.abs(hpass[good]))
    quiet = good & (np.abs(hpass) < 5 * 1.4826 * mad)
    if quiet.sum() > 50:
        noise = 1.4826 * mp.nanmedian(np.abs(hpass[quiet]))
    else:
        noise = mad
    if not np.isfinite(noise) or noise <= 0:
        noise = mp.nanstd(hpass[good])
    cand = np.where((hpass > np.roll(hpass, 1))
                    & (hpass >= np.roll(hpass, -1))
                    & (hpass > nsig * noise))[0]
    near_nan = ndimage.binary_dilation(~good, iterations=3)
    cand = cand[(cand > 2) & (cand < npix - 3) & ~near_nan[cand]]
    if len(cand) == 0:
        # note: no line above threshold
        return _empty_lines('40-518-01009', noise)
    pos, fwhm, amp = subpixel_peaks(hpass, cand, 1)
    keep = np.isfinite(pos) & np.isfinite(fwhm) & (amp > 0)
    pos, fwhm, amp = pos[keep], fwhm[keep], amp[keep]
    if len(pos) >= 5:
        med = mp.nanmedian(fwhm)
        # refit with a wider window for well-sampled lines
        if med > 3.5:
            half = int(max(1, round(med / 2.5)))
            outs = subpixel_peaks(hpass, np.round(pos).astype(int), half)
            pos2, fwhm2, amp2 = outs
            ok2 = np.isfinite(pos2) & np.isfinite(fwhm2) & (amp2 > 0)
            pos, fwhm, amp = pos2[ok2], fwhm2[ok2], amp2[ok2]
            med = mp.nanmedian(fwhm)
        sel = (fwhm > 0.6 * med) & (fwhm < 1.6 * med)
        pos, fwhm, amp = pos[sel], fwhm[sel], amp[sel]
    # peak flux close to the fitted amplitude (no hot pixels, no blends)
    ipos = np.clip(np.round(pos).astype(int), 0, npix - 1)
    ratio = hpass[ipos] / amp
    sel = (ratio > 0.6) & (ratio < 1.4)
    pos, fwhm, amp = pos[sel], fwhm[sel], amp[sel]
    order = np.argsort(-amp)[:nmax]
    pos, fwhm, amp = pos[order], fwhm[order], amp[order]
    # note: {0} lines
    note = str(textentry('40-518-01010', args=[len(pos)]))
    return HCLines(x=pos, amp=amp, fwhm=fwhm, snr=amp / noise, noise=noise,
                   ok=len(pos) > 0, note=note)


# =============================================================================
# Start of code
# =============================================================================
if __name__ == '__main__':
    print('Hello World!')

# =============================================================================
# End of code
# =============================================================================
