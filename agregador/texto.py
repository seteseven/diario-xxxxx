"""Utilidades de texto: limpeza, normalização, tokenização, frases e datas em português."""
from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

DIAS_SEMANA = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
               "sexta-feira", "sábado", "domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

UFS = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia",
    "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia",
    "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe",
    "TO": "Tocantins",
}


def data_extenso(d) -> str:
    return f"{DIAS_SEMANA[d.weekday()]}, {d.day} de {MESES[d.month - 1]} de {d.year}"


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    """minúsculas e sem acento"""
    return sem_acento(s).lower()


# ---------------------------------------------------------------- limpeza

_TAG = re.compile(r"<[^>]+>")
_ESPACOS = re.compile(r"\s+")
_SCRIPT = re.compile(r"(?is)<(script|style).*?>.*?</\1>")
_BOILER = re.compile(
    r"\s*(The post .{0,300}? appeared first on .{0,100}?\.?"
    r"|O post .{0,300}? apareceu primeiro em .{0,100}?\.?"
    r"|La entrada .{0,300}? apareció primero en .{0,100}?\.?)\s*$", re.I)
_CORTE = re.compile(r"\s*(\[\s*(…|\.\.\.)\s*\]|\(\s*…\s*\)|Leia mais.*|Continue reading.*|Read more.*)\s*$", re.I)


def limpar_html(s: str | None) -> str:
    if not s:
        return ""
    s = _SCRIPT.sub(" ", s)
    s = _TAG.sub(" ", s)
    s = html.unescape(s).replace("\xa0", " ")
    s = _ESPACOS.sub(" ", s).strip()
    s = _BOILER.sub("", s)
    s = _CORTE.sub("…", s)
    return s.strip()


# ---------------------------------------------------------------- tokens

_STOP = {
    "pt": """de da do das dos em no na nos nas por para com sem sob sobre entre ate ao aos as os um uma
        uns umas e ou mas que se como mais menos muito muita muitos muitas ja ainda tambem so sao foi
        ser esta estao tem ter vai vao apos antes depois durante contra seu sua seus suas ele ela eles
        elas isso isto essa esse este num numa pelo pela pelos pelas lhe quando onde porque pode podem
        diz disse afirma aponta novo nova novos novas anos ano dia dias vez cada nao sim apenas segundo
        conforme""",
    "en": """the and but for with from that this these those his her their its are was were been being
        not new says said say after before over under into out about than more most less will would can
        could may might has have had does did also just amid per via""",
    "es": """los las una unos unas del pero que por para con sin sobre entre hasta desde como mas menos muy
        ya aun tambien solo son fue ser esta estan tiene tener van tras antes despues durante contra sus
        este estos estas ese esa eso nuevo nueva anos ano dia dias""",
}
STOPWORDS = {k: set(v.split()) for k, v in _STOP.items()}
_TODAS = set().union(*STOPWORDS.values())
_RE_PALAVRA = re.compile(r"\w+", re.UNICODE)


def tokens_pares(texto: str, idioma: str = "pt") -> list[tuple[str, str]]:
    """[(forma normalizada, forma original em minúsculas)] sem stopwords."""
    stop = STOPWORDS.get(idioma, _TODAS)
    saida = []
    for m in _RE_PALAVRA.finditer(texto.lower()):
        orig = m.group(0)
        n = sem_acento(orig)
        if len(n) >= 3 and not n.isdigit() and "_" not in n and n not in stop:
            saida.append((n, orig))
    return saida


def tokens(texto: str, idioma: str = "pt") -> list[str]:
    return [n for n, _ in tokens_pares(texto, idioma)]


_FIM_FRASE = re.compile(r"(?<=[.!?…])\s+(?=[\"“‘'(\[]?[A-ZÁÀÂÃÉÊÍÓÔÕÚÇ0-9])")


def frases(texto: str) -> list[str]:
    return [f.strip() for f in _FIM_FRASE.split(texto or "") if len(f.strip()) >= 25]


# ---------------------------------------------------------------- URLs

_PARAMS_RUIDO = {"fbclid", "gclid", "ref", "cmpid", "at_medium", "at_campaign", "at_custom1"}


def normalizar_url(url: str) -> str:
    p = urlsplit(url.strip())
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
         if not k.lower().startswith("utm_") and k.lower() not in _PARAMS_RUIDO]
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", urlencode(q), ""))


def id_artigo(url: str) -> str:
    return hashlib.sha1(normalizar_url(url).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- filtros por termo

def compilar_termos(termos) -> re.Pattern | None:
    """Termos sem acento/maiúscula; '*' = qualquer final de palavra. Casa em texto já normalizado."""
    pad = []
    for t in termos or []:
        t = norm(str(t)).strip()
        if not t:
            continue
        pad.append(r"\b" + re.escape(t).replace(r"\*", r"\w*") + r"\b")
    return re.compile("|".join(pad)) if pad else None


def dividir_termos(texto: str) -> list[str]:
    return [t.strip() for t in re.split(r"[,;|]", texto or "") if t.strip()]
