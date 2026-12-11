"""The core promise: the same request in any language produces the same canonical contract."""
import pytest

from app.i18n.normalize import detect_language, normalize, parse_duration, parse_number, skeleton
from app.nlu.parser import parse, parse_compound, safe_calc

# (english, hindi, marathi, expected intent, expected slots)
EQUIVALENTS = [
    ("open chrome", "क्रोम खोलो", "क्रोम उघड", "app.open", {"app": "chrome"}),
    ("close notepad", "नोटपैड बंद करो", "नोटपॅड बंद कर", "app.close", {"app": "notepad"}),
    ("volume up", "आवाज बढ़ाओ", "आवाज वाढव", "volume.up", {}),
    ("volume down", "आवाज कम करो", "आवाज कमी कर", "volume.down", {}),
    ("set volume to 40", "आवाज 40 करो", "आवाज ४० कर", "volume.set", {"level": 40}),
    ("mute", "म्यूट करो", "म्यूट कर", "volume.mute", {}),
    ("take a screenshot", "स्क्रीनशॉट लो", "स्क्रीनशॉट घे", "screen.screenshot", {}),
    ("what time is it", "कितने बजे हैं", "किती वाजले", "info.time", {}),
    ("set a timer for 5 minutes", "५ मिनट का टाइमर लगाओ", "५ मिनिटांचा टायमर लाव", "timer.set", {"duration": 300}),
    ("lock the computer", "कंप्यूटर लॉक करो", "कॉम्प्युटर लॉक कर", "system.lock", {}),
    ("shut down", "कंप्यूटर बंद करो", "कॉम्प्युटर बंद कर", "system.shutdown", {}),
    ("next song", "अगला गाना", "पुढचे गाणे", "media.next", {}),
    ("open downloads folder", "डाउनलोड्स फोल्डर खोलो", "डाउनलोड्स फोल्डर उघड", "files.open_folder", {"folder": "downloads"}),
    ("click on submit", "submit पर क्लिक करो", "submit वर क्लिक कर", "screen.click_text", {"text": "submit"}),
    ("battery status", "बैटरी कितनी है", "बॅटरी किती आहे", "system.battery", {}),
    ("cancel shutdown", "शटडाउन रद्द करो", "शटडाउन रद्द कर", "system.cancel_shutdown", {}),
    ("stop", "रुको", "थांब", "assistant.stop", {}),
]


@pytest.mark.parametrize("en,hi,mr,intent,slots", EQUIVALENTS)
def test_same_intent_in_three_languages(en, hi, mr, intent, slots):
    for text in (en, hi, mr):
        c = parse(text)
        assert c is not None, text
        assert c.intent == intent, (text, c)
        assert c.slots == slots, (text, c)


def test_language_detection():
    assert detect_language("open chrome") == "en"
    assert detect_language("क्रोम खोलो") == "hi"
    assert detect_language("क्रोम उघड") == "mr"
    assert detect_language("chrome kholo") == "hi"


def test_numbers_and_durations():
    assert parse_number("५०") == 50 and parse_number("fifty") == 50
    assert parse_number("पन्नास") == 50 and parse_number("पचास") == 50
    assert parse_duration("1 hour 30 minutes") == 5400
    assert parse_duration("पाच मिनिटे") == 300 and parse_duration("दो घंटे") == 7200
    assert parse_duration("10min") == 600


def test_normalisation_folds_variants():
    assert normalize("ज़रा  पाँच!") == normalize("जरा पांच")
    assert skeleton("टेलिग्राम") == skeleton("Telegram")
    assert skeleton("सबमिट") == skeleton("Submit")


def test_polite_fillers_and_wake_words():
    assert parse("please open chrome").intent == "app.open"
    c = parse("सूत्र क्रोम खोलो", wake_words=["सूत्र"])
    assert c.intent == "app.open"
    assert parse("मुझे आवाज बंद करो").intent == "volume.mute"


def test_mishearing_is_repaired_with_lower_confidence():
    c = parse("opan chrome")
    assert c.intent == "app.open" and c.source == "repair" and c.confidence < 0.9


def test_context_pronoun():
    assert parse("close it", last_app="spotify").slots["app"] == "spotify"
    assert parse("ते बंद कर", last_app="spotify").intent == "app.close"
    assert parse("close it").intent == "window.close"


def test_compound_commands():
    cs = parse_compound("open chrome and search for python")
    assert [c.intent for c in cs] == ["app.open", "web.search"]
    cs = parse_compound("क्रोम खोलो और फिर आवाज बढ़ाओ")
    assert [c.intent for c in cs] == ["app.open", "volume.up"]
    cs = parse_compound("क्रोम उघड आणि मग आवाज वाढव")
    assert [c.intent for c in cs] == ["app.open", "volume.up"]
    assert [c.intent for c in parse_compound("क्रोम खोलो उसके बाद आवाज कम करो")] == ["app.open", "volume.down"]
    assert len(parse_compound("search for cats and dogs")) == 1
    assert parse_compound("note buy milk and eggs")[0].slots["text"] == "buy milk and eggs"


def test_unknown_returns_none():
    assert parse("blah blah xyzzy") is None
    assert parse("") is None


def test_safe_calc_blocks_code():
    assert safe_calc("2 + 3 * 4") == 14
    assert safe_calc("__import__('os').system('x')") is None
    assert safe_calc("9 ** 9 ** 9") is None


def test_calc_phrases():
    assert parse("what is 12 plus 30").slots["expr"] == "12 + 30"
    assert parse("12 गुणा 3 कितना होता है").slots["expr"] == "12 * 3"


def test_risk_levels():
    assert parse("shut down").risk == "high"
    assert parse("close notepad").risk == "medium"
    assert parse("volume up").risk == "low"
