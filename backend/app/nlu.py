"""OFFLINE rule-based natural-language understanding (deterministic, no LLM).
Extracts hard constraints vs soft preferences and resolves follow-ups from conversation state."""
from __future__ import annotations
import re, statistics
from .dataset import MovieDB
from .models import Intent, Constraints

GENRE_WORDS = {
    "animated": "Animation", "animation": "Animation", "cartoon": "Animation", "cartoons": "Animation", "anime": "Animation",
    "sci-fi": "Sci-Fi", "scifi": "Sci-Fi", "sci fi": "Sci-Fi", "science fiction": "Sci-Fi",
    "romantic comedy": "Romance", "rom-com": "Romance", "romance": "Romance", "romantic": "Romance",
    "comedy": "Comedy", "comedies": "Comedy", "thriller": "Thriller", "thrillers": "Thriller", "horror": "Horror",
    "drama": "Drama", "dramas": "Drama", "action": "Action", "adventure": "Adventure", "fantasy": "Fantasy",
    "crime": "Crime", "mystery": "Mystery", "whodunit": "Mystery", "musical": "Musical", "musicals": "Musical",
    "war": "War", "family": "Family", "documentary": "Documentary", "biopic": "Biography", "biography": "Biography",
    "history": "History", "historical": "History", "sport": "Sport", "sports": "Sport", "music": "Music",
}
MOOD_WORDS = {
    "hopeful": ["hopeful"], "hope": ["hopeful"], "uplifting": ["uplifting", "hopeful"], "feel-good": ["uplifting", "heartwarming", "comforting"],
    "feel good": ["uplifting", "heartwarming", "comforting"], "heartwarming": ["heartwarming"], "wholesome": ["heartwarming", "comforting"],
    "emotional": ["emotional", "tearjerker"], "touching": ["emotional", "heartwarming"], "moving": ["emotional"], "tearjerker": ["tearjerker"],
    "sad": ["emotional", "bittersweet"], "dark": ["dark", "gritty"], "gritty": ["gritty"], "intense": ["intense"],
    "scary": ["scary"], "spooky": ["scary"], "creepy": ["scary"], "thrilling": ["thrilling", "tense"], "exciting": ["thrilling", "adrenaline"],
    "action-packed": ["thrilling", "adrenaline"], "tense": ["tense", "suspenseful"], "suspenseful": ["suspenseful"],
    "funny": ["funny"], "hilarious": ["funny"], "laugh": ["funny"], "comedic": ["funny"], "light-hearted": ["playful", "funny", "comforting"],
    "lighthearted": ["playful", "funny", "comforting"], "romantic": ["romantic"], "mind-bending": ["mind-bending", "cerebral"],
    "twisty": ["mind-bending", "suspenseful"], "thoughtful": ["thoughtful", "cerebral"], "cerebral": ["cerebral"], "deep": ["thoughtful"],
    "cozy": ["comforting"], "comforting": ["comforting"], "relaxing": ["comforting"], "epic": ["epic"], "quirky": ["quirky"],
    "whimsical": ["whimsical"], "inspiring": ["inspiring"], "inspirational": ["inspiring"], "motivational": ["inspiring"],
    "nostalgic": ["nostalgic"], "melancholic": ["melancholic"], "bittersweet": ["bittersweet"], "stylish": ["stylish"], "awe": ["awe"],
    "adventurous": ["adventurous"], "playful": ["playful"],
}
LANG_WORDS = {"hindi": "Hindi", "bollywood": "Hindi", "korean": "Korean", "japanese": "Japanese", "french": "French", "spanish": "Spanish",
              "italian": "Italian", "telugu": "Telugu", "mandarin": "Mandarin", "chinese": "Mandarin", "portuguese": "Portuguese", "english": "English"}
OFFTOPIC = re.compile(r"\b(news|weather|stock|bitcoin|crypto|capital of|president|prime minister|translate|write (me )?(a )?(code|program|essay)|"
                      r"python|recipe|homework|solve|calculate|football score|cricket score|who won)\b")
GREET = re.compile(r"^\s*(hi|hello|hey|yo|good (morning|evening)|thanks|thank you|help)\W*$")
NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "an": 1, "a": 1}
FOLLOW_START = re.compile(r"^\s*(and |but |also |what about|how about|more |less |fewer |something (shorter|longer|lighter|darker|else|different|newer|older|funnier|"
                          r"calmer|scarier)|shorter|longer|lighter|darker|remove|exclude|only |without |no |not |another|any other|those|these|same but|make it|can you|"
                          r"older|newer|funnier|calmer)", re.I)

