import re


STOP_WORDS = {
    "хочу", "сделать", "нужен", "нужно", "нужна", "дай", "подбери", "найди",
    "какой", "какие", "плагин", "плагины", "звук", "звучание", "чтобы", "чтоб",
    "для", "под", "про", "как", "или", "это", "мне", "очень", "просто", "типо",
    "на", "в", "с", "к", "по", "из", "от", "до", "без", "при", "и", "а", "но",
}

# Ключ -> (список корней/слов для поиска в описании и названии, приоритетные категории)
INTENT_RULES = {
    "плак": (["плак", "колокольч", "маримб", "арпедж", "pigments", "vital", "spire", "nexus", "jun-6", "mallets"], ["Synth"]),
    "пэд": (["пэд", "атмосфер", "текстур", "хор", "струнн", "shimmer", "omnisphere", "jun-6", "solina", "cs-80"], ["Synth", "Reverb/Delay"]),
    "лид": (["лид", "суперпил", "певуч", "пробивн", "jup-8000", "spire", "mini v4", "pigments", "vital"], ["Synth"]),
    "аккорд": (["аккорд", "пианино", "рояль", "электропианино", "rhodes", "stage-73", "wurli", "prophet", "jun-6"], ["Synth"]),
    "пианин": (["пианино", "рояль", "клавиш", "rhodes", "stage-73", "wurli", "cp-70", "piano"], ["Synth"]),
    "бас": (["бас", "808", "саб", "низ", "trilian", "mini v4", "acid", "ms-20", "disperser"], ["Bass", "Synth"]),
    "808": (["808", "саб", "бас", "перегруз", "сатурац", "trilian", "saturn", "decapitator", "disperser", "faturator"], ["Bass", "FX"]),
    "вокал": (["вокал", "голос", "тюн", "формант", "де-эссер", "auto-tune", "melodyne", "1176", "pro-ds", "littlealterboy", "microshift"], ["FX", "Comp", "Reverb/Delay"]),
    "ударн": (["ударн", "барабан", "кик", "снэйр", "хэт", "драм", "панч", "атак", "xo", "1176", "devilloc", "clipper", "transient"], ["Comp", "FX", "Synth"]),
    "кик": (["кик", "ударн", "панч", "клиппер", "атак", "disperser", "clipper", "transient", "xo"], ["Comp", "FX"]),
    "снэйр": (["снэйр", "ударн", "плейт", "1176", "valhallaplate", "valhallavintageverb", "devilloc"], ["Comp", "Reverb/Delay"]),
    "ярк": (["ярк", "блестящ", "пробивн", "звонк", "стеклян", "свеж", "верх", "jup-8", "spire", "dx7", "cp-70", "valhallaplate"], ["Synth", "EQ", "Reverb/Delay"]),
    "тепл": (["тёпл", "тепл", "аналог", "ламп", "плёнк", "мягк", "бархат", "винтаж", "jun-6", "stage-73", "fatso", "pultec", "radiator"], ["Synth", "FX", "EQ"]),
    "жирн": (["жирн", "плотн", "мощн", "сатурац", "перегруз", "насыщ", "decapitator", "saturn", "faturator", "fatso", "mini v4", "disperser"], ["FX", "Bass", "Comp"]),
    "грязн": (["грязн", "агрессив", "перегруз", "злой", "хруст", "биткраш", "лоу-фай", "decapitator", "devilloc", "bitcrush", "saturn", "acid"], ["FX", "Comp"]),
    "лоуфай": (["лоу-фай", "винтаж", "плёнк", "треск", "винил", "расстройк", "8-бит", "vinyl", "izvinyl", "mellotron", "emulator", "bitcrush", "sq80"], ["FX", "Synth"]),
    "космос": (["космич", "галактич", "эмбиент", "бесконечн", "хвост", "мерца", "shimmer", "supermassive", "crystallizer", "freqecho"], ["Reverb/Delay"]),
    "объем": (["объём", "пространств", "реверб", "комнат", "хвост", "глубин", "valhalla", "pro-r"], ["Reverb/Delay"]),
    "эхо": (["эхо", "дилэй", "повтор", "echoboy", "valhalladelay", "primaltap", "delay"], ["Reverb/Delay"]),
    "шир": (["шир", "стерео", "хорус", "ансамбл", "microshift", "ubermod", "haas", "stereo", "chorus", "ensemble"], ["FX", "Utility", "Reverb/Delay"]),
    "чист": (["чист", "резонанс", "срез", "хирургич", "прозрачн", "pro-q", "tdr nova", "slice eq", "pro-ds"], ["EQ", "Comp"]),
    "резонанс": (["резонанс", "динамическ", "чист", "pro-q", "tdr nova"], ["EQ"]),
    "сайдчейн": (["сайдчейн", "дакер", "кач", "compactor", "shaperbox"], ["Comp", "FX"]),
    "громк": (["громк", "лимитер", "пик", "мастеринг", "клиппер", "pro-l", "clipper", "limiter"], ["Comp"]),
    "переход": (["переход", "остановк", "реверс", "разгон", "глитч", "tape stop", "reverser", "supermassive", "shaperbox", "freqecho"], ["FX", "Reverb/Delay"]),
    "мрачн": (["мрачн", "тёмн", "темн", "демонич", "трэп", "omnisphere", "prophet-vs", "sq80", "littlealterboy", "augmented brass"], ["Synth", "FX"]),
}


def _normalize_text(text):
    text = (text or "").lower().replace("ё", "е")
    text = text.replace("лоу-фай", "лоуфай").replace("lo-fi", "лоуфай").replace("lofi", "лоуфай")
    return text


def _stem(word):
    if len(word) >= 6:
        return word[:5]
    if len(word) >= 4:
        return word[:4]
    return word


def smart_recommend(query, plugins, limit=15):
    clean_query = _normalize_text(query).strip()
    if not clean_query:
        return []

    raw_words = re.findall(r"[a-zа-я0-9\-]+", clean_query)
    words = [w for w in raw_words if len(w) >= 2 and w not in STOP_WORDS]
    if not words:
        return []

    expanded_terms = set()
    boost_categories = set()

    for w in words:
        w_stem = _stem(w)
        expanded_terms.add(w_stem)
        for rule_key, (terms, cats) in INTENT_RULES.items():
            if rule_key in w or w_stem in rule_key:
                for t in terms:
                    expanded_terms.add(_normalize_text(t))
                for c in cats:
                    boost_categories.add(c)

    scored = []
    for plugin in plugins:
        name = _normalize_text(plugin.get("name", ""))
        desc = _normalize_text(plugin.get("description", ""))
        note = _normalize_text(plugin.get("note", ""))
        cat = plugin.get("category", "")

        score = 0
        hits = []

        # Прямые совпадения слов пользователя (самый высокий вес)
        for w in words:
            st = _stem(w)
            if st in name:
                score += 12
                hits.append(w)
            elif st in desc or st in note:
                score += 8
                hits.append(w)

        # Совпадения по расширенным продюсерским терминам
        for term in expanded_terms:
            if term in name:
                score += 6
            elif term in desc or term in note:
                score += 4

        if score == 0:
            continue

        # Бонус за подходящую категорию
        if cat in boost_categories:
            score += 5

        # Небольшой бонус за избранное и частоту использования
        if plugin.get("favorite"):
            score += 2
        if (plugin.get("use_count") or 0) > 0:
            score += 1

        row_copy = dict(plugin)
        row_copy["_smart_score"] = score
        scored.append(row_copy)

    scored.sort(key=lambda x: (-x["_smart_score"], x["name"].lower()))
    return scored[:limit]