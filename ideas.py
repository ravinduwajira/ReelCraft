"""ReelCraft: "Give me an idea" - a viral-style idea that fills a form's blanks.

Uses the local Antigravity CLI (agy). If Antigravity is unreachable or slow, an idea comes from the built-in bank
below (free, offline, English + Sinhala). Recent ideas are remembered so the button does not repeat itself.
Ideas are sized to the video length the user picked.
"""
import random, re

import antigravity_backend as agy

FUNNY_FORMATS = ('POV / relatable', 'expectation vs reality', 'escalation: it keeps getting worse',
                 'fail with a twist ending', 'one clueless character', 'loop ending')

KINDS = {
    'doc': {
        'what': 'a documentary for YouTube',
        'fields': {
            'topic': 'the film as a sharp QUESTION with a specific, surprising angle (not just a subject), 8-20 words',
            'thumb': 'thumbnail text, 2-5 punchy words, ALL CAPS if English',
            'tone': 'exactly one of: classic history documentary | true crime, cold and tense | science and space, full of wonder | nature documentary, calm | video essay, thoughtful',
        },
        'rules': 'Real, well-documented events, people, places or science with public-domain archive photos available '
                 '(history, space, disasters, mysteries, inventions, wars, explorers). A curiosity gap: a fact most '
                 'people get wrong, a forgotten turn, a "how did this happen?" question. Nothing defamatory, no living private people.',
    },
    'story': {
        'what': 'an animated short story with talking animals or people (painted storybook style)',
        'fields': {
            'topic': 'the story premise in 1-3 sentences: who wants what, what stands in the way, the twist',
            'moral': 'the moral or last line, under 12 words',
            'who': 'exactly one of: kids | everyone | grown-ups',
        },
        'rules': 'Characters can be a girl, boy, old man, old woman, hare, fox, owl, tortoise, mouse, deer, crow, '
                 'elephant, monkey. A clear want, a funny or surprising turn, an ending that lands in one line. '
                 'Fable energy, but fresh - not a retelling of a famous fable.',
    },
    'motivation': {
        'what': 'a motivational video with a deep narrated voice and big quote text',
        'fields': {
            'topic': 'the theme plus the opening hook line, e.g. "Discipline - Nobody is coming to save you." 6-25 words',
        },
        'rules': 'One hard truth that stops the scroll, then the turn to hope. Specific and honest, never cheesy. '
                 'Themes: discipline, failure, loneliness of the grind, comparison, quiet years, starting late, '
                 'money mindset, health, family responsibility.',
    },
    'funny': {
        'what': 'a funny animated short (comedy skit) for Reels, Shorts and TikTok',
        'fields': {
            'topic': 'the skit in 1-3 sentences: the situation (shown in the first second), how it escalates, the turn',
            'punchline': 'the last line or final visual gag, under 12 words',
            'format': 'exactly one of: ' + ' | '.join(FUNNY_FORMATS),
        },
        'rules': 'Comedy that goes viral is RELATABLE or ABSURD: an everyday moment everyone has lived (school, work, '
                 'parents, siblings, money, phones, gym, cooking, mornings, online shopping), or a silly "what if" taken '
                 'seriously. Rule of three, escalation, a surprise ending, and a loop or tag-a-friend factor. '
                 'Playful, never mean: no jokes punching down at real people, groups, religions or tragedies; family-safe.',
    },
    'long': {
        'what': 'an explainer video',
        'fields': {
            'topic': 'the video as a question people actually search, with a surprising angle, 8-20 words',
        },
        'rules': 'Everyday things with a hidden "how does that work?", money, science, technology, history of '
                 'ordinary objects. The answer should be explainable with diagrams.',
    },
}

SI_RULES = ('The audience is Sri Lankan. Write every field in natural spoken Sinhala (Sinhala script), except the '
            'fixed-choice fields (tone, who, format), which stay exactly as listed in English. Use Sri Lankan context: '
            'Sri Lankan history and kings, places (Sigiriya, Anuradhapura, Kandy, Galle, Jaffna, Yala, Adam\'s Peak, '
            'tanks/wewa), festivals (Avurudu, Vesak, Poson), village and city life, school, cricket, buses and trains, '
            'food, family, local proverbs, real Sri Lankan events and people from history. Respect every community.')

IT_RULES = ('The audience is Italian. Write every field in natural, idiomatic Italian (as spoken in Italy, not a word-for-word '
            'translation), except the fixed-choice fields (tone, who, format), which stay exactly as listed in English. '
            'Where it fits, use Italian context: Italian history, cities and regions, food, family, school, football, '
            'trains, the euro, everyday Italian life. Respect every community.')