def _num(s):
    s = s.lower()
    return NUMW.get(s) if s in NUMW else (float(s) if re.fullmatch(r"\d+(\.\d+)?", s) else None)

def parse_runtime(t: str):
    """Return (runtime_max, runtime_min, notes)."""
    mx = mn = None
    m = re.search(r"(?:under|less than|below|within|no more than|at most|shorter than|up to|max(?:imum)?)\s+(\d+(?:\.\d+)?|one|two|three|four|an?)\s*(hours?|hrs?|h|minutes?|mins?|m)\b(?:\s*(?:and a half|and half))?", t)
    if m:
        v = _num(m.group(1)); unit = m.group(2)
        if v is not None:
            mx = int(v * 60) if unit.startswith("h") else int(v)
            if "and a half" in m.group(0) or "and half" in m.group(0): mx += 30
    m2 = re.search(r"(\d+)\s*(?:minutes?|mins?)\s*(?:or less|or shorter|max)", t)
    if m2: mx = int(m2.group(1))
    m3 = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\s*(?:or less|or shorter|max)", t)
    if m3: mx = int(float(m3.group(1)) * 60)
    if re.search(r"(?:over|more than|longer than|at least|above)\s+(\d+(?:\.\d+)?|one|two|three)\s*(hours?|hrs?|minutes?|mins?)", t):
        mm = re.search(r"(?:over|more than|longer than|at least|above)\s+(\d+(?:\.\d+)?|one|two|three)\s*(hours?|hrs?|minutes?|mins?)", t)
        v = _num(mm.group(1)); mn = int(v * 60) if mm.group(2).startswith("h") else int(v)
    return mx, mn

