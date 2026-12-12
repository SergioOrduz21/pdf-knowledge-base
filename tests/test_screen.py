from pdfkb.ui import screen

# Sergio's screen: 1920x1080 with the taskbar along the top (60 px).
TOP_BAR = screen.Area(0, 60, 1920, 1080)


def test_tall_form_stays_below_a_top_taskbar():
    w, h, x, y = screen.place(760, 1400, 700, TOP_BAR, frame_top=40, frame_side=8)
    assert y >= 60
    assert y + 40 + h + 8 <= 1080
    assert x >= 0 and x + w + 16 <= 1920


def test_short_form_is_centred_in_the_free_area():
    w, h, x, y = screen.place(760, 500, 700, TOP_BAR, frame_top=40, frame_side=8)
    assert (w, h) == (760, 500)
    assert y == 60 + (1020 - 500 - 48) // 2


def test_saved_position_behind_the_taskbar_is_not_reused():
    assert not screen.fits((760, 900, 580, 0), TOP_BAR, 40, 8, 700, 360)
    assert screen.fits((760, 900, 580, 80), TOP_BAR, 40, 8, 700, 360)


def test_saved_file_round_trip(tmp_path):
    path = tmp_path / "ventana.txt"
    screen.save(path, "zoomed", "760x900+580+80")
    assert screen.read_saved(path) == ("zoomed", (760, 900, 580, 80))
    path.write_text("basura", encoding="utf-8")
    assert screen.read_saved(path) is None
    assert screen.parse_geometry("800x600+-1900+40") == (800, 600, -1900, 40)


def test_the_file_picker_opens_where_the_last_pdf_was_chosen(tmp_path):
    from pdfkb.ui.screen import read_folder, save_folder

    saved = tmp_path / "ultima_carpeta.txt"
    desktop = tmp_path / "Escritorio"
    books = tmp_path / "Unitropico" / "Fundaciones"
    books.mkdir(parents=True)
    desktop.mkdir()

    assert read_folder(saved, desktop) == desktop  # the first time: the Desktop
    save_folder(saved, books)
    assert read_folder(saved, desktop) == books
    books.rmdir()  # moved or deleted since then
    assert read_folder(saved, desktop) == desktop
