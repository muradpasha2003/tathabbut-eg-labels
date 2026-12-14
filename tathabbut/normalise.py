#!/usr/bin/env python3
"""The text pipeline: normalise, redact, hash.

This module is the contract between the labels file and anyone rebuilding the
corpus. A row key is ``sha256(redact(norm(text)))`` of the comment exactly as the
source returns it, so the key survives the reader's own redaction pass: they fetch
the comment, run it through this module, and land on the same hash we published.

Every rule below is part of the key. Changing one changes every key, which is why
PIPELINE_VERSION is pinned and tests/test_roundtrip.py checks known fixtures.

Design notes carried over from the build:
* Nothing is paraphrased. Only spans that can point at a person become a
  bracketed placeholder. Wording, spelling, emoji, censored profanity and slurs
  are left exactly as written, because they are the signal the corpus tests.
* Rules fire on construction, not on bare words: several Arabic given names are
  also common nouns or prepositions, so a name is only redacted when the comment
  is addressing or identifying someone.
* Redaction cannot make text unlinkable. See docs/anonymisation.md.
"""
import hashlib, re, unicodedata, collections


PLACEHOLDER = {
    "url": "[URL]", "email": "[EMAIL]", "handle": "[HANDLE]",
    "subreddit": "[SUBREDDIT]", "phone": "[PHONE]", "number": "[NUMBER]",
    "name": "[NAME]", "org": "[ORG]", "place": "[PLACE]", "media": "[MEDIA]",
}

# ---------------------------------------------------------------------------
# Vocabularies. One entry per line: multi-word entries are matched as a unit.
# ---------------------------------------------------------------------------

# Egyptian districts and neighbourhoods. Redacted wherever they appear: a
# district plus a job or a school is a small population. City and governorate
# names are NOT in this list (see PLACES): they are usually the topic of a
# comment, and a city of millions identifies nobody.
DISTRICTS = """
المعادي
مدينة نصر
مصر الجديدة
شبرا الخيمة
سموحة
سيدي جابر
سيدي بشر
العجوزة
المهندسين
التجمع الخامس
التجمع الاول
الشيخ زايد
الزاوية الحمراء
حدائق القبة
عين شمس
محرم بك
كرموز
العطارين
الابراهيمية
المنتزه
العجمي
ابو قير
الرحاب
الخصوص
""".strip().splitlines()

# Named universities, colleges, hospitals and private employers. A named
# school or employer in a comment about yourself is an indirect identifier, and
# it carries no information about whether the comment is abuse.
# Ministries, banks and newspapers are deliberately NOT here: they are public
# institutions that comments discuss as news, and naming one identifies nobody.
ORGS = """
جامعة القاهرة
جامعة عين شمس
جامعة الاسكندرية
جامعة الإسكندرية
جامعة المنصورة
جامعة طنطا
جامعة الزقازيق
جامعة المنوفية
جامعة حلوان
جامعة اسيوط
جامعة أسيوط
جامعة اسوان
جامعة جنوب الوادي
جامعة قناة السويس
جامعة بنها
جامعة كفر الشيخ
جامعة دمياط
جامعة بورسعيد
جامعة السويس
جامعة الفيوم
جامعة بني سويف
جامعة المنيا
جامعة سوهاج
جامعة الازهر
جامعة الأزهر
الجامعة الامريكية
الجامعة الأمريكية
الجامعة الالمانية
الجامعة الألمانية
الجامعة البريطانية
جامعة النيل
هندسة عين شمس
هندسة القاهرة
طب القصر العيني
القصر العيني
طب عين شمس
كلية الهندسة
كلية الطب
كلية التجارة
كلية الحقوق
كلية الصيدلة
كلية الحاسبات
مستشفى 57357
فودافون
اورنج
ايتيصالات
""".strip().splitlines()

