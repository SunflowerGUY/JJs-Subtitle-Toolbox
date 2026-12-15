"""Drift correction for the Subtitle Toolbox's Drift Workspace (Adrian, 2 Nov 2026,
from "Correcting frame-rate mismatch on Subtitle Files" in DOCS).

Subtitles that start in time but drift further out as the film goes on need
their times stretched, not only moved. Each reference point says where a
moment in the subtitle file (s, seconds) really is in the film (f). The
correction is the straight line f = a + b*s that fits the points best, or,
when the timing jumps partway (a scene cut from one release and not the
other), one line for each part, all with the same b.

Reference points come from the film's speech (measure(): the syllable rhythm
Find Timing listens for, matched one stretch of the film at a time) or by
hand (the Timing Workspace's offset at the playhead).

Every progressive drift isn't a frame-rate mismatch: b is worked out from the
points first, and only called a frame-rate mismatch when it lands on one of
the known ratios (25 / 23.976 and so on).
"""

import math
import subprocess

import numpy as np

import toolbox_sound as ts

STEP = 0.1          # the rhythm has a value every 0.1 s
REACH = 120.0       # the whole-film search, seconds either way
WINDOW_REACH = 30.0  # each stretch's search, around where the last one was
# A long run of stretches that all failed, searched as one group this far either way, past
# REACH (9 Nov 2026: Chalk N Duster's copy lacks 3 minutes, more than REACH, 15 minutes in, and
# the rest of the film never matched). Run only for a run of RESCUE_STRETCHES or more, and kept
# only if RESCUE_HITS of them, and a third of the run, then match on their own near that shift.
RESCUE_REACH = 600.0
RESCUE_STRETCHES = 4
RESCUE_HITS = 3
RESCUE_STANDOUT = 5.0  # the group's best, in spreads above the average of the whole search
ONE_POINT_SHARE = 0.25   # a lone speech point must cover this share of the lines to be trusted (see fit)
STANDOUT = 4.0      # with nothing clear, the whole film's best must stand this many spreads out
UNSURE_SCATTER = 3.0  # points typically further than this (s) from the fit: the lines don't match
# Each point refined on its lines' first REFINE_HEAD seconds only (Adrian, 6 Nov 2026): a
# line stays up after its speech ends, so matching whole lines left them 0.29 s early on the
# median against where Adrian put them by hand (7 films); matching their first second, 0.00 s.
# None leaves the points as matched on whole lines (v0.3); v0.4 sets 1.0.
REFINE_HEAD = None
REFINE_REACH = 1.0  # how far the refining may move a point, seconds either way

# b values a frame-rate mismatch gives: (b, what it means). b = film time / subtitle time.
FRAME_RATES = [
    (25 / 23.976, "timed for a 25 fps (PAL) copy; this film runs at 23.976 fps"),
    (23.976 / 25, "timed for a 23.976 fps copy; this film is a 25 fps (PAL) copy"),
    (25 / 24, "timed for a 25 fps (PAL) copy; this film runs at 24 fps"),
    (24 / 25, "timed for a 24 fps copy; this film is a 25 fps (PAL) copy"),
    (24 / 23.976, "timed for a 24 fps copy; this film runs at 23.976 fps (or 30 against 29.97)"),
    (23.976 / 24, "timed for a 23.976 fps copy; this film runs at 24 fps (or 29.97 against 30)"),
    (29.97 / 25, "timed for a 29.97 fps (NTSC) copy; this film is a 25 fps (PAL) copy"),
    (25 / 29.97, "timed for a 25 fps (PAL) copy; this film is a 29.97 fps (NTSC) copy"),
]
NOISY_OFFSET_MAX = 0.3   # an offset under the points' scatter counts as none, up to this (s): see fit()
NOISY_SCATTER = 0.15     # points typically this far (s) from the fit: say the scatter is the measuring's
_RATE_MATCH = 3e-4 # b within 0.03% of a ratio counts as that ratio (2 s over 2 hours)


class DriftError(Exception):
    pass


# ---------------------------------------------------------------- the speech

