"""Measure separately the solid removed and added by the candidate (mm³)."""

import argparse
import json
from pathlib import Path

import manifold3d
import numpy as np

from mesh_audit import triangles


def solid(path):
    corners = np.array(list(triangles(path)), dtype=np.float64).reshape(-1, 3)
    vertices, indices = np.unique(corners, axis=0, return_inverse=True)
    mesh = manifold3d.Mesh64(vertices, indices.reshape(-1, 3).astype(np.uint64))
    result = manifold3d.Manifold(mesh)
    if result.status() != manifold3d.Error.NoError or result.volume() <= 0:
        raise ValueError(f"expected a positively oriented manifold: {path}")
    return result


def differences(reference, candidate):
    removed = reference - candidate
    added = candidate - reference
    if any(part.status() != manifold3d.Error.NoError for part in (removed, added)):
        raise ValueError("solid subtraction failed")
    return {
        "removed_mm3": removed.volume(),
        "added_mm3": added.volume(),
        "reference_mm3": reference.volume(),
        "candidate_mm3": candidate.volume(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    print(json.dumps(differences(solid(args.reference), solid(args.candidate))))
