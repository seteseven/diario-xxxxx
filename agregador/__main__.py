"""Linha de comando.

  python -m agregador diario            # coleta, monta e grava a edição de hoje (e envia e-mail, se configurado)
  python -m agregador periodo --de 2026-11-01 --ate 2026-11-30 --termos "clima, cop30" --secao ambiente
  python -m agregador feeds             # só testa os feeds e mostra quais respondem
  python -m agregador demo              # gera um jornal de teste com dados fictícios (sem internet)
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import pathlib
import sys
import tempfile
from zoneinfo import ZoneInfo

from . import armazenamento, coletor, config, emailer, jornal, montar, periodo
from .texto import data_extenso, dividir_termos

RAIZ = config.RAIZ


def _url_base() -> str | None:
    if os.environ.get("PAGES_URL"):
        return os.environ["PAGES_URL"].rstrip("/") + "/"
    repo = os.environ.get("GITHUB_REPOSITORY")  # dono/repo
    if repo and "/" in repo:
        dono, nome = repo.split("/", 1)
        return f"https://{dono}.github.io/{nome}/"
    return None


def cmd_diario(args, cfg) -> int:
    J = cfg["jornal"]
    tz = ZoneInfo(J["fuso"])
    agora = dt.datetime.now(dt.timezone.utc)
    dados = pathlib.Path(args.dados)
    docs = pathlib.Path(args.docs)

    if args.demo:
        from . import demo
        artigos, status = demo.gerar(agora), {}
        armazenamento.salvar(artigos, dados, J["fuso"])
    else:
        artigos, status = coletor.coletar(cfg)
        if status and not any(s["ok"] for s in status.values()):
            print("ERRO: nenhum feed respondeu (sem internet ou bloqueio). Nada foi gerado.", file=sys.stderr)
            return 2
        novas = armazenamento.salvar(artigos, dados, J["fuso"])
        print(f"{novas} matérias novas guardadas em {dados}/")

    janela = armazenamento.carregar_janela(dados, agora, J.get("janela_horas", 36), J["fuso"])
    ed = montar.montar_edicao(cfg, janela, status, agora)
    base_docs = docs / "edicoes"
    base_docs.mkdir(parents=True, exist_ok=True)
    arq = base_docs / f"{ed['data']}.html"
    arq.write_text(jornal.html_edicao(ed, base="../"), encoding="utf-8")
    jornal.atualizar_indice(docs, J["titulo"], J.get("retencao_edicoes", 60))
    print(f"Edição gravada: {arq}")

    if args.debug_feeds and status:
        (pathlib.Path(args.docs) / "feeds.md").write_text(coletor.status_markdown(status), encoding="utf-8")

    if not args.sem_email and emailer.configurado():
        url = _url_base()
        url_ed = f"{url}edicoes/{ed['data']}.html" if url else None
        corpo = jornal.html_edicao(ed, base=url or "")
        if url_ed:
            corpo = corpo.replace('<header class="cabecalho">',
                                  f'<div class="aviso">Abrir no navegador: <a href="{url_ed}">{url_ed}</a></div><header class="cabecalho">', 1)
        emailer.enviar(f'{J["titulo"]} — {data_extenso(agora.astimezone(tz).date())}', corpo,
                       emailer.texto_simples(ed, url_ed))
    return 0


def cmd_periodo(args, cfg) -> int:
    J = cfg["jornal"]
    tz = ZoneInfo(J["fuso"])
    hoje = dt.datetime.now(tz).date()
    ate = dt.date.fromisoformat(args.ate) if args.ate else hoje
    if args.de:
        de = dt.date.fromisoformat(args.de)
    else:
        de = ate - dt.timedelta(days=args.dias - 1)
    if de > ate:
        print("ERRO: a data inicial é posterior à final.", file=sys.stderr)
        return 2
    termos = dividir_termos(args.termos)
    if args.secao and args.secao not in cfg["secoes"]:
        print(f"ERRO: seção '{args.secao}' não existe. Opções: {', '.join(cfg['secoes'])}", file=sys.stderr)
        return 2
    rel = periodo.relatorio(cfg, args.dados, de, ate, termos, args.secao)
    docs = pathlib.Path(args.docs)
    (docs / "periodos").mkdir(parents=True, exist_ok=True)
    slug = ""
    if termos or args.secao:
        import re
        from .texto import sem_acento
        slug = "_" + re.sub(r"[^a-z0-9]+", "-", sem_acento(" ".join(termos + ([args.secao] if args.secao else [])).lower())).strip("-")[:40]
    arq = docs / "periodos" / f"{de}_a_{ate}{slug}.html"
    arq.write_text(jornal.html_periodo(rel, base="../"), encoding="utf-8")
    jornal.atualizar_indice(docs, J["titulo"], J.get("retencao_edicoes", 60))
    print(f"Relatório gravado: {arq} ({rel['n_materias']} matérias)")
    if args.email and emailer.configurado():
        url = _url_base()
        url_rel = f"{url}periodos/{arq.name}" if url else None
        corpo = jornal.html_periodo(rel, base=url or "")
        emailer.enviar(f"Relatório de período {de} a {ate}", corpo,
                       f"Relatório de {de} a {ate}: {rel['n_materias']} matérias.\n{url_rel or ''}")
    return 0


def cmd_feeds(args, cfg) -> int:
    _, status = coletor.coletar(cfg)
    print(coletor.status_markdown(status))
    return 0


def cmd_demo(args, cfg) -> int:
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="jornal_demo_"))
    args.dados, args.docs = str(tmp / "dados"), str(tmp / "docs")
    args.demo, args.sem_email, args.debug_feeds = True, True, False
    rc = cmd_diario(args, cfg)
    args.de, args.ate, args.dias, args.termos, args.secao, args.email = None, None, 14, "cop30, clima", None, False
    cmd_periodo(args, cfg)
    print(f"\nPronto. Abra {args.docs}/index.html")
    return rc


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="agregador", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", help="caminho do config.yaml")
    p.add_argument("--dados", default=str(RAIZ / "dados"))
    p.add_argument("--docs", default=str(RAIZ / "docs"))
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("diario", help="gera a edição de hoje")
    d.add_argument("--sem-email", action="store_true")
    d.add_argument("--demo", action="store_true", help="usa dados fictícios")
    d.add_argument("--debug-feeds", action="store_true", help="grava docs/feeds.md com a situação de cada feed")

    r = sub.add_parser("periodo", help="relatório de tendências")
    r.add_argument("--de", help="data inicial AAAA-MM-DD")
    r.add_argument("--ate", help="data final AAAA-MM-DD (padrão: hoje)")
    r.add_argument("--dias", type=int, default=30, help="se --de não for dado: últimos N dias")
    r.add_argument("--termos", default="", help="termos separados por vírgula (opcional)")
    r.add_argument("--secao", help="id de uma seção do config.yaml (opcional)")
    r.add_argument("--email", action="store_true")

    sub.add_parser("feeds", help="testa os feeds")
    sub.add_parser("demo", help="jornal de teste com dados fictícios")

    args = p.parse_args(argv)
    try:
        cfg = config.carregar(args.config)
    except config.ErroConfig as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2
    return {"diario": cmd_diario, "periodo": cmd_periodo, "feeds": cmd_feeds, "demo": cmd_demo}[args.cmd](args, cfg)


if __name__ == "__main__":
    sys.exit(main())
