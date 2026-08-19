    #!/usr/bin/env python3
"""COLREG (1972 Collision Regulations) -> Lingua Primae metagraph.

Authoritative encoding from the task spec (NOT the earlier 0-7 scheme):
  vertex types (x10): 10 ENTITY 20 PROPERTY 30 CLASS 40 COLLECTION
                      50 STATE 60 EVENT 70 HEURISTIC 80 RELATION
  arc types    (x10): 10 HAS 20 IS_A 30 RELATES 40 CONTAINS 50 IS 60 PRODUCES 70 CAUSES
  vertices deduped globally by name; value = number of textual MENTIONS.
  arcs one row per occurrence (NOT deduped); graph_id = sentence id;
  Relation/Operation carry an anchor vertex (verb / operator).
Offline; Python stdlib only.
"""
import csv, json, os, re, sys, uuid
from collections import Counter

IN_PATH = "opinions.txt"
OUT_DIR = "colreg_output"

# ============================ CLOSED-CLASS LEXICONS ======================== #
ARTICLES = {"a", "an", "the"}
DETERMINERS = ARTICLES | {
    "this", "that", "these", "those", "my", "your", "his", "her", "its",
    "our", "their", "thy", "thine", "no", "every", "each", "some", "any",
    "all", "both", "half", "such", "another", "either", "neither", "many",
    "much", "few", "several", "enough", "whatever", "whichever", "certain",
    "same", "own"}
PRONOUNS = {
    "i", "you", "he", "she", "it", "we", "they", "me", "him", "us", "them",
    "mine", "yours", "hers", "ours", "theirs", "myself", "yourself", "himself",
    "herself", "itself", "ourselves", "yourselves", "themselves", "who",
    "whom", "whose", "which", "what", "thou", "thee", "ye", "whoever",
    "one", "ones", "none", "anybody", "anyone", "anything", "everybody",
    "everyone", "everything", "nobody", "nothing", "somebody", "someone",
    "something", "oneself"}
PREPOSITIONS = {
    "of", "in", "on", "at", "by", "for", "with", "about", "against",
    "between", "into", "through", "throughout", "during", "before", "after",
    "above", "below", "to", "from", "up", "down", "over", "under", "upon",
    "within", "without", "toward", "towards", "among", "amongst", "beneath",
    "beside", "besides", "beyond", "near", "off", "onto", "per", "unto",
    "via", "amid", "across", "behind", "around", "along", "round", "till",
    "despite", "concerning", "regarding", "astern", "abeam", "ahead"}
COORD_CONJ = {"and", "or", "but", "nor", "yet", "so", "either", "neither"}
SUBORD_CONJ = {
    "because", "although", "though", "while", "whilst", "whereas", "if",
    "unless", "until", "when", "whenever", "where", "wherever", "whether",
    "lest", "since", "as", "than", "provided", "insofar"}
BE = {"am", "is", "are", "was", "were", "be", "been", "being"}
HAVE = {"have", "has", "had", "having"}
DO = {"do", "does", "did", "doing", "done"}
MODALS = {"will", "would", "shall", "should", "can", "could", "may", "might",
          "must", "ought", "need", "dare"}
NEGATIONS = {"not", "n't", "never", "nor", "neither"}
# definitional verbs -> route through the copula branch (Classification/Denotation)
DEFINITIONAL = {"mean", "means", "meant", "signify", "signifies", "denote",
                "denotes", "include", "includes", "comprise", "comprises",
                "constitute", "constitutes", "represent", "represents",
                "regard", "regarded", "deem", "deemed"}
ADVERBS = {
    "now", "then", "there", "here", "very", "more", "most", "much", "less",
    "least", "too", "also", "even", "only", "still", "again", "ever", "soon",
    "thus", "hence", "far", "near", "away", "back", "else", "once", "twice",
    "well", "perhaps", "indeed", "instead", "how", "why", "when", "where",
    "henceforth", "forth", "forward", "onward", "apart", "aside", "abroad",
    "always", "almost", "quite", "rather", "somewhat", "however", "moreover",
    "nevertheless", "meanwhile", "therefore", "besides", "yet", "ago",
    "thereby", "therein", "hereby", "herein", "thereof", "thereon", "hereof",
    "everywhere", "anywhere", "nowhere", "somewhere", "together", "alone",
    "enough", "practicable", "possible", "necessary", "accordingly", "duly",
    "clearly", "readily", "hereinafter", "aforesaid", "respectively"}

