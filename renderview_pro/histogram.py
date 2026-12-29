"""Read-only source-value histograms; no color conversion or image mutation."""
from math import ceil, sqrt

import numpy as np

BINS = 128
MAX_SAMPLES = 262144


def read_samples(image, limit=MAX_SAMPLES):
    """Read a bounded regular grid, avoiding a full-frame copy for large buffers."""
    width, height = image.size
    channels = image.channels
    if width < 1 or height < 1 or channels not in {1, 3, 4}:
        raise ValueError('Unsupported pixel buffer')
    stride = max(1, ceil(sqrt(width * height / limit)))
    while ceil(width / stride) * ceil(height / stride) > limit:
        stride += 1
    if stride == 1:
        values = np.empty(width * height * channels, dtype=np.float32)
        image.pixels.foreach_get(values)
        values = values.reshape(-1, channels)
    else:
        columns = ceil(width / stride)
        values = np.empty((ceil(height / stride) * columns, channels), dtype=np.float32)
        offset = 0
        for y in range(0, height, stride):
            row = np.asarray(image.pixels[y * width * channels:(y + 1) * width * channels], dtype=np.float32)
            row = row.reshape(width, channels)[::stride]
            values[offset:offset + len(row)] = row
            offset += len(row)
    rgba = np.ones((len(values), 4), dtype=np.float32)
    if channels == 1:
        rgba[:, :3] = values
    else:
        rgba[:, :channels] = values
    return rgba, width * height


def calculate(rgba, channel='RGB', auto_range=True, bins=BINS):
    """Common RGB count scale; alpha includes transparent pixels, RGB excludes them.

    Source components are used as stored, including premultiplied values. The
    display transform, checkerboard and viewer channel display are not applied.
    Non-finite components are omitted independently and never placed in bins.
    """
    indices = {'RGB': (0, 1, 2), 'R': (0,), 'G': (1,), 'B': (2,), 'A': (3,)}[channel]
    visible = np.isfinite(rgba[:, 3]) & (rgba[:, 3] > 0)
    components = []
    for index in indices:
        values = rgba[:, index] if index == 3 else rgba[visible, index]
        components.append(values[np.isfinite(values)].astype(np.float64, copy=False))
    nonempty = [values for values in components if len(values)]
    minimum = min(float(values.min()) for values in nonempty) if nonempty else None
    maximum = max(float(values.max()) for values in nonempty) if nonempty else None
    low, high = 0.0, 1.0
    if auto_range and channel != 'A' and minimum is not None:
        low, high = min(0.0, minimum), max(1.0, maximum)
    counts = [np.histogram(values, bins=bins, range=(low, high))[0] for values in components]
    return {'counts': counts, 'indices': indices, 'range': (low, high),
            'minimum': minimum, 'maximum': maximum,
            'peak': max((int(values.max()) for values in counts), default=0),
            'below': sum(int(np.count_nonzero(values < low)) for values in components),
            'above': sum(int(np.count_nonzero(values > high)) for values in components),
            'samples': len(rgba), 'visible': int(np.count_nonzero(visible))}
