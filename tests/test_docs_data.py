from site_scripts import ROOT, script

data = script("docs-data")


def test_the_committed_reference_data_matches_the_code():
    stale = [path.relative_to(ROOT).as_posix() for path, text in data.files().items() if not path.exists() or path.read_text() != text]

    assert stale == [], "run: uv run python scripts/docs-data.py"


def test_usb_usage_shows_the_choice_between_a_stick_and_a_folder():
    usb = data.commands()["usb"]

    assert usb["usage"][0] == "(TARGET | --stage DIR)"
    assert "[--dry-run | --backups | --restore [TIME]]" in usb["usage"]


def test_a_stated_default_moves_out_of_the_help_text():
    minutes = next(option for option in data.commands()["mix"]["options"] if option["name"] == "--minutes MINUTES")

    assert minutes == {"name": "--minutes MINUTES", "default": "60", "choices": [], "help": "Length of the mix"}


def test_every_option_explains_itself():
    silent = [f"{name} {option['name']}" for name, command in data.commands().items() for option in command["options"] if not option["help"]]

    assert silent == []


def test_an_arc_picture_has_a_bar_for_each_slice():
    picture = data.arc_svg("rise", ((0.0, 0.2), (1.0, 0.9)))

    assert picture.count("<rect") == data.BARS + 1
    assert 'height="6"' in picture
    assert 'height="28"' in picture
