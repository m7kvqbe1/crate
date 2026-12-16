import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import stft

from crate_sort.mix.dsp import CROSSOVERS

CHROMA_SIZE = 4096
CHROMA_HOP = 1024
CHROMA_BAND = (100.0, 4000.0)
SUSTAIN_FRAMES = 9
STRIKE_BINS = 17
HEARD_DB = 12.0
MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
KEY_PROFILES = np.array([np.roll(shape, tonic) for shape in (MAJOR, MINOR) for tonic in range(12)])


def bass_share(frequencies: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + (frequencies / CROSSOVERS[0]) ** 4)


def registers(signal: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    first, last = (int(round(edge * rate)) for edge in (edges[0], edges[-1]))
    excerpt = np.asarray(signal[first:last], dtype=np.float64)
    frequencies, times, spectrum = stft(excerpt, fs=rate, nperseg=CHROMA_SIZE, noverlap=CHROMA_SIZE - CHROMA_HOP)
    rows = frequencies <= CHROMA_BAND[1] * 1.1
    magnitude = np.abs(spectrum[rows])
    sustained = median_filter(magnitude, size=(1, SUSTAIN_FRAMES), mode="nearest")
    struck = median_filter(magnitude, size=(STRIKE_BINS, 1), mode="nearest")
    kept = magnitude * sustained**2 / np.maximum(sustained**2 + struck**2, 1e-12)
    band = (frequencies[rows] >= CHROMA_BAND[0]) & (frequencies[rows] <= CHROMA_BAND[1])
    classes = np.round(12 * np.log2(frequencies[rows][band] / 440.0)).astype(int) % 12
    share = bass_share(frequencies[rows][band])[:, None]
    folded = np.stack([np.eye(12)[classes].T @ (kept[band] * weight) for weight in (share, 1.0 - share)])
    owners = np.searchsorted(edges - edges[0], times, side="right") - 1
    return np.array([folded[:, :, owners == bar].sum(axis=2) for bar in range(len(edges) - 1)]).reshape(-1, 2, 12)


def harmonic_chroma(signal: np.ndarray, rate: int, edges: np.ndarray) -> np.ndarray:
    return registers(signal, rate, edges).sum(axis=1)


def played_together(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    totals = first.sum(axis=1), second.sum(axis=1)
    return np.minimum(*totals) > 10 ** (-HEARD_DB / 20) * np.maximum(*totals)


def key_fit(chroma: np.ndarray) -> float:
    spread = float(np.std(chroma))
    if spread <= 0:
        return 0.0
    profiles = (KEY_PROFILES - KEY_PROFILES.mean(axis=1, keepdims=True)) / KEY_PROFILES.std(axis=1, keepdims=True)
    return float(np.max(profiles @ ((chroma - chroma.mean()) / spread)) / len(chroma))


def clash(first: np.ndarray, second: np.ndarray) -> float:
    return min(key_fit(first), key_fit(second)) - key_fit(first + second)
