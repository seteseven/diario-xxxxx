"""Modo período: histórias recorrentes, termos frequentes e tendências em um intervalo de datas."""
from __future__ import annotations

import datetime as dt
import math
from collections import Counter, defaultdict

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

from .agrupador import analisador, documentos
from .armazenamento import carregar_intervalo
from .texto import compilar_termos, dividir_termos, norm, tokens_pares


def _filtrar(artigos, cfg, termos: list[str], secao: str | None):
    if secao:
        artigos = [a for a in artigos if secao in a["secoes"]]
    rx = compilar_termos(termos)
    if rx:
        artigos = [a for a in artigos if rx.search(norm(a["titulo"] + " " + a.get("resumo", "")))]
    return artigos


def _dia(a, tz):
    return a["_t"].astimezone(tz).date().isoformat()


def _historias(artigos, tz, limiar_cluster, limiar_historia, topo=15):
    """Agrupa por dia e idioma e liga os grupos de dias seguidos pela similaridade dos centróides."""
    por_idioma = defaultdict(list)
    for a in artigos:
        por_idioma[a["idioma"]].append(a)
    todas = []
    for idioma, arts in por_idioma.items():
        if len(arts) < 2:
            todas.append([{"arts": [a], "dia": _dia(a, tz), "c": None} for a in arts])
            continue
        vec = TfidfVectorizer(analyzer=analisador(idioma), sublinear_tf=True, min_df=1)
        try:
            X = vec.fit_transform(documentos(arts))
        except ValueError:
            continue
        por_dia = defaultdict(list)
        for i, a in enumerate(arts):
            por_dia[_dia(a, tz)].append(i)
        grupos = []
        for dia in sorted(por_dia):
            idx = por_dia[dia]
            if len(idx) == 1:
                rotulos = [0]
            else:
                sim = (X[idx] @ X[idx].T).toarray()
                dist = np.clip(1 - sim, 0, 1)
                np.fill_diagonal(dist, 0)
                rotulos = AgglomerativeClustering(
                    n_clusters=None, metric="precomputed", linkage="average",
                    distance_threshold=1 - limiar_cluster).fit_predict(dist)
            sub = defaultdict(list)
            for k, r in zip(idx, rotulos):
                sub[int(r)].append(k)
            for ks in sub.values():
                c = np.asarray(X[ks].mean(axis=0)).ravel()
                nrm = np.linalg.norm(c) or 1.0
                grupos.append({"arts": [arts[k] for k in ks], "dia": dia, "c": c / nrm})
        todas.append(grupos)

    historias = []
    for grupos in todas:
        ativas = []  # cada uma: {"grupos": [...], "soma": vetor}
        for g in grupos:  # já em ordem de dia
            melhor, ms = None, 0.0
            if g["c"] is not None:
                for h in ativas:
                    c = h["soma"] / (np.linalg.norm(h["soma"]) or 1.0)
                    s = float(c @ g["c"])
                    if s > ms:
                        melhor, ms = h, s
            if melhor is not None and ms >= limiar_historia:
                melhor["grupos"].append(g)
                melhor["soma"] = melhor["soma"] + g["c"]
            else:
                ativas.append({"grupos": [g], "soma": g["c"] if g["c"] is not None else np.zeros(1)})
        historias += ativas

    saida = []
    for h in historias:
        arts = [a for g in h["grupos"] for a in g["arts"]]
        dias = sorted({g["dia"] for g in h["grupos"]})
        por_fonte = {}
        for a in sorted(arts, key=lambda a: -a.get("peso", 1.0)):
            por_fonte.setdefault(a["fonte"], a)
        maior = max(h["grupos"], key=lambda g: len({a["fonte"] for a in g["arts"]}))
        rep = max(maior["arts"], key=lambda a: (a.get("peso", 1.0), len(a.get("resumo", ""))))
        n_f = len(por_fonte)
        score = math.log2(1 + n_f) * (1 + 0.6 * (len(dias) - 1)) + 0.1 * math.log2(1 + len(arts))
        saida.append({
            "titulo": rep["titulo"], "link": rep["link"], "n_fontes": n_f, "n_materias": len(arts),
            "n_dias": len(dias), "primeiro": dias[0], "ultimo": dias[-1], "score": score,
            "fontes": [{"nome": a["fonte"], "link": a["link"], "selo": a.get("selo")} for a in por_fonte.values()],
        })
    saida = [h for h in saida if h["n_materias"] > 1] or saida
    saida.sort(key=lambda h: -h["score"])
    return saida[:topo]


def _contar_termos(artigos):
    """Frequência por documento (cada matéria conta uma vez) de palavras e pares de palavras."""
    df_uni, df_bi = Counter(), Counter()
    forma_uni, forma_bi = defaultdict(Counter), defaultdict(Counter)
    por_art = []
    for a in artigos:
        pares = tokens_pares(a["titulo"] + ". " + a.get("resumo", ""), a["idioma"])
        unis = set()
        bis = set()
        for n, o in pares:
            unis.add(n)
            forma_uni[n][o] += 1
        for (n1, o1), (n2, o2) in zip(pares, pares[1:]):
            b = n1 + " " + n2
            bis.add(b)
            forma_bi[b][o1 + " " + o2] += 1
        df_uni.update(unis)
        df_bi.update(bis)
        por_art.append((unis, bis))
    return df_uni, df_bi, forma_uni, forma_bi, por_art


