"""Languages supported by Whisper (speech input) and used for translation.

Sorted by English name; Persian is intentionally placed last.
The same list is generated into ui/data/languages.js by tools/gen_languages.py.
"""
from __future__ import annotations

# (code, English name, native name)
_RAW = [
    ("af", "Afrikaans", "Afrikaans"), ("sq", "Albanian", "Shqip"), ("am", "Amharic", "አማርኛ"),
    ("ar", "Arabic", "العربية"), ("hy", "Armenian", "Հայերեն"), ("as", "Assamese", "অসমীয়া"),
    ("az", "Azerbaijani", "Azərbaycanca"), ("ba", "Bashkir", "Башҡортса"), ("eu", "Basque", "Euskara"),
    ("be", "Belarusian", "Беларуская"), ("bn", "Bengali", "বাংলা"), ("bs", "Bosnian", "Bosanski"),
    ("br", "Breton", "Brezhoneg"), ("bg", "Bulgarian", "Български"), ("yue", "Cantonese", "粵語"),
    ("ca", "Catalan", "Català"), ("zh", "Chinese", "中文"), ("hr", "Croatian", "Hrvatski"),
    ("cs", "Czech", "Čeština"), ("da", "Danish", "Dansk"), ("nl", "Dutch", "Nederlands"),
    ("en", "English", "English"), ("et", "Estonian", "Eesti"), ("fo", "Faroese", "Føroyskt"),
    ("fi", "Finnish", "Suomi"), ("fr", "French", "Français"), ("gl", "Galician", "Galego"),
    ("ka", "Georgian", "ქართული"), ("de", "German", "Deutsch"), ("el", "Greek", "Ελληνικά"),
    ("gu", "Gujarati", "ગુજરાતી"), ("ht", "Haitian Creole", "Kreyòl ayisyen"), ("ha", "Hausa", "Hausa"),
    ("haw", "Hawaiian", "ʻŌlelo Hawaiʻi"), ("he", "Hebrew", "עברית"), ("hi", "Hindi", "हिन्दी"),
    ("hu", "Hungarian", "Magyar"), ("is", "Icelandic", "Íslenska"), ("id", "Indonesian", "Bahasa Indonesia"),
    ("it", "Italian", "Italiano"), ("ja", "Japanese", "日本語"), ("jw", "Javanese", "Basa Jawa"),
    ("kn", "Kannada", "ಕನ್ನಡ"), ("kk", "Kazakh", "Қазақша"), ("km", "Khmer", "ខ្មែរ"),
    ("ko", "Korean", "한국어"), ("lo", "Lao", "ລາວ"), ("la", "Latin", "Latina"),
    ("lv", "Latvian", "Latviešu"), ("ln", "Lingala", "Lingála"), ("lt", "Lithuanian", "Lietuvių"),
    ("lb", "Luxembourgish", "Lëtzebuergesch"), ("mk", "Macedonian", "Македонски"), ("mg", "Malagasy", "Malagasy"),
    ("ms", "Malay", "Bahasa Melayu"), ("ml", "Malayalam", "മലയാളം"), ("mt", "Maltese", "Malti"),
    ("mi", "Maori", "Māori"), ("mr", "Marathi", "मराठी"), ("mn", "Mongolian", "Монгол"),
    ("my", "Myanmar", "မြန်မာ"), ("ne", "Nepali", "नेपाली"), ("no", "Norwegian", "Norsk"),
    ("nn", "Nynorsk", "Nynorsk"), ("oc", "Occitan", "Occitan"), ("ps", "Pashto", "پښتو"),
    ("pl", "Polish", "Polski"), ("pt", "Portuguese", "Português"), ("pa", "Punjabi", "ਪੰਜਾਬੀ"),
    ("ro", "Romanian", "Română"), ("ru", "Russian", "Русский"), ("sa", "Sanskrit", "संस्कृतम्"),
    ("sr", "Serbian", "Српски"), ("sn", "Shona", "chiShona"), ("sd", "Sindhi", "سنڌي"),
    ("si", "Sinhala", "සිංහල"), ("sk", "Slovak", "Slovenčina"), ("sl", "Slovenian", "Slovenščina"),
    ("so", "Somali", "Soomaali"), ("es", "Spanish", "Español"), ("su", "Sundanese", "Basa Sunda"),
    ("sw", "Swahili", "Kiswahili"), ("sv", "Swedish", "Svenska"), ("tl", "Tagalog", "Tagalog"),
    ("tg", "Tajik", "Тоҷикӣ"), ("ta", "Tamil", "தமிழ்"), ("tt", "Tatar", "Татарча"),
    ("te", "Telugu", "తెలుగు"), ("th", "Thai", "ไทย"), ("bo", "Tibetan", "བོད་སྐད།"),
    ("tr", "Turkish", "Türkçe"), ("tk", "Turkmen", "Türkmençe"), ("uk", "Ukrainian", "Українська"),
    ("ur", "Urdu", "اردو"), ("uz", "Uzbek", "Oʻzbekcha"), ("vi", "Vietnamese", "Tiếng Việt"),
    ("cy", "Welsh", "Cymraeg"), ("yi", "Yiddish", "ייִדיש"), ("yo", "Yoruba", "Yorùbá"),
    ("fa", "Persian", "فارسی"),  # last on purpose
]

LANGUAGES = [{"code": c, "name": n, "native": nat} for c, n, nat in _RAW]
BY_CODE = {x["code"]: x for x in LANGUAGES}

# Whisper itself does not know these two codes under the same name.
WHISPER_ALIASES = {"jw": "jw", "yue": "yue"}


def name_of(code: str) -> str:
    return BY_CODE.get((code or "").lower(), {}).get("name", code or "")
