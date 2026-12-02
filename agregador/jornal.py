"""Geração das páginas HTML (edição diária, relatório por período, índice) e do manifesto de PWA."""
from __future__ import annotations

import datetime as dt
import html
import json
import pathlib
import re

from .texto import data_extenso

CSS = """
:root{--bg:#f6f1e7;--papel:#fffdf8;--tinta:#1c1a17;--suave:#6b655b;--linha:#d9d1bf;--acento:#8b1e1e;--link:#1d3f72;--chip:#ece4d2}
@media (prefers-color-scheme:dark){:root{--bg:#14120f;--papel:#1c1a16;--tinta:#ece6d8;--suave:#a39b8b;--linha:#37332b;--acento:#e07a6b;--link:#8fb4ee;--chip:#2a2620}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--tinta);font:17px/1.55 Georgia,'Times New Roman',serif;-webkit-text-size-adjust:100%}
.pagina{max-width:760px;margin:0 auto;background:var(--papel);padding:16px 16px 40px;min-height:100vh}
@media(min-width:800px){.pagina{margin:24px auto;border:1px solid var(--linha);padding:28px 40px 48px;min-height:0}}
a{color:var(--link)}
.cabecalho{text-align:center;border-bottom:3px double var(--tinta);padding-bottom:10px;margin-bottom:6px}
.cabecalho h1{margin:6px 0 2px;font-size:2.2rem;letter-spacing:.02em;font-weight:700}
.data{color:var(--suave);font-size:.9rem;font-style:italic;font-family:Georgia,serif}
nav.indice{display:flex;flex-wrap:wrap;gap:6px 14px;justify-content:center;margin:12px 0 4px;font:600 .8rem/1 system-ui,sans-serif;text-transform:uppercase;letter-spacing:.06em}
nav.indice a{text-decoration:none;color:var(--suave);padding:4px 0}
h2.secao{font:700 .95rem/1 system-ui,sans-serif;text-transform:uppercase;letter-spacing:.12em;color:var(--acento);border-bottom:1px solid var(--tinta);padding-bottom:6px;margin:34px 0 4px}
h3.sub{font:700 .85rem/1 system-ui,sans-serif;text-transform:uppercase;letter-spacing:.08em;color:var(--suave);margin:22px 0 2px}
.materia{padding:14px 0;border-bottom:1px solid var(--linha)}
.materia:last-child{border-bottom:0}
.materia h4{margin:0 0 4px;font-size:1.12rem;line-height:1.3}
.materia h4 a{color:var(--tinta);text-decoration:none}
.materia h4 a:hover{text-decoration:underline}
.manchete h4{font-size:1.45rem}
.original{display:block;color:var(--suave);font-size:.85rem;font-style:italic;font-weight:400;margin-top:2px}
.resumo{margin:4px 0 8px;color:var(--tinta);font-size:.97rem}
.fontes{font:.78rem/1.9 system-ui,sans-serif;color:var(--suave)}
.fontes a{display:inline-block;background:var(--chip);color:var(--tinta);text-decoration:none;border-radius:11px;padding:0 9px;margin:0 4px 2px 0}
.fontes a:hover{text-decoration:underline}
.fontes .selo{font-size:.68rem;color:var(--suave)}
.badge{font:700 .7rem/1 system-ui,sans-serif;background:var(--acento);color:#fff;border-radius:9px;padding:3px 8px;margin-right:6px;vertical-align:2px}
.uf{font:700 .78rem/1 system-ui,sans-serif;color:var(--acento);margin-right:6px}
.estado{margin:12px 0 0}
.estado>strong{font:700 .85rem/1.4 system-ui,sans-serif}
.vazio{color:var(--suave);font-style:italic;padding:10px 0}
.rodape{margin-top:34px;padding-top:12px;border-top:3px double var(--tinta);color:var(--suave);font:.8rem/1.5 system-ui,sans-serif;text-align:center}
.aviso{background:var(--chip);border-radius:6px;padding:8px 12px;margin:12px 0;font:.82rem/1.45 system-ui,sans-serif}
.grade{display:grid;grid-template-columns:1fr;gap:4px 24px}
@media(min-width:620px){.grade.duas{grid-template-columns:1fr 1fr}}
.termos{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0;font:.85rem/1 system-ui,sans-serif}
.termos span{background:var(--chip);border-radius:12px;padding:5px 10px}
.termos small{color:var(--suave);margin-left:4px}
table.t{width:100%;border-collapse:collapse;font:.85rem/1.4 system-ui,sans-serif;margin:8px 0}
table.t td,table.t th{padding:5px 6px;border-bottom:1px solid var(--linha);text-align:left}
table.t td.n,table.t th.n{text-align:right;font-variant-numeric:tabular-nums}
svg.graf{width:100%;height:auto;display:block;margin:8px 0}
svg.graf .barra{fill:var(--acento)}
svg.graf text{fill:var(--suave);font:10px system-ui,sans-serif}
.lista-edicoes a{display:block;padding:10px 0;border-bottom:1px solid var(--linha);text-decoration:none;font-size:1.02rem}
.lista-edicoes small{color:var(--suave);font-family:system-ui,sans-serif}
"""


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def _cabeca(titulo: str, subtitulo: str, extra_css: str = "") -> str:
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="theme-color" content="#8b1e1e">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Diário">
<link rel="manifest" href="{{BASE}}manifest.webmanifest">
<title>{esc(titulo)} — {esc(subtitulo)}</title>
<style>{CSS}{extra_css}</style></head><body><div class="pagina">"""


def _rodape(extra: str = "") -> str:
    return f'<div class="rodape">{extra}</div></div></body></html>'


def _link_fonte(f: dict) -> str:
    selo = f' <span class="selo">({esc(f["selo"])})</span>' if f.get("selo") else ""
    return f'<a href="{esc(f["link"])}" target="_blank" rel="noopener">{esc(f["nome"])}{selo}</a>'


def _materia(h: dict, manchete: bool = False, uf: bool = False) -> str:
    titulo = h.get("titulo_pt") or h["titulo"]
    original = f'<span class="original">{esc(h["titulo"])}</span>' if h.get("titulo_pt") and h["titulo_pt"] != h["titulo"] else ""
    badge = f'<span class="badge">{h["n_fontes"]} fontes</span>' if h["n_fontes"] > 1 else ""
    ufx = f'<span class="uf">{esc(h["uf"])}</span>' if uf and h.get("uf") else ""
    idioma = {"en": " · en", "es": " · es"}.get(h["idioma"], "")
    resumo = f'<p class="resumo">{esc(h["resumo"])}</p>' if h.get("resumo") else ""
    fontes = " ".join(_link_fonte(f) for f in h["fontes"])
    return (f'<article class="materia{" manchete" if manchete else ""}">'
            f'<h4>{ufx}{badge}<a href="{esc(h["link"])}" target="_blank" rel="noopener">{esc(titulo)}</a>{original}</h4>'
            f'{resumo}<div class="fontes">{fontes}<span class="selo">{idioma}</span></div></article>')


def html_edicao(ed: dict, base: str = "") -> str:
    d = dt.date.fromisoformat(ed["data"])
    out = [_cabeca(ed["titulo"], data_extenso(d)).replace("{BASE}", base)]
    out.append(f'<header class="cabecalho"><div class="data">Edição de {esc(data_extenso(d))}</div>'
               f'<h1>{esc(ed["titulo"])}</h1>'
               f'<div class="data">{ed["n_materias"]} matérias lidas</div></header>')

    nav = ['<a href="#manchetes">Manchetes</a>'] + [f'<a href="#{esc(b["id"])}">{esc(b["titulo"])}</a>' for b in ed["blocos"]]
    out.append('<nav class="indice">' + "".join(nav) + "</nav>")

    if ed["feeds_total"] and len(ed["feeds_falhas"]) > ed["feeds_total"] * 0.5:
        out.append('<div class="aviso">⚠️ Mais da metade das fontes não respondeu hoje. A edição pode estar incompleta.</div>')

    out.append('<h2 class="secao" id="manchetes">Manchetes</h2>')
    if ed["manchetes"]:
        out += [_materia(h, manchete=True) for h in ed["manchetes"]]
    else:
        out.append('<p class="vazio">Nenhuma matéria encontrada nesta edição.</p>')

    for b in ed["blocos"]:
        out.append(f'<h2 class="secao" id="{esc(b["id"])}">{esc(b["titulo"])}</h2>')
        if b["tipo"] == "lista":
            out += [_materia(h) for h in b["historias"]] or ['<p class="vazio">Nada relevante hoje.</p>']
        elif b["tipo"] == "regioes":
            for sb in b["subsecoes"]:
                out.append(f'<h3 class="sub">{esc(sb["titulo"])}</h3>')
                out += [_materia(h) for h in sb["historias"]] or ['<p class="vazio">Nada relevante hoje.</p>']
        elif b["tipo"] == "estados":
            if not b["estados"]:
                out.append('<p class="vazio">Nenhum estado com matérias políticas hoje.</p>')
            for e in b["estados"]:
                out.append(f'<div class="estado"><strong>{esc(e["nome"])}</strong></div>')
                out += [_materia(h, uf=False) for h in e["historias"]]

    falhas = ""
    if ed["feeds_falhas"]:
        nomes = ", ".join(esc(f) for f in ed["feeds_falhas"][:25])
        mais = f" e mais {len(ed['feeds_falhas']) - 25}" if len(ed["feeds_falhas"]) > 25 else ""
        falhas = f"<br>Sem resposta hoje ({len(ed['feeds_falhas'])} de {ed['feeds_total']} feeds): {nomes}{mais}."
    gerada = dt.datetime.fromisoformat(ed["gerada_em"].replace("Z", "+00:00"))
    out.append(_rodape(
        f'Gerado automaticamente em {gerada.strftime("%d/%m/%Y %H:%M")} UTC. Resumos extrativos: trechos das próprias fontes.'
        f'<br>O número de fontes indica quantos veículos distintos trataram do mesmo fato. '
        f'Selos como “pública” e “estatal” indicam o tipo de financiamento.{falhas}'
        f'<br><a href="{base}index.html">← todas as edições</a>'))
    return "".join(out)


# ---------------------------------------------------------------- relatório por período

def _svg_barras(serie: list[tuple[str, int]], titulo: str) -> str:
    if not serie:
        return ""
    w, h, pad_b, pad_t = 700, 150, 22, 16
    mx = max(v for _, v in serie) or 1
    bw = w / len(serie)
    barras, rotulos = [], []
    passo = max(1, len(serie) // 10)
    for i, (rot, v) in enumerate(serie):
        alt = (h - pad_b - pad_t) * v / mx
        x = i * bw
        barras.append(f'<rect class="barra" x="{x + 1:.1f}" y="{h - pad_b - alt:.1f}" '
                      f'width="{max(bw - 2, 1):.1f}" height="{alt:.1f}"><title>{esc(rot)}: {v}</title></rect>')
        if i % passo == 0:
            rotulos.append(f'<text x="{x + bw / 2:.1f}" y="{h - 6}" text-anchor="middle">{esc(rot[5:])}</text>')
    return (f'<svg class="graf" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(titulo)}">'
            f'<text x="0" y="11">{esc(titulo)} (máx. {mx})</text>{"".join(barras)}{"".join(rotulos)}</svg>')


def _termos(lista: list[dict], mostra_taxa: bool = False) -> str:
    if not lista:
        return '<p class="vazio">Sem dados suficientes.</p>'
    itens = []
    for t in lista:
        extra = f' ×{t["razao"]:.1f}' if mostra_taxa and t.get("razao") else ""
        itens.append(f'<span>{esc(t["termo"])}<small>{t["n"]}{extra}</small></span>')
    return '<div class="termos">' + "".join(itens) + "</div>"


def _br(iso: str) -> str:
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def html_periodo(rel: dict, base: str = "../") -> str:
    de, ate = rel["de"], rel["ate"]
    filtro = []
    if rel.get("termos"):
        filtro.append("termos: " + ", ".join(rel["termos"]))
    if rel.get("secao"):
        filtro.append("seção: " + rel["secao"])
    sub = f"{de} a {ate}" + (f" — {'; '.join(filtro)}" if filtro else "")
    out = [_cabeca("Relatório de período", sub).replace("{BASE}", base)]
    out.append(f'<header class="cabecalho"><div class="data">Relatório de período</div>'
               f'<h1 style="font-size:1.7rem">{esc(_br(de))} → {esc(_br(ate))}</h1>'
               f'<div class="data">{esc("; ".join(filtro)) or "todos os temas"}</div></header>')

    if rel["n_materias"] == 0:
        out.append('<p class="vazio">Nenhuma matéria guardada neste período. '
                   'O arquivo só tem edições a partir do dia em que o programa começou a rodar.</p>')
        out.append(_rodape(f'<a href="{base}index.html">← início</a>'))
        return "".join(out)

    out.append(f'<div class="aviso"><b>{rel["n_materias"]}</b> matérias de <b>{rel["n_fontes"]}</b> veículos '
               f'em <b>{rel["n_dias"]}</b> dias com registro.</div>')
    out.append(_svg_barras(rel["por_dia"], "Matérias por dia"))

    out.append('<h2 class="secao">Histórias que mais se repetiram</h2>')
    out.append('<p class="resumo">Ordenadas por número de veículos e por quantos dias o assunto continuou na imprensa.</p>')
    for h in rel["historias"]:
        dias = f'{h["n_dias"]} dia{"s" if h["n_dias"] > 1 else ""}'
        periodo = h["primeiro"] if h["primeiro"] == h["ultimo"] else f'{h["primeiro"]} → {h["ultimo"]}'
        fontes = " ".join(_link_fonte(f) for f in h["fontes"][:8])
        mais = f' <span class="selo">+{len(h["fontes"]) - 8}</span>' if len(h["fontes"]) > 8 else ""
        out.append(f'<article class="materia"><h4><span class="badge">{h["n_fontes"]} fontes · {dias}</span>'
                   f'<a href="{esc(h["link"])}" target="_blank" rel="noopener">{esc(h["titulo"])}</a></h4>'
                   f'<div class="fontes">{esc(periodo)} · {h["n_materias"]} matérias<br>{fontes}{mais}</div></article>')

    out.append('<h2 class="secao">Padrões de texto</h2>')
    out.append('<h3 class="sub">Termos mais frequentes</h3>' + _termos(rel["termos_top"]))
    out.append('<h3 class="sub">Expressões mais frequentes</h3>' + _termos(rel["expressoes_top"]))
    if rel.get("em_alta") is not None:
        out.append(f'<h3 class="sub">Em alta (segunda metade vs. primeira)</h3>' + _termos(rel["em_alta"], True))
        out.append(f'<h3 class="sub">Perdendo espaço</h3>' + _termos(rel["em_queda"], True))
    else:
        out.append('<p class="vazio">Tendências (em alta / em queda) precisam de pelo menos 4 dias com registro.</p>')

    if rel.get("serie_termos"):
        for termo, serie in rel["serie_termos"].items():
            out.append(f'<h3 class="sub">Evolução de “{esc(termo)}”</h3>' + _svg_barras(serie, f"Matérias com “{termo}”"))

    out.append('<h2 class="secao">Cobertura por seção e veículo</h2><div class="grade duas"><div>'
               '<table class="t"><tr><th>Seção</th><th class="n">Matérias</th></tr>')
    for nome, n in rel["por_secao"]:
        out.append(f'<tr><td>{esc(nome)}</td><td class="n">{n}</td></tr>')
    out.append('</table></div><div><table class="t"><tr><th>Veículo</th><th class="n">Matérias</th></tr>')
    for nome, n in rel["por_fonte"][:15]:
        out.append(f'<tr><td>{esc(nome)}</td><td class="n">{n}</td></tr>')
    out.append('</table></div></div>')
    out.append(_rodape(f'Gerado em {rel["gerado_em"]}. <br><a href="{base}index.html">← início</a>'))
    return "".join(out)


# ---------------------------------------------------------------- índice e PWA

_RE_ED = re.compile(r"^(\d{4}-\d{2}-\d{2})\.html$")


def atualizar_indice(docs: pathlib.Path, titulo: str, retencao: int = 60) -> None:
    docs = pathlib.Path(docs)
    (docs / "edicoes").mkdir(parents=True, exist_ok=True)
    (docs / "periodos").mkdir(parents=True, exist_ok=True)
    (docs / ".nojekyll").write_text("", encoding="utf-8")

    edicoes = sorted((p for p in (docs / "edicoes").glob("*.html") if _RE_ED.match(p.name)), reverse=True)
    for velha in edicoes[retencao:]:
        velha.unlink()
    edicoes = edicoes[:retencao]
    periodos = sorted((docs / "periodos").glob("*.html"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]

    out = [_cabeca(titulo, "início").replace("{BASE}", "")]
    out.append(f'<header class="cabecalho"><h1>{esc(titulo)}</h1><div class="data">suas notícias, agregadas</div></header>')
    out.append('<h2 class="secao">Edições</h2><div class="lista-edicoes">')
    if edicoes:
        for p in edicoes:
            d = dt.date.fromisoformat(p.stem)
            out.append(f'<a href="edicoes/{p.name}">{esc(data_extenso(d))}</a>')
    else:
        out.append('<p class="vazio">Ainda não há edições.</p>')
    out.append("</div>")
    if periodos:
        out.append('<h2 class="secao">Relatórios por período</h2><div class="lista-edicoes">')
        for p in periodos:
            nome = p.stem.replace("_a_", " → ").replace("_", " ")
            out.append(f'<a href="periodos/{p.name}">{esc(nome)}</a>')
        out.append("</div>")
    out.append(_rodape("Dica: no celular, use “Adicionar à tela inicial” no menu do navegador."))
    (docs / "index.html").write_text("".join(out), encoding="utf-8")

    manifesto = {"name": titulo, "short_name": "Diário", "start_url": "./index.html",
                 "display": "standalone", "background_color": "#f6f1e7", "theme_color": "#8b1e1e",
                 "icons": [{"src": "icone.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any"}]}
    (docs / "manifest.webmanifest").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    (docs / "icone.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" rx="18" fill="#8b1e1e"/>'
        '<text x="50" y="68" font-family="Georgia,serif" font-size="58" font-weight="700" text-anchor="middle" fill="#fffdf8">D</text></svg>',
        encoding="utf-8")
