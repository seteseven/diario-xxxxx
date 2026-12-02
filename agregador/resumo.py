"""Resumo extrativo: escolhe as frases mais representativas do que as próprias fontes publicaram."""
from __future__ import annotations

import numpy as np

from .texto import frases, tokens


def _jaccard(a, b) -> float:
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a and b else 0.0


def escolher_representante(idxs: list[int], sim, artigos: list[dict]) -> int:
    """Matéria mais 'central' do grupo (maior similaridade média com as outras)."""
    if len(idxs) == 1 or sim is None:
        return idxs[0]
    sub = sim[np.ix_(idxs, idxs)]
    cent = (sub.sum(axis=1) - 1.0) / (len(idxs) - 1)
    melhor = max(range(len(idxs)),
                 key=lambda k: (cent[k] * artigos[idxs[k]].get("peso", 1.0),
                                len(artigos[idxs[k]].get("resumo", ""))))
    return idxs[melhor]


def _cortar(texto: str, limite: int) -> str:
    if len(texto) <= limite:
        return texto
    corte = texto[: limite - 1].rsplit(" ", 1)[0].rstrip(" ,;:-–—")
    return corte + "…"


def resumir(idxs, rep_i, artigos, grupos, max_chars=300, max_frases=2) -> str:
    rep = artigos[rep_i]
    idioma = rep["idioma"]
    tok_titulo = set(tokens(rep["titulo"], idioma))

    cent, vocab = None, {}
    if grupos.X is not None:
        cent = np.asarray(grupos.X[idxs].mean(axis=0)).ravel()
        vocab = grupos.vec.vocabulary_

    ordem = [rep_i] + sorted((i for i in idxs if i != rep_i),
                             key=lambda i: -artigos[i].get("peso", 1.0))
    candidatas = []
    for rank, i in enumerate(ordem[:4]):
        for fr in frases(artigos[i].get("resumo", "")):
            toks = tokens(fr, idioma)
            if len(toks) < 4:
                continue
            if tok_titulo and len(set(toks) & tok_titulo) / len(set(toks)) >= 0.8:
                continue  # só repete o título
            if cent is not None:
                s = sum(cent[vocab[t]] for t in set(toks) if t in vocab) / (len(toks) + 4) ** 0.5
            else:
                s = 1.0 / (rank + 1)
            s /= 1 + 0.15 * rank
            candidatas.append((s, toks, fr))
    candidatas.sort(key=lambda c: -c[0])

    escolhidas, toks_esc = [], []
    for _, toks, fr in candidatas:
        if any(_jaccard(toks, t) > 0.6 for t in toks_esc):
            continue
        if escolhidas and sum(len(e) for e in escolhidas) + len(fr) > max_chars:
            continue
        escolhidas.append(fr)
        toks_esc.append(toks)
        if len(escolhidas) >= max_frases:
            break
    return _cortar(" ".join(escolhidas), max_chars)
