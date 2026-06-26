#!/usr/bin/env python3
"""Bram Stoker's *Dracula* -> Lingua Primae metagraph (self-contained, offline).

Same scheme as the Frankenstein build (Living Knowledge, Sec 4.2 - seven atomics
in three classes). Each sentence S -> a graph (graph_id == S); concept vertices
deduped globally => one interlinked metagraph. Arc.anchor carries phi(e):
qualifier C (Relation) or heuristic/agent P (Operation).

Target DB schema (NOTE: arcs now include a guid column):
  vertices(id, guid, name, type, value)
  arcs(id, graph_id, name, type, guid, start, end, weight, anchor)
"""
import csv, json, os, re, sys, uuid
from collections import Counter

IN_PATH = "dracula.txt"
OUT_DIR = "dracula_output"

# ============================ CLOSED-CLASS LEXICONS ======================== #
ARTICLES = {"a", "an", "the"}
DETERMINERS = ARTICLES | {
    "this", "that", "these", "those", "my", "your", "his", "her", "its",
    "our", "their", "thy", "thine", "no", "every", "each", "some", "any",
    "all", "both", "half", "such", "another", "either", "neither", "many",
    "much", "few", "several", "enough", "whatever", "whichever", "yon",
    "yonder", "certain", "same", "own"}
PRONOUNS = {
    "i", "you", "he", "she", "it", "we", "they", "me", "him", "us", "them",
    "mine", "yours", "hers", "ours", "theirs", "myself", "yourself", "himself",
    "herself", "itself", "ourselves", "yourselves", "themselves", "who",
    "whom", "whose", "which", "what", "thou", "thee", "ye", "whoever",
    "whomever", "one", "ones", "none", "anybody", "anyone", "anything",
    "everybody", "everyone", "everything", "nobody", "nothing", "somebody",
    "someone", "something", "oneself"}
PREPOSITIONS = {
    "of", "in", "on", "at", "by", "for", "with", "about", "against",
    "between", "into", "through", "throughout", "during", "before", "after",
    "above", "below", "to", "from", "up", "down", "over", "under", "upon",
    "within", "without", "toward", "towards", "among", "amongst", "beneath",
    "beside", "besides", "beyond", "near", "off", "onto", "per", "unto",
    "via", "amid", "amidst", "across", "behind", "around", "along", "round",
    "till", "despite", "concerning", "regarding", "betwixt"}
COORD_CONJ = {"and", "or", "but", "nor", "yet", "so", "either", "neither"}
SUBORD_CONJ = {
    "because", "although", "though", "while", "whilst", "whereas", "if",
    "unless", "until", "when", "whenever", "where", "wherever", "whether",
    "lest", "ere", "since", "as", "than", "albeit"}
CAUSAL_SUBORD = {"because", "since", "as", "for"}
BE = {"am", "is", "are", "was", "were", "be", "been", "being", "art", "wast",
      "wert", "beest"}
HAVE = {"have", "has", "had", "having", "hath", "hast", "hadst"}
DO = {"do", "does", "did", "doing", "done", "doth", "dost", "didst"}
MODALS = {"will", "would", "shall", "should", "can", "could", "may", "might",
          "must", "ought", "wilt", "shalt", "wouldst", "couldst", "shouldst",
          "mayst", "mightst", "canst", "durst", "need", "dare"}
NEGATIONS = {"not", "n't", "never", "nor", "neither", "nay"}
ADVERBS = {
    "now", "then", "there", "here", "very", "more", "most", "much", "less",
    "least", "too", "also", "even", "only", "still", "again", "ever", "soon",
    "thus", "hence", "far", "near", "away", "back", "else", "once", "twice",
    "well", "perhaps", "indeed", "instead", "how", "why", "when", "where",
    "whence", "whither", "hither", "thither", "henceforth", "withal", "forth",
    "forward", "onward", "anew", "aloud", "apart", "aside", "abroad", "nigh",
    "perchance", "yea", "ay", "aye", "sometimes", "sometime", "oft", "often",
    "always", "almost", "quite", "rather", "somewhat", "however", "moreover",
    "nevertheless", "meanwhile", "therefore", "wherefore", "besides", "yet",
    "ago", "thence", "whereby", "thereby", "therein", "herein", "thereof",
    "thereon", "everywhere", "anywhere", "nowhere", "somewhere", "downward",
    "upward", "inward", "outward", "homeward", "together", "alone", "enough",
    "ere", "anon", "betimes", "elsewhere", "hitherto", "heretofore",
    "thenceforth", "notwithstanding", "fain", "wherewith", "whereon",
    "herewith", "thereupon", "whereof", "natheless", "presently", "lately",
    "shortly", "directly", "scarcely", "hardly", "barely", "merely"}
COPULAS = BE | {"become", "becomes", "became", "becoming", "seem", "seems",
                "seemed", "seeming", "appear", "appears", "appeared",
                "remain", "remains", "remained", "prove", "proved", "proves"}

OPERATION_VERBS = {
    "create", "make", "form", "build", "construct", "fashion", "produce",
    "generate", "fabricate", "mould", "mold", "shape", "compose", "manufacture",
    "forge", "craft", "design", "invent", "transform", "convert", "frame",
    "bestow", "animate", "assemble", "erect", "model", "carve", "weave",
    "cast", "coin", "devise", "concoct", "contrive", "engender", "beget",
    "breed", "kindle", "compound", "constitute"}
