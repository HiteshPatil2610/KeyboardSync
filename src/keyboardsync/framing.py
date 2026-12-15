"""Estimate the visible picture from paired borders on a small screen sample."""

from PIL import Image, ImageChops


def _margin(values: Image.Image) -> int:
    """Find matching dark bars at the top and bottom, tolerating player controls."""
    width, height = values.size
    limit = int(height * 0.40)
    # Skip the outer 5% horizontally to avoid window borders and corner logos.
    pad = width // 20
    width -= pad * 2
    edges = [
        values.crop((pad, 0, pad + width, limit + 3)).tobytes(),
        values.crop((pad, height - limit - 3, pad + width, height))
        .transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes(),
    ]
    dark = [0, 0]
    transitions = [0, 0]
    for depth in range(1, limit + 1):
        k = depth * width
        rows = [edge[k-width:k] for edge in edges]
        for i, row in enumerate(rows):
            dark[i] += sum(v <= 110 for v in row)
        if depth < 2:
            continue
        # Playback controls can fill the outer rows of an otherwise dark bar.
        if depth >= 10 and min(dark) < 0.60 * k:
            break
        # A bar ends at a sustained transition. Ignore isolated captions and
        # thin seek lines. Allow one sample of rounding between the two sides.
        for i, (row, edge) in enumerate(zip(rows, edges)):
            if sum(v <= 22 for v in row) >= 0.89 * width:
                if any(sum(v > 22 for v in edge[j:j+width]) < width * 0.18
                       for j in (k, k + width)):
                    continue
            elif (sum(v <= 110 for v in row) < width * 0.64 or
                  sum(v - u >= 36 for u, v in zip(row, edge[k:k+width])) < width * 0.52 or
                  sum(v - u >= 36 for u, v in zip(row, edge[k+width:k+2*width])) < width * 0.45):
                continue
            transitions[i] = depth
        if min(transitions) >= depth - 1:
            return depth
    return 0


class PictureBounds:
    """Sample borders periodically and ignore short-lived scene changes."""

    def __init__(self):
        self.bounds = None
        self.pending = None
        self.skip = 0

    def update(self, image: Image.Image):
        if self.skip:
            self.skip -= 1
            return self.bounds
        self.skip = 5
        r, g, b = image.split()
        values = ImageChops.lighter(ImageChops.lighter(r, g), b)
        dy = _margin(values)
        middle = values.crop((0, dy, image.width, image.height - dy))
        dx = _margin(middle.transpose(Image.Transpose.TRANSPOSE))
        candidate = (dx, dy, image.width - dx, image.height - dy)
        if self.bounds is None or candidate == self.pending:
            self.bounds = candidate
        self.pending = candidate
        return self.bounds
