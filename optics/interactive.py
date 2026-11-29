"""Georeferenced, time-specific overlays for the interactive optics map."""
from pathlib import Path
import numpy as np
from PIL import Image


def overlay(path, values, land, key, lat):
    """Write a north-up Web Mercator PNG aligned with Leaflet tiles."""
    if values.shape != land.shape or values.shape[0] != len(lat):
        raise ValueError('Optics overlay grid mismatch')
    bounds = [0, 10, 25, 45, 65, 101]
    colors = [(40, 59, 51), (66, 108, 81), (92, 147, 100), (158, 189, 114), (211, 177, 106)]
    if key == 'contrail':
        bounds = [0, 1, 2, 3, 4]
        colors = [(40, 59, 51), (142, 129, 99), (214, 169, 87), (102, 167, 127)]
    rgba = np.zeros((*values.shape, 4), dtype=np.uint8)
    valid = land & np.isfinite(values)
    for lower, upper, color in zip(bounds[:-1], bounds[1:], colors):
        selected = valid & (values >= lower) & (values < upper)
        rgba[selected, :3] = color
        rgba[selected, 3] = 190
    south = float(lat[0] - (lat[1] - lat[0]) / 2)
    north = float(lat[-1] + (lat[1] - lat[0]) / 2)
    mercator = lambda degrees: np.log(np.tan(np.pi / 4 + np.deg2rad(degrees) / 2))
    y = np.linspace(mercator(north), mercator(south), len(lat) * 2)
    sample_lat = np.rad2deg(2 * np.arctan(np.exp(y)) - np.pi / 2)
    rows = np.clip(np.rint((sample_lat - lat[0]) / (lat[1] - lat[0])).astype(int), 0, len(lat) - 1)
    image = Image.fromarray(rgba[rows], 'RGBA').resize((len(values[0]) * 2, len(rows)), Image.Resampling.NEAREST)
    image.save(Path(path), optimize=True)


def bounds(lat, lon):
    return [[float(lat[0] - (lat[1] - lat[0]) / 2), float(lon[0] - (lon[1] - lon[0]) / 2)],
            [float(lat[-1] + (lat[1] - lat[0]) / 2), float(lon[-1] + (lon[1] - lon[0]) / 2)]]