TRANSITION_VERBS = {
    "cause", "provoke", "induce", "trigger", "lead", "result", "bring",
    "drive", "force", "compel", "engender", "spark", "kindle", "produce",
    "render", "occasion", "effect", "excite", "rouse", "arouse", "awaken",
    "inspire", "prompt", "stir", "beget", "create"}

IRREGULAR = {
    "was": "be", "were": "be", "is": "be", "am": "be", "are": "be",
    "been": "be", "being": "be", "had": "have", "has": "have", "having": "have",
    "did": "do", "does": "do", "done": "do", "doing": "do", "made": "make",
    "making": "make", "makes": "make", "took": "take", "taken": "take",
    "takes": "take", "taking": "take", "came": "come", "comes": "come",
    "coming": "come", "saw": "see", "seen": "see", "sees": "see",
    "seeing": "see", "knew": "know", "known": "know", "knows": "know",
    "knowing": "know", "got": "get", "gotten": "get", "gets": "get",
    "getting": "get", "gave": "give", "given": "give", "gives": "give",
    "giving": "give", "found": "find", "finds": "find", "finding": "find",
    "thought": "think", "thinks": "think", "thinking": "think", "told": "tell",
    "tells": "tell", "telling": "tell", "became": "become", "becomes": "become",
    "becoming": "become", "left": "leave", "leaves": "leave", "leaving": "leave",
    "felt": "feel", "feels": "feel", "feeling": "feel", "brought": "bring",
    "brings": "bring", "bringing": "bring", "began": "begin", "begun": "begin",
    "begins": "begin", "kept": "keep", "keeps": "keep", "keeping": "keep",
    "held": "hold", "holds": "hold", "holding": "hold", "wrote": "write",
    "written": "write", "writes": "write", "writing": "write", "stood": "stand",
    "stands": "stand", "standing": "stand", "heard": "hear", "hears": "hear",
    "hearing": "hear", "meant": "mean", "means": "mean", "meaning": "mean",
    "met": "meet", "meets": "meet", "meeting": "meet", "ran": "run",
    "runs": "run", "running": "run", "paid": "pay", "pays": "pay",
    "spoke": "speak", "spoken": "speak", "speaks": "speak", "speaking": "speak",
    "lay": "lie", "lain": "lie", "lies": "lie", "lying": "lie", "led": "lead",
    "leads": "lead", "leading": "lead", "grew": "grow", "grown": "grow",
    "grows": "grow", "growing": "grow", "lost": "lose", "loses": "lose",
    "losing": "lose", "fell": "fall", "fallen": "fall", "falls": "fall",
    "falling": "fall", "sent": "send", "sends": "send", "sending": "send",
    "built": "build", "builds": "build", "building": "build",
    "understood": "understand", "drew": "draw", "drawn": "draw", "draws": "draw",
    "broke": "break", "broken": "break", "breaks": "break", "breaking": "break",
    "spent": "spend", "cut": "cut", "rose": "rise", "risen": "rise",
    "rises": "rise", "rising": "rise", "drove": "drive", "driven": "drive",
    "drives": "drive", "driving": "drive", "bought": "buy", "wore": "wear",
    "worn": "wear", "chose": "choose", "chosen": "choose", "sought": "seek",
    "seeks": "seek", "threw": "throw", "thrown": "throw", "caught": "catch",
    "won": "win", "forgot": "forget", "forgotten": "forget", "sprang": "spring",
    "sprung": "spring", "bore": "bear", "borne": "bear", "born": "bear",
    "bears": "bear", "beheld": "behold", "bound": "bind", "sank": "sink",
    "sunk": "sink", "shone": "shine", "wept": "weep", "fled": "flee",
    "struck": "strike", "clung": "cling", "hung": "hang", "swore": "swear",
    "sworn": "swear", "dwelt": "dwell", "slew": "slay", "slain": "slay",
    "goes": "go", "went": "go", "gone": "go", "going": "go", "lit": "light",
    "laid": "lay", "said": "say", "says": "say", "saying": "say"}
IRREGULAR_BASES = set(IRREGULAR.values()) | {
    "create", "destroy", "form", "love", "hate", "fear", "hope", "wish",
    "seek", "find", "kill", "murder", "pursue", "follow", "wander", "gaze",
    "behold", "discover", "resolve", "determine", "perceive", "endeavour",
    "endeavor", "continue", "return", "appear", "enter", "quit", "approach",
    "regard", "consider", "imagine", "conceive", "relate", "describe",
    "possess", "obtain", "procure", "receive", "produce", "occupy", "inhabit",
    "sleep", "watch", "guard", "protect", "attack", "bite", "drink", "open"}

