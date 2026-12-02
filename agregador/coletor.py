"""Coleta dos feeds RSS/Atom, em paralelo, tolerante a falhas."""
from __future__ import annotations

import calendar
import datetime as dt
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import feedparser
import requests

from .config import compilar
from .texto import id_artigo, limpar_html, norm

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/124.0 Safari/537.36 DiarioAgregado/1.0"),
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8,es;q=0.7",
}


def _baixar(fonte: dict, timeout: int):
    """Devolve (entradas, erro). Tenta duas vezes."""
    erro = None
    for tentativa in range(2):
        try:
            r = requests.get(fonte["url"], headers=HEADERS, timeout=timeout)
            r.raise_for_status()
            d = feedparser.parse(r.content)
            if d.bozo and not d.entries:
                raise ValueError(f"feed inválido ({type(d.bozo_exception).__name__})")
            return d.entries, None
        except Exception as e:  # noqa: BLE001 - qualquer falha de rede/feed vira aviso
            erro = f"{type(e).__name__}: {str(e)[:110]}"
            if tentativa == 0:
                time.sleep(1.5)
    return [], erro


def _data(entry) -> dt.datetime | None:
    for k in ("published_parsed", "updated_parsed", "created_parsed"):
        t = entry.get(k)
        if t:
            try:
                return dt.datetime.fromtimestamp(calendar.timegm(t), dt.timezone.utc)
            except (OverflowError, ValueError, OSError):
                continue
    return None


def _resumo_entrada(e) -> str:
    bruto = e.get("summary") or e.get("description") or ""
    if not bruto and e.get("content"):
        bruto = e["content"][0].get("value", "")
    return limpar_html(bruto)


def _casa(cfg: dict, rx: dict, secao: str, fonte: dict, texto: str) -> bool:
    """texto já normalizado."""
    if fonte.get("estado") and secao in ("estados", "rio"):
        r = rx["palavras"].get("estados")
        return bool(r and r.search(texto))
    r = rx["palavras"].get(secao)
    if not (r and r.search(texto)):
        return False
    for outra in cfg["secoes"][secao].get("exigir") or []:
        ro = rx["palavras"].get(outra)
        if ro and not ro.search(texto):
            return False
    return True


def detectar_regiao(rx: dict, texto: str) -> str | None:
    melhor, n_melhor = None, 0
    for sub, r in rx["sub"].items():
        n = len(r.findall(texto)) if r else 0
        if n > n_melhor:
            melhor, n_melhor = sub, n
    return melhor


def atribuir_secoes(cfg: dict, rx: dict, fonte: dict, titulo: str, resumo: str):
    texto = norm(titulo + " " + resumo)
    secs = set(fonte["secoes"])
    regiao = fonte.get("regiao")
    for s in fonte["filtrar"]:
        if s == "regioes":
            r = detectar_regiao(rx, texto)
            if r:
                secs.add(s)
                regiao = regiao or r
        elif _casa(cfg, rx, s, fonte, texto):
            secs.add(s)
    if "regioes" not in secs:
        regiao = None
    return sorted(secs), regiao


def coletar(cfg: dict, log=print):
    """Baixa todos os feeds. Devolve (artigos, status_por_feed)."""
    J = cfg["jornal"]
    rx = compilar(cfg)
    agora = dt.datetime.now(dt.timezone.utc)
    idade_max = dt.timedelta(hours=J.get("idade_maxima_coleta_horas", 72))
    max_itens = J.get("max_itens_por_feed", 60)
    timeout = J.get("timeout_segundos", 20)

    artigos: dict[str, dict] = {}
    status: dict[str, dict] = {}

    def trabalhar(fonte):
        t0 = time.time()
        entradas, erro = _baixar(fonte, timeout)
        return fonte, entradas, erro, time.time() - t0

    with ThreadPoolExecutor(max_workers=J.get("threads", 12)) as ex:
        futuros = [ex.submit(trabalhar, f) for f in cfg["fontes"]]
        for fut in as_completed(futuros):
            fonte, entradas, erro, seg = fut.result()
            aproveitadas = 0
            for pos, e in enumerate(entradas[:max_itens]):
                titulo = limpar_html(e.get("title", ""))
                link = (e.get("link") or "").strip()
                if not titulo or not link:
                    continue
                resumo = _resumo_entrada(e)
                if norm(resumo) == norm(titulo):
                    resumo = ""
                secs, regiao = atribuir_secoes(cfg, rx, fonte, titulo, resumo)
                if not secs:
                    continue
                publicado = _data(e) or agora
                if publicado > agora + dt.timedelta(hours=1):
                    publicado = agora
                if agora - publicado > idade_max:
                    continue
                aid = id_artigo(link)
                if aid in artigos:  # mesma matéria vinda de dois feeds: une as seções
                    ex_art = artigos[aid]
                    ex_art["secoes"] = sorted(set(ex_art["secoes"]) | set(secs))
                    ex_art["regiao"] = ex_art.get("regiao") or regiao
                    ex_art["pos"] = min(ex_art["pos"], pos)
                    continue
                artigos[aid] = {
                    "id": aid, "titulo": titulo, "link": link, "fonte": fonte["nome"],
                    "selo": fonte.get("selo"), "resumo": resumo[:500],
                    "publicado": publicado.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "coletado": agora.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "idioma": fonte["idioma"], "secoes": secs, "estado": fonte.get("estado"),
                    "regiao": regiao, "pos": pos, "peso": fonte.get("peso", 1.0),
                }
                aproveitadas += 1
            status[fonte["rotulo"]] = {
                "rotulo": fonte["rotulo"], "url": fonte["url"], "ok": erro is None,
                "n_entradas": len(entradas), "n_aproveitadas": aproveitadas,
                "erro": erro, "seg": round(seg, 1),
            }
    ok = sum(1 for s in status.values() if s["ok"])
    log(f"Feeds: {ok}/{len(status)} responderam; {len(artigos)} matérias aproveitadas.")
    return list(artigos.values()), status


def status_markdown(status: dict) -> str:
    linhas = ["| Feed | Situação | Itens | Aproveitados | Tempo |", "|---|---|---:|---:|---:|"]
    for s in sorted(status.values(), key=lambda s: (s["ok"], s["rotulo"])):
        sit = "✅ ok" if s["ok"] else f"❌ {s['erro']}"
        if s["ok"] and s["n_entradas"] == 0:
            sit = "⚠️ vazio"
        linhas.append(f"| {s['rotulo']} | {sit} | {s['n_entradas']} | {s['n_aproveitadas']} | {s['seg']}s |")
    ok = sum(1 for s in status.values() if s["ok"])
    return f"**{ok} de {len(status)} feeds responderam**\n\n" + "\n".join(linhas)
