"""Agrupa matérias que falam do mesmo fato (TF-IDF + agrupamento hierárquico)."""
from __future__ import annotations

from collections import defaultdict

import numpy as np
from sklearn.cluster import AgglomerativeClustering
from sklearn.feature_extraction.text import TfidfVectorizer

from .texto import tokens


class Grupos:
    """clusters: lista de listas de índices; X/vec/sim: matriz TF-IDF, vetorizador e similaridades."""

    def __init__(self, clusters, X=None, vec=None, sim=None):
        self.clusters, self.X, self.vec, self.sim = clusters, X, vec, sim


def analisador(idioma: str):
    def an(doc: str):
        toks = tokens(doc, idioma)
        return toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
    return an


def documentos(artigos) -> list[str]:
    # o título pesa o dobro do resumo
    return [(a["titulo"] + ". ") * 2 + (a.get("resumo") or "")[:300] for a in artigos]


def agrupar(artigos: list[dict], idioma: str, limiar: float) -> Grupos:
    n = len(artigos)
    if n == 0:
        return Grupos([])
    if n == 1:
        return Grupos([[0]])
    vec = TfidfVectorizer(analyzer=analisador(idioma), sublinear_tf=True)
    try:
        X = vec.fit_transform(documentos(artigos))
    except ValueError:  # vocabulário vazio
        return Grupos([[i] for i in range(n)])
    sim = (X @ X.T).toarray()
    dist = np.clip(1.0 - sim, 0.0, 1.0)
    np.fill_diagonal(dist, 0.0)
    rotulos = AgglomerativeClustering(
        n_clusters=None, metric="precomputed", linkage="average",
        distance_threshold=1.0 - limiar,
    ).fit_predict(dist)
    por_rotulo = defaultdict(list)
    for i, r in enumerate(rotulos):
        por_rotulo[int(r)].append(i)
    return Grupos(list(por_rotulo.values()), X, vec, sim)