def parse_message(text: str, db: MovieDB, prev: dict | None, profile: dict) -> Intent:
    t = text.lower().replace("’", "'").strip()
    prev = prev or {}
    notes: list[str] = []
    titles = db.find_titles(text)
    if GREET.match(t): return Intent(kind="chitchat", raw_query=text)
    if re.search(r"\b(my watch ?list|on my list|saved movies)\b", t) and not titles and re.search(r"\b(show|what|list|display|see|open)\b", t):
        return Intent(kind="watchlist", raw_query=text)
    if re.search(r"(my (taste|preferences?|profile)|what do you know about me)", t) and re.search(r"\b(show|what|tell|summar)", t):
        return Intent(kind="profile", raw_query=text)
    if len(titles) >= 2 and re.search(r"\b(compare|versus|vs\.?|difference between|which is better|or)\b", t):
        return Intent(kind="compare", raw_query=text, compare_ids=[m.id for m in titles[:3]])
    cast_hits = []
    for m in db.movies:
        for c in m.cast:
            if len(c) > 5 and c.lower() in t and c not in cast_hits: cast_hits.append(c)

    # ---- follow-up detection
    has_prev = bool(prev.get("last_rec_ids"))
    new_genre_words = [w for w in GENRE_WORDS if re.search(r"(?<![a-z-])" + re.escape(w) + r"(?![a-z-])", t)]
    words = re.findall(r"[a-z'-]+", t)
    followup = has_prev and not titles and not cast_hits and (bool(FOLLOW_START.match(t)) or len(words) <= 4)
    if has_prev and not followup and len(words) <= 8 and not titles and re.search(
            r"\b(shorter|longer|less intense|more emotional|lighter|darker|funnier|something else|different|watched|remove)\b", t):
        followup = True

    c = Constraints(**(prev.get("constraints") or {})) if followup else Constraints()
    soft = list(prev.get("soft_moods", [])) if followup else []
    avoid = list(prev.get("avoid_moods", [])) if followup else []
    anchors = list(prev.get("anchors", [])) if followup else []
    actors = list(prev.get("actors", [])) if followup else []
    prev_ids = prev.get("last_rec_ids", [])
    prev_movies = [db.get(i) for i in prev_ids if db.get(i)]
    sem_parts: list[str] = [prev.get("semantic_query", "")] if followup else []

    # ---- anchors / actors
    if titles:
        anchors = [m.id for m in titles]
        sem_parts = []
    if cast_hits:
        actors = cast_hits; sem_parts = []; c.actors = cast_hits; notes.append('cast filter: ' + ', '.join(cast_hits))
    if followup is False and not titles: anchors = [] if not titles else anchors

    # ---- runtime
    mx, mn = parse_runtime(t)
    if mx: c.runtime_max = mx; notes.append(f"runtime: at most {mx} min (stated)")
    if mn: c.runtime_min = mn; notes.append(f"runtime: at least {mn} min (stated)")
    if re.search(r"\b(short(er)?|quick|brief)\b", t) and not mx and not re.search(r"short ?film", t):
        rts = [m.runtime_min for m in prev_movies if m.runtime_min]
        if followup and rts and re.search(r"shorter|quick", t):
            ref = int(statistics.median(rts)); c.runtime_max = max(80, ref - 1)
            notes.append(f"'shorter' interpreted as at most {c.runtime_max} min (below the median {ref} min of the previous results)")
        elif "shorter" in t and anchors and db.get(anchors[0]) and db.get(anchors[0]).runtime_min:
            ref = db.get(anchors[0]).runtime_min; c.runtime_max = ref - 1
            notes.append(f"'shorter' interpreted as at most {c.runtime_max} min (shorter than {db.get(anchors[0]).title}, {ref} min)")
        else:
            c.runtime_max = 110; notes.append("'short' interpreted as under 110 min")
    if re.search(r"\blong(er)?\b|\bepic length\b", t) and not mn and not re.search(r"\blong ago\b", t):
        rts = [m.runtime_min for m in prev_movies if m.runtime_min]
        ref = int(statistics.median(rts)) if rts else 120
        c.runtime_min = ref + 1; notes.append(f"'longer' interpreted as over {ref} min")
    # ---- language
    for w, l in LANG_WORDS.items():
        if w == "english" and not re.search(r"in english|english[- ]language|english (movie|film)s?", t): continue
        if re.search(r"\b" + w + r"\b", t) and not re.search(r"\b" + w + r" (actor|actress)\b", t):
            if l not in c.languages: c.languages = (c.languages if followup and "only" not in t and "what about" not in t else []) + [l]
            notes.append(f"language: {l}")
    if re.search(r"\b(non-english|foreign)\b", t):
        c.languages = [l for l in db.languages if l != "English"]; notes.append("language: any non-English")
    # ---- genres (hard include / exclude)
    neg = re.findall(r"(?:no|not|without|except|avoid|skip|exclude|remove)\s+(?:any\s+)?([a-z -]+?)(?:\s+(?:movies?|films?)|\b)", t)
    neg_text = " ".join(neg)
    exclude = []
    for w in new_genre_words:
        pat = r"(?:no|not|without|except|avoid|skip|exclude|less|remove)\s+(?:any\s+)?(?:\w+\s+)?" + re.escape(w)
        if re.search(pat, t) and "less intense" not in t:
            exclude.append(GENRE_WORDS[w])
    inc = []
    for w in new_genre_words:
        g = GENRE_WORDS[w]
        if g in exclude: continue
        if w in ("romantic",) : continue          # 'romantic' is handled as a mood, not a hard genre
        if w == "family" and re.search(r"family[- ]friendly|(for|with|by|enjoy)\s+(my |the |your )?(whole )?family|whole family|\bkids\b|children", t): continue
        if w == "war" and re.search(r"\bwar(s)?\b", t) is None: continue
        if w in ("music",) and re.search(r"about music|musical", t) is None: continue
        if g not in inc: inc.append(g)
    if exclude:
        c.exclude_genres = sorted(set(c.exclude_genres + exclude)); notes.append("excluded genres: " + ", ".join(exclude))
        c.include_genres = [g for g in c.include_genres if g not in exclude]
    if inc:
        if followup and re.search(r"\b(what|how) about|only|just|instead\b", t): c.include_genres = inc
        else: c.include_genres = sorted(set(inc) if not followup else set(inc) | set(c.include_genres))
        notes.append("genre filter: " + ", ".join(c.include_genres))
    # ---- family friendly
    if re.search(r"family[- ]friendly|(for|with|by|enjoy)\s+(my |the |your )?(whole )?(family|kids|children)|whole family|kid[- ]safe|safe for kids|\bkids\b", t):
        c.family_friendly = True; notes.append("family-friendly (editorial content descriptors, approximate)")
    # ---- years
    ym = re.search(r"\b(?:from the |in the )?(19[4-9]0|20[0-2]0)s\b", t)
    if ym:
        y = int(ym.group(1)); c.year_min, c.year_max = y, y + 9; notes.append(f"decade {y}s")
    if re.search(r"\b(classic|older|old[- ]school|vintage|golden age)\b", t): c.year_max = 1999; notes.append("older/classic -> year <= 1999")
    if re.search(r"\b(recent|newer|modern|new releases?|latest|contemporary)\b", t): c.year_min = 2010; notes.append("recent -> year >= 2010")
    # ---- watched / else
    if re.search(r"(remove|exclude|hide|skip|without|don't show|do not show).{0,25}(watched|seen)|haven'?t (watched|seen)|not (yet )?(watched|seen)|unseen", t):
        c.exclude_watched = True; notes.append("excluding films you've marked watched")
    if re.search(r"(include|show).{0,20}(watched|seen)", t): c.exclude_watched = False
    if re.search(r"something else|different|another|other options|more like (this|these)|any other|else\b", t) and has_prev:
        c.exclude_ids = sorted(set(c.exclude_ids + prev_ids)); notes.append("excluding the previous recommendations")
    # ---- moods (soft)
    new_moods: list[str] = []
    for w, ms in MOOD_WORDS.items():
        if re.search(r"(?<![a-z-])" + re.escape(w) + r"(?![a-z-])", t):
            neg_mood = re.search(r"(?:not|less|no|without|nothing too|isn't|avoid)\s+(?:too\s+|very\s+)?" + re.escape(w), t)
            for m in ms:
                if neg_mood:
                    if m not in avoid: avoid.append(m)
                elif m not in new_moods: new_moods.append(m)
    # relative follow-up phrases
    if re.search(r"less intense|calmer|gentler|milder|not (so|too) intense|less violent", t):
        ints = [m.intensity for m in prev_movies if m.intensity]
        ref = int(round(statistics.median(ints))) if ints else 3
        c.intensity_max = max(2, ref - 1); new_moods += ["comforting"]; avoid += ["intense"]
        notes.append(f"'less intense' interpreted as intensity <= {c.intensity_max} on the editorial 1-5 scale (previous median {ref})")
    if re.search(r"lighter|more fun|funnier|less serious", t):
        c.intensity_max = min(c.intensity_max or 3, 3); new_moods += ["funny", "playful", "comforting"]; notes.append("'lighter' -> intensity <= 3 and funny/playful mood boost")
    if re.search(r"darker|grittier", t): new_moods += ["dark", "gritty"]
    if re.search(r"more emotional|more moving|tear", t): new_moods += ["emotional", "tearjerker"]
    if re.search(r"scarier", t): new_moods += ["scary"]
    new_moods = [m for m in dict.fromkeys(new_moods) if m not in avoid]
    soft = list(dict.fromkeys(([m for m in soft if m not in avoid] if followup else []) + new_moods))
    avoid = list(dict.fromkeys(avoid))

    # ---- out of scope
    movie_signal = bool(titles or cast_hits or inc or new_moods or exclude or c.runtime_max or c.languages or c.family_friendly or followup)
    if OFFTOPIC.search(t) and not movie_signal:
        return Intent(kind="out_of_scope", raw_query=text)

    # ---- semantic query text (what gets embedded)
    cleaned = re.sub(r"\b(something|recommend|suggest|show me|give me|i want|i'd like|can you|please|a movie|movies|film|films|like|similar to|but)\b", " ", t)
    cleaned = re.sub(r"\b(more|less|but|and|the|a|an|me|some)\b|[,.!?]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if followup and not titles:
        sem = (prev.get("semantic_query") or "").strip()
        extra = " ".join(soft + [g.lower() for g in c.include_genres])
        sem = (sem + " " + extra).strip() if extra else sem
    else:
        sem = cleaned
    for aid in anchors:
        a = db.get(aid)
        if a and a.title.lower() in sem: sem = sem.replace(a.title.lower(), " ")
    sem = re.sub(r"\s+", " ", sem).strip()
    intent = Intent(kind="recommend", raw_query=text, semantic_query=sem or t, anchors=anchors, actors=actors, soft_moods=soft,
                    avoid_moods=avoid, constraints=c, is_followup=followup, interpretations=notes, source="offline-rules")
    if followup: intent.interpretations.insert(0, "Treated as a follow-up to the previous request (kept earlier constraints and preferences)")
    return intent
