"""A small QR code generator (byte mode, error correction M, versions 1-10): enough for a link of up to ~210 characters.
No dependency: the code is drawn in the app as an SVG from the matrix this returns."""
from __future__ import annotations

# error-correction codewords per block / number of blocks, level M, versions 1..10
_ECC_PER_BLOCK = [10, 16, 26, 18, 24, 16, 18, 22, 22, 26]
_BLOCKS = [1, 1, 1, 2, 2, 4, 4, 4, 5, 5]
_ALIGN = [[], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50]]


def _raw_modules(ver: int) -> int:
    n = (16 * ver + 128) * ver + 64
    if ver >= 2:
        a = ver // 7 + 2
        n -= (25 * a - 10) * a - 55
        if ver >= 7:
            n -= 36
    return n


def _data_codewords(ver: int) -> int:
    return _raw_modules(ver) // 8 - _ECC_PER_BLOCK[ver - 1] * _BLOCKS[ver - 1]


def _rs_divisor(deg: int) -> list[int]:
    res = [0] * (deg - 1) + [1]
    root = 1
    for _ in range(deg):
        for j in range(deg):
            res[j] = _mul(res[j], root)
            if j + 1 < deg:
                res[j] ^= res[j + 1]
        root = _mul(root, 2)
    return res


def _mul(x: int, y: int) -> int:
    z = 0
    for i in range(7, -1, -1):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_remainder(data: list[int], div: list[int]) -> list[int]:
    res = [0] * len(div)
    for b in data:
        f = b ^ res.pop(0)
        res.append(0)
        for i, c in enumerate(div):
            res[i] ^= _mul(c, f)
    return res


