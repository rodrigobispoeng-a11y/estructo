"""D-276 (decisão do Eng. Rodrigo, 14/11/2026): "Nasce em" do pilar com "Vinculado no solo" (padrão, sem exigir fundação
lançada) e "Pilar, sapata, bloco, tubulão ou cortina" (apoio reconhecido sozinho embaixo; sem ele, C-05).

Caso à mão: Fundação na cota 0 e Tipo na cota 3,00; pilar P1 20 × 20 (centro na inserção) nascendo na Fundação.
- Muro M1 na Fundação pela linha (0; 0)–(10; 0), tipologia L-INT, aterro à esquerda, ponta a = 0,30, t_topo = 0,20: a
  linha é a face livre do fuste (x = a, deslocamento 0) e a face do aterro fica a 0,20 à esquerda (+y), então o topo
  do fuste ocupa y ∈ [0; 0,20] para x ∈ [0; 10]. P1 em (5; 0,10): sobre o muro. Em (5; 1,00): fora.
- Pilar P2 no Tipo, em (5; 1,00), sobre o P1 da Fundação em (5; 1,00) 20 × 20: reconhecido (pilar abaixo).
"""
import json

import pytest

from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import consistencia_planta as cp
from estructo.modelo import elementos as el
from estructo.modelo.muros import Muro

SOLO, VIGA, LAJE, ABAIXO = el.APOIOS_PILAR


def _caso(x=5.0, y=0.10, nasce_em=ABAIXO):
    ed = Edificio("D276", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                     Pavimento("Tipo", 3.0, 3.0, "Tipo"),
                                                     Pavimento("Cobertura", 6.0, 3.0, "Tipo")])
    fund, tipo, cob = ed.pavimentos
    p = el.Pilar("P1", id="P1", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=tipo.id, nasce_em=nasce_em)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p)
    return ed, fund, tipo, cob


def test_opcoes_e_padrao():
    assert el.APOIOS_PILAR == ("Vinculado no solo", "Viga", "Laje", "Pilar, sapata, bloco, tubulão ou cortina")
    assert el.Pilar().nasce_em == "Vinculado no solo"


def test_vinculado_no_solo_sem_fundacao_nao_acusa():
    ed, fund, *_r = _caso(nasce_em=SOLO)
    assert cp.pilares_sem_apoio(ed, fund) == []


def test_sobre_fundacao_sem_nada_embaixo_acusa():
    ed, fund, *_r = _caso(y=1.0)
    assert cp.pilares_sem_apoio(ed, fund) == ["P1"]


def test_cortina_reconhecida():
    ed, fund, *_r = _caso()
    fund.muros.append(Muro("M1", pontos=[(0.0, 0.0), (10.0, 0.0)], lado_aterro="Esquerdo", tipologia="L-INT",
                           ponta=0.30, espessura_topo=0.20))
    assert cp.pilares_sem_apoio(ed, fund) == []
    ed.pilares[0].y = 1.0                                       # fora do topo do fuste
    assert cp.pilares_sem_apoio(ed, fund) == ["P1"]


def test_pilar_sobre_pilar_reconhecido():
    ed, fund, tipo, cob = _caso(y=1.0, nasce_em=SOLO)
    p2 = el.Pilar("P2", id="P2", x=5.0, y=1.0, nasce_pavimento_id=tipo.id, morre_pavimento_id=cob.id, nasce_em=ABAIXO)
    el.sincronizar_lances(ed, p2)
    for lc in p2.lances:
        lc.b, lc.h = 0.20, 0.20
    ed.pilares.append(p2)
    assert cp.pilares_sem_apoio(ed, tipo) == []
    p2.x = 8.0                                                  # sem pilar embaixo
    assert cp.pilares_sem_apoio(ed, tipo) == ["P2"]


@pytest.mark.parametrize("antigo, novo", [("Fundação ou solo", SOLO),
                                          ("Pilar, bloco, sapata ou tubulão", ABAIXO), ("Viga", VIGA)])
def test_arquivo_antigo_abre_com_os_nomes_novos(tmp_path, antigo, novo):
    ed, *_r = _caso()
    caminho = provisorio.salvar(Projeto(edificios=[ed]), tmp_path / "p.json")
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    dados["projeto"]["edificios"][0]["pilares"][0]["nasce_em"] = antigo
    caminho.write_text(json.dumps(dados), encoding="utf-8")
    assert provisorio.abrir(caminho).edificios[0].pilares[0].nasce_em == novo


def test_solo_em_planta_intermediaria_so_com_altura_da_fundacao():
    """D-523 (decisão do Eng. Rodrigo, 23/11/2026): pilar «Vinculado no solo» que nasce no Tipo (planta intermediária,
    como os de sapata no subsolo do TQS) acusa C-05 sem altura da fundação e passa com ela (HFUN 0,40 m)."""
    ed, fund, tipo, cob = _caso(nasce_em=SOLO)
    p = ed.pilares[0]
    p.nasce_pavimento_id, p.morre_pavimento_id = tipo.id, cob.id
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.20
    assert cp.pilares_sem_apoio(ed, tipo) == ["P1"]
    p.altura_fundacao = 0.40
    assert cp.pilares_sem_apoio(ed, tipo) == []