OPERATION_VERBS = {
    "create", "make", "form", "build", "construct", "fashion", "produce",
    "generate", "fabricate", "shape", "compose", "manufacture", "forge",
    "craft", "design", "invent", "transform", "convert", "frame", "assemble",
    "erect", "carve", "cast", "devise", "contrive", "compound", "constitute",
    "establish", "fit", "equip", "install", "rig", "provide", "prescribe",
    "exhibit", "display"}
TRANSITION_VERBS = {
    "cause", "provoke", "induce", "trigger", "lead", "result", "bring",
    "drive", "force", "compel", "render", "occasion", "effect", "prevent",
    "avoid", "impede", "endanger", "hamper", "restrict", "involve", "require"}

IRREGULAR = {
    "was": "be", "were": "be", "is": "be", "am": "be", "are": "be",
    "been": "be", "being": "be", "had": "have", "has": "have", "having": "have",
    "did": "do", "does": "do", "done": "do", "doing": "do", "made": "make",
    "making": "make", "makes": "make", "took": "take", "taken": "take",
    "takes": "take", "taking": "take", "came": "come", "comes": "come",
    "coming": "come", "saw": "see", "seen": "see", "sees": "see",
    "seeing": "see", "knew": "know", "known": "know", "knows": "know",
    "got": "get", "gets": "get", "getting": "get", "gave": "give",
    "given": "give", "gives": "give", "giving": "give", "found": "find",
    "finds": "find", "finding": "find", "thought": "think", "thinks": "think",
    "told": "tell", "tells": "tell", "kept": "keep", "keeps": "keep",
    "keeping": "keep", "held": "hold", "holds": "hold", "holding": "hold",
    "meant": "mean", "means": "mean", "meaning": "mean", "met": "meet",
    "meets": "meet", "ran": "run", "runs": "run", "running": "run",
    "shown": "show", "showed": "show", "shows": "show", "showing": "show",
    "lay": "lie", "lain": "lie", "lies": "lie", "lying": "lie", "led": "lead",
    "leads": "lead", "leading": "lead", "grew": "grow", "grown": "grow",
    "grows": "grow", "growing": "grow", "lost": "lose", "loses": "lose",
    "fell": "fall", "fallen": "fall", "falls": "fall", "falling": "fall",
    "sent": "send", "sends": "send", "sending": "send", "built": "build",
    "builds": "build", "building": "build", "understood": "understand",
    "drew": "draw", "drawn": "draw", "draws": "draw", "broke": "break",
    "broken": "break", "breaks": "break", "cut": "cut", "rose": "rise",
    "risen": "rise", "rises": "rise", "rising": "rise", "drove": "drive",
    "driven": "drive", "drives": "drive", "driving": "drive", "bore": "bear",
    "borne": "bear", "bears": "bear", "bound": "bind", "binds": "bind",
    "sank": "sink", "sunk": "sink", "shone": "shine", "struck": "strike",
    "hung": "hang", "goes": "go", "went": "go", "gone": "go", "going": "go",
    "laid": "lay", "said": "say", "says": "say", "saying": "say"}
IRREGULAR_BASES = set(IRREGULAR.values()) | {
    "keep", "maintain", "avoid", "prevent", "pass", "sound", "signal",
    "exhibit", "carry", "show", "display", "alter", "change", "reduce",
    "stop", "proceed", "cross", "overtake", "approach", "follow", "comply",
    "apply", "deem", "consider", "determine", "observe", "manoeuvre",
    "navigate", "anchor", "tow", "fish", "sail", "steer", "operate", "use",
    "restrict", "engage", "require", "permit", "hamper", "impede", "endanger"}

ADJECTIVES = {
    "safe", "unsafe", "proper", "improper", "clear", "restricted", "reduced",
    "full", "early", "substantial", "large", "small", "long", "short", "high",
    "low", "wide", "narrow", "close", "great", "good", "little", "special",
    "such", "adequate", "appropriate", "sufficient", "insufficient", "able",
    "unable", "practicable", "impracticable", "necessary", "possible",
    "visible", "invisible", "audible", "white", "red", "green", "yellow",
    "blue", "black", "coloured", "all-round", "single", "additional",
    "separate", "sufficient", "constant", "steady", "safe", "clear",
    "immediate", "extreme", "minimum", "maximum", "vertical", "horizontal",
    "forward", "aft", "sternmost", "lowermost", "uppermost", "same",
    "different", "similar", "certain", "actual", "apparent", "true", "false",
    "power-driven", "sailing", "seagoing", "inconspicuous", "partly",
    "submerged", "special", "final", "authentic", "present", "international",
    "national", "competent", "responsible", "prudent", "ordinary", "due",
    "special", "current", "existing", "relevant", "concerned", "general",
    "technical", "official", "practical", "reasonable", "dangerous"}
