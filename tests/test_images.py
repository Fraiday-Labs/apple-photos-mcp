from PIL import Image

from apple_photos_mcp.images import normalize_image

ORIENTATION = 0x0112
GPS_IFD = 0x8825


def _src_with_exif(path, size=(4032, 3024), orientation=6):
    im = Image.new("RGB", size, (200, 30, 30))
    exif = Image.Exif()
    exif[ORIENTATION] = orientation  # 6 = rotate 90 CW on display
    exif[0x0110] = "iPhone 17 Pro"  # Model
    exif.get_ifd(GPS_IFD)[2] = (39.0, 44.0, 0.0)  # fake latitude
    im.save(path, "JPEG", exif=exif.tobytes())
    return path


def test_resizes_long_edge_and_applies_orientation(tmp_path):
    src = _src_with_exif(tmp_path / "in.jpg")
    out = normalize_image(src, tmp_path / "out.jpg", max_long_edge=1568)
    # Orientation 6 swaps width/height: 4032x3024 landscape becomes portrait.
    assert (out.width, out.height) == (1176, 1568)
    assert (out.source_width, out.source_height) == (4032, 3024)


def test_strips_all_exif_including_gps(tmp_path):
    src = _src_with_exif(tmp_path / "in.jpg")
    out = normalize_image(src, tmp_path / "out.jpg")
    with Image.open(out.path) as im:
        assert len(im.getexif()) == 0
        assert "exif" not in im.info


def test_small_images_are_not_upscaled(tmp_path):
    src = tmp_path / "small.png"
    Image.new("RGB", (800, 600)).save(src)
    out = normalize_image(src, tmp_path / "out.jpg")
    assert (out.width, out.height) == (800, 600)


def test_refuses_to_overwrite_source(tmp_path):
    src = _src_with_exif(tmp_path / "in.jpg")
    try:
        normalize_image(src, src)
    except ValueError:
        return
    raise AssertionError("expected ValueError")