ADJECTIVES = {
    "good", "great", "new", "old", "young", "little", "small", "large", "big",
    "long", "short", "high", "low", "deep", "wide", "broad", "narrow", "thick",
    "thin", "heavy", "light", "dark", "bright", "pale", "white", "black",
    "red", "green", "blue", "grey", "gray", "cold", "hot", "warm", "cool",
    "icy", "frozen", "wild", "calm", "quiet", "silent", "loud", "soft", "hard",
    "rough", "smooth", "sharp", "dull", "sweet", "bitter", "sad", "happy",
    "joyful", "sorrowful", "miserable", "wretched", "dismal", "gloomy",
    "dreadful", "fearful", "horrible", "horrid", "hideous", "ghastly",
    "monstrous", "terrible", "frightful", "awful", "fierce", "savage", "cruel",
    "gentle", "kind", "tender", "fond", "dear", "beloved", "lovely",
    "beautiful", "fair", "ugly", "noble", "base", "vile", "wicked", "evil",
    "innocent", "guilty", "pure", "holy", "sacred", "divine", "human", "mortal",
    "immortal", "dead", "alive", "living", "weak", "strong", "feeble", "frail",
    "powerful", "mighty", "vast", "immense", "infinite", "eternal", "ancient",
    "modern", "strange", "curious", "wonderful", "marvellous", "amazing",
    "common", "rare", "true", "false", "real", "certain", "sure", "clear",
    "obscure", "secret", "hidden", "open", "free", "poor", "rich",
    "unhappy", "anxious", "eager", "weary", "tired", "restless", "lonely",
    "solitary", "desolate", "barren", "fertile", "dreary", "bleak",
    "sublime", "majestic", "magnificent", "splendid", "glorious", "grand",
    "humble", "proud", "haughty", "bold", "brave", "timid", "fearless",
    "deadly", "fatal", "sickly", "ill", "healthy", "sound", "faint",
    "dim", "vague", "distant", "remote", "present", "absent", "former",
    "latter", "whole", "entire", "complete", "perfect", "broken", "ruined",
    "delightful", "agreeable", "pleasant", "amiable", "benevolent",
    "generous", "selfish", "jealous", "envious", "vengeful", "furious",
    "passionate", "ardent", "violent", "raging", "frantic", "mad", "insane",
    "rational", "reasonable", "wise", "foolish", "ignorant", "learned", "able",
    "unable", "capable", "worthy", "unworthy", "fit", "useful",
    "useless", "vain", "idle", "busy", "active", "swift", "slow", "rapid",
    "sudden", "gradual", "constant", "frequent", "single", "double",
    "chief", "principal", "main", "important", "necessary", "natural",
    "unnatural", "supernatural", "earthly", "heavenly", "wintry", "stormy",
    "serene", "tranquil", "peaceful", "melancholy", "mournful",
    "tearful", "pitiable", "helpless", "hopeless", "hopeful", "deserted",
    "abandoned", "forlorn", "accursed", "blessed", "cursed", "strange",
    "pallid", "bloody", "crimson", "scarlet", "uneasy", "nervous", "afraid",
    "asleep", "awake", "undead", "ghostly", "haggard", "feverish"}
ADJ_SUFFIXES = ("ous", "ful", "ive", "able", "ible", "ical", "ic", "ish",
                "less", "ent", "ant", "ary", "ory", "ane", "ine", "ile",
                "ese", "like", "most", "esque", "some", "id")
NOUN_SUFFIXES = ("tion", "sion", "ment", "ness", "ity", "ship", "hood", "dom",
                 "ism", "ist", "ance", "ence", "ure", "age", "ery", "cy",
                 "or", "ar", "ling")
PUNCT = set(".,;:!?-\"'`()[]{}_")

# ============================ NORMALIZE / SEGMENT ========================== #
def normalize(text):
    text = text.replace("“", '"').replace("”", '"')
    text = text.replace("‘", "'").replace("’", "'")
    text = text.replace("—", " -- ").replace("–", " -- ")
    text = text.replace("…", ".")
    return text

ABBREV = {"mr", "mrs", "ms", "dr", "st", "mt", "sr", "jr", "rev", "hon",
          "prof", "capt", "col", "gen", "lt", "sgt", "no", "vol", "etc", "vs"}
_SENT_END = re.compile(r'([.!?]+["\')\]]?)(\s+)')

def split_sentences(paragraph):
    out, start = [], 0
    for m in _SENT_END.finditer(paragraph):
        end = m.end(1)
        prev = paragraph[max(0, start):end]
        words = re.findall(r"[A-Za-z.]+", prev[-12:])
        last = words[-1].rstrip(".").lower() if words else ""
        if last in ABBREV or (len(last) == 1 and last.isalpha()):
            continue
        sent = paragraph[start:end].strip()
        if sent:
            out.append(sent)
        start = m.end()
    tail = paragraph[start:].strip()
    if tail:
        out.append(tail)
    return out

_TOKEN = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|[0-9]+|--|[^\sA-Za-z0-9]")

def tokenize(sent):
    return _TOKEN.findall(sent)