def encode(text: str) -> list[list[bool]]:
    data = text.encode("utf-8")
    ver = next((v for v in range(1, 11) if len(data) <= _data_codewords(v) - (2 if v < 10 else 3)), None)
    if ver is None:
        raise ValueError("text too long for the small QR generator")
    bits: list[int] = []

    def put(val: int, n: int) -> None:
        bits.extend((val >> i) & 1 for i in range(n - 1, -1, -1))

    put(0b0100, 4)
    put(len(data), 8 if ver < 10 else 16)
    for b in data:
        put(b, 8)
    cap = _data_codewords(ver) * 8
    put(0, min(4, cap - len(bits)))
    put(0, -len(bits) % 8)
    pad = 0xEC
    while len(bits) < cap:
        put(pad, 8)
        pad ^= 0xEC ^ 0x11
    cw = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]

    nb, ecl = _BLOCKS[ver - 1], _ECC_PER_BLOCK[ver - 1]
    raw = _raw_modules(ver) // 8
    short = nb - raw % nb
    sl = raw // nb - ecl
    div = _rs_divisor(ecl)
    blocks, k = [], 0
    for i in range(nb):
        d = cw[k:k + sl + (0 if i < short else 1)]
        k += len(d)
        ecc = _rs_remainder(d, div)
        if i < short:
            d = d + [0]                                       # dummy slot so every block has the same length; skipped below
        blocks.append(d + ecc)
    out: list[int] = []
    for i in range(len(blocks[0])):
        for j, b in enumerate(blocks):
            if i != sl or j >= short:
                out.append(b[i])
    size = ver * 4 + 17
    mod = [[False] * size for _ in range(size)]
    fn = [[False] * size for _ in range(size)]

    def setf(x: int, y: int, v: bool) -> None:
        mod[y][x] = v
        fn[y][x] = True

    for i in range(size):
        setf(6, i, i % 2 == 0)
        setf(i, 6, i % 2 == 0)

    def finder(cx: int, cy: int) -> None:
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    setf(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    finder(3, 3)
    finder(size - 4, 3)
    finder(3, size - 4)
    pos = _ALIGN[ver - 1]
    for i, cy in enumerate(pos):
        for j, cx in enumerate(pos):
            if not ((i == 0 and j == 0) or (i == 0 and j == len(pos) - 1) or (i == len(pos) - 1 and j == 0)):
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        setf(cx + dx, cy + dy, max(abs(dx), abs(dy)) != 1)

    def fmt(mask: int) -> None:
        d = (0b00 << 3) | mask                                    # level M = 00
        r = d
        for _ in range(10):
            r = (r << 1) ^ ((r >> 9) * 0x537)
        bits15 = ((d << 10) | r) ^ 0x5412
        g = lambda i: (bits15 >> i) & 1 == 1  # noqa: E731
        for i in range(6):
            setf(8, i, g(i))
        setf(8, 7, g(6))
        setf(8, 8, g(7))
        setf(7, 8, g(8))
        for i in range(9, 15):
            setf(14 - i, 8, g(i))
        for i in range(8):
            setf(size - 1 - i, 8, g(i))
        for i in range(8, 15):
            setf(8, size - 15 + i, g(i))
        setf(8, size - 8, True)
    fmt(0)
    if ver >= 7:
        r = ver
        for _ in range(12):
            r = (r << 1) ^ ((r >> 11) * 0x1F25)
        v = (ver << 12) | r
        for i in range(18):
            bit = (v >> i) & 1 == 1
            a, b = size - 11 + i % 3, i // 3
            setf(a, b, bit)
            setf(b, a, bit)

    # data placement
    bitsq = [(c >> (7 - i)) & 1 for c in out for i in range(8)]
    k = 0
    x = size - 1
    up = True
    while x > 0:
        if x == 6:
            x = 5
        for step in range(size):
            y = size - 1 - step if up else step
            for dx in (0, 1):
                xx = x - dx
                if not fn[y][xx]:
                    mod[y][xx] = bool(bitsq[k]) if k < len(bitsq) else False
                    k += 1
        up = not up
        x -= 2

    def masked(mask: int) -> list[list[bool]]:
        f = [lambda x, y: (x + y) % 2 == 0, lambda x, y: y % 2 == 0, lambda x, y: x % 3 == 0, lambda x, y: (x + y) % 3 == 0,
             lambda x, y: (x // 3 + y // 2) % 2 == 0, lambda x, y: x * y % 2 + x * y % 3 == 0,
             lambda x, y: (x * y % 2 + x * y % 3) % 2 == 0, lambda x, y: ((x + y) % 2 + x * y % 3) % 2 == 0][mask]
        return [[mod[y][x] ^ (not fn[y][x] and f(x, y)) for x in range(size)] for y in range(size)]

    best, best_p = None, 10 ** 9
    for m in range(8):
        grid = masked(m)
        _write_format(grid, size, m)
        p = _penalty(grid, size)
        if p < best_p:
            best, best_p = grid, p
    return best


def _write_format(g: list[list[bool]], size: int, mask: int) -> None:
    d = mask
    r = d
    for _ in range(10):
        r = (r << 1) ^ ((r >> 9) * 0x537)
    b = ((d << 10) | r) ^ 0x5412
    bit = lambda i: (b >> i) & 1 == 1  # noqa: E731
    for i in range(6):
        g[i][8] = bit(i)
    g[7][8] = bit(6)
    g[8][8] = bit(7)
    g[8][7] = bit(8)
    for i in range(9, 15):
        g[8][14 - i] = bit(i)
    for i in range(8):
        g[8][size - 1 - i] = bit(i)
    for i in range(8, 15):
        g[size - 15 + i][8] = bit(i)
    g[size - 8][8] = True


def _penalty(g: list[list[bool]], n: int) -> int:
    p = 0
    for rows in (g, [list(c) for c in zip(*g)]):
        for row in rows:
            run = 1
            for i in range(1, n):
                if row[i] == row[i - 1]:
                    run += 1
                    if run == 5:
                        p += 3
                    elif run > 5:
                        p += 1
                else:
                    run = 1
    for y in range(n - 1):
        for x in range(n - 1):
            if g[y][x] == g[y][x + 1] == g[y + 1][x] == g[y + 1][x + 1]:
                p += 3
    dark = sum(sum(r) for r in g)
    p += abs(dark * 100 // (n * n) - 50) // 5 * 10
    return p


def to_svg_path(matrix: list[list[bool]], border: int = 2) -> tuple[str, int]:
    """(svg path data, side length in modules) ready for <svg viewBox="0 0 side side"><path d=.../></svg>."""
    n = len(matrix)
    parts = [f"M{x + border},{y + border}h1v1h-1z" for y, row in enumerate(matrix) for x, v in enumerate(row) if v]
    return "".join(parts), n + 2 * border
