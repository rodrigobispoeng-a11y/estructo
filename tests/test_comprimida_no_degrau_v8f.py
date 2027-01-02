"""V.8f (01/01/2027, D-4554): com degrau no fundo da viga sobre o apoio, as barras de baixo ainda somam a As′ do negativo nas duas
faces dele.

Conta à mão (NBR 6118:2023, 9.3.2.1, 9.4.2.4 e 9.4.2.5; C25, CA-50, ø12,5, boa aderência): fbd = 2,25·0,7·0,3·25^(2/3)/1,4 = 2,885 MPa;
ℓb = (1,25/4)·434,78/2,885 = 47,1 cm. Apoio de 20 cm (4,90 a 5,10), cobrimento de 2,5 cm, viga funda à esquerda: a barra dela para em
5,075, a 17,5 cm da face esquerda, e o gancho não conta na compressão (9.4.2.1). Com 3 ø12,5 de cada lado (3,68 cm²) e As′ = 2,98 cm²:
    a funda ancora 3,68·17,5/47,1 = 1,37 cm² na face esquerda; faltam 2,98 − 1,37 = 1,61 cm² da rasa;
    a rasa passa 47,1·1,61/3,68 = 20,6 cm da face esquerda: começa em 4,90 − 0,206 = 4,694 m.
Antes ela passava 47,1·2,98/3,68 = 38,1 cm da face DIREITA (4,719 m): 18,1 cm da esquerda, 1,41 cm²; soma 2,78 < 2,98.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.vigas import armacao as am

from test_barra_de_baixo_no_degrau_d2705 import _barra, _com_degrau
from test_vigas_v6_armacao import A1, _lb, _viga

INI, FIM = -0.075, 10.075
COMP = 2.98
LB = (1.25 / 4) * (500 / 1.15) / (2.25 * 0.7 * 0.3 * 25 ** (2 / 3) / 1.4) / 100       # m


def _lb_m(_phi: float) -> float:
    return LB


def _espelhar(b):
    return replace(b, s0=round(10.0 - b.s1, 4), s1=round(10.0 - b.s0, 4), gancho_e=b.gancho_d, gancho_d=b.gancho_e)


def _par_de_barras():
    funda = replace(_barra(3, INI, 5.075), gancho_e=15.0, gancho_d=15.0)
    rasa = replace(_barra(3, 4.719, FIM), gancho_d=15.0)
    return funda, rasa


def _ancorada(b, x: float) -> float:
    """cm² à mão: a fração reta até a ponta mais próxima."""
    return b.qtd * A1 * min(1.0, max(0.0, min(x - b.s0, b.s1 - x)) / LB)


def test_lb_da_conta_a_mao():
    assert LB == pytest.approx(0.471, abs=5e-4)
    assert LB == pytest.approx(_lb(12.5, True) / 100, rel=1e-3)


@pytest.mark.parametrize("espelho", [False, True])
def test_a_barra_rasa_completa_a_comprimida(espelho):
    funda, rasa = _par_de_barras()
    barras = [_espelhar(b) if espelho else b for b in (funda, rasa)]
    face = 5.10 if espelho else 4.90
    assert sum(_ancorada(b, face) for b in barras) < COMP - 0.15                 # o defeito
    [(antes, depois)] = am.cobrir_comprimida(barras, _com_degrau(espelho), INI, FIM, (4.90, 5.10), COMP, _lb_m)
    assert barras[0] == (_espelhar(funda) if espelho else funda)                  # a funda não passa da face oposta
    alem = LB * (COMP - 3 * A1 * 0.175 / LB) / (3 * A1)
    passou = (depois.s1 - face) if espelho else (face - depois.s0)
    assert alem == pytest.approx(0.206, abs=1e-3)
    assert alem - 1e-6 <= passou < alem + 0.01 + 1e-6                             # de 1 em 1 cm
    for x in (4.90, 5.10):
        assert sum(_ancorada(b, x) for b in barras) >= COMP
    # já coberta: nada muda
    assert am.cobrir_comprimida(barras, _com_degrau(espelho), INI, FIM, (4.90, 5.10), COMP, _lb_m) == []


def test_sem_como_cobrir_as_barras_ficam_como_estavam():
    barras = list(_par_de_barras())
    antes = list(barras)
    # as três da rasa inteiras e a funda somam no máximo 3,68 + 1,37 = 5,05 cm²
    assert am.cobrir_comprimida(barras, _com_degrau(False), INI, FIM, (4.90, 5.10), 5.2, _lb_m) == []
    assert barras == antes


def test_ponta_da_barra_nao_sai_do_concreto_nem_passa_de_12_m():
    # a funda (60 cm) à esquerda do P2: a barra dela não entra no vão de 50 cm; a rasa segue até o outro extremo
    viga = _com_degrau(False)
    funda, rasa = _barra(2, INI, 5.0), _barra(2, 5.0, FIM)
    assert am._ate_onde_segue(funda, viga, INI, FIM, True) == pytest.approx(5.075)
    assert am._ate_onde_segue(rasa, viga, INI, FIM, False) == pytest.approx(INI)
    longa = _viga([0.0, 10.0, 20.0])                                              # sem degrau: os 12 m da barra
    b = _barra(2, INI, 10.0)
    fim = am._ate_onde_segue(b, longa, INI, 20.075, True)
    assert replace(b, s1=fim).comprimento <= am.COMPRIMENTO_MAXIMO_CM
    assert fim == pytest.approx(12.0 + INI, abs=0.011)


def _da_viga(pontos, b, alturas, q, largura=0.20):
    """(linhas em falta, armação) da viga contínua sobre pilares de 20 cm, os internos com `largura`, pelo caminho do programa. Ponto negativo: ponta de balanço."""
    from test_grelha_pavimento import _pilar

    from estructo.aplicacoes import conferencia_viga as cv
    from estructo.aplicacoes import vigas_do_modelo as vm
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    ed = Edificio("x", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    fund, ter = ed.pavimentos
    apoiados = [x for x in pontos if x >= 0.0]
    for i, x in enumerate(apoiados, 1):
        _pilar(ed, f"P{i}", x, 0.0, fund, fund, b=largura if 1 < i < len(apoiados) else 0.20)
    v = el.Viga("V1", b=b, h=max(alturas), pontos=[(x, 0.0) for x in pontos],
                secoes_trecho=[{"trecho": i, "b": b, "h": h} for i, h in enumerate(alturas)])
    v.cargas.append(el.CargaAplicada(valor=q, descricao="p"))
    ter.vigas.append(v)
    armacoes = []
    original = am.armar_viga
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(am, "armar_viga", lambda *a, **k: armacoes.append(original(*a, **k)) or armacoes[-1])
        [doc] = vm.documentos(Projeto(edificios=[ed]), ed, pavimentos=[ter.id], servico=False)[0]
    return [x for x in cv.conferir(doc, doc.aplicacao["exigido"]) if x.atende is False], armacoes


@pytest.mark.parametrize("pontos, b, alturas, q", [
    ((0.0, 7.5, 11.5), 0.3, (0.4, 0.8), 40.0),                       # faltava 16,62 < 17,32
    ((0.0, 5.0, 10.0, 15.0), 0.12, (0.4, 0.6, 0.6), 40.0),           # 8,70 < 9,40
    ((-1.5, 0.0, 2.0), 0.15, (0.8, 0.4), 60.0),                      # raiz do balanço mais alta
    ((-1.5, 0.0, 7.5, 9.5), 0.15, (0.3, 0.6, 0.8), 40.0),            # 1,57 < 13,38: os ø12,5 não cabiam, e ficavam 2 ø10
])
def test_viga_com_degrau_sai_com_a_comprimida_pedida(pontos, b, alturas, q):
    faltas, _arm = _da_viga(pontos, b, alturas, q)
    assert [f.descricao for f in faltas if "comprimida" in f.descricao] == []


@pytest.mark.parametrize("pontos, alturas, q, largura", [
    ((0.0, 7.5, 11.5), (0.5, 0.4), 25.0, 0.50),                      # faltava 5,53 < 7,25
    ((0.0, 7.5, 11.5), (0.5, 0.4), 25.0, 0.60),                      # 6,71 < 7,77
    ((0.0, 4.0, 11.5), (0.4, 0.5), 25.0, 0.60),                      # espelhada
    ((0.0, 6.0, 10.0), (0.5, 0.4), 35.0, 0.40),                      # 4,36 < 4,49
])
def test_apoio_largo_com_degrau(pontos, alturas, q, largura):
    """A ponta da barra mais rasa fica dentro do apoio, sem chegar à face da viga mais alta: também é esticada."""
    faltas, armacoes = _da_viga(pontos, 0.2, alturas, q, largura)
    assert faltas == []
    assert armacoes[-1].sem_comprimida == ()
    assert any("As′ embaixo em P2" in c[0] for c in armacoes[-1].comprimentos)          # o caso tem mesmo armadura dupla


def test_ponta_dentro_do_apoio_largo():
    """Apoio de 60 cm (4,70 a 5,30), funda à esquerda até 5,275: na face esquerda ela tem 57,5 cm > ℓb e conta inteira, 3,68 cm². Com
    As′ = 4,50 cm², a rasa, 4 ø12,5 (4,91) que começam dentro do apoio (4,90), tem de passar 47,1·(4,50 − 3,68)/4,91 = 7,8 cm dessa face."""
    funda = replace(_barra(3, INI, 5.275), gancho_e=15.0, gancho_d=15.0)
    barras = [funda, replace(_barra(4, 4.90, FIM), gancho_d=15.0)]
    assert _ancorada(barras[1], 4.70) == 0.0
    assert am.cobrir_comprimida(barras, _com_degrau(False, t=0.60), INI, FIM, (4.70, 5.30), 4.50, _lb_m)
    alem = LB * (4.50 - 3 * A1) / (4 * A1)
    assert barras[0] == funda
    assert alem - 1e-6 <= 4.70 - barras[1].s0 < alem + 0.01 + 1e-6


def test_entre_armacoes_a_que_cobre_a_comprimida_vence_a_mais_leve():
    leve = am.ArmacaoViga("V1", [_barra(2, 0.0, 5.0)], [], [], [], [], "50A", "60A", sem_comprimida=("P2",))
    completa = am.ArmacaoViga("V1", [_barra(3, 0.0, 5.0)], [], [], [], [], "50A", "60A")
    for a in (leve, completa):
        a.numerar()
    assert am.massa_kg(leve) < am.massa_kg(completa)
    assert min(leve, completa, key=am._mais_leve) is completa
