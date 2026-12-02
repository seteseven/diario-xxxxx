"""Dados sintéticos para testar o programa sem internet (python -m agregador demo)."""
from __future__ import annotations

import datetime as dt
import random

# (seções, regiao, idioma, ativo_de_dia, ativo_ate_dia, [títulos por veículo], resumo)
# dia 0 = hoje; negativo = no passado
EVENTOS = [
    (["nacional"], None, "pt", -9, 0,
     ["Congresso aprova texto-base da reforma do orçamento federal",
      "Câmara dos Deputados aprova reforma do orçamento em votação apertada",
      "Plenário da Câmara aprova texto-base do orçamento; oposição critica"],
     "O plenário da Câmara dos Deputados aprovou o texto-base da reforma do orçamento federal. A votação terminou com margem estreita e o Senado analisa o tema na próxima semana."),
    (["nacional"], None, "pt", -4, 0,
     ["STF julga ação sobre emendas parlamentares e marca nova sessão",
      "Supremo retoma julgamento sobre emendas parlamentares nesta semana"],
     "O Supremo Tribunal Federal retomou o julgamento sobre a transparência das emendas parlamentares. O ministro relator votou por ampliar a fiscalização dos repasses."),
    (["nacional"], None, "pt", -2, 0,
     ["Planalto articula votação de projeto sobre isenção do imposto de renda",
      "Governo federal tenta destravar projeto do imposto de renda no Congresso"],
     "O governo federal busca apoio de partidos aliados para votar o projeto de isenção do imposto de renda. Líderes da base se reuniram no Planalto."),
    (["rio"], None, "pt", -3, 0,
     ["Alerj aprova projeto sobre segurança pública no Rio de Janeiro",
      "Assembleia Legislativa do Rio aprova texto sobre policiamento"],
     "A Assembleia Legislativa do Rio de Janeiro aprovou em dois turnos o projeto que reformula o policiamento. O governador deve sancionar a lei."),
    (["internacional"], None, "pt", -6, 0,
     ["ONU aprova resolução sobre cessar-fogo em Gaza",
      "Conselho da ONU vota resolução de cessar-fogo em Gaza",
      "Resolução da ONU pede cessar-fogo imediato em Gaza"],
     "O Conselho de Segurança da ONU votou uma resolução que pede cessar-fogo imediato em Gaza. Países europeus apoiaram o texto e os Estados Unidos se abstiveram."),
    (["internacional"], None, "en", -5, 0,
     ["UN Security Council votes on Gaza ceasefire resolution",
      "Security Council passes ceasefire resolution on Gaza as US abstains",
      "Gaza ceasefire resolution adopted at United Nations"],
     "The United Nations Security Council voted on a resolution calling for an immediate ceasefire in Gaza. The United States abstained during the vote."),
    (["internacional", "regioes"], "asia", "en", -3, 0,
     ["India and China hold border talks after months of tension",
      "New border talks between India and China begin in Beijing"],
     "Officials from India and China met in Beijing for new border talks. Both sides described the meeting as constructive."),
    (["regioes"], "africa", "en", -7, 0,
     ["Nigeria central bank holds interest rate as inflation eases",
      "Nigeria keeps interest rate unchanged amid slowing inflation"],
     "Nigeria's central bank held its benchmark interest rate. Inflation has slowed for three consecutive months, analysts said."),
    (["regioes"], "africa", "en", -2, 0,
     ["South Africa coalition government faces budget dispute",
      "Budget dispute strains South Africa coalition"],
     "South Africa's coalition government is split over next year's budget. Parties are negotiating tax proposals."),
    (["regioes"], "latam", "es", -4, 0,
     ["Argentina anuncia nuevo paquete de medidas económicas",
      "Gobierno argentino presenta nuevo paquete económico",
      "Argentina: el Gobierno lanza medidas económicas y anuncia ajuste"],
     "El Gobierno argentino anunció un nuevo paquete de medidas económicas. Los sindicatos convocaron una protesta para la próxima semana."),
    (["regioes"], "latam", "es", -1, 0,
     ["México y Estados Unidos negocian acuerdo migratorio",
      "Negociación migratoria entre México y Estados Unidos avanza"],
     "México y Estados Unidos retomaron la negociación de un acuerdo migratorio. Se espera una declaración conjunta."),
    (["ambiente"], None, "pt", -10, 0,
     ["COP30: países chegam a acordo preliminar sobre financiamento climático",
      "Negociadores da COP30 fecham texto preliminar de financiamento do clima",
      "Conferência do clima COP30 avança em financiamento climático"],
     "Negociadores da conferência do clima COP30 fecharam um texto preliminar sobre financiamento climático. Países em desenvolvimento pedem mais recursos."),
    (["ambiente"], None, "pt", -3, 0,
     ["Desmatamento na Amazônia cai pelo terceiro mês seguido, aponta Inpe",
      "Dados do Inpe mostram nova queda no desmatamento da Amazônia"],
     "O desmatamento na Amazônia caiu pelo terceiro mês seguido, segundo o Inpe. Pesquisadores alertam que a seca ainda eleva o risco de queimadas."),
    (["ciencia"], None, "pt", -2, 0,
     ["Cientistas brasileiros sequenciam genoma de espécie rara da Mata Atlântica",
      "Pesquisadores sequenciam genoma de espécie ameaçada da Mata Atlântica"],
     "Cientistas brasileiros sequenciaram o genoma de uma espécie rara da Mata Atlântica. O estudo foi publicado em revista científica internacional."),
    (["ciencia"], None, "en", -1, 0,
     ["Astronomers detect unusual signal with new space telescope",
      "New telescope detects unusual signal from distant galaxy"],
     "Astronomers detected an unusual signal using a new space telescope. Researchers said further observations are needed."),
]