BANK = {
    ('doc', 'it'): [
        {'topic': 'Perché la Torre di Pisa pende da 850 anni e non è mai crollata?', 'thumb': 'NON CADE MAI', 'tone': 'classic history documentary'},
        {'topic': 'Come fecero i Romani a costruire una cupola di cemento che resiste da quasi 2.000 anni?', 'thumb': 'IL CEMENTO ETERNO', 'tone': 'video essay, thoughtful'},
        {'topic': 'Cosa successe davvero a Pompei nelle 24 ore dopo l\'eruzione del 79 d.C.?', 'thumb': '24 ORE A POMPEI', 'tone': 'classic history documentary'},
    ],
    ('story', 'it'): [
        {'topic': 'Un gatto di Napoli che ruba una sfogliatella ogni mattina scopre che il pasticciere la lascia lì apposta per lui.', 'moral': 'A volte chi ci aiuta non si fa vedere.', 'who': 'everyone'},
        {'topic': 'Una piccola tartaruga vuole vedere il mare, ma tutti le dicono che è troppo lenta per arrivarci prima dell\'estate.', 'moral': 'Piano piano si arriva lontano.', 'who': 'kids'},
    ],
    ('motivation', 'it'): [
        {'topic': 'Gli anni silenziosi - Nessuno applaude mentre costruisci. Costruisci lo stesso.'},
        {'topic': 'Non sei in ritardo - Corri sul tuo orologio, non su quello degli altri.'},
        {'topic': 'Disciplina - La motivazione se ne va il martedì. La disciplina resta.'},
    ],
    ('funny', 'it'): [
        {'topic': 'Un ragazzo prova ad aprire un pacchetto di patatine in silenzio durante un esame. Ogni tentativo fa più rumore del precedente, finché tutta l\'aula lo guarda.', 'punchline': 'La prof allunga la mano: "Condividi."', 'format': 'escalation: it keeps getting worse'},
        {'topic': 'La nonna dice "mangia solo un piatto" e poi continua a portare portate fino a mezzanotte.', 'punchline': '"E adesso il secondo."', 'format': 'POV / relatable'},
    ],
    ('long', 'it'): [
        {'topic': 'Perché il caffè espresso italiano ha bisogno di esattamente 9 bar di pressione?'},
        {'topic': 'Dove vanno davvero i soldi quando paghi con la carta?'},
        {'topic': 'Come fa il telefono a sapere dove sei anche senza internet?'},
    ],
    ('doc', 'en'): [
        {'topic': 'Why did the "unsinkable" Titanic carry lifeboats for only half its passengers?', 'thumb': 'HALF WERE LEFT', 'tone': 'classic history documentary'},
        {'topic': 'How did 1969 computers weaker than a calculator land men on the Moon?', 'thumb': 'WEAKER THAN YOUR PHONE', 'tone': 'science and space, full of wonder'},
        {'topic': 'The 1883 Krakatoa eruption was heard 4,800 km away. What happened to the world after?', 'thumb': 'THE LOUDEST SOUND', 'tone': 'classic history documentary'},
        {'topic': 'Why did the Great Pyramid stay the tallest building on Earth for almost 4,000 years?', 'thumb': '4,000 YEARS ON TOP', 'tone': 'classic history documentary'},
        {'topic': 'How did a single missing bolt bring down the Tacoma Narrows Bridge?', 'thumb': 'IT DANCED, THEN FELL', 'tone': 'video essay, thoughtful'},
    ],
    ('doc', 'si'): [
        {'topic': 'කාශ්‍යප රජු ගල් පර්වතයක් මුදුනේ මාලිගාවක් හැදුවේ ඇයි?', 'thumb': 'සීගිරියේ රහස', 'tone': 'classic history documentary'},
        {'topic': 'ක්‍රිස්තු පූර්වයේ අනුරාධපුරයේ වැව් හැදුවේ කොහොමද, අදටත් ඒවා වැඩ කරන්නේ ඇයි?', 'thumb': 'දහස් අවුරුදු වැව', 'tone': 'video essay, thoughtful'},
        {'topic': '2004 සුනාමිය එදා උදේ ලංකාවට ආවේ කොහොමද? කිසිවෙක් කලින් නොදැනගත්තේ ඇයි?', 'thumb': 'එදා උදේ', 'tone': 'classic history documentary'},
        {'topic': 'ශ්‍රී ලංකාවට තේ ආවේ කොහොමද? කෝපි වගාව විනාශ වුණ හැටි', 'thumb': 'කෝපි වෙනුවට තේ', 'tone': 'classic history documentary'},
    ],
    ('story', 'en'): [
        {'topic': 'A crow who collects shiny things finds a lost key and must choose between keeping it and helping the old woman who cannot get home.', 'moral': 'What you give back shines longer.', 'who': 'everyone'},
        {'topic': 'A tortoise is laughed at for building his house too slowly, until the first monsoon storm arrives.', 'moral': 'Slow hands build what storms cannot break.', 'who': 'kids'},
        {'topic': 'A young fox pretends to be brave to impress the forest, and gets stuck on the wrong side of the river.', 'moral': 'Real courage is asking for help.', 'who': 'kids'},
    ],
    ('story', 'si'): [
        {'topic': 'අවුරුදු චාරිත්‍රවලට ලෑස්ති වෙන ගමේ, පොඩි හාවෙක් ලිප ගිනි මොහොත අමතක කරනවා. ඊට පස්සේ මුළු කැලෑවම උදව් කරනවා.', 'moral': 'එකට ඉන්නකොට කිසි දෙයක් පරක්කු නෑ.', 'who': 'kids'},
        {'topic': 'වැව අයිනේ ඉන්න ආඩම්බර කොකෙක්, තමන්ට වඩා පොඩි මාළුවෙක්ගෙන් ලොකු පාඩමක් ඉගෙන ගන්නවා.', 'moral': 'පොඩි අයත් ලොකු දේවල් දන්නවා.', 'who': 'kids'},
        {'topic': 'නගරයට ගිය පුතා අවුරුදු දහයකට පස්සේ ගමට එනකොට, අම්මා තාම එයා ආසම කෑම හදාගෙන බලාගෙන ඉන්නවා.', 'moral': 'ගෙදර කියන්නේ කවුරුහරි බලාගෙන ඉන්න තැන.', 'who': 'grown-ups'},
    ],
    ('motivation', 'en'): [
        {'topic': 'The quiet years - Nobody claps while you are building. Build anyway.'},
        {'topic': 'Starting late - You are not behind. You are on your own clock.'},
        {'topic': 'Discipline - Motivation leaves by Tuesday. Discipline stays.'},
    ],
    ('motivation', 'si'): [
        {'topic': 'නිහඬ අවුරුදු - ඔයා හදනකොට කවුරුත් අත්පුඩි ගහන්නේ නෑ. ඒත් හදන්න.'},
        {'topic': 'පරක්කු වුණා කියලා හිතන්න එපා - ඔයාගේ කාලය ඔයාගේම ඔරලෝසුවෙන්.'},
        {'topic': 'අම්මා තාත්තා වෙනුවෙන් - ඔයා මහන්සි වෙන්නේ කා වෙනුවෙන්ද කියලා අමතක කරන්න එපා.'},
    ],
    ('funny', 'en'): [
        {'topic': 'A man tries to quietly open a crisp packet in a silent exam hall. Every try is louder than the last, until the whole room is watching.', 'punchline': 'The teacher holds out her hand: "Share."', 'format': 'escalation: it keeps getting worse'},
        {'topic': 'What if your phone battery had feelings? At 1% it starts writing a goodbye letter while you search for a charger.', 'punchline': 'Plugged in. "I am never forgiving you."', 'format': 'one clueless character'},
        {'topic': 'A cat watches its owner do a home workout video and copies every move perfectly, then refuses to do the last one.', 'punchline': 'The cat walks off: "Same time tomorrow."', 'format': 'fail with a twist ending'},
    ],
    ('funny', 'si'): [
        {'topic': 'අම්මා "විනාඩි පහෙන් එනවා" කියලා කඩේට යනවා. පැය දෙකක් යනකොට ගෙදර අයට මොකද වෙන්නේ.', 'punchline': 'අම්මා එනවා: "පාරේදී නැන්දා කෙනෙක් හම්බුණා."', 'format': 'POV / relatable'},
        {'topic': 'බස් එකේ "තව එක්කෙනෙක්ට ඉඩ තියෙනවා" කියලා කොන්දොස්තර මහත්තයා මුළු ගමම ඇතුළට දානවා.', 'punchline': '"පිටිපස්සට යන්න, තව ඉඩ තියෙනවා!"', 'format': 'escalation: it keeps getting worse'},
    ],
    ('long', 'en'): [
        {'topic': 'Why does a plane wing actually lift? (It is not what your teacher said)'},
        {'topic': 'Where does the money go when you tap your card?'},
        {'topic': 'How does your phone know where you are without the internet?'},
    ],
    ('long', 'si'): [
        {'topic': 'බැංකුවට දාන සල්ලි ඇත්තටම යන්නේ කොහෙද?'},
        {'topic': 'දුම්රියක් කෝච්චි පීල්ලෙන් පනින්නේ නැත්තේ ඇයි?'},
        {'topic': 'ලංකාවේ විදුලිය හැදෙන්නේ කොහොමද, බිල වැඩි වෙන්නේ ඇයි?'},
    ],
}