# Place names used to decide whether "انا من X" / "ساكن في X" is a
# self-identification. Countries and cities only; districts are above.
PLACES = """
القاهرة
الاسكندرية
الإسكندرية
الجيزة
المنصورة
طنطا
المحلة
الزقازيق
اسيوط
أسيوط
اسوان
أسوان
الاقصر
الأقصر
السويس
الاسماعيلية
الإسماعيلية
بورسعيد
دمياط
كفر الشيخ
بنها
شبين الكوم
الفيوم
بني سويف
المنيا
سوهاج
قنا
الغردقة
شرم الشيخ
مرسى مطروح
العريش
دمنهور
كفر الدوار
ابو حماد
مدينة السادات
6 اكتوبر
العاشر من رمضان
السعودية
الكويت
قطر
الامارات
الإمارات
البحرين
عمان
الاردن
الأردن
تركيا
ليبيا
السودان
اليمن
سوريا
العراق
فلسطين
لبنان
المغرب
الجزائر
تونس
موريتانيا
امريكا
أمريكا
كندا
المانيا
ألمانيا
فرنسا
ايطاليا
إيطاليا
انجلترا
بريطانيا
هولندا
بلجيكا
السويد
النرويج
الدنمارك
سويسرا
النمسا
اسبانيا
إسبانيا
اليونان
روسيا
اوكرانيا
أوكرانيا
الصين
اليابان
كوريا
الهند
باكستان
ماليزيا
اندونيسيا
استراليا
أستراليا
نيجيريا
اثيوبيا
إثيوبيا
كينيا
جنوب افريقيا
""".strip().splitlines()

# Generic objects that can follow "انا من" or "بشتغل في" without naming a place
# or an employer. Kept so the self-identification rules do not fire on them.
GENERIC_OBJ = set("""
مجال المجال مجالنا حاجة حاجه الشغل شغل شركة الشركة مصر الحكومة الحكومه البيت
المستشفى مستشفى البنك بنك المدرسة مدرسة الجامعة جامعه المصنع مصنع المطعم مطعم
الخليج الخارج الحياه الحياة الكلية كلية معهد السوق سوق
الطب هندسة تجارة حاسبات صيدلة حقوق تعليم ابتدائي اعدادي ثانوي
متابعينك متابعين عشاق الشعب الناس الوطن بلدنا العيلة اهلي صحابي
محل شركات اللوجيستيك لوجيستيك محاسبة المحاسبة تسويق التسويق المبيعات مبيعات
كول الكول الايتي وقته وقتي الوقت الفتره الفترة
""".split())

# Arabic given names. Matched only in an addressing or self-identifying context
# (see the rules below), never as a bare word: several of these are also common
# nouns or prepositions (علي, حسن, نور, كمال) and redacting them blindly would
# destroy ordinary text.
ARABIC_NAMES = set("""
محمد
أحمد
احمد
محمود
مصطفى
مصطفي
عمر
علي
حسن
حسين
حسام
كريم
شريف
طارق
يوسف
إبراهيم
ابراهيم
خالد
عمرو
هاني
وائل
سلمى
منى
آية
اية
سارة
ساره
ندى
مريم
مينا
بيشوي
رامي
أمير
امير
عبدالله
عبدالرحمن
عبدالفتاح
سيف
زياد
ياسين
مالك
أنس
انس
طه
سعيد
رمضان
جمال
سامي
هشام
أشرف
اشرف
إسلام
اسلام
شادي
أيمن
ايمن
تامر
باسم
كمال
مدحت
مجدي
رضا
عادل
فادي
ماجد
نادر
وليد
يحيى
صلاح
صبري
عاطف
مؤمن
منصور
عماد
شعبان
رجب
صابر
أنور
انور
عرفة
لطفي
نبيل
سمير
فؤاد
رأفت
رافت
موسى
عيسى
رضوان
شحاتة
سليمان
داوود
هارون
يعقوب
زكريا
""".strip().splitlines())