ESTADOS = [("BA", "Bahia", "governador da Bahia anuncia obras e Assembleia Legislativa vota orçamento estadual"),
           ("PE", "Pernambuco", "Assembleia Legislativa de Pernambuco debate projeto do governador sobre transporte"),
           ("RS", "Rio Grande do Sul", "Governador do Rio Grande do Sul sanciona lei de apoio à reconstrução")]

FONTES = {
    "pt": [("Agência Brasil", 1.0, "pública"), ("Folha de S.Paulo", 1.2, None), ("G1", 1.2, None),
           ("CartaCapital", 1.0, None), ("Brasil de Fato", 1.0, None), ("BBC News Brasil", 1.2, "pública"),
           ("Nexo", 1.0, None)],
    "en": [("The Guardian", 1.2, None), ("The New York Times", 1.2, None), ("BBC News", 1.2, "pública"),
           ("Al Jazeera", 1.0, "estatal (Catar)"), ("The Hindu", 1.0, None), ("Daily Maverick", 1.0, None),
           ("Dawn", 1.0, None)],
    "es": [("Página/12", 1.0, None), ("La Jornada", 1.0, None), ("El País América", 1.2, None)],
}


def gerar(agora: dt.datetime, dias: int = 14, semente: int = 7) -> list[dict]:
    """Matérias sintéticas dos últimos `dias` dias, no formato do coletor."""
    from .texto import id_artigo
    rnd = random.Random(semente)
    artigos = []
    for dia in range(-dias + 1, 1):
        for secoes, regiao, idioma, ini, fim, titulos, resumo in EVENTOS:
            if not (ini <= dia <= fim):
                continue
            fontes = rnd.sample(FONTES[idioma], k=min(len(FONTES[idioma]), rnd.randint(2, 5)))
            for pos, (nome, peso, selo) in enumerate(fontes):
                titulo = titulos[pos % len(titulos)]
                t = agora + dt.timedelta(days=dia, hours=-rnd.randint(1, 9))
                link = f"https://exemplo.{nome.lower().replace(' ', '').replace('/', '')}.test/{abs(hash((titulo, dia))) % 10**7}"
                artigos.append({
                    "id": id_artigo(link + str(pos)), "titulo": titulo, "link": link, "fonte": nome, "selo": selo,
                    "resumo": resumo, "publicado": t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "coletado": agora.strftime("%Y-%m-%dT%H:%M:%SZ"), "idioma": idioma,
                    "secoes": secoes, "estado": None, "regiao": regiao, "pos": rnd.randint(0, 12), "peso": peso,
                })
        if dia == 0:
            for uf, nome_uf, titulo in ESTADOS:
                link = f"https://g1.exemplo.test/{uf.lower()}/{dia}"
                artigos.append({
                    "id": id_artigo(link), "titulo": titulo[0].upper() + titulo[1:], "link": link,
                    "fonte": f"G1 {nome_uf}", "selo": None,
                    "resumo": titulo[0].upper() + titulo[1:] + ". A proposta segue para análise nas comissões.",
                    "publicado": (agora - dt.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "coletado": agora.strftime("%Y-%m-%dT%H:%M:%SZ"), "idioma": "pt",
                    "secoes": ["estados"], "estado": uf, "regiao": None, "pos": 2, "peso": 1.0,
                })
    return artigos
