"""Leitura e validação do config.yaml."""
from __future__ import annotations

import os
import pathlib

import yaml

from .texto import compilar_termos

RAIZ = pathlib.Path(__file__).resolve().parent.parent


class ErroConfig(Exception):
    pass


def carregar(caminho: str | os.PathLike | None = None) -> dict:
    caminho = pathlib.Path(caminho or os.environ.get("JORNAL_CONFIG") or RAIZ / "config.yaml")
    try:
        with open(caminho, encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ErroConfig(f"config.yaml com erro de formatação: {e}") from e
    validar(cfg)
    return cfg


def validar(cfg: dict) -> None:
    for k in ("jornal", "ranking", "agrupamento", "secoes", "fontes"):
        if not cfg.get(k):
            raise ErroConfig(f"config.yaml: falta a seção '{k}'")
    secoes = cfg["secoes"]
    if "regioes" in secoes and not secoes["regioes"].get("subsecoes"):
        raise ErroConfig("config.yaml: a seção 'regioes' precisa de 'subsecoes'")
    subs = set((secoes.get("regioes") or {}).get("subsecoes") or {})
    for f in cfg["fontes"]:
        for campo in ("nome", "url", "idioma"):
            if not f.get(campo):
                raise ErroConfig(f"config.yaml: fonte sem '{campo}': {f}")
        f["secoes"] = f.get("secoes") or []
        f["filtrar"] = f.get("filtrar") or []
        f.setdefault("peso", 1.0)
        f["rotulo"] = f["nome"] + (f" — {f['feed']}" if f.get("feed") else "")
        for s in f["secoes"] + f["filtrar"]:
            if s not in secoes:
                raise ErroConfig(f"fonte '{f['rotulo']}': seção desconhecida '{s}'")
        if "regioes" in f["secoes"] and f.get("regiao") not in subs:
            raise ErroConfig(f"fonte '{f['rotulo']}': use regiao: {sorted(subs)} quando a seção for 'regioes'")
        if not f["secoes"] and not f["filtrar"]:
            raise ErroConfig(f"fonte '{f['rotulo']}': defina 'secoes' e/ou 'filtrar'")


def compilar(cfg: dict) -> dict:
    """Expressões regulares prontas para cada seção."""
    rx = {"palavras": {}, "prioritarias": {}, "sub": {}}
    for sid, s in cfg["secoes"].items():
        rx["palavras"][sid] = compilar_termos(s.get("palavras"))
        rx["prioritarias"][sid] = compilar_termos(s.get("prioritarias"))
        for sub_id, sub in (s.get("subsecoes") or {}).items():
            rx["sub"][sub_id] = compilar_termos(sub.get("palavras"))
    return rx
