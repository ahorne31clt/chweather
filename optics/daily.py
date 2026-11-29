"""Compact, location-selectable optics ingredients for the rest-of-day graphic."""
import hashlib

import numpy as np


def write_grid(path, cubes, land, order):
    """Store [phenomenon, UTC hour, latitude, longitude] as unsigned bytes.

    255 means outside the valid land grid; scores and contrail categories are
    0–100 and 0–3 respectively. The binary layout is declared in the manifest.
    """
    frames = [np.asarray(cubes[key], dtype=float) for key in order]
    shape = frames[0].shape
    if len(shape) != 3 or any(frame.shape != shape for frame in frames) or land.shape != shape[1:]:
        raise ValueError('Daily optics grid dimensions differ')
    packed = np.stack(frames)
    valid = np.isfinite(packed) & land[None, None]
    if np.any(valid & ((packed < 0) | (packed > 100))):
        raise ValueError('Daily optics index outside supported range')
    data = np.where(valid, np.rint(packed), 255).astype(np.uint8)
    path.write_bytes(data.tobytes(order='C'))
    return hashlib.sha256(path.read_bytes()).hexdigest(), list(data.shape)