ADJ_SUFFIXES = ("ous", "ful", "ive", "able", "ible", "ical", "ic", "ish",
                "less", "ent", "ant", "ary", "ory", " ine", "ese", "most",
                "esque", "some", "id")
NOUN_SUFFIXES = ("tion", "sion", "ment", "ness", "ity", "ship", "hood",
                 "ism", "ance", "ence", "ure", "age", "ery", "cy", "or",
                 "er", "ing")
PUNCT = set(".,;:!?-\"'`()[]{}_/")

# ============================ NORMALIZE / SEGMENT ========================== #
def normalize(text):
    text = text.replace("“", '"').replace("”", '"')
    text = text.replace("‘", "'").replace("’", "'")
    text = text.replace("—", " -- ").replace("–", " -- ")
    text = text.replace("…", ".")
    return text

ABBREV = {"mr", "mrs", "ms", "dr", "st", "mt", "no", "vol", "art", "para",
          "fig", "sec", "cf", "etc", "vs", "i.e", "e.g"}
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
        if lc in DEFINITIONAL:
            tags.append((tok, "BE")); continue          # route definitions as copula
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
    "vessels": "vessel", "lights": "light", "vices": "vice", "aircraft": "aircraft"}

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
        if base.endswith(("at", "iz", "ut", "ol", "iv", "ag", "ac", "in", "os", "us")):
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
        elif base.endswith(("at", "iz", "ut", "ol", "iv", "ag", "v", "c", "u", "os", "us")):
            base += "e"
        return base
    if lc.endswith(("sses", "ches", "shes", "xes", "zes")) and len(lc) > 4:
        return lc[:-2]
    if lc.endswith("es") and len(lc) > 3:
        return lc[:-1]
    if lc.endswith("s") and len(lc) > 3 and not lc.endswith("ss"):
        return lc[:-1]
    return lc

# ============================== ENUMERATIONS (x10) ======================== #
VTYPE = {"ENTITY": 10, "PROPERTY": 20, "CLASS": 30, "COLLECTION": 40,
         "STATE": 50, "EVENT": 60, "HEURISTIC": 70, "RELATION": 80}
VTYPE_DOC = [
    (10, "ENTITY", "an individual thing (proper or concrete): Dracula, ship, castle"),
    (20, "PROPERTY", "an attribute / quality value: pale, dreadful, cold"),
    (30, "CLASS", "a kind / category / type: man, count, vampire"),
    (40, "COLLECTION", "an aggregate / group / set: gipsies, wolves, men"),
    (50, "STATE", "a state / condition (transition endpoint): alive, undead"),
    (60, "EVENT", "an event / process (causation endpoint): death, storm, fear"),
    (70, "HEURISTIC", "an operator / production agent (the Operation anchor)"),
    (80, "RELATION", "a reified relation / qualifier concept (the Relation anchor)")]
ATYPE = {"HAS": 10, "IS_A": 20, "RELATES": 30, "CONTAINS": 40,
         "IS": 50, "PRODUCES": 60, "CAUSES": 70}
ATYPE_DOC = [
    (10, "HAS", "Attribution", "ENTITY(10) -> PROPERTY(20)", "-"),
    (20, "IS_A", "Classification", "ENTITY(10) -> CLASS(30)", "-"),
    (30, "RELATES", "Relation", "ENTITY(10) -> ENTITY(10)", "RELATION(80) = the verb/qualifier"),
    (40, "CONTAINS", "Collection", "COLLECTION(40) -> ENTITY(10)", "-"),
    (50, "IS", "Denotation", "ENTITY(10) -> ENTITY(10) (symmetric)", "-"),
    (60, "PRODUCES", "Operation", "ENTITY(10) -> ENTITY(10) (source->product)", "HEURISTIC(70) = the operator"),
    (70, "CAUSES", "Transition", "STATE(50)/EVENT(60) -> STATE(50)/EVENT(60)", "-")]
COLLECTIVE_HINTS = {
    "vessel", "vessels", "craft", "party", "parties", "class", "category",
    "group", "number", "series", "fleet", "convoy", "authority", "state",
    "government", "signal", "light", "lights", "rule", "rules", "person",
    "persons", "annex"}
POSSESSIVE_DETS = {"my", "your", "his", "her", "its", "our", "their"}
PREP_BY = {"by"}
PREP_TO = {"to", "into", "in", "unto"}

# ============================ LOAD (COLREG-aware) ========================= #
SECTION_RE = re.compile(r"^\s*(Rule|Article|Annex|Section|Part|Chapter)\s+"
                        r"([0-9]+|[IVXLC]+)\b", re.I)
