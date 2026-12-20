import pytest

from zimo_scribe import qr

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")


def _decode(text: str) -> str:
    m = qr.encode(text)
    n, sc, b = len(m), 8, 4
    img = np.full(((n + 2 * b) * sc,) * 2, 255, np.uint8)
    for y in range(n):
        for x in range(n):
            if m[y][x]:
                img[(y + b) * sc:(y + b + 1) * sc, (x + b) * sc:(x + b + 1) * sc] = 0
    return cv2.QRCodeDetector().detectAndDecode(img)[0]


@pytest.mark.parametrize("text", ["x", "http://192.168.1.23:54321/abcdefghijkl", "http://10.0.0.5:50000/" + "Zq9" * 30,
                                  "http://172.16.0.9:61000/" + "k" * 150, "A" * 205])
def test_qr_is_readable_by_a_real_decoder(text):
    assert _decode(text) == text


def test_qr_too_long_is_refused_and_svg_is_drawn():
    with pytest.raises(ValueError):
        qr.encode("x" * 400)
    d, side = qr.to_svg_path(qr.encode("hello"))
    assert d.startswith("M") and side == 21 + 4
