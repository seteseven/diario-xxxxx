"""Monta a edição: agrupa, ranqueia, resume e organiza em seções."""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from .agrupador import agrupar
from .config import compilar
from .ranking import pontuar
from .resumo import escolher_representante, resumir
from .texto import UFS


def _historias(artigos: list[dict], cfg: dict, agora: dt.datetime, rx_prior) -> list[dict]:
    """Agrupa por idioma (não dá para comparar idiomas), pontua e resume."""
    J = cfg["jornal"]
    por_idioma = defaultdict(list)
    for a in artigos:
        por_idioma[a["idioma"]].append(a)

    historias = []
    for idioma, arts in por_idioma.items():
        g = agrupar(arts, idioma, cfg["agrupamento"]["limiar_similaridade"])
        for idxs in g.clusters:
            membros = [arts[i] for i in idxs]
            rep_i = escolher_representante(idxs, g.sim, arts)
            rep = arts[rep_i]
            sc = pontuar(membros, cfg, agora, rx_prior)
            fontes, vistos = [], set()
            for a in sorted(membros, key=lambda a: (a["id"] != rep["id"], -a.get("peso", 1.0))):
                if a["fonte"] in vistos:
                    continue
                vistos.add(a["fonte"])
                fontes.append({"nome": a["fonte"], "link": a["link"], "titulo": a["titulo"],
                               "selo": a.get("selo"), "idioma": a["idioma"]})
            historias.append({
                "id": rep["id"], "titulo": rep["titulo"], "titulo_pt": None, "link": rep["link"],
                "idioma": idioma, "fonte": rep["fonte"], "selo": rep.get("selo"),
                "resumo": resumir(idxs, rep_i, arts, g, J.get("max_chars_resumo", 300)),
                "fontes": fontes, "n_fontes": sc["n_fontes"], "n_materias": len(membros),
                "score": round(sc["score"], 4),
                "publicado": max(a["publicado"] for a in membros),
                "uf": rep.get("estado"), "regiao": rep.get("regiao"),
            })
    historias.sort(key=lambda h: (-h["score"], h["titulo"]))
    return historias


def _traduzir(historias: list[dict], log=print) -> None:
    pend = [h for h in historias if h["idioma"] != "pt"]
    if not pend:
        return
    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        log("Tradução desligada: pacote deep-translator não instalado.")
        return
    falhas = 0
    for h in pend:
        try:
            h["titulo_pt"] = GoogleTranslator(source=h["idioma"], target="pt").translate(h["titulo"])
        except Exception:  # noqa: BLE001 - tradução é opcional
            falhas += 1
            if falhas >= 3:
                log("Tradução interrompida após falhas seguidas; mantendo títulos originais.")
                return


def montar_edicao(cfg: dict, artigos: list[dict], status: dict | None,
                  agora: dt.datetime, log=print) -> dict:
    J = cfg["jornal"]
    rx = compilar(cfg)
    secoes = cfg["secoes"]
    blocos = []
    todas_para_manchete = []

    for sid, s in secoes.items():
        if sid == "estados":
            por_uf = defaultdict(list)
            for a in artigos:
                if "estados" in a["secoes"] and a.get("estado") and a["estado"] != "RJ":
                    por_uf[a["estado"]].append(a)
            lista = []
            for uf, arts in por_uf.items():
                hs = _historias(arts, cfg, agora, rx["prioritarias"].get(sid))[: J.get("max_por_estado", 2)]
                if hs:
                    lista.append({"uf": uf, "nome": UFS.get(uf, uf), "historias": hs})
            lista.sort(key=lambda e: e["nome"])
            blocos.append({"id": sid, "titulo": s["titulo"], "tipo": "estados", "estados": lista})

        elif sid == "regioes":
            subs = []
            for sub_id, sub in s["subsecoes"].items():
                arts = [a for a in artigos if "regioes" in a["secoes"] and a.get("regiao") == sub_id]
                hs = _historias(arts, cfg, agora, None)[: J.get("max_por_regiao", 5)]
                subs.append({"id": sub_id, "titulo": sub["titulo"], "historias": hs})
                todas_para_manchete += hs
            blocos.append({"id": sid, "titulo": s["titulo"], "tipo": "regioes", "subsecoes": subs})

        else:
            arts = [a for a in artigos if sid in a["secoes"]]
            hs = _historias(arts, cfg, agora, rx["prioritarias"].get(sid))[: J.get("max_itens_secao", 8)]
            blocos.append({"id": sid, "titulo": s["titulo"], "tipo": "lista", "historias": hs})
            todas_para_manchete += hs

    # manchetes: melhores histórias gerais, sem repetir
    manchetes, vistos = [], set()
    for h in sorted(todas_para_manchete, key=lambda h: -h["score"]):
        if h["id"] in vistos:
            continue
        vistos.add(h["id"])
        manchetes.append(h)
        if len(manchetes) >= J.get("max_manchetes", 6):
            break

    if J.get("traduzir_manchetes"):
        alvo = list(manchetes)
        for b in blocos:
            alvo += b.get("historias", []) + [h for sb in b.get("subsecoes", []) for h in sb["historias"]]
        _traduzir(alvo, log)
        # histórias repetidas entre manchetes e seções são o mesmo dict? não: copia o título
        mapa = {h["id"]: h["titulo_pt"] for h in alvo if h.get("titulo_pt")}
        for b in blocos:
            for h in (b.get("historias", []) + [x for sb in b.get("subsecoes", []) for x in sb["historias"]]
                      + [x for e in b.get("estados", []) for x in e["historias"]]):
                h["titulo_pt"] = h.get("titulo_pt") or mapa.get(h["id"])
        for h in manchetes:
            h["titulo_pt"] = h.get("titulo_pt") or mapa.get(h["id"])

    falhas = sorted(s["rotulo"] for s in (status or {}).values() if not s["ok"])
    return {
        "titulo": J.get("titulo", "Diário Agregado"),
        "data": agora.astimezone(__import__("zoneinfo").ZoneInfo(J["fuso"])).date().isoformat(),
        "gerada_em": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_materias": len(artigos),
        "manchetes": manchetes,
        "blocos": blocos,
        "feeds_total": len(status or {}),
        "feeds_falhas": falhas,
    }