LATIN_NAMES = set("""
ahmed ahmad mohamed mohammed muhammad mahmoud mostafa mustafa omar omer ali hassan
hussain hussein hossam karim kareem sherif sharif tarek tarik youssef yusuf ibrahim
khaled khalid amr hany wael nour noor salma mona aya sara sarah nada mariam maryam
mina bishoy ramy rami amir abdullah abdallah abdelrahman abdelrhman seif ziad yassin
anas taha ramadan gamal samy sami hesham ashraf islam shady ayman tamer
bassem kamal medhat magdy reda sayed adel fady maged nader walid yahia salah sabry
atef momen emad shaban ragab saber anwar lotfy nabil samir fouad raafat
""".split())

# ---------------------------------------------------------------------------
# Patterns
# ---------------------------------------------------------------------------
AR = r"\u0600-\u06FF"

RE_URL = re.compile(r"(?:https?://|www\.)\S+|\bt\.me/\S+", re.I)
RE_BARE_DOMAIN = re.compile(
    r"\b(?:[\w-]+\.)+(?:com|net|org|io|me|ly|co|eg|info|link|app|dev|tv|online|shop|store)(?:/\S*)?",
    re.I)
RE_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}")
RE_HANDLE = re.compile(r"(?<![\w])@[\w" + AR + r"][\w" + AR + r"._-]{0,40}")
RE_USERPATH = re.compile(r"(?<![\w])/?u/[\w-]{2,40}")
RE_SUBREDDIT = re.compile(r"(?<![\w])/?r/[\w-]{2,40}")
RE_PHONE = re.compile(r"(?<!\d)(?:\+?20|0020|0)?1[0125]\d{8}(?!\d)")
RE_PHONE_GENERIC = re.compile(r"(?<!\d)\+?\d[\d \-()]{8,}\d(?!\d)")
RE_LONGNUM = re.compile(r"(?<![\d])\d{6,}(?![\d])")
RE_MEDIA = re.compile(r"!\[[^\]]*\]\([^)]*\)")
RE_URLTOKEN = re.compile(r"(?<!\w)URL(?!\w)")
RE_HANDLEISH = re.compile(
    r"\b(?=[A-Za-z0-9_-]{7,}\b)(?=[A-Za-z0-9_-]*[A-Za-z])(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]+\b")
RE_UNDERSCORE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+\b")
RE_LATIN_TOKEN = re.compile(r"\b[A-Za-z][A-Za-z'\-]{2,}\b")

RE_SELF_PLACE = re.compile(
    r"((?:انا|أنا|احنا|إحنا|انى|أنى)\s+(?:من|ساكن(?:ة|ه)?\s+(?:في|فى)|عايش(?:ة|ه)?\s+(?:في|فى)|"
    r"مقيم(?:ة|ه)?\s+(?:في|فى)))\s+([" + AR + r"]{3,}(?:\s+[" + AR + r"]{3,})?)")
RE_WORK = re.compile(
    r"(?<![" + AR + r"])((?:بشتغل|اشتغل|شغال(?:ة|ه)?|بدرس|طالب(?:ة|ه)?|اتخرجت|متخرج(?:ة|ه)?|مدير(?:ة|ه)?)"
    r"\s+(?:في|فى))\s+([" + AR + r"]{3,}(?:\s+[" + AR + r"]{3,})?)")
RE_SELF_NAME = re.compile(r"(?<![" + AR + r"])((?:اسمي|أسمى|انا|أنا|انى|أنى|معاك|معاكم)\s+)([" + AR + r"]{3,})")
RE_NAMED_PERSON = re.compile(r"(?<![" + AR + r"])((?:زي|زى|اسمه|اسمها|واحد\s+زي|واحد\s+زى)\s+)([" + AR + r"]{3,})")
RE_VOCATIVE = re.compile(r"(?<![" + AR + r"])(يا\s+)([" + AR + r"]{3,})")

BOT_MARKERS = ("performed automatically", "i am a bot", "contact the moderators",
               "automoderator", "this action was performed", "automatically removed",
               "تم حذف منشورك", "تم حذف تعليقك", "your post was automatically")


def _boundary(term):
    return r"(?<![" + AR + r"\w])" + re.escape(term) + r"(?![" + AR + r"\w])"


