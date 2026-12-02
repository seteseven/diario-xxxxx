"""Testes rápidos, sem internet:  python tests/test_basico.py"""
import datetime as dt
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from agregador import armazenamento, config, coletor, demo, montar, periodo  # noqa: E402
from agregador.config import compilar  # noqa: E402
from agregador.texto import compilar_termos, limpar_html, norm, normalizar_url  # noqa: E402

cfg = config.carregar()
rx = compilar(cfg)


def test_config_valida():
    assert len(cfg["fontes"]) > 80
    assert {"nacional", "rio", "estados", "internacional", "regioes", "ambiente", "ciencia"} <= set(cfg["secoes"])


def test_termos():
    r = compilar_termos(["cientist*", "cop30", "camara dos deputados"])
    assert r.search(norm("Cientistas descobrem..."))
    assert r.search(norm("Câmara dos Deputados vota"))
    assert not r.search(norm("hipercientista"))  # só casa início de palavra
    assert r.search(norm("a COP30 começa"))


def test_limpeza():
    assert limpar_html("<p>Olá&nbsp;<b>mundo</b></p><script>x()</script>") == "Olá mundo"
    assert "utm_" not in normalizar_url("https://a.com/x/?utm_source=z&id=3")


def test_atribuicao_secoes():
    f = {"nome": "X", "secoes": [], "filtrar": ["nacional", "rio", "ambiente", "regioes"], "estado": None}
    s, reg = coletor.atribuir_secoes(cfg, rx, f, "Alerj aprova projeto no Rio de Janeiro", "A Assembleia vota o orçamento")
    assert "rio" in s, s  # cita o Rio E tem termo político (alerj/assembleia)
    s, _ = coletor.atribuir_secoes(cfg, rx, f, "Show no Rio de Janeiro lota o Maracanã", "")
    assert "rio" not in s, s  # cita o Rio, mas não é política
    s, reg = coletor.atribuir_secoes(cfg, rx, f, "Eleições na Argentina e o Senado", "")
    assert "regioes" in s and reg == "latam", (s, reg)
    s, reg = coletor.atribuir_secoes(cfg, rx, f, "Desmatamento na Amazônia cai", "")
    assert "ambiente" in s
    s, reg = coletor.atribuir_secoes(cfg, rx, f, "Time vence o campeonato", "")
    assert s == []


def test_edicao_e_periodo():
    agora = dt.datetime.now(dt.timezone.utc)
    arts = demo.gerar(agora)
    with tempfile.TemporaryDirectory() as tmp:
        armazenamento.salvar(arts, tmp, cfg["jornal"]["fuso"])
        # salvar duas vezes não duplica
        assert armazenamento.salvar(arts, tmp, cfg["jornal"]["fuso"]) == 0
        janela = armazenamento.carregar_janela(tmp, agora, 36, cfg["jornal"]["fuso"])
        ed = montar.montar_edicao(cfg, janela, {}, agora)
        assert ed["manchetes"] and all(b["id"] for b in ed["blocos"])
        top = ed["manchetes"][0]
        assert top["n_fontes"] >= 3
        rel = periodo.relatorio(cfg, tmp, agora.date() - dt.timedelta(days=13), agora.date())
        assert rel["n_materias"] > 50 and rel["historias"]
        assert rel["historias"][0]["n_dias"] >= 5  # a COP30 dura vários dias
        rel2 = periodo.relatorio(cfg, tmp, agora.date() - dt.timedelta(days=13), agora.date(), ["cop30"])
        assert 0 < rel2["n_materias"] < rel["n_materias"]
        vazio = periodo.relatorio(cfg, tmp, dt.date(2020, 1, 1), dt.date(2020, 1, 5))
        assert vazio["n_materias"] == 0


if __name__ == "__main__":
    for nome, fn in list(globals().items()):
        if nome.startswith("test_"):
            fn()
            print("ok  ", nome)
    print("Tudo certo.")
