"""Armazenamento em disco: um arquivo .jsonl.gz por dia (fácil de versionar no Git)."""
from __future__ import annotations

import datetime as dt
import gzip
import io
import json
import pathlib
from collections import defaultdict
from zoneinfo import ZoneInfo


def parse_iso(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def _arquivo(pasta, dia: dt.date) -> pathlib.Path:
    return pathlib.Path(pasta) / dia.strftime("%Y-%m") / f"{dia.isoformat()}.jsonl.gz"


def _ler(caminho: pathlib.Path) -> list[dict]:
    if not caminho.exists():
        return []
    with gzip.open(caminho, "rt", encoding="utf-8") as f:
        return [json.loads(linha) for linha in f if linha.strip()]


def _escrever(caminho: pathlib.Path, artigos) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    texto = "\n".join(json.dumps(a, ensure_ascii=False, sort_keys=True)
                      for a in sorted(artigos, key=lambda a: a["id"])) + "\n"
    buf = io.BytesIO()
    # mtime=0 => mesmo conteúdo gera os mesmos bytes (sem commits à toa)
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        gz.write(texto.encode("utf-8"))
    caminho.write_bytes(buf.getvalue())


def salvar(artigos: list[dict], pasta, fuso: str) -> int:
    """Grava as matérias no arquivo do dia (fuso local) de publicação. Devolve quantas eram novas."""
    tz = ZoneInfo(fuso)
    por_dia = defaultdict(list)
    for a in artigos:
        por_dia[parse_iso(a["publicado"]).astimezone(tz).date()].append(a)
    novas = 0
    for dia, lista in por_dia.items():
        arq = _arquivo(pasta, dia)
        existentes = {a["id"]: a for a in _ler(arq)}
        for a in lista:
            a = {k: v for k, v in a.items() if not k.startswith("_")}
            ex = existentes.get(a["id"])
            if ex is None:
                existentes[a["id"]] = a
                novas += 1
            else:
                ex["secoes"] = sorted(set(ex["secoes"]) | set(a["secoes"]))
                ex["regiao"] = ex.get("regiao") or a.get("regiao")
        _escrever(arq, existentes.values())
    return novas


def carregar_intervalo(pasta, de: dt.date, ate: dt.date) -> list[dict]:
    """Todas as matérias gravadas nos dias [de, ate] (inclusive)."""
    saida = []
    dia = de
    while dia <= ate:
        for a in _ler(_arquivo(pasta, dia)):
            a["_t"] = parse_iso(a["publicado"])
            saida.append(a)
        dia += dt.timedelta(days=1)
    return saida


def carregar_janela(pasta, agora: dt.datetime, horas: int, fuso: str) -> list[dict]:
    tz = ZoneInfo(fuso)
    corte = agora - dt.timedelta(hours=horas)
    arts = carregar_intervalo(pasta, corte.astimezone(tz).date(), agora.astimezone(tz).date())
    return [a for a in arts if corte <= a["_t"] <= agora + dt.timedelta(hours=1)]