# ================================ TAGGER =================================== #
def tag(tokens):
    tags = []
    for i, tok in enumerate(tokens):
        lc = tok.lower()
        if tok == "--" or all(c in PUNCT for c in tok):
            tags.append((tok, "PUNCT")); continue
        if tok.isdigit():
            tags.append((tok, "NUM")); continue
        if lc in PRONOUNS:
            tags.append((tok, "PRON")); continue
        if lc in DETERMINERS:
            tags.append((tok, "DET")); continue
        if lc in BE:
            tags.append((tok, "BE")); continue
        if lc in HAVE:
            tags.append((tok, "HAVE")); continue
        if lc in DO:
            tags.append((tok, "DO")); continue
        if lc in MODALS:
            tags.append((tok, "MODAL")); continue
        if lc in NEGATIONS:
            tags.append((tok, "NEG")); continue
        if lc in SUBORD_CONJ and lc not in PREPOSITIONS:
            tags.append((tok, "SCONJ")); continue
        if lc in COORD_CONJ:
            tags.append((tok, "CCONJ")); continue
        if lc in PREPOSITIONS:
            tags.append((tok, "PREP")); continue
        if lc in ADVERBS:
            tags.append((tok, "ADV")); continue
        if tok[0].isupper() and i > 0 and tokens[i - 1] not in ('"', "'"):
            tags.append((tok, "PROPN")); continue
        if lc in ADJECTIVES:
            tags.append((tok, "ADJ")); continue
        if lc in IRREGULAR or lc in IRREGULAR_BASES:
            tags.append((tok, "VERB")); continue
        if lc.endswith("ly") and len(lc) > 3:
            tags.append((tok, "ADV")); continue
        if lc.endswith(ADJ_SUFFIXES) and len(lc) > 4:
            tags.append((tok, "ADJ")); continue
        if lc.endswith("ing") and len(lc) > 4:
            tags.append((tok, "VERB")); continue
        if lc.endswith("ed") and len(lc) > 3:
            tags.append((tok, "VERB")); continue
        if lc.endswith(NOUN_SUFFIXES) and len(lc) > 4:
            tags.append((tok, "NOUN")); continue
        tags.append((tok, "NOUN"))
    return tags

# ============================== LEMMATIZE ================================== #
IRREG_PLURAL = {
    "men": "man", "women": "woman", "children": "child", "feet": "foot",
    "teeth": "tooth", "geese": "goose", "mice": "mouse", "lives": "life",
    "wives": "wife", "knives": "knife", "leaves": "leaf", "selves": "self",
    "elves": "elf", "thieves": "thief", "people": "person", "oxen": "ox",
    "wolves": "wolf"}

def lemma_noun(word):
    lc = word.lower()
    if lc in IRREG_PLURAL:
        return IRREG_PLURAL[lc]
    if lc.endswith("ss") or lc.endswith("us") or lc.endswith("is"):
        return lc
    if lc.endswith("ies") and len(lc) > 4:
        return lc[:-3] + "y"
    if lc.endswith(("ches", "shes", "xes", "zes", "sses")) and len(lc) > 4:
        return lc[:-2]
    if lc.endswith("es") and len(lc) > 3:
        return lc[:-1]
    if lc.endswith("s") and len(lc) > 3:
        return lc[:-1]
    return lc

def lemma_verb(word):
    lc = word.lower()
    if lc in IRREGULAR:
        return IRREGULAR[lc]
    if lc.endswith("ing") and len(lc) > 4:
        base = lc[:-3]
        if len(base) > 1 and base[-1] == base[-2] and base[-1] not in "lsr":
            base = base[:-1]
        if base.endswith(("at", "iz", "ut", "ol", "iv", "ag", "ac", "in")):
            base += "e"
        return base
    if lc.endswith("ies") and len(lc) > 4:
        return lc[:-3] + "y"
    if lc.endswith("ied") and len(lc) > 4:
        return lc[:-3] + "y"
    if lc.endswith("ed") and len(lc) > 3:
        base = lc[:-2]
        if len(base) > 2 and base[-1] == base[-2] and base[-1] not in "lsr":
            base = base[:-1]
        elif base.endswith(("at", "iz", "ut", "ol", "iv", "ag", "v", "c", "u")):
            base += "e"
        return base
    # sibilant + es -> strip 'es'; else -es is stem+s -> strip 's'  (suppose, believe)
    if lc.endswith(("sses", "ches", "shes", "xes", "zes")) and len(lc) > 4:
        return lc[:-2]
    if lc.endswith("es") and len(lc) > 3:
        return lc[:-1]
    if lc.endswith("s") and len(lc) > 3 and not lc.endswith("ss"):
        return lc[:-1]
    return lc

# ============================== ENUMERATIONS =============================== #
VTYPE = {"ENTITY": 0, "PROPERTY": 1, "CLASS": 2, "COLLECTION": 3,
         "STATE": 4, "EVENT": 5, "HEURISTIC": 6, "RELATION": 7}
VTYPE_DOC = {
    0: ("ENTITY", "An individual thing (proper or concrete): Dracula, ship, castle"),
    1: ("PROPERTY", "An attribute / quality value: pale, dreadful, cold"),
    2: ("CLASS", "A kind / category / type: man, count, vampire"),
    3: ("COLLECTION", "An aggregate / group / set: gipsies, wolves, men"),
    4: ("STATE", "A state / condition (transition endpoint): alive, undead"),
    5: ("EVENT", "An event / process (causation endpoint): death, storm, fear"),
    6: ("HEURISTIC", "An operator / production agent P (the Operation square)"),
    7: ("RELATION", "A reified relation / qualifier concept C (Relation anchor)")}
ATYPE = {"HAS": 10, "IS_A": 20, "RELATES": 30, "CONTAINS": 40,
         "IS": 50, "PRODUCES": 60, "CAUSES": 70}
