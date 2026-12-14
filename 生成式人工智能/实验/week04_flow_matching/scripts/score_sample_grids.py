"""Proxy quality scores for 10x10 MNIST sample grids (rows = digits 0-9).

These are cheap proxies, NOT FID and NOT human review:
  sharpness  mean Laplacian energy per tile (higher = crisper edges)
  ink        mean pixel value (higher = bolder strokes)
  diversity  mean pairwise L2 distance between the 10 samples of each digit row

The real-MNIST row uses the first 10 training images of each digit, so the
generated grids can be compared against the dataset statistics.

    python scripts/score_sample_grids.py outputs/offline/heun_cfg_1.5.png ...
"""

import argparse
from pathlib import Path

import matplotlib.image as mpimg
import numpy as np
from torchvision import datasets


def load_grid(path: str | Path) -> np.ndarray:
    """Split a torchvision save_image grid (10 rows, padding 2) into 100 28x28 tiles."""
    image = mpimg.imread(path)
    gray = image[..., :3].mean(-1)
    return np.stack([gray[2 + 30 * i:30 + 30 * i, 2 + 30 * j:30 + 30 * j]
                     for i in range(10) for j in range(10)])


def score(tiles: np.ndarray) -> tuple[float, float, float]:
    center = tiles[:, 1:-1, 1:-1]
    dxx = tiles[:, 1:-1, 2:] - 2 * center + tiles[:, 1:-1, :-2]
    dyy = tiles[:, 2:, 1:-1] - 2 * center + tiles[:, :-2, 1:-1]
    sharpness = float((dxx ** 2 + dyy ** 2).mean())
    ink = float(tiles.mean())
    diversity = float(np.mean([
        np.mean([np.linalg.norm(row[a] - row[b]) for a in range(10) for b in range(a + 1, 10)])
        for row in (tiles[d * 10:(d + 1) * 10].reshape(10, -1) for d in range(10))
    ]))
    return sharpness, ink, diversity


def real_tiles(data_dir: str | Path = "data") -> np.ndarray:
    dataset = datasets.MNIST(data_dir, train=True, download=False)
    images = dataset.data.float() / 255.0
    labels = dataset.targets
    picks = [(labels == digit).nonzero().squeeze(1)[:10] for digit in range(10)]
    return np.stack([images[index].numpy() for group in picks for index in group])


def main() -> None:
    parser = argparse.ArgumentParser(description="Proxy quality scores for MNIST sample grids")
    parser.add_argument("grids", nargs="+", help="10x10 sample grids saved by save_image")
    parser.add_argument("--data", default="data", help="MNIST root for the reference row")
    parser.add_argument("--no-reference", action="store_true", help="skip the real-MNIST row")
    args = parser.parse_args()

    print(f"{'grid':18s} {'sharpness':>10s} {'ink':>7s} {'diversity':>10s}")
    for path in args.grids:
        sharpness, ink, diversity = score(load_grid(path))
        print(f"{Path(path).stem:18s} {sharpness:10.5f} {ink:7.3f} {diversity:10.3f}")
    if not args.no_reference:
        sharpness, ink, diversity = score(real_tiles(args.data))
        print(f"{'real MNIST':18s} {sharpness:10.5f} {ink:7.3f} {diversity:10.3f}")


if __name__ == "__main__":
    main()
