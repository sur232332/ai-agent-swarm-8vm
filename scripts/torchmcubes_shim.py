"""CPU stand-in for torchmcubes (which needs a CUDA/C++ build), same call and axis order."""
import numpy as np
import torch
from skimage import measure


def marching_cubes(volume, threshold):
    v, f, _, _ = measure.marching_cubes(volume.cpu().numpy(), threshold)
    v = v[:, ::-1].copy()  # torchmcubes returns x,y,z with x on the last axis
    return torch.from_numpy(v.astype(np.float32)), torch.from_numpy(f[:, ::-1].astype(np.int64).copy())