def redact(text, stats=None):
    """Return text with identifying spans replaced. Order matters."""
    if stats is None:
        stats = collections.Counter()
    t = unicodedata.normalize("NFC", text or "")

    for rx, key in ((RE_URL, "url"), (RE_EMAIL, "email"), (RE_BARE_DOMAIN, "url"),
                    (RE_MEDIA, "media"), (RE_URLTOKEN, "url"),
                    (RE_HANDLE, "handle"), (RE_USERPATH, "handle"),
                    (RE_SUBREDDIT, "subreddit"), (RE_HANDLEISH, "handle"),
                    (RE_UNDERSCORE, "handle")):
        t, n = rx.subn(PLACEHOLDER[key], t)
        stats[key] += n

    for rx in (RE_PHONE, RE_PHONE_GENERIC):
        t, n = rx.subn(PLACEHOLDER["phone"], t)
        stats["phone"] += n
    t, n = RE_LONGNUM.subn(PLACEHOLDER["number"], t)
    stats["number"] += n

    def _place(m):
        obj = m.group(2).strip()
        head = obj.split()[0]
        if head in GENERIC_OBJ:
            return m.group(0)
        if obj in PLACES or head in PLACES:
            stats["place"] += 1
            return m.group(1) + " " + PLACEHOLDER["place"]
        return m.group(0)          # "انا من متابعينك" is not a place
    t = RE_SELF_PLACE.sub(_place, t)

    def _org(m):
        obj = m.group(2).strip()
        head = obj.split()[0]
        if head in GENERIC_OBJ or obj in GENERIC_OBJ or head in PLACES or obj in PLACES:
            return m.group(0)
        stats["org"] += 1
        return m.group(1) + " " + PLACEHOLDER["org"]
    t = RE_WORK.sub(_org, t)

    def _name(m):
        if m.group(2).strip() in ARABIC_NAMES:
            stats["name"] += 1
            return m.group(1) + PLACEHOLDER["name"]
        return m.group(0)
    t = RE_SELF_NAME.sub(_name, t)
    t = RE_NAMED_PERSON.sub(_name, t)
    t = RE_VOCATIVE.sub(_name, t)

    for lst, key, ph in ((ORGS, "org", PLACEHOLDER["org"]),
                         (DISTRICTS, "place", PLACEHOLDER["place"])):
        for term in sorted(lst, key=len, reverse=True):
            t, n = re.subn(_boundary(term), ph, t)
            stats[key] += n

    def _lat(m):
        w = m.group(0)
        if w.lower() in LATIN_NAMES:
            stats["name"] += 1
            return PLACEHOLDER["name"]
        return w
    t = RE_LATIN_TOKEN.sub(_lat, t)

    t = re.sub(r"(?:\[[A-Z]+\]\s*){3,}", lambda m: m.group(0).strip().split(" ")[0] + " ", t)
    t = re.sub(r"\[\[([A-Z]+)\]", r"[\1]", t)
    t = re.sub(r"[ \t]{2,}", " ", t).strip()
    return t


# ---------------------------------------------------------------------------
# Pipeline: one definition, used by the label builder, the collector and the loader.
# ---------------------------------------------------------------------------
PIPELINE_VERSION = "1"

RE_WS = re.compile(r"\s+")


def norm(text):
    """Normalise a raw comment the way the corpus build did, before redaction.

    Order matters and is fixed: direction marks to spaces, links to the token URL,
    whitespace collapsed. Anything that changes here changes every row key.
    """
    t = (text or "")
    t = t.replace("\u200f", " ").replace("\u200e", " ")
    t = re.sub(r"https?://\S+", " URL ", t)
    return RE_WS.sub(" ", t).strip()


def redacted_text(raw):
    """The text a reader can reproduce: normalised, then stripped of identifiers."""
    return redact(norm(raw))


def row_key(raw):
    """sha256 of the redacted text, hex. This is the join key to the labels file."""
    return hashlib.sha256(redacted_text(raw).encode("utf-8")).hexdigest()
