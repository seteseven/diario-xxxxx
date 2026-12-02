"""Pontuação de cada história (grupo de matérias)."""
from __future__ import annotations

import datetime as dt
import math

from .texto import norm


def pontuar(membros: list[dict], cfg: dict, agora: dt.datetime, rx_prior=None) -> dict:
    """membros: matérias do grupo (com '_t' = datetime de publicação, aware)."""
    R = cfg["ranking"]
    P = R["pesos"]

    fontes: dict[str, float] = {}
    for a in membros:
        fontes[a["fonte"]] = max(fontes.get(a["fonte"], 0.0), a.get("peso", 1.0))
    cobertura = sum(fontes.values())
    cob_n = min(1.0, math.log2(1 + cobertura) / math.log2(1 + R["saturacao_fontes"]))

    idade_h = max(0.0, (agora - max(a["_t"] for a in membros)).total_seconds() / 3600)
    rec = 0.5 ** (idade_h / R["meia_vida_horas"])

    pos = min(a.get("pos", 99) for a in membros)
    dest = 1.0 / (1.0 + pos / R["escala_destaque"])

    tema = 0.0
    if rx_prior:
        for a in membros:
            if rx_prior.search(norm(a["titulo"])):
                tema = 1.0
                break
            if rx_prior.search(norm(a.get("resumo", ""))):
                tema = max(tema, 0.5)

    score = (P["cobertura"] * cob_n + P["recencia"] * rec
             + P["destaque"] * dest + P["tema"] * tema)
    return {"score": score, "n_fontes": len(fontes), "cobertura": cob_n,
            "recencia": rec, "destaque": dest, "tema": tema}