def _kind(kind):
    return kind if kind in KINDS else 'long'


def minutes(length):
    """'8 minutes' -> 8.0, '45 seconds' -> 0.75, '' -> None"""
    m = re.match(r'\s*(\d+(?:\.\d+)?)\s*(min|sec)', length or '', re.I)
    if not m: return None
    return float(m.group(1)) / (60 if m.group(2).lower() == 'sec' else 1)


def length_rules(length):
    m = minutes(length)
    if m is None: return '', False
    words = round(m * 145)
    if m <= 1.5:
        return (f'LENGTH: the video is {length} (about {words} spoken words). The idea must fit that: ONE sharp question '
                'or claim with ONE payoff, nothing that needs background or several parts.\n'), False
    if m <= 5:
        size = 'a focused topic with 2 to 3 parts: the hook, the explanation, and a twist or payoff'
    elif m <= 10:
        size = 'a topic rich enough for 4 to 5 chapters, each with its own question, example or turn'
    else:
        size = 'a big topic with real depth for 5 to 7 chapters: background, several turns, stories or cases, and a strong ending'
    return (f'LENGTH: the video is {length} (about {words} spoken words). Size the idea to it: {size}. '
            'Not too thin to fill the time, not so big it has to be rushed.\n'), True


def prompt_for(kind, lang, style, recent, length=''):
    k = KINDS[_kind(kind)]
    rules, outline = length_rules(length)
    fields = '\n'.join(f'- "{n}": {d}' for n, d in k['fields'].items())
    if outline:
        fields += ('\n- "outline": the chapters or parts in order, sized to the length, as short titles joined by " / "'
                   + (' (in Sinhala)' if lang == 'si' else ' (in Italian)' if lang == 'it' else ''))
    avoid = '\n'.join(f'- {r}' for r in recent[-15:]) or '- (none yet)'
    return (
        f'Invent ONE fresh idea for {k["what"]}' + (f' in the style "{style}"' if style else '') + ' that has a real chance '
        'to go viral on YouTube / Shorts / Reels. Viral means: a curiosity gap in the first line, specific details '
        '(names, numbers, places), emotional stakes, a payoff worth waiting for, and a topic people search or share.\n'
        f'{k["rules"]}\n' + rules + (SI_RULES + '\n' if lang == 'si' else IT_RULES + '\n' if lang == 'it' else 'Write in English.\n') +
        f'Do not repeat or closely copy these recent ideas:\n{avoid}\n'
        'Copyright-safe: original idea, no film/TV/game franchises, no real brands as the subject.\n'
        f'Reply with ONLY a JSON object with these keys:\n{fields}\n- "why": one short English sentence on why it could go viral'
    )