ATYPE_DOC = {
    10: ("HAS", "Attribution", "as it is", "entity -> property",
         'diagram "has" (inverse "of"); e.g. Socrates is wise'),
    20: ("IS_A", "Classification", "as it is", "instance -> class",
         'diagram "is a" (inverse "in"); e.g. Socrates is a man'),
    30: ("RELATES", "Relation", "in relation to others", "subject -> object",
         'diagram "relates"; anchor=qualifier C "by"; Plato taught by Socrates'),
    40: ("CONTAINS", "Collection", "in relation to others", "collection -> member",
         'diagram "contains" (inverse "of []", 0..n); Socrates is a Greek'),
    50: ("IS", "Denotation", "in relation to others", "instance -> instance",
         'diagram "is" (symmetric); Leonidas is King'),
    60: ("PRODUCES", "Operation", "employment of things", "source -> product",
         'diagram "produce/to"; anchor=heuristic P; source via "from"; Wood into fire'),
    70: ("CAUSES", "Transition", "employment of things", "cause -> effect",
         'diagram state->state (0..n); Fire causes smoke')}
ATYPE_INVERSE_DOC = {
    11: ("OF", "Attribution inverse: property -> entity", 'diagram "of"'),
    21: ("IN", "Classification inverse: class -> instance", 'diagram "in"'),
    31: ("BY", "Relation anchor link: qualifier C -> arc", 'diagram "by"'),
    41: ("OF_SET", "Collection inverse: member -> collection", 'diagram "of []"'),
    61: ("FROM", "Operation source link: material B -> arc", 'diagram "from"')}
COLLECTIVE_HINTS = {
    "family", "humankind", "mankind", "humanity", "race", "species", "crew",
    "people", "nation", "company", "party", "group", "band", "host", "number",
    "multitude", "crowd", "society", "community", "peasant", "villager",
    "men", "women", "children", "inhabitant", "gipsy", "gypsy", "wolf",
    "sailor", "patient", "friend"}
POSSESSIVE_DETS = {"my", "your", "his", "her", "its", "our", "their", "thy", "thine"}
PREP_BY = {"by"}
PREP_TO = {"to", "into", "in", "unto"}

# ============================ PARAGRAPH LOADING ============================ #
SECTION_RE = re.compile(r"^\s*(Letter|Chapter)\s+([0-9IVXLC]+)\s*$", re.I)

def load_paragraphs(path):
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    m = re.search(r"\*\*\*\s*START OF THE PROJECT GUTENBERG.*?\*\*\*", raw)
    if m:
        raw = raw[m.end():]
    m = re.search(r"\*\*\*\s*END OF THE PROJECT GUTENBERG", raw)
    if m:
        raw = raw[:m.start()]
    lines = raw.split("\n")
    paragraphs, buf = [], []
    section = "Front Matter"
    body_started = False

    def flush():
        if buf:
            text = re.sub(r"\s+", " ", " ".join(buf)).strip()
            if text:
                paragraphs.append((section, text))
            buf.clear()

    for ln in lines:
        s = ln.strip()
        sm = SECTION_RE.match(ln)
        if sm:
            flush()
            section = "%s %s" % (sm.group(1).capitalize(), sm.group(2).upper())
            body_started = True
            continue
        if s == "":
            flush(); continue
        if not body_started:
            if len(s) > 70:
                body_started = True
            else:
                continue
        buf.append(s)
    flush()
    return paragraphs

# ================================ METAGRAPH ================================ #
class MetaGraph:
    def __init__(self):
        self.vertices = {}; self.vlist = []; self.arcs = []
        self._nv = 1; self._na = 1

    def vertex(self, name, vtype):
        if not name:
            return None
        name = re.sub(r"\s+", " ", name).strip()
        if name.endswith("'s"):
            name = name[:-2]
        elif name.endswith("'"):
            name = name[:-1]
        name = name[:64]
        lc = name.lower()
        if (not name or lc in PRONOUNS or lc in ADVERBS or lc in DETERMINERS
                or lc in PREPOSITIONS or lc in COORD_CONJ or lc in SUBORD_CONJ
                or lc in BE or lc in HAVE or lc in DO or lc in MODALS
                or lc in NEGATIONS or len(lc) < 2 or not re.search(r"[a-z]", lc)):
            return None
        v = self.vertices.get(lc)
        if v is None:
            v = {"id": self._nv, "guid": str(uuid.uuid4()), "name": name,
                 "type": vtype, "value": 0.0, "degree": 0}
            self.vertices[lc] = v; self.vlist.append(v); self._nv += 1
        else:
            if (v["type"] == VTYPE["ENTITY"] and not v["name"][:1].isupper()
                    and vtype in (VTYPE["CLASS"], VTYPE["PROPERTY"],
                                  VTYPE["COLLECTION"], VTYPE["EVENT"], VTYPE["STATE"])):
                v["type"] = vtype
        return v["id"]

    def arc(self, graph_id, name, atype, start, end, anchor=None, weight=1.0):
        if start is None or end is None or start == end:
            return False
        self.arcs.append({"id": self._na, "graph_id": graph_id, "name": name[:64],
                          "type": atype, "guid": str(uuid.uuid4()),
                          "start": start, "end": end,
                          "weight": weight, "anchor": anchor if anchor else ""})
        self._na += 1
        self.vlist[start - 1]["degree"] += 1
        self.vlist[end - 1]["degree"] += 1
        if anchor:
            self.vlist[anchor - 1]["degree"] += 1
        return True

    def finalize(self):
        for v in self.vlist:
            v["value"] = float(v["degree"])