def _top(df, formas, n_docs, topo, minimo=2, teto=0.35):
    itens = [(t, c) for t, c in df.items() if c >= minimo and c / n_docs <= teto]
    itens.sort(key=lambda x: (-x[1], x[0]))
    return [{"termo": formas[t].most_common(1)[0][0], "n": c} for t, c in itens[:topo]]


def _tendencias(artigos, por_art, tz, formas_uni, topo=14):
    dias = sorted({_dia(a, tz) for a in artigos})
    if len(dias) < 4:
        return None, None
    meio = dias[len(dias) // 2]
    ini = [i for i, a in enumerate(artigos) if _dia(a, tz) < meio]
    fim = [i for i, a in enumerate(artigos) if _dia(a, tz) >= meio]
    if not ini or not fim:
        return None, None
    c_ini, c_fim = Counter(), Counter()
    for i in ini:
        c_ini.update(por_art[i][0])
    for i in fim:
        c_fim.update(por_art[i][0])
    minimo = max(3, int(0.004 * len(artigos)))
    sobe, desce = [], []
    for t in set(c_ini) | set(c_fim):
        r_i = (c_ini[t] + 0.5) / len(ini)
        r_f = (c_fim[t] + 0.5) / len(fim)
        if c_fim[t] >= minimo and r_f > r_i:
            sobe.append((r_f / r_i * math.log(1 + c_fim[t]), r_f / r_i, t, c_fim[t]))
        if c_ini[t] >= minimo and r_i > r_f:
            desce.append((r_i / r_f * math.log(1 + c_ini[t]), r_i / r_f, t, c_ini[t]))
    fmt = lambda lst: [{"termo": formas_uni[t].most_common(1)[0][0], "n": n, "razao": r}  # noqa: E731
                       for _, r, t, n in sorted(lst, reverse=True)[:topo]]
    return fmt(sobe), fmt(desce)


def relatorio(cfg: dict, pasta, de: dt.date, ate: dt.date, termos: list[str] | None = None,
              secao: str | None = None, agora: dt.datetime | None = None) -> dict:
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(cfg["jornal"]["fuso"])
    agora = agora or dt.datetime.now(dt.timezone.utc)
    termos = [t for t in (termos or []) if t.strip()]
    base = carregar_intervalo(pasta, de, ate)
    # evita contar a mesma matéria duas vezes se aparecer em arquivos de dias diferentes
    unicas = {a["id"]: a for a in base}
    arts = _filtrar(list(unicas.values()), cfg, termos, secao)

    rel = {"de": de.isoformat(), "ate": ate.isoformat(), "termos": termos, "secao": secao,
           "n_materias": len(arts), "gerado_em": agora.astimezone(tz).strftime("%d/%m/%Y %H:%M"),
           "n_fontes": len({a["fonte"] for a in arts}), "n_dias": len({_dia(a, tz) for a in arts})}
    if not arts:
        return rel

    dia_a_dia = Counter(_dia(a, tz) for a in arts)
    d, serie = de, []
    while d <= ate:
        serie.append((d.isoformat(), dia_a_dia.get(d.isoformat(), 0)))
        d += dt.timedelta(days=1)
    rel["por_dia"] = serie

    nomes_secao = {k: v["titulo"] for k, v in cfg["secoes"].items()}
    cont_sec = Counter(s for a in arts for s in a["secoes"])
    rel["por_secao"] = [(nomes_secao.get(k, k), n) for k, n in cont_sec.most_common()]
    rel["por_fonte"] = Counter(a["fonte"] for a in arts).most_common()

    rel["historias"] = _historias(arts, tz, cfg["agrupamento"]["limiar_similaridade"],
                                  cfg["agrupamento"].get("limiar_historia", 0.35))

    df_u, df_b, f_u, f_b, por_art = _contar_termos(arts)
    n = len(arts)
    rel["termos_top"] = _top(df_u, f_u, n, 25, minimo=2 if n < 200 else 3)
    rel["expressoes_top"] = _top(df_b, f_b, n, 20, minimo=2 if n < 200 else 3, teto=0.25)
    rel["em_alta"], rel["em_queda"] = _tendencias(arts, por_art, tz, f_u)

    if termos:  # evolução diária de cada termo pedido
        rel["serie_termos"] = {}
        for t in termos:
            rx = compilar_termos([t])
            c = Counter(_dia(a, tz) for a in arts if rx.search(norm(a["titulo"] + " " + a.get("resumo", ""))))
            d, s = de, []
            while d <= ate:
                s.append((d.isoformat(), c.get(d.isoformat(), 0)))
                d += dt.timedelta(days=1)
            rel["serie_termos"][t] = s
    return rel


__all__ = ["relatorio", "dividir_termos"]