def speech_rhythm(ffmpeg, film, track=0, on_start=None, pan=None, run_kwargs=None, on_errors=None):
    """The film's speech rhythm, 10 values a second (numpy), or None if the
    sound is too short to use. How: see match_speech in the Toolbox (from
    Little Freddy): the 300-3000 Hz band's loudness rising and falling 3-8
    times a second, its strength taken every 0.1 s, centred on its median."""
    cmd = [ffmpeg, "-hide_banner", "-v", "error", "-i", film, "-map", f"0:a:{track}", "-vn",
           "-ac", "1", "-af", ts.KEEP_TIME + "," + (pan + "," if pan else "") + "highpass=f=300,lowpass=f=3000,aresample=8000,"
           "aeval=val(0)*val(0),lowpass=f=40,aresample=100", "-f", "f32le", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL, **(run_kwargs or {}))
    if on_start:
        on_start(proc)
    out, err = proc.communicate(timeout=3600)
    if on_errors:
        on_errors(err.decode("utf-8", "replace"))
    if proc.returncode != 0 or len(out) < 4 * 6000:
        return None
    power = np.frombuffer(out[:len(out) // 4 * 4], dtype="<f4").astype(np.float64)
    x = np.log(np.maximum(power, 0.0) + 1e-12)
    # The 3-8 Hz rhythm of the log power: a band-pass biquad (RBJ, 100 samples a second).
    w0 = 2 * math.pi * math.sqrt(3 * 8) / 100
    alpha = math.sin(w0) / (2 * (math.sqrt(3 * 8) / 5))
    a0 = 1 + alpha
    b0, b2, a1, a2 = alpha / a0, -alpha / a0, -2 * math.cos(w0) / a0, (1 - alpha) / a0
    y = _biquad(x, b0, b2, a1, a2)
    n = len(y) // 10
    if n < 600:
        return None
    energy = (y[:n * 10] ** 2).reshape(n, 10).mean(axis=1)
    rhythm = np.log(np.sqrt(energy) + 1e-6)
    return np.clip(rhythm - np.median(rhythm), -3.0, 3.0)


def _biquad(x, b0, b2, a1, a2):
    """y[n] = b0 x[n] + b2 x[n-2] - a1 y[n-1] - a2 y[n-2], in plain Python
    (a recursive filter can't be done a whole array at a time)."""
    out = np.empty_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for k, v in enumerate(x.tolist()):
        y = b0 * v + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, y
        out[k] = y
    return out


class Speech:
    """The rhythm made ready for scoring: how much speech falls inside lines
    placed at given times."""

    def __init__(self, rhythm):
        self.n = len(rhythm)
        self.prefix = np.concatenate(([0.0], np.cumsum(rhythm - rhythm.mean())))

    def scores(self, starts, ends, lags):
        """For each lag (in steps of 0.1 s): the speech inside the lines
        [starts, ends) (seconds, numpy) moved by it, per tenth of a second of line."""
        a = np.round(starts / STEP).astype(np.int64)
        b = np.round(ends / STEP).astype(np.int64)
        keep = b > a
        a, b = a[keep], b[keep]
        covered = max(1, int((b - a).sum()))
        out = np.empty(len(lags))
        for k in range(0, len(lags), 256):   # a block of lags at a time, to keep the arrays small
            lag = lags[k:k + 256, None]
            hi = self.prefix[np.clip(b[None, :] + lag, 0, self.n)]
            lo = self.prefix[np.clip(a[None, :] + lag, 0, self.n)]
            out[k:k + 256] = (hi - lo).sum(axis=1) / covered
        return out

    def best(self, starts, ends, centre=0.0, reach=REACH, check=True):
        """(shift in seconds, peak height, clear, sure) for the lines moved to
        fit the speech, searched within centre +- reach; None if there's no
        clear best. The same test as Find Timing's: the best stands 3 spreads
        above the average and clear of every other shift more than 1 s away.
        check=False skips the test (a short search, close to a known answer)."""
        steps = int(round(reach / STEP))
        mid = int(round(centre / STEP))
        lags = np.arange(mid - steps, mid + steps + 1)
        scores = self.scores(starts, ends, lags)
        best = int(np.argmax(scores))
        avg, spread = scores.mean(), scores.std() or 1e-9
        far = np.abs(np.arange(len(scores)) - best) > 10
        clear = (scores[best] - scores[far].max()) / spread if far.any() else 0.0
        # A best at the very end of the search is the search's limit, not the film's (9 Nov 2026:
        # Pennies From Heaven's SRT got +30.0 s, WINDOW_REACH exactly, and moved with the limit).
        if check and ((scores[best] - avg) / spread < 3 or clear < 0.3 or best in (0, len(scores) - 1)):
            return None
        # Between the tenths: the top of a parabola through the best and its neighbours.
        nudge = 0.0
        if 0 < best < len(scores) - 1:
            left, top, right = scores[best - 1], scores[best], scores[best + 1]
            bend = left - 2 * top + right
            if bend < 0:
                nudge = max(-0.5, min(0.5, 0.5 * (left - right) / bend))
        return (lags[best] + nudge) * STEP, float(scores[best]), float(clear), clear >= 1.0

    def standout(self, starts, ends, centre=0.0, reach=REACH):
        """(shift, how many spreads the best stands above the average) for the lines,
        without best()'s test of standing clear of the other shifts."""
        steps = int(round(reach / STEP))
        lags = np.arange(int(round(centre / STEP)) - steps, int(round(centre / STEP)) + steps + 1)
        scores = self.scores(starts, ends, lags)
        k = int(np.argmax(scores))
        return lags[k] * STEP, float((scores[k] - scores.mean()) / (scores.std() or 1e-9))

    def each(self, starts, ends):
        """The speech inside each line placed at [starts, ends) (seconds, numpy)."""
        a = np.clip(np.round(starts / STEP).astype(np.int64), 0, self.n)
        b = np.clip(np.round(ends / STEP).astype(np.int64), 0, self.n)
        return self.prefix[b] - self.prefix[a]

    def near(self, starts, ends, guess, near=3.0, wide=60.0):
        """The shift within guess +- near that fits the speech best, or None unless
        it stands 2 spreads above the average of the wider search (guess +- wide)
        and is a true peak, not the edge of the narrow search."""
        steps, mid = int(round(wide / STEP)), int(round(guess / STEP))
        lags = np.arange(mid - steps, mid + steps + 1)
        scores = self.scores(starts, ends, lags)
        close = np.abs(lags - mid) <= int(round(near / STEP))
        best = int(np.flatnonzero(close)[np.argmax(scores[close])])
        if abs(lags[best] - mid) >= int(round(near / STEP)):
            return None
        if (scores[best] - scores.mean()) / (scores.std() or 1e-9) < 2.0:
            return None
        return lags[best] * STEP


# ---------------------------------------------------------------- measuring

def window_length(duration):
    """Each stretch measured on its own: a twentieth of the film, 2 to 5 minutes (5-minute
    stretches followed Autumn Leaves' uneven drift best; 10 minutes blurred it)."""
    return max(120.0, min(300.0, duration / 20))


def rescue(speech, points, missed, b0, lines_of):
    """Where a long run of stretches all failed, look for the run as one group further away
    than the stretches were searched, and add a point for each stretch that then matches on
    its own. Returns the stretches still unmatched. See RESCUE_REACH."""
    known = sorted(p["s"] for p in points)
    runs, run = [], []
    for item in missed:
        if run and any(run[-1][2] < x < item[2] for x in known):
            runs.append(run)
            run = []
        run.append(item)
    if run:
        runs.append(run)
    left = []
    for run in runs:
        if len(run) < RESCUE_STRETCHES or not points:
            left += run
            continue
        mid = run[len(run) // 2][2]
        ref = min(points, key=lambda p: abs(p["s"] - mid))
        guess = ref["f"] - b0 * ref["s"]
        # Not Speech.best's test: over so long a group a scale a hair out, or a small jump inside
        # it, spreads the peak into several close together. The best need only stand clear of
        # everything further off than each stretch will be searched.
        steps, centre = int(round(RESCUE_REACH / STEP)), int(round(guess / STEP))
        lags = np.arange(centre - steps, centre + steps + 1)
        scores = speech.scores(np.concatenate([r[0] for r in run]) * b0, np.concatenate([r[1] for r in run]) * b0, lags)
        top = int(np.argmax(scores))
        spread = scores.std() or 1e-9
        far = np.abs(lags - lags[top]) > int(round(WINDOW_REACH / STEP))
        shift = lags[top] * STEP
        if (scores[top] - scores.mean()) / spread < RESCUE_STANDOUT or (scores[top] - scores[far].max()) / spread < 1.0 \
                or top in (0, len(scores) - 1) or abs(shift - guess) < REACH:
            left += run
            continue
        hits = [(r, speech.best(r[0] * b0, r[1] * b0, shift, WINDOW_REACH)) for r in run]
        good = [(r, h) for r, h in hits if h is not None]
        if len(good) < max(RESCUE_HITS, len(run) / 3):
            left += run
            continue
        taken = {id(r) for r, _h in good}
        # The rest get a second look, but not one beyond the first or last that matched: there the
        # stretch holds the jump itself, and half-way between the two sides means nothing. (A point
        # made there hid the jump's real place: Chalk N Duster's missing scene came out 5 minutes late.)
        ends_of = [r[2] for r, _h in good]
        left += [r for r in run if id(r) not in taken and min(ends_of) < r[2] < max(ends_of)]
        for r, h in good:
            points.append({"s": r[2], "f": b0 * r[2] + h[0], "sure": h[3], "lines": len(r[0]), "source": "speech"})
            lines_of[id(points[-1])] = (r[0], r[1])
    points.sort(key=lambda p: p["s"])
    return left


def measure(speech, cues, duration, progress=None, stop=None, force=None):
    """Reference points from the speech: [{"s", "f", "sure", "lines", "source"}].
    cues: [(start, end)] as in the subtitle file. First the whole film is
    tried at each known frame-rate ratio (and at none), to know roughly where
    the lines belong; then each stretch is matched on its own, close to there.
    force=(b, shift) skips that first step and starts from the given ratio and
    shift (measure_best uses it to start again)."""
    starts = np.array([c[0] for c in cues], dtype=float)
    ends = np.array([c[1] for c in cues], dtype=float)
    if len(starts) < 10:
        raise DriftError("There are too few lines to measure.")
    trials = [1.0] + [b for b, _what in FRAME_RATES]
    found = []
    for k, b in enumerate(trials if force is None else []):
        if stop and stop():
            return None
        if progress:
            progress(f"Trying the whole film at {_ratio_words(b)}...", k / (len(trials) + 10))
        hit = speech.best(starts * b, ends * b)
        if hit:
            found.append((hit[1], b, hit[0]))
    if force is not None:
        b0, a0 = force
    else:
        b0, a0 = (max(found)[1], max(found)[2]) if found else (1.0, 0.0)

    length = window_length(duration or float(ends.max()))
    points, missed = [], []
    lines_of = {}   # id(point): (starts, ends) of the lines it was matched on, for refine()
    centre = a0
    edges = np.arange(0.0, float(starts.max()) + length, length)
    for k, lo in enumerate(edges):
        if stop and stop():
            return None
        if progress:
            progress(f"Matching stretch {k + 1} of {len(edges)} to the speech...",
                     (len(trials) + 10 * k / len(edges)) / (len(trials) + 10))
        pick = (starts >= lo) & (starts < lo + length)
        if pick.sum() < 8:
            continue
        s_part, e_part = starts[pick], ends[pick]
        if float((e_part - s_part).sum()) < 20:
            continue
        s_mid = float(np.median(s_part))
        hit = speech.best(s_part * b0, e_part * b0, centre, WINDOW_REACH)
        if hit is None:
            hit = speech.best(s_part * b0, e_part * b0, a0, REACH)
        if hit is None:
            missed.append((s_part, e_part, s_mid))
            continue
        shift, _peak, _clear, sure = hit
        points.append({"s": s_mid, "f": b0 * s_mid + shift, "sure": sure, "lines": int(pick.sum()),
                       "source": "speech"})
        lines_of[id(points[-1])] = (s_part, e_part)
        centre = shift

    missed = rescue(speech, points, missed, b0, lines_of)

    # A second look at the stretches that didn't match clearly (Adrian, 2 Nov 2026: in
    # Autumn Leaves, music under the talking left half the stretches just short of the
    # test, though they agreed with their neighbours). Each is searched only near where
    # its neighbours say it belongs, and kept, as weak, if that spot still stands out.
    # Nothing clear at all, but the whole film stands well out at one shift (Adrian, 8 Nov
    # 2026: The Golden Voyage of Sinbad, its lines in time; the whole film stood 4.6 spreads
    # out at -0.4 s, but its peak was broad, so not "clear", and no 5-minute stretch passed,
    # under the music and effects). That shift is the neighbours' guess for every stretch.
    anchor = None
    if not points and not found and force is None:
        best_z = 0.0
        for b in trials:
            shift, z = speech.standout(starts * b, ends * b)
            if z >= STANDOUT and z > best_z:
                best_z, anchor, b0 = z, shift, b
    still = []
    if len(points) >= 2 or anchor is not None:
        known_s = [p["s"] for p in points] or [0.0]
        known_shift = [p["f"] - b0 * p["s"] for p in points] or [anchor]
        for s_part, e_part, s_mid in missed:
            guess = float(np.interp(s_mid, known_s, known_shift))
            hit = speech.near(s_part * b0, e_part * b0, guess)
            if hit is not None:
                points.append({"s": s_mid, "f": b0 * s_mid + hit, "sure": False, "lines": len(s_part),
                               "source": "speech"})
                lines_of[id(points[-1])] = (s_part, e_part)
            else:
                still.append((s_part, e_part, s_mid))
        points.sort(key=lambda p: p["s"])

    # The ends (Adrian, 2 Nov 2026: Dr Jekyll's copy lacks a 98 s scene 4 1/2 minutes
    # in; the 2 minutes of talk before it matched only weakly, so no point was made there
    # and the whole film was taken to be 98 s out). A stretch before the first point (or
    # after the last) that still hasn't matched is searched widely, and its best shift
    # set against the one its neighbour gives: kept, as an "edge" point, if its lines
    # hold far more speech there (on Dr Jekyll 11 times as much: 1,222 against 106).
    if points:
        first_s, last_s = points[0]["s"], points[-1]["s"]
        for s_part, e_part, s_mid in still:
            if first_s < s_mid < last_s or len(s_part) < 12:
                continue
            ref = points[0] if s_mid <= first_s else points[-1]
            guess = ref["f"] - b0 * ref["s"]
            hit = speech.best(s_part * b0, e_part * b0, guess, REACH, check=False)
            if hit is None or abs(hit[0] - guess) < 1.0:
                continue
            # A best at the very limit of the search isn't a peak (Adrian, 8 Nov 2026: Show Boat's
            # and The Dish's openings both "matched" exactly 120.0 s late, the search's reach).
            if abs(hit[0] - guess) >= REACH - 0.5:
                continue
            # At the end, a shift earlier than the rest means a cut just before these lines,
            # and the cut takes the first of them with it: at least 8 must be left, or the
            # lines that showed it would be the ones cut (Autumn Leaves' closing song, 17
            # lines over 90 s, matched 111 s early: a false cut).
            if s_mid > last_s and hit[0] < guess and (s_part >= s_part.min() + (guess - hit[0])).sum() < 8:
                continue
            # The same at the start, the other way round (Adrian, 8 Nov 2026: Show Boat's opening
            # song, 26 lines, matched 120 s late: a 2-minute "missing scene" after 5 lines, the
            # rest of the song pushed past the lines that follow it). A shift later than the rest
            # means a cut after these lines: the cut has to fit before the next point's lines, and
            # takes any of these it overlaps. Most of them, and at least 8, must be left, or the
            # lines that showed it would be the ones cut. (Dr Jekyll's 42 lines before its cut
            # scene all stay: the next point's lines start 4 1/2 minutes after them.)
            if s_mid < first_s and hit[0] > guess:
                after = max(float(s_part.max()), float(lines_of[id(ref)][0].min()))
                left = int((s_part <= after - (hit[0] - guess)).sum())
                if left < 8 or left < len(s_part) / 2:
                    continue
            there, here = speech.each(s_part * b0 + hit[0], e_part * b0 + hit[0]), \
                speech.each(s_part * b0 + guess, e_part * b0 + guess)
            if there.sum() > 0 and there.sum() >= 3 * max(here.sum(), 0.0) and (there > here).mean() >= 0.65:
                points.append({"s": s_mid, "f": b0 * s_mid + hit[0], "sure": False, "lines": len(s_part),
                               "source": "speech", "edge": True})
                lines_of[id(points[-1])] = (s_part, e_part)
        points.sort(key=lambda p: p["s"])
    if REFINE_HEAD:
        refine(speech, points, lines_of, b0)
    return points


def measure_best(speech, cues, duration, progress=None, stop=None):
    """(points, note): measure(), and when its fit is poor (irregular, or no correction to trust, or
    nothing at all) the whole measurement is run again from the start at each known frame-rate ratio
    and at none, each from a shift of 0, and the best fit that holds up is kept (Adrian, 20 Nov 2026).
    Narnia: the whole-film test picked the right ratio but a false shift of -31 s to start from, so the
    first stretches missed and the rest followed them (6.9 s off). Starting from 0 gave 0.15 s. A fit
    that was already good is left alone. note says what happened ("" when nothing was retried)."""
    points = measure(speech, cues, duration, progress, stop)
    if points is None or (stop and stop()):
        return points, ""

    def judged(pts):
        if not pts:
            return None
        try:
            return fit(pts, duration, speech, cues)
        except (ValueError, np.linalg.LinAlgError):
            return None

    first = judged(points)
    if first is not None and not first.irregular and not first.unsure:
        return points, ""
    ratios = [1.0] + [b for b, _what in FRAME_RATES]

    def cost(model, pts):
        """Scatter, plus 0.1 s for every jump, plus 1 s if a jump rests on a part with fewer than 2 points
        (Narnia, 20 Nov 2026: a lone first point matched 100 s early, and a made-up jump at 14 minutes
        let the fit drop it for 0.15 s against the plain straight line's 0.17 s)."""
        cuts = sorted(model.breaks)
        lone = False
        if cuts:
            edges = [-1e9] + cuts + [1e9]
            for lo, hi in zip(edges[:-1], edges[1:]):
                if sum(1 for q in pts if q.get("on", True) and lo <= q["s"] < hi) < 2:
                    lone = True
        return model.rms + 0.1 * len(cuts) + (1.0 if lone else 0.0)

    best = None
    for k, b in enumerate(ratios):
        if stop and stop():
            return points, ""
        if progress:
            progress(f"The first try didn't fit well. Starting again at {_ratio_words(b)} "
                     f"({k + 1} of {len(ratios)})...", k / len(ratios))
        pts = measure(speech, cues, duration, None, stop, force=(b, 0.0))
        model = judged(pts)
        if model is None or model.irregular or model.unsure or model.used < 3:
            continue
        score = cost(model, pts)
        if best is None or score < best[0]:
            best = (score, pts, b)
    if best is None:
        return points, ""
    return best[1], (f"The first try didn't fit, so it started again at {_ratio_words(best[2])} "
                     f"and that fitted ({len(best[1])} points).")


def refine(speech, points, lines_of, b0, head=None, reach=None):
    """The speech points all moved by one amount: the median of how far each would move for
    its lines' first `head` seconds to fit the speech best, within `reach` of where the whole
    lines put it (Adrian, 6 Nov 2026: a line stays up after its speech has ended, so whole
    lines sit early). The whole lines find where the lines belong and the shape of the drift;
    their starts settle the last few tenths, the same for the whole film, so the shape is
    kept exactly (moving each point by its own amount added a slight slope to 4 of 82 films).
    Points whose best would be the edge of the search don't vote; fewer than 3 votes, no move."""
    head = head or REFINE_HEAD
    reach = reach or REFINE_REACH
    votes = []
    for p in points:
        if id(p) not in lines_of:
            continue
        s_part, e_part = lines_of[id(p)]
        shift = p["f"] - b0 * p["s"]
        hit = speech.best(s_part * b0, np.minimum(e_part, s_part + head) * b0, shift, reach, check=False)
        if hit is not None and abs(hit[0] - shift) < reach - STEP:
            votes.append(hit[0] - shift)
    if len(votes) < 3:
        return
    move = round(float(np.median(votes)), 3)
    for p in points:
        if id(p) in lines_of:
            p["f"] += move
            p["refined"] = move


def _ratio_words(b):
    if b == 1.0:
        return "its own speed"
    return f"{b:.5f} times"


def find_break(speech, cues, model_before, model_after, s_lo, s_hi):
    """Where between s_lo and s_hi (subtitle time) the timing jumps from one
    line's fit to the next: the gap between two lines that puts the most speech
    inside the lines on both sides. None if no line falls between."""
    pick = [c for c in cues if s_lo <= c[0] < s_hi]
    if len(pick) < 2:
        return None
    starts = np.array([c[0] for c in pick])
    ends = np.array([c[1] for c in pick])

    def each(model):
        a, b = model
        lo = np.round((a + b * starts) / STEP).astype(np.int64)
        hi = np.round((a + b * ends) / STEP).astype(np.int64)
        return (speech.prefix[np.clip(hi, 0, speech.n)] - speech.prefix[np.clip(lo, 0, speech.n)])

    before, after = each(model_before), each(model_after)
    # the split k: lines [0, k) on the first fit, [k, n) on the second
    total = np.concatenate(([0.0], np.cumsum(before))) + np.concatenate((np.cumsum(after[::-1])[::-1], [0.0]))
    k = int(np.argmax(total[1:-1])) + 1
    return (ends[k - 1] + starts[k]) / 2


def find_cut(speech, cues, model_before, model_after, s_lo, s_hi, fixed=()):
    """A backward jump: the film lacks a scene the subtitles have (Adrian, 2 Nov 2026:
    Dr Jekyll's copy is missing 98 s, lines 49-76). Returns (first cut line's start,
    [(start, end)] of the lines to leave out), or None.

    The cut lines can't be told by the speech alone: moved either way they land on
    someone else's talking, so they score well both ways. What gives them away is
    overlap: after the cut, a line can't land on film time the part before it already
    uses. So for each place the cut could start, the lines before it go on the first
    fit, the later ones on the second, leaving out any that would land before the
    first part ends; the place that puts the most speech inside the kept lines wins.

    That finds how many lines are cut, but its place can be a few lines out: two groups
    of lines fit the same talking about equally (on Dr Jekyll it chose 15 s late). Your
    own points settle it: fixed = [(s, f)] of hand-made points; a line you placed is
    kept, on the side its film time says."""
    pick = sorted(c for c in cues if s_lo <= c[0] < s_hi)
    if len(pick) < 3:
        return None
    starts = np.array([c[0] for c in pick])
    ends = np.array([c[1] for c in pick])
    (a1, b1), (a2, b2) = model_before, model_after
    first = speech.each(a1 + b1 * starts, a1 + b1 * ends)
    second = speech.each(a2 + b2 * starts, a2 + b2 * ends)
    lead = np.concatenate(([0.0], np.cumsum(first)))
    land = a2 + b2 * starts
    # Your points: (index of the line, True if it's after the cut)
    pins = []
    for ps, pf in fixed:
        j = int(np.argmin(np.abs(starts - ps)))
        if abs(starts[j] - ps) < 0.01:
            pins.append((j, abs(pf - (a2 + b2 * ps)) < abs(pf - (a1 + b1 * ps))))
    best = None
    for k in range(1, len(pick)):
        stop = a1 + b1 * ends[k - 1] - 1.0           # where the first part ends (lines may overlap 1 s at a join)
        kept = land[k:] >= stop
        if any((after and (j < k or not kept[j - k])) or (not after and j >= k) for j, after in pins):
            continue
        score = lead[k] + float(second[k:][kept].sum())
        if best is None or score > best[0]:
            best = (score, k, kept)
    if best is None:
        return None
    _score, k, kept = best
    gone = [(float(starts[k + j]), float(ends[k + j])) for j in np.flatnonzero(~kept)]
    return float(starts[k]), gone


# ---------------------------------------------------------------- fitting

class Model:
    """f = a + b*s, with a different a after each break (subtitle times)."""

    def __init__(self, b, intercepts, breaks):
        self.b = float(b)
        self.intercepts = [float(a) for a in intercepts]
        self.breaks = [float(x) for x in breaks]
        self.kind = ""          # "none", "offset", "frame-rate", "drift"
        self.rate = None        # what a frame-rate ratio means, when b is one
        self.near_rate = None   # (ratio, what it means) when b is a ratio plus a little extra drift
        self.drift_total = 0.0  # how far the scale moves the lines over the whole film (s)
        self.rms = 0.0          # how far the points are from the fit (s)
        self.worst = 0.0
        self.irregular = False
        self.outliers = []      # indexes (in the points given) left out of the fit
        self.follow = None      # (file times, how far each point is off the line): see following()
        self.dropped = []       # [(start, end)] lines in a cut scene: not in this film, left out
        self.weak_share = 0.0   # the share of the points used that are weak speech matches
        self.wander = 0.0       # how much neighbouring points agree in their scatter (-1 to 1)
        self.unsure = False     # too few points for the parts and slope fitted: see fit()
        self.used = 0           # the points the fit used
        self.cuts = []          # [(first, last line start, how many)] for each cut scene

    def part(self, s):
        k = 0
        while k < len(self.breaks) and s >= self.breaks[k]:
            k += 1
        return k

    def line(self, s):
        """The straight line (in parts), without following the points."""
        return self.intercepts[self.part(s)] + self.b * s

    def at(self, s):
        if self.follow is None:
            return self.line(s)
        xs, offs = self.follow
        return self.line(s) + float(np.interp(s, xs, offs))

    def error(self, s):
        """How late a subtitle at s is (+ late), before the correction."""
        return s - self.at(s)

    def apply(self, cues):
        """Copies of `cues` (dicts with start and end, as in the file) moved onto
        the film's times, in time order; each keeps its time in the file as
        "src". A line's end goes with its start, so no line is split by a break."""
        out = []
        gone = {round(s, 3) for s, _e in self.dropped}
        for cue in cues:
            if round(cue["start"], 3) in gone:
                continue        # in a scene this film doesn't have
            start = self.at(cue["start"])
            out.append(dict(cue, start=start, end=start + self.b * (cue["end"] - cue["start"]),
                            src=cue["start"]))
        out.sort(key=lambda c: c["start"])
        return out


def _solve(s, f, w, parts, nparts, b=None):
    """Weighted least squares: (b, intercepts, residuals). parts[i] says which
    part of the film point i is in; b is shared, unless given."""
    cols = [] if b is not None else [s]
    for k in range(nparts):
        cols.append((parts == k).astype(float))
    design = np.column_stack(cols)
    target = f - (b * s if b is not None else 0.0)
    root = np.sqrt(w)
    coef, *_ = np.linalg.lstsq(design * root[:, None], target * root, rcond=None)
    if b is None:
        b, intercepts = coef[0], coef[1:]
    else:
        intercepts = coef
    resid = f - (intercepts[parts] + b * s)
    return float(b), list(intercepts), resid


def _rms(resid, w):
    return float(math.sqrt((w * resid ** 2).sum() / w.sum())) if len(resid) else 0.0


def fit(points, duration, speech=None, cues=None):
    """The best Model for the points that are on, or None with fewer than one.
    Jumps: up to three, each needing two points on both sides, a jump of at
    least half a second and the fit at least twice as close. Points far from
    every fit are left out (Model.outliers). With the speech and the lines,
    each break is placed in the gap between lines where the speech says it is;
    without them, halfway between the points either side."""
    use = [i for i, p in enumerate(points) if p.get("on", True)]
    if not use:
        return None
    order = sorted(use, key=lambda i: points[i]["s"])
    s = np.array([points[i]["s"] for i in order])
    f = np.array([points[i]["f"] for i in order])
    w = np.array([2.0 if points[i]["source"] == "hand" else (1.0 if points[i].get("sure", True) else 0.5)
                  for i in order])
    span = max(duration or 0.0, float(s.max()) if len(s) else 0.0, 1.0)
    keep = np.ones(len(s), dtype=bool)
    # An edge point (see measure) may stand alone on its side of a jump at the very start or end.
    edge = [bool(points[i].get("edge")) for i in order]

    def sizes_ok(trial):
        sizes = np.diff([0] + trial + [len(s)])
        if len(sizes) and sizes[0] == 1 and edge[0]:
            sizes = sizes[1:]
        if len(sizes) and sizes[-1] == 1 and edge[-1]:
            sizes = sizes[:-1]
        return not (sizes < 2).any()

    def solve(cuts, b=None):
        parts = np.searchsorted(np.array(cuts), np.arange(len(s)), side="right") if cuts else np.zeros(len(s), int)
        bb, intercepts, resid = _solve(s[keep], f[keep], w[keep], parts[keep], len(cuts) + 1, b)
        full = f - (np.array(intercepts)[parts] + bb * s)
        return bb, intercepts, full, _rms(resid, w[keep])

    if len(s) == 1:
        model = Model(1.0, [f[0] - s[0]], [])
        model.kind = "offset" if abs(f[0] - s[0]) >= 0.05 else "none"
        model.used = 1
        # One point can't disagree with itself, so nothing has checked it (9 Nov 2026). Not
        # trusted if it's all Measure Drift found and it's only a small part of the lines. A
        # point of your own, or one left on after switching the others off, is your decision.
        # A short clip is one stretch anyway: The Court Jester's 5 minutes, 30 of 97 lines.
        only = points[order[0]]
        model.unsure = (len(points) == 1 and only["source"] == "speech" and cues is not None
                        and only.get("lines", 0) < ONE_POINT_SHARE * len(cues))
        return model

    # A lone stray point is left out first (Adrian, 2 Nov 2026: The Awful Truth #1, 7 of 8
    # points at +13.3 s and one 25 s off; the stray bent the line so far that the test
    # below, which judges each point against the bent line, couldn't see it). A point
    # goes if leaving it out makes the fit at least 3 times closer and it then misses by
    # 8 times the new typical error (and 2 s). Edge points and your own are never taken:
    # one alone on its side of a jump is meant to be (Dr Jekyll). A real jump has two or
    # more points on each side, so taking one of them doesn't close up the fit like this.
    hand = [points[i]["source"] == "hand" for i in order]
    for _lone in range(max(1, len(s) // 4)):
        if keep.sum() < 4:
            break
        _b0, _i0, _r0, rms0 = solve([])
        best = None
        for j in np.flatnonzero(keep):
            if edge[j] or hand[j]:
                continue
            keep[j] = False
            _b1, _i1, r1, rms1 = solve([])
            keep[j] = True
            if best is None or rms1 < best[1]:
                best = (j, rms1, abs(r1[j]))
        if best is None or not (best[1] < rms0 / 3 and best[2] > max(2.0, 8 * best[1])):
            break
        keep[best[0]] = False

    for _round in range(2):
        cuts = []   # point indexes where a new part starts
        b, intercepts, resid, rms = solve(cuts)
        while len(cuts) < 3:
            best = None
            for k in range(1, len(s)):
                if k in cuts:
                    continue
                trial = sorted(cuts + [k])
                if not sizes_ok(trial):
                    continue
                tb, ti, tr, trms = solve(trial)
                where = trial.index(k)
                jump = abs(ti[where + 1] - ti[where])
                if jump >= 0.5 and trms <= rms / 2 and (best is None or trms < best[3]):
                    best = (trial, tb, ti, trms, tr)
            if best is None:
                break
            cuts, b, intercepts, rms, resid = best
        # Points far from the fit (a bad match) are left out, and the fit made again.
        live = np.abs(resid[keep])
        mad = float(np.median(live)) * 1.4826 if len(live) else 0.0
        far = keep & (np.abs(resid) > max(0.6, 5 * mad))
        if not far.any() or keep.sum() - far.sum() < 2:
            break
        keep &= ~far

    # Plain offset: no more than half a second of drift over the whole film.
    rate = None
    if abs(b - 1.0) * span < 0.5:
        b, intercepts, resid, rms = solve(cuts, 1.0)
    else:
        for ratio, what in FRAME_RATES:
            if abs(b / ratio - 1) < _RATE_MATCH:
                rb, ri, rr, rrms = solve(cuts, ratio)
                if rrms <= max(rms * 1.25, rms + 0.05):
                    b, intercepts, resid, rms, rate = rb, ri, rr, rrms, what
                break

    # Far points judged again, now the slope is settled, and from each part's median rather
    # than the fitted line (Adrian, 8 Nov 2026: Show Boat's two weak matches in songs, 0.8 s
    # out of 11, pulled the line towards them, so every point looked scattered and they stayed
    # in. From the median the other nine are within 0.16 s, and those two 0.84 and 0.94 s out).
    settled = 1.0 if abs(b - 1.0) * span < 0.5 else (b if rate else None)
    parts = np.searchsorted(np.array(cuts), np.arange(len(s)), side="right") if cuts else np.zeros(len(s), int)
    for _again in range(2):
        shift = f - b * s
        mid = np.zeros(len(s))
        for n in range(len(cuts) + 1):
            here = keep & (parts == n)
            if here.any():
                mid[parts == n] = np.median(shift[here])
        off = np.abs(shift - mid)
        mad = float(np.median(off[keep])) * 1.4826 if keep.any() else 0.0
        far = keep & (off > max(0.6, 5 * mad))
        if (not far.any() or keep.sum() - far.sum() < 2
                or len(set(parts[keep & ~far])) < len(cuts) + 1):   # every part keeps a point
            break
        keep &= ~far
        b, intercepts, resid, rms = solve(cuts, settled)

    def place(breaks_now):
        """Where each jump falls, from the speech when there is it."""
        out = []
        for n, k in enumerate(cuts):
            where = None
            if speech is not None and cues:
                # A stretch holding the jump is matched to whichever side has more of it, so
                # the jump can lie anywhere between the points either side of those two.
                lo = float(s[k - 2]) if k >= 2 else 0.0
                hi = float(s[k + 1]) if k + 1 < len(s) else float("inf")
                if n:
                    lo = max(lo, out[-1])
                if n + 1 < len(cuts):
                    hi = min(hi, float(s[cuts[n + 1] - 1]))
                where = find_break(speech, cues, (intercepts[n], b), (intercepts[n + 1], b), lo, hi)
            out.append(where if where is not None else breaks_now[n] if breaks_now
                       else (float(s[k - 1]) + float(s[k])) / 2)
        return out

    breaks = place(None)
    if breaks and speech is not None and cues:
        # A stretch holding a jump blurs both sides of it, so each part's offset is
        # measured again from its own lines, now that the jump's place is known,
        # and the jump placed again with those.
        edges = [float("-inf")] + breaks + [float("inf")]
        for n in range(len(intercepts)):
            part = [c for c in cues if edges[n] <= c[0] < edges[n + 1]]
            if len(part) < 8:
                continue
            hit = speech.best(np.array([c[0] for c in part]) * b, np.array([c[1] for c in part]) * b,
                              intercepts[n], 3.0, check=False)
            if hit:
                intercepts[n] = hit[0]
        breaks = place(breaks)

    # A backward jump is a cut scene: its lines are found and left out (see find_cut).
    dropped, cut_list = [], []
    if breaks and speech is not None and cues:
        for n, k in enumerate(cuts):
            if intercepts[n + 1] > intercepts[n] - 1.0:
                continue
            lo = float(s[k - 2]) if k >= 2 else 0.0
            hi = float(s[k + 1]) if k + 1 < len(s) else float("inf")
            if n:
                lo = max(lo, breaks[n - 1])
            if n + 1 < len(cuts):
                hi = min(hi, float(s[cuts[n + 1] - 1]))
            fixed = [(points[i]["s"], points[i]["f"]) for i in order if points[i]["source"] == "hand"]
            found = find_cut(speech, cues, (intercepts[n], b), (intercepts[n + 1], b), lo, hi, fixed)
            if found:
                breaks[n], gone = found
                if gone:
                    dropped += gone
                    cut_list.append((gone[0][0], gone[-1][0], len(gone)))

    model = Model(b, intercepts, breaks)
    model.dropped, model.cuts = dropped, cut_list
    model.rate = rate
    model.rms = rms
    model.worst = float(np.abs(resid[keep]).max()) if keep.any() else 0.0
    model.outliers = [order[i] for i in range(len(s)) if not keep[i]]
    model.irregular = rms > 0.4 or len(model.outliers) * 4 > len(s)
    used = [order[i] for i in range(len(s)) if keep[i]]
    model.weak_share = (sum(1 for i in used if points[i]["source"] == "speech" and not points[i].get("sure", True))
                        / max(1, len(used)))
    # Scatter that wanders (neighbours agree) is the subtitles'; scatter that jumps about is the
    # measuring's. Autumn Leaves (a real wander, shown by Whisper): +0.47; The Spirit of St.
    # Louis (16 of 17 points weak): +0.22.
    live = resid[keep]
    if len(live) >= 5 and live.std() > 0:
        model.wander = float(np.corrcoef(live[:-1], live[1:])[0, 1])
    # The speech is found about 0.1 s after the lines start (Find Timing's matching
    # does the same), so an offset under 0.15 s counts as none. So does one smaller than the
    # points' own scatter, up to 0.3 s (Adrian, 20 Nov 2026: Tea with Mussolini's own subtitles,
    # scatter 0.18 s, were told "0.159 s later: Apply Correction"; the whole lines found -0.05 s,
    # and the 0.16 came from refine()'s fixed nudge): the measuring can't tell it from nothing.
    drift = abs(b - 1.0) * span
    # Not for an irregular fit: its scatter says the lines wander, not that the offset is nothing.
    little = 0.15 if model.irregular else max(0.15, min(NOISY_OFFSET_MAX, rms))
    if rate:
        model.kind = "frame-rate"
    elif drift >= 0.5:
        model.kind = "drift"
    elif cuts or any(abs(a) >= little for a in intercepts):
        model.kind = "offset"
    else:
        model.kind = "none"
    model.drift_total = (b - 1.0) * span
    # A fit with jumps needs points to spare (Adrian, 8 Nov 2026: Spellbound's CRTRN SRT, for
    # another cut, gave 4 weak points up to 4 minutes apart; two were end points, allowed to
    # stand alone across a jump, so 3 parts and a slope, 4 numbers, met all 4 exactly: "within
    # 0.00 s", with a missing scene and a jump). Each part's offset, and the slope if it's
    # measured, takes a point; at least 2 more must check them, or it isn't to be trusted.
    unknowns = len(intercepts) + (0 if rate or model.kind in ("offset", "none") else 1)
    model.used = int(keep.sum())
    model.unsure = len(intercepts) > 1 and model.used - unknowns < 2
    # Or scattered by tens of seconds (the same day: Spellbound's RARBG and AMIABLE SRTs, 8 and 10
    # points, typically 42 and 47 s off any fit, were called "Progressive drift"). Over 113 logged
    # films the right SRTs scatter by 0.65 s at most.
    model.unsure = model.unsure or rms > UNSURE_SCATTER
    if model.kind == "drift":
        # Almost a frame-rate ratio, but with a little real drift of its own that the
        # exact ratio leaves behind (Adrian, 2 Nov 2026: The Sting #3 measured x1.042830
        # against PAL's x1.042709; the exact ratio left a -0.3 to +0.6 s slope). The extra
        # must be tiny beside the ratio's own difference from 1, or a plain drift near
        # 24/23.976 (x1.001) would be called one.
        for ratio, what in FRAME_RATES:
            if abs(b / ratio - 1) < 0.001 and abs(b - ratio) <= 0.05 * abs(ratio - 1):
                model.near_rate = (ratio, what)
                break
    return model


def following(model, points):
    """A copy of the model that follows the points (Adrian, 2 Nov 2026: Autumn Leaves
    drifts unevenly, wandering a second either side of its straight line). Each point
    that's used is met exactly; between points the correction changes evenly, and
    before the first and after the last it keeps that point's distance from the line.
    Measured against Whisper's timing on Autumn Leaves: typical error 0.31 s, against
    0.53 s for the straight line and 0.58 s uncorrected."""
    out = set(model.outliers)
    use = sorted((p["s"], p["f"] - model.line(p["s"])) for n, p in enumerate(points)
                 if p.get("on", True) and n not in out)
    if len(use) < 2:
        return model
    copy = Model(model.b, model.intercepts, model.breaks)
    # "unsure" and "used" too (9 Nov 2026): without them Uneven turned "no correction to trust" into a trusted fit.
    for key in ("kind", "rate", "near_rate", "drift_total", "rms", "worst", "irregular", "outliers",
                "dropped", "cuts", "weak_share", "wander", "unsure", "used"):
        setattr(copy, key, getattr(model, key))
    copy.follow = (np.array([u[0] for u in use]), np.array([u[1] for u in use]))
    return copy


def describe(model, duration):
    """(heading, lines of detail) for the Drift Workspace."""
    if model is None:
        return "No reference points yet", []
    if model.unsure and model.used == 1:
        return ("Only one point found: no correction to trust", [
            "Only one stretch of the lines matched the speech, so nothing can check it, and it isn't offered.",
            "These subtitles are most likely for another cut or release of the film. Try another SRT, add "
            "points of your own, or transcribe the film with Whisper."])
    if model.unsure:
        why = (f"The {model.used} points are typically {model.rms:.0f} s from any fit that can be drawn "
               "through them: the speech matched in scattered places, not along the film."
               if model.rms > UNSURE_SCATTER else
               f"Only {model.used} points were found, and they're far apart. A fit with "
               f"{len(model.breaks)} jump{'s' if len(model.breaks) != 1 else ''} could be drawn through them, "
               "but no point is left over to check it, so it isn't offered.")
        return ("The points don't agree: no correction to trust", [why,
            "These subtitles are most likely for another cut or release of the film. Try another SRT, add "
            "points of your own, or transcribe the film with Whisper."])
    jumps = len(model.breaks)
    heads = {"none": "In sync: nothing to correct",
             "offset": "Constant offset",
             "frame-rate": "Frame-rate mismatch",
             "drift": "Progressive drift"}
    head = heads[model.kind]
    # The error at each end before the correction: a slight drift can sit on a big offset
    # (Adrian, 7 Nov 2026: 0.7 s of drift, but every line 1.2 to 1.9 s early, was called
    # "Nearly in sync ... correcting it is optional").
    ends = (model.error(0.0), model.error((duration or 0.0) / model.b)) if duration else (model.error(0.0),) * 2
    slight = model.kind == "drift" and not model.near_rate and abs(model.drift_total) < 1.0
    # How far out every line is at least: the smaller end, when both ends are out the same way.
    floor = min(abs(e) for e in ends) if ends[0] * ends[1] > 0 else 0.0
    worst_end = max(abs(e) for e in ends)
    synced = slight and worst_end < 0.5             # no line noticeably out
    offset_led = slight and not synced and floor >= 0.3
    if model.kind == "drift" and model.near_rate:
        head = "Frame-rate mismatch, with a little extra drift"
    elif synced:
        # Under a second over the whole film (Adrian, 2 Nov 2026: The Sting #1, 0.6 s
        # over 2 hours, was called "Progressive drift" and looked alarming).
        head = "Nearly in sync: slight drift"
    elif offset_led:
        mean = (ends[0] + ends[1]) / 2
        head = f"Mostly an offset: about {_signed(mean)}, with slight drift"
    elif slight:
        head = "Slight drift"
    scenes = len(model.cuts)
    plain = jumps - scenes
    extras = []
    if scenes:
        extras.append("a scene missing from this film" if scenes == 1 else f"{scenes} scenes missing from this film")
    if plain:
        extras.append(f"{plain} jump{'s' if plain > 1 else ''} in the timing")
    if extras:
        head += ", with " + " and ".join(extras)
    detail = []
    if model.rate:
        detail.append("The subtitles were " + model.rate + ".")
    elif model.kind == "drift" and model.near_rate:
        ratio, what = model.near_rate
        extra = model.b / ratio - 1
        detail.append("The subtitles were " + what + ".")
        detail.append(f"On top of that they drift a further {extra * 100:+.4f}% ({abs(extra) * (duration or 0):.1f} s "
                      f"over the film), which the exact ratio (× {ratio:.6f}) would leave behind. "
                      "It's measured and corrected too.")
    elif synced:
        detail.append(f"Only {abs(model.drift_total):.1f} s of drift over the whole film: correcting it is optional.")
    elif offset_led:
        detail.append(f"Every line is out by more than the drift: {_signed(ends[0])} at the start, {_signed(ends[1])} "
                      f"at the end (only {abs(model.drift_total):.1f} s of drift over the film). Correct it.")
    elif slight:
        detail.append(f"Only {abs(model.drift_total):.1f} s of drift over the whole film, but the lines are "
                      f"{_signed(ends[0])} at the start and {_signed(ends[1])} at the end: worth correcting.")
    first = model.intercepts[0]
    if model.kind in ("frame-rate", "drift"):
        pct = (model.b - 1) * 100
        detail.append(f"Scale: × {model.b:.6f}  ({pct:+.4f}%: the lines are "
                      f"{'stretched' if pct > 0 else 'squeezed'} to fit the film)")
        end = duration or 0.0
        if end and (synced or not slight):   # the other slight drifts say their ends above
            detail.append(f"Error before the correction: {_signed(model.error(0.0))} at the start, "
                          f"{_signed(model.error(end / model.b))} at the end.")
    elif model.kind == "none" and not model.breaks:
        detail.append(f"No offset or drift to correct: the {abs(first):.2f} s found is within what "
                      "the measuring can tell.")
    else:
        detail.append(f"Offset: every line {_moved(first)}.")
    for first, last, count in model.cuts:
        detail.append(f"Missing scene: {count} line{'s' if count > 1 else ''} (about {clock(first)} to {clock(last)} in the "
                      "file) aren't in this film, so they're left out. The count is reliable, but the place can be "
                      "a few lines out: play across it, and if it's wrong, add a point of your own on the first line "
                      "after the gap. A Whisper transcription avoids the guesswork.")
    scenes = {round(first, 3) for first, _last, _n in model.cuts}
    for k, at in enumerate(model.breaks):
        if round(at, 3) in scenes:
            continue            # told above, as a missing scene
        jump = model.intercepts[k + 1] - model.intercepts[k]
        detail.append(f"Jump at {clock(model.at(at))} in the film ({clock(at)} in the file): from there on "
                      f"the lines move a further {abs(jump):.2f} s {'later' if jump > 0 else 'earlier'}.")
    if model.outliers:
        n = len(model.outliers)
        detail.append(f"{n} point{'s' if n > 1 else ''} didn't fit and {'were' if n > 1 else 'was'} left out.")
    detail.append(f"The points sit within {model.worst:.2f} s of the straight line (typically {model.rms:.2f} s).")
    if model.rms >= NOISY_SCATTER and model.kind in ("none", "offset") and not model.irregular:
        # Each point is one 5-minute stretch's average, found to a tenth of a second (Adrian, 20 Nov
        # 2026: Tea with Mussolini's dots ranged over 0.6 s, but with no slope its lines were in time).
        detail.append("The dots scatter more than usual (most films sit within 0.1 s). With no slope across the "
                      "film that is the measuring's, from music or noise under the talking, not the subtitles': "
                      "each dot is a whole stretch's average, not one line.")
    if model.follow is not None:
        # Uneven: the After chart is flat by design (Adrian, 8 Nov 2026: it looked like a perfect
        # result, and Follow the points was taken for an alternative to Fine Timing).
        detail.append(f"Uneven: the correction bends to meet all {len(model.follow[0])} points, so the After "
                      "chart is flat by design. That doesn't prove the timing is right: check the preview "
                      "between points.")
    elif model.irregular and model.weak_share >= 0.6 and model.wander < 0.35:
        # Most points weak (Adrian, 2 Nov 2026: The Spirit of St. Louis, 16 of 17 weak, scattered
        # +-1 s round a 2.1 s offset): the scatter is the measuring's, and following it would put
        # that noise into the subtitles.
        detail.append(f"The points scatter, but {model.weak_share:.0%} of them are weak matches (music or noise "
                      "under the talking) and the scatter has no pattern, so it's most likely the measuring's, "
                      "not the subtitles'. "
                      "Keep Steady, and check a few places in the preview.")
    elif model.irregular:
        detail.append("Irregular: the points don't follow a straight line well. Try The drift is: Uneven, "
                      "and check it in the preview.")
    return head, detail


def uneven_suits(model):
    """Whether The drift is: Uneven suits this fit better than Steady (Adrian, 8 Nov 2026):
    the points wander, and not just from weak matches scattering at random (see describe)."""
    return (model is not None and model.irregular
            and not (model.weak_share >= 0.6 and model.wander < 0.35))


def coverage(cues, duration, model=None):
    """Stretches of the film with no lines (Adrian, 2 Nov 2026: an Abbott and Costello
    SRT was in time but stopped at 1:05:41 of a 1:22:48 film, the first of two CD parts).
    Warns when the lines start late, stop early, or have a hole in the middle, longer
    than 4 minutes or 8% of the film. cues: [(start, end)] as in the file; the model,
    if given, places them in the film. Whether there's talking there isn't guessed:
    the speech rhythm can't tell talking in short bursts (Abbott's chase) from music.
    Returns [(text, from, to)] in film time."""
    if not cues or not duration:
        return []
    b = model.b if model is not None else 1.0
    place = model.at if model is not None else (lambda s: s)
    spans = sorted((place(s), place(s) + (e - s) * b) for s, e in cues)
    least = max(240.0, 0.08 * duration)
    out = []
    first, last = spans[0][0], max(e for _s, e in spans)
    if first >= least:
        out.append((f"The lines start late: none until {clock(first)}. Play the start to check: "
                    "if there's talking, the file may be the second of two parts (CD2).", 0.0, first))
    widest = max(((spans[k + 1][0] - spans[k][1], spans[k][1], spans[k + 1][0]) for k in range(len(spans) - 1)),
                 default=(0.0, 0.0, 0.0))
    if widest[0] >= least:
        out.append((f"A hole with no lines from {clock(widest[1])} to {clock(widest[2])} "
                    f"({widest[0] / 60:.0f} minutes). Play it to check whether lines are missing.",
                    widest[1], widest[2]))
    if duration - last >= least:
        out.append((f"The lines stop early: at {clock(last)}, but the film runs to {clock(duration)} "
                    f"({(duration - last) / 60:.0f} minutes with none). Play the end to check: if there's "
                    "talking, the file may be the first of two parts (CD1) or cut short.", last, duration))
    return out


def unmeasured(points, cues, model, duration):
    """Stretches at the start or end of the film's lines with no points (Adrian, 2 Nov
    2026: Dr Jekyll's first 9 minutes had none, so a scene cut 4 1/2 minutes in went
    unseen, and the chart showed one flat line though the captions only lined up at the
    start). Over 5 minutes, or a tenth of the film. Returns lines of warning."""
    if model is None or not cues or not points:
        return []
    out = set(model.outliers)
    used = sorted(p["f"] for n, p in enumerate(points) if p.get("on", True) and n not in out)
    if not used:
        return []
    gone = {round(s, 3) for s, _e in model.dropped}
    kept = [c for c in cues if round(c[0], 3) not in gone]
    first, last = model.at(kept[0][0]), model.at(kept[-1][1])
    least = max(300.0, 0.1 * (duration or 0.0))
    notes = []
    advice = ("If the captions line up in one part of the film but not in another, the film may have had a scene "
              "cut out: play it, and add a point of your own where a line is out.")
    if used[0] - first >= least:
        notes.append(f"No points in the first {(used[0] - first) / 60:.0f} minutes of the lines ({clock(first)} to "
                     f"{clock(used[0])} in the film), so they weren't checked. " + advice)
    # The middle too (Adrian, 2 Nov 2026: The Spirit of St. Louis had no points from 7:52 to
    # 43:02): over 15 minutes, or 15% of the film, between two points.
    middle = max(900.0, 0.15 * (duration or 0.0))
    wide = max(((used[k + 1] - used[k], used[k], used[k + 1]) for k in range(len(used) - 1)), default=(0, 0, 0))
    if wide[0] >= middle:
        notes.append(f"No points for {wide[0] / 60:.0f} minutes in the middle ({clock(wide[1])} to {clock(wide[2])} "
                     "in the film), so the lines there weren't checked: play a little of it to be sure.")
    if last - used[-1] >= least:
        notes.append(f"No points in the last {(last - used[-1]) / 60:.0f} minutes of the lines ({clock(used[-1])} to "
                     f"{clock(last)} in the film), so they weren't checked. " + advice)
    return notes


THIN_WEAK = 0.5      # thin evidence: at least this share of the points used are weak...
THIN_GAP = 900.0     # ...and the points leave this long (s) unmeasured, or one was left out
STRAY_LINES = 25
STRAY_LOW, STRAY_HIGH = 0.5, 5.0  # a left-out point this far off (s) looks like a stretch out,
                                   # not a wrong match (those are far further out) or noise


def thin_evidence(model, points):
    """Why the measurement has little to go on, in words, or "" (Adrian, 8 Nov 2026,
    Strictly Ballroom; see advice()). Thin: a left-out point 0.5 to 5 s off the fit (a
    stretch that disagrees, not a wrong match), or most points weak with 15 minutes or more
    between two of them. Checked against the log's last measurement of each film and SRT
    (115): before Apply it says so for 8 of the 30 that would otherwise be "save", among
    them Strictly Ballroom and Catch Me If You Can, both timed line by line by Adrian."""
    if model is None or model.unsure:
        return ""
    out = set(model.outliers)
    used = sorted(p["f"] for n, p in enumerate(points) if p.get("on", True) and n not in out)
    # A stretch of fewer than STRAY_LINES lines (the end credits: Tea with Mussolini's last 21, 20 Nov
    # 2026) is too small to show that a stretch is out.
    strays = [(p["f"], p["f"] - model.at(p["s"])) for n, p in enumerate(points)
              if n in out and STRAY_LOW <= abs(p["f"] - model.at(p["s"])) <= STRAY_HIGH
              and p.get("lines", STRAY_LINES) >= STRAY_LINES]
    wide = max(((b - a, a, b) for a, b in zip(used, used[1:])), default=(0.0, 0.0, 0.0))
    weak = model.weak_share >= THIN_WEAK
    why = []
    if weak and (wide[0] >= THIN_GAP or strays):
        n_weak = round(model.weak_share * len(used))
        why.append(f"{n_weak} of the {len(used)} points are weak matches")
    if weak and wide[0] >= THIN_GAP:
        why.append(f"none from {clock(wide[1])} to {clock(wide[2])}")
    for f, e in strays[:2]:
        why.append(f"the point at {clock(f)}, {e:+.1f} s out, was left out as a stray")
    return ", ".join(why)


# Before Fine Timing, not after (Adrian, 9 Nov 2026): Apply Correction sets the nudge back to zero, and
# Fine Timing puts each line it hears on its first word, so a nudge after it would pull them off again.
NUDGE_FIRST = "If the lines are all a little early or late, nudge them first with \u2212100 ms / +100 ms."


def advice(model, points, applied, fine_done, can_fine, correction_on=False):
    """What to do next, after Measure Drift (Adrian, 7 Nov 2026: Shakespeare in Love was
    corrected from 5 minutes out to tenths, and it wasn't said whether Fine Timing was worth it).
    Returns (heading, reason, level), level "ok", "tip" or "look"; or None before a measurement.
    Judged on how far each stretch the fit uses is still out once it's applied."""
    if model is None:
        return None
    if model.unsure:
        return ("Try another SRT",
                ("Only one stretch matched the speech, so" if model.used == 1 else "The few points found don't agree, so")
                + " there's no correction to trust: these subtitles are "
                "most likely for another cut. Another SRT, points of your own, or a Whisper transcription.",
                "look")
    in_sync = model.kind == "none" and not model.breaks
    if fine_done and correction_on and not applied:
        # Measure Drift always measures the lines as they are in the file (Adrian, 20 Nov 2026: after
        # Fine Timing he measured again, saw the first chart and "Next: Apply Correction (4)", and
        # feared the work was lost). It isn't: say so, and say not to apply it.
        return ("Already corrected: save (6 or 7)",
                "This chart shows the times in the file, before the correction and Fine Timing, so it looks "
                "the same as the first time. The lines already have both. Play a line or two in the preview, "
                "then save. Don't apply it again: that would undo Fine Timing.", "ok")
    if not applied and not in_sync:
        return ("Next: Apply Correction (4)",
                "Put the lines onto the fit, then check the After correction chart.", "tip")
    if fine_done:
        return ("Next: save (6 or 7)",
                "Fine Timing is on the lines. Play a line or two in the preview, then save. "
                "A nudge now would move them off their first words.", "ok")
    if model.follow is not None:
        # Uneven meets every point, so what's left at the points is always nil: it can't tell.
        return ("Check the preview, then save (6 or 7)",
                "With Uneven the correction meets every point, so the After chart can't show what's left. "
                "Play a few lines between points in the preview. " + NUDGE_FIRST + " Fine Timing (5) then times each line to its "
                "first spoken word, if some are still out.", "look")
    out = set(model.outliers)
    left = sorted(((p["f"], model.at(p["s"]) - p["f"]) for n, p in enumerate(points)
                   if p.get("on", True) and n not in out), key=lambda q: q[0])
    if not left:
        return None
    worst = max(abs(e) for _f, e in left)
    # A stretch is "out" only beyond the points' own scatter (20 Nov 2026: scatter 0.18 s, worst 0.34 s).
    limit = max(0.3, min(0.6, 2 * model.rms))
    far = [(f, e) for f, e in left if abs(e) >= limit]
    where = ", ".join(clock(f) for f, _e in far[:3]) + (" and more" if len(far) > 3 else "")
    many = f"{len(far)} stretch{'es' if len(far) != 1 else ''}"
    thin = thin_evidence(model, points)
    if worst < limit and thin:
        # Little to go on (Adrian, 8 Nov 2026: Strictly Ballroom said "In sync", but every line
        # from 38:00 to 61:00 was 0.8 s early; 8 of 10 points weak, none from 31:07 to 59:12,
        # and the one point in that stretch, +1.7 s, left out as a stray. He timed all 1,294
        # lines by hand; Fine Timing takes that stretch from 0.79 s out to 0.20 s.)
        if can_fine:
            return ("Recommended: Fine Timing (5)",
                    f"The lines look in time where they were measured, but there was little to go on: {thin}. "
                    "A stretch could still be out without showing here. " + NUDGE_FIRST + " Fine Timing then times every line to its "
                    "first spoken word, so it puts such a stretch right. Then check a line or two and save.",
                    "tip")
        return ("Check the preview before saving",
                f"The lines look in time where they were measured, but there was little to go on: {thin}. "
                "Play a few lines there before saving.", "look")
    if worst < limit:
        return ("Next: save (6 or 7)",
                f"Every stretch is within {worst:.{2 if worst < 0.1 else 1}f} s{'' if in_sync else ' after the correction'}: finer than "
                "anyone watching will notice. Play a line or two. " + NUDGE_FIRST
                + " After that, Fine Timing (5) is optional, for the last tenths.", "ok")
    if worst < 1.0:
        if can_fine:
            return ("Recommended: Fine Timing (5)",
                    f"{many} {'is' if len(far) == 1 else 'are'} still 0.3 to {worst:.1f} s out (around {where}). "
                    + NUDGE_FIRST + " Fine Timing then times every line to its first spoken word, so it puts those right without "
                    "moving the rest. Then check a line there in the preview and save.", "tip")
        return ("Recommended: Advanced Timing Adjustments",
                f"{many} {'is' if len(far) == 1 else 'are'} still 0.3 to {worst:.1f} s out (around {where}). "
                "Time the lines there by hand in Advanced Timing Adjustments, then save.", "tip")
    follow = " Try The drift is: Uneven, as the points wander." if uneven_suits(model) else ""
    return ("Look closer before saving",
            f"{many} {'is' if len(far) == 1 else 'are'} still up to {worst:.1f} s out (around {where}): "
            "play those places in the preview." + follow + " Lines there can be timed by hand in "
            "Advanced Timing Adjustments" + (", or with Fine Timing (5)." if can_fine else "."), "look")


def _signed(seconds):
    if abs(seconds) < 0.05:
        return "in time"
    return f"{abs(seconds):.1f} s {'late' if seconds > 0 else 'early'}"


def _moved(a):
    if abs(a) < 0.0005:
        return "stays put"
    return f"{abs(a):.3f} s {'later' if a > 0 else 'earlier'}"


def clock(seconds):
    seconds = max(0, int(round(seconds)))
    return f"{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"