BOILER = re.compile(r"(Vol\.\s*1050|United\s+Nations|Nations\s+Unies|"
                    r"Recueil\s+des|Treaty\s+Series|Tfreaty|S[ée]ries|Trait[ée]s|"
                    r"1-15824|^No\.\s|^\s*\d{1,4}\s*$)", re.I)

def load_paragraphs(path):
    with open(path, encoding="utf-8", errors="ignore") as fh:
        raw = fh.read()
    lines = raw.split("\n")
    paragraphs, buf = [], []
    section = "Preamble"

    def flush():
        if buf:
            text = re.sub(r"\s+", " ", " ".join(buf)).strip()
            if text:
                paragraphs.append((section, text))
            buf.clear()

    for ln in lines:
        s = ln.strip()
        if s == "":
            flush(); continue
        if BOILER.search(s):
            continue
        m = SECTION_RE.match(s)
        if m:
            flush()
            section = "%s %s" % (m.group(1).capitalize(), m.group(2).upper())
            rest = s[m.end():].strip(" .,-")
            if rest and len(rest) > 3:      # heading has trailing prose -> keep it
                buf.append(rest)
            continue
        buf.append(s)
    flush()
    return paragraphs

# ================================ METAGRAPH ================================ #
MENTIONS = Counter()

def content_key(tok, tp):
    if tp == "PROPN":
        return tok.lower()
    if tp == "NOUN":
        return lemma_noun(tok)
    if tp == "ADJ":
        return tok.lower()
    if tp == "VERB":
        return lemma_verb(tok)
    return None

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
                or lc in NEGATIONS or lc in DEFINITIONAL
                or len(lc) < 2 or not re.search(r"[a-z]", lc)):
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
                          "start": start, "end": end, "weight": weight,
                          "anchor": anchor if anchor else ""})
        self._na += 1
        self.vlist[start - 1]["degree"] += 1
        self.vlist[end - 1]["degree"] += 1
        if anchor:
            self.vlist[anchor - 1]["degree"] += 1
        return True

    def finalize(self):
        for v in self.vlist:
            m = MENTIONS.get(v["name"].lower(), 0)
            v["value"] = float(m if m > 0 else v["degree"])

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

def extract_sentence(sent, sid, mg):
    n0 = len(mg.arcs)
    tokens = tokenize(sent)
    if not tokens:
        return 0
    tags = tag(tokens)
    for tk, tp in tags:                       # count textual mentions
        key = content_key(tk, tp)
        if key and len(key) >= 2:
            MENTIONS[key] += 1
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

    write_csv("sentences.csv", ["id", "section", "text", "num_primitives"],
              (list(r) for r in sentences))
    write_csv("vertices.csv", ["id", "guid", "name", "type", "value"],
              ([v["id"], v["guid"], v["name"], v["type"], v["value"]] for v in mg.vlist))
    write_csv("arcs.csv",
              ["id", "graph_id", "name", "type", "guid", "start", "end", "weight", "anchor"],
              ([a["id"], a["graph_id"], a["name"], a["type"], a["guid"], a["start"],
                a["end"], a["weight"], a["anchor"]] for a in mg.arcs))
    write_csv("vertex_types.csv", ["type", "code", "description"], VTYPE_DOC)
    write_csv("arc_types.csv", ["type", "code", "primitive", "direction", "anchor"], ATYPE_DOC)

    vn = {v: k for k, v in VTYPE.items()}; an = {v: k for k, v in ATYPE.items()}
    vc = Counter(v["type"] for v in mg.vlist); ac = Counter(a["type"] for a in mg.arcs)
    topv = sorted(mg.vlist, key=lambda x: -x["value"])[:20]
    stats = {
        "work": "COLREG 1972 (UN Treaty Series #15824)",
        "sentences": len(sentences),
        "sentences_with_primitives": sum(1 for s in sentences if s[3] > 0),
        "vertices": len(mg.vlist), "arcs": len(mg.arcs),
        "arcs_by_primitive": {"%d_%s" % (t, an[t]): ac[t] for t in sorted(ac)},
        "vertices_by_type": {"%d_%s" % (t, vn[t]): vc[t] for t in sorted(vc)},
        "top_concepts_by_mentions": [[v["name"], int(v["value"]), v["type"]] for v in topv]}
    with open(os.path.join(OUT_DIR, "stats.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, indent=2)
    print(json.dumps({k: v for k, v in stats.items() if k != "top_concepts_by_mentions"}, indent=2))
    print("TOP mentions:", ", ".join("%s(%d)" % (n, c) for n, c, _ in stats["top_concepts_by_mentions"][:15]))

if __name__ == "__main__":
    main()