# =============================== NP CHUNKING ============================== #
NOMINAL = {"NOUN", "PROPN"}

def chunk_nps(tags):
    chunks = []; i, n = 0, len(tags)
    while i < n:
        pos = tags[i][1]
        if pos in ("DET", "NUM", "ADJ") or pos in NOMINAL:
            j = i; det = None; adjs = []; head = None; head_pos = None; saw = False
            while j < n and tags[j][1] in ("DET", "NUM", "ADJ", "NOUN", "PROPN"):
                tk, tp = tags[j]
                if tp == "DET":
                    if saw:
                        break
                    det = tk.lower()
                elif tp == "ADJ":
                    adjs.append(tk.lower())
                elif tp == "PROPN":
                    head, head_pos, saw = tk, "PROPN", True
                elif tp == "NOUN":
                    head, head_pos, saw = tk, "NOUN", True
                j += 1
            if head is not None:
                if head_pos == "PROPN":
                    span = []; k = j - 1
                    while k >= i and tags[k][1] == "PROPN":
                        span.insert(0, tags[k][0]); k -= 1
                    name = " ".join(span)
                else:
                    name = lemma_noun(head)
                chunks.append({"i0": i, "i1": j - 1, "head": head,
                               "head_pos": head_pos, "proper": head_pos == "PROPN",
                               "det": det, "adjs": adjs, "name": name})
                i = j; continue
        i += 1
    return chunks

def chunk_after(chunks, idx):
    for c in chunks:
        if c["i0"] >= idx:
            return c
    return None

def is_plural_head(ch):
    h = ch["head"].lower()
    return (lemma_noun(h) != h and h.endswith("s")) or h in IRREG_PLURAL

# ============================== CLAUSE SPLIT ============================== #
REL_PRON = {"who", "whom", "whose", "which", "that"}

def split_clauses(tags):
    segs, cur, marker = [], [], None
    for tk, tp in tags:
        lc = tk.lower()
        boundary = (tp in ("SCONJ", "CCONJ") or tk == ";" or tk == "--"
                    or (tp == "PRON" and lc in REL_PRON))
        if boundary:
            if cur:
                segs.append((cur, marker))
            cur = []
            marker = lc if (tp == "SCONJ" or lc in REL_PRON or tp == "CCONJ") else None
        else:
            cur.append((tk, tp))
    if cur:
        segs.append((cur, marker))
    return segs

# =========================== PRIMITIVE EXTRACTION ========================= #
def find_verb_group(tags, start):
    i, n = start, len(tags)
    while i < n and tags[i][1] not in ("BE", "HAVE", "DO", "MODAL", "VERB"):
        i += 1
    if i >= n:
        return None
    i0 = i; has_be = has_have = False; lex_idx = None
    while i < n and tags[i][1] in ("BE", "HAVE", "DO", "MODAL", "NEG", "ADV", "VERB"):
        tp = tags[i][1]
        if tp == "BE":
            has_be = True
        elif tp == "HAVE":
            has_have = True
        elif tp == "VERB":
            lex_idx = i
        i += 1
    return (i0, i - 1, has_be, has_have, lex_idx)

def prep_obj(tags, chunks, vstart, preps):
    for i in range(vstart, len(tags)):
        tk, tp = tags[i]
        if tp == "PREP" and tk.lower() in preps:
            c = chunk_after(chunks, i + 1)
            if c and c["i0"] == i + 1:
                return c
    return None

def emit_chunk(ch, sid, mg, vtype_hint):
    vid = mg.vertex(ch["name"], VTYPE["ENTITY"] if ch["proper"] else vtype_hint)
    if vid is not None:
        for adj in ch["adjs"]:
            pid = mg.vertex(adj, VTYPE["PROPERTY"])
            mg.arc(sid, "has", ATYPE["HAS"], vid, pid)
    return vid

def classify_nominal(subj_id, comp, seg, be_end, sid, mg):
    head_lemma = comp["name"]
    one_of = any(seg[k][0].lower() == "one"
                 for k in range(be_end, min(be_end + 2, len(seg))))
    plural = is_plural_head(comp) or comp["head"].lower() in COLLECTIVE_HINTS
    if comp["proper"]:
        cid = mg.vertex(comp["name"], VTYPE["ENTITY"])
        mg.arc(sid, "is", ATYPE["IS"], subj_id, cid)
    elif one_of or plural:
        cid = mg.vertex(head_lemma, VTYPE["COLLECTION"])
        mg.arc(sid, "contains", ATYPE["CONTAINS"], cid, subj_id)
        for adj in comp["adjs"]:
            mg.arc(sid, "has", ATYPE["HAS"], cid, mg.vertex(adj, VTYPE["PROPERTY"]))
    elif comp["det"] == "the" or comp["det"] in POSSESSIVE_DETS:
        cid = mg.vertex(head_lemma, VTYPE["ENTITY"])
        mg.arc(sid, "is", ATYPE["IS"], subj_id, cid)
        for adj in comp["adjs"]:
            mg.arc(sid, "has", ATYPE["HAS"], cid, mg.vertex(adj, VTYPE["PROPERTY"]))
    else:
        cid = mg.vertex(head_lemma, VTYPE["CLASS"])
        mg.arc(sid, "is a", ATYPE["IS_A"], subj_id, cid)
        for adj in comp["adjs"]:
            mg.arc(sid, "has", ATYPE["HAS"], cid, mg.vertex(adj, VTYPE["PROPERTY"]))