def clean(kind, idea):
    k = KINDS[_kind(kind)]
    res = {n: str(idea.get(n, '')).strip() for n in k['fields']}
    if 'tone' in res and res['tone'] not in ('classic history documentary', 'true crime, cold and tense', 'science and space, full of wonder', 'nature documentary, calm', 'video essay, thoughtful'):
        res['tone'] = 'classic history documentary'
    if 'who' in res and res['who'] not in ('kids', 'everyone', 'grown-ups'):
        res['who'] = 'everyone'
    if 'format' in res and res['format'] not in FUNNY_FORMATS:
        res['format'] = ''
    res['why'] = str(idea.get('why', '')).strip()
    if str(idea.get('outline', '')).strip():
        res['outline'] = str(idea['outline']).strip()
    return res


def generate(kind, lang='en', style='', recent=(), length=''):
    kind = _kind(kind); lang = lang if lang in ('si', 'it') else 'en'
    recent = list(recent)
    why_bank = 'From the built-in idea list (Antigravity was not reachable).'
    if agy.is_connected():
        try:
            raw = agy.run_json(prompt_for(kind, lang, style, recent, length), timeout=180)
            idea = clean(kind, raw if isinstance(raw, dict) else {})
            if idea.get('topic'):
                idea['source'] = 'antigravity'
                return idea
        except Exception:
            pass
    else:
        why_bank = ('From the built-in idea list: the Antigravity CLI (agy) is not installed on this PC, '
                    'so new ideas cannot be written yet.')
    pool = [i for i in BANK.get((kind, lang), BANK[(kind, 'en')]) if i['topic'] not in recent] or BANK.get((kind, lang), BANK[(kind, 'en')])
    idea = dict(random.choice(pool)); idea['why'] = why_bank
    return clean(kind, idea) | {'source': 'bank'}