def extract_clause(seg, marker, sid, mg, prev_subject):
    tags = seg
    chunks = chunk_nps(tags)
    subj = chunks[0] if chunks else None
    if subj and subj["i0"] > 0 and tags[subj["i0"] - 1][1] == "PREP":
        subj = chunks[1] if len(chunks) > 1 else None
    vstart = subj["i1"] + 1 if subj else 0
    vg = find_verb_group(tags, vstart)
    subj_id = emit_chunk(subj, sid, mg, VTYPE["ENTITY"]) if subj else None
    if vg is None:
        return subj_id or prev_subject
    vi0, vi1, has_be, has_have, lex_idx = vg
    if subj_id is None and marker in REL_PRON and prev_subject is not None:
        subj_id = prev_subject

    if lex_idx is None and has_be:
        k = vi1 + 1; adj_run = []; kk = k
        while kk < len(tags) and tags[kk][1] in ("ADV", "ADJ"):
            if tags[kk][1] == "ADJ":
                adj_run.append(tags[kk][0].lower())
            kk += 1
        comp = chunk_after(chunks, k)
        if comp is not None and comp["i0"] == kk and not adj_run:
            if subj_id is not None:
                classify_nominal(subj_id, comp, tags, vi1 + 1, sid, mg)
        elif adj_run and subj_id is not None:
            for adj in adj_run:
                mg.arc(sid, "has", ATYPE["HAS"], subj_id, mg.vertex(adj, VTYPE["PROPERTY"]))
        elif comp is not None and subj_id is not None:
            classify_nominal(subj_id, comp, tags, vi1 + 1, sid, mg)
        return subj_id or prev_subject

    if lex_idx is None and has_have:
        comp = chunk_after(chunks, vi1 + 1)
        if comp is not None and subj_id is not None:
            oid = emit_chunk(comp, sid, mg,
                             VTYPE["ENTITY"] if comp["proper"] else VTYPE["PROPERTY"])
            mg.arc(sid, "has", ATYPE["HAS"], subj_id, oid)
        return subj_id or prev_subject

    if lex_idx is not None:
        vlemma = lemma_verb(tags[lex_idx][0])
        obj = chunk_after(chunks, lex_idx + 1)
        passive = (has_be and tags[lex_idx][0].lower().endswith(("ed", "en", "t", "n"))
                   and tags[lex_idx][0].lower() not in OPERATION_VERBS)
        if passive:
            agent = prep_obj(tags, chunks, lex_idx + 1, PREP_BY)
            agent_id = emit_chunk(agent, sid, mg, VTYPE["HEURISTIC"]) if agent else None
            if vlemma in OPERATION_VERBS and subj_id is not None:
                material = prep_obj(tags, chunks, lex_idx + 1, {"from", "out", "of"})
                mat_id = emit_chunk(material, sid, mg, VTYPE["ENTITY"]) if material else None
                start = mat_id or agent_id
                if start:
                    mg.arc(sid, vlemma, ATYPE["PRODUCES"], start, subj_id, anchor=agent_id)
            elif vlemma in TRANSITION_VERBS and subj_id is not None and agent_id is not None:
                mg.arc(sid, "causes", ATYPE["CAUSES"], agent_id, subj_id)
            elif subj_id is not None and agent_id is not None:
                rid = mg.vertex(vlemma, VTYPE["RELATION"])
                mg.arc(sid, vlemma, ATYPE["RELATES"], agent_id, subj_id, anchor=rid)
            return subj_id or prev_subject
        if subj_id is None:
            return prev_subject
        if vlemma in OPERATION_VERBS and obj is not None:
            prod_id = emit_chunk(obj, sid, mg,
                                 VTYPE["ENTITY"] if obj["proper"] else VTYPE["CLASS"])
            material = prep_obj(tags, chunks, lex_idx + 1, {"from", "out", "of", "with"})
            if material is not None:
                mat_id = emit_chunk(material, sid, mg, VTYPE["ENTITY"])
                mg.arc(sid, vlemma, ATYPE["PRODUCES"], mat_id, prod_id, anchor=subj_id)
            else:
                mg.arc(sid, vlemma, ATYPE["PRODUCES"], subj_id, prod_id, anchor=subj_id)
        elif vlemma in TRANSITION_VERBS:
            tgt = obj or prep_obj(tags, chunks, lex_idx + 1, PREP_TO)
            if tgt is not None and subj is not None:
                e_id = mg.vertex(tgt["name"], VTYPE["EVENT"])
                c_id = mg.vertex(subj["name"], VTYPE["EVENT"])
                mg.arc(sid, "causes", ATYPE["CAUSES"], c_id, e_id)
        elif obj is not None:
            o_id = emit_chunk(obj, sid, mg, VTYPE["ENTITY"])
            rid = mg.vertex(vlemma, VTYPE["RELATION"])
            mg.arc(sid, vlemma, ATYPE["RELATES"], subj_id, o_id, anchor=rid)
        return subj_id or prev_subject
    return subj_id or prev_subject

def extract_global(tags, sid, mg):
    for i, (tk, tp) in enumerate(tags):
        if tk.endswith("'s") and tp in ("PROPN", "NOUN") and len(tk) > 2:
            owner = tk[:-2]; nxt = None
            for j in range(i + 1, min(i + 4, len(tags))):
                if tags[j][1] in ("NOUN", "PROPN"):
                    nxt = tags[j]; break
                if tags[j][1] not in ("ADJ", "DET"):
                    break
            if nxt:
                oid = mg.vertex(owner if owner[:1].isupper() else owner.lower(), VTYPE["ENTITY"])
                did = mg.vertex(lemma_noun(nxt[0]) if nxt[1] == "NOUN" else nxt[0],
                                VTYPE["ENTITY"] if nxt[1] == "PROPN" else VTYPE["PROPERTY"])
                mg.arc(sid, "has", ATYPE["HAS"], oid, did)
    for i, (tk, tp) in enumerate(tags):
        if tp == "SCONJ" and tk.lower() == "because":
            ch = chunk_nps(tags); left = None
            for c in ch:
                if c["i1"] < i:
                    left = c
                else:
                    break
            right = chunk_after(ch, i + 1)
            if left and right:
                e_id = mg.vertex(left["name"], VTYPE["EVENT"])
                c_id = mg.vertex(right["name"], VTYPE["EVENT"])
                mg.arc(sid, "causes", ATYPE["CAUSES"], c_id, e_id)

def extract_sentence(sent, sid, mg):
    n0 = len(mg.arcs)
    tokens = tokenize(sent)
    if not tokens:
        return 0
    tags = tag(tokens)
    prev = None
    for seg, marker in split_clauses(tags):
        prev = extract_clause(seg, marker, sid, mg, prev)
    extract_global(tags, sid, mg)
    return len(mg.arcs) - n0

# ================================== MAIN =================================== #
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    paragraphs = load_paragraphs(IN_PATH)
    print("paragraphs:", len(paragraphs))
    mg = MetaGraph(); sentences = []; sid = 0
    for section, para in paragraphs:
        para = normalize(para)
        for sent in split_sentences(para):
            if len(sent) < 3 or not re.search(r"[A-Za-z]", sent):
                continue
            sid += 1
            n = extract_sentence(sent, sid, mg)
            sentences.append((sid, section, sent, n))
    mg.finalize()

    def write_csv(name, header, rows):
        with open(os.path.join(OUT_DIR, name), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(header)
            for r in rows:
                w.writerow(r)

    write_csv("vertices.csv", ["id", "guid", "name", "type", "value"],
              ([v["id"], v["guid"], v["name"], v["type"], v["value"]] for v in mg.vlist))
    write_csv("arcs.csv",
              ["id", "graph_id", "name", "type", "guid", "start", "end", "weight", "anchor"],
              ([a["id"], a["graph_id"], a["name"], a["type"], a["guid"], a["start"],
                a["end"], a["weight"], a["anchor"]] for a in mg.arcs))
    write_csv("sentences.csv", ["id", "section", "text", "num_primitives"],
              (list(r) for r in sentences))
    arows = [[t, c, p, cl, d, note] for t, (c, p, cl, d, note) in ATYPE_DOC.items()]
    arows += [[t, c, "(inverse)", "", "", desc + "; " + note]
              for t, (c, desc, note) in ATYPE_INVERSE_DOC.items()]
    write_csv("arc_types.csv", ["type", "code", "primitive", "class", "direction", "diagram_note"], arows)
    write_csv("vertex_types.csv", ["type", "code", "description"],
              [[t, c, d] for t, (c, d) in VTYPE_DOC.items()])

    an = {v: k for k, v in ATYPE.items()}; vn = {v: k for k, v in VTYPE.items()}
    ac = Counter(a["type"] for a in mg.arcs); vc = Counter(v["type"] for v in mg.vlist)
    topv = sorted(mg.vlist, key=lambda x: -x["value"])[:30]
    stats = {
        "work": "Dracula (Bram Stoker, Gutenberg #345)",
        "sentences": len(sentences),
        "sentences_with_primitives": sum(1 for s in sentences if s[3] > 0),
        "vertices": len(mg.vlist), "arcs": len(mg.arcs),
        "arcs_by_primitive": {("%d_%s" % (t, an.get(t, "?"))): ac[t] for t in sorted(ac)},
        "vertices_by_type": {("%d_%s" % (t, vn.get(t, "?"))): vc[t] for t in sorted(vc)},
        "top_concepts": [[v["name"], int(v["value"])] for v in topv]}
    with open(os.path.join(OUT_DIR, "stats.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, indent=2)
    print(json.dumps({k: v for k, v in stats.items() if k != "top_concepts"}, indent=2))
    print("TOP:", ", ".join("%s(%d)" % (n, c) for n, c in stats["top_concepts"][:18]))

if __name__ == "__main__":
    main()
