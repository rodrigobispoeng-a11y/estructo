"""A2 do CT-D4, carga e giro no nó do P2 (06/12/2026): faixa de laje junto da viga (D-1085), mola do pilar que muda de
seção acima da planta (D-1086) e nervura até a face com a faixa de borda medida da face da viga (D-1087).

Medido no .GRE do TQS V26.8.42 (EST-CT-D4-P2, Pisos 1, 2 e 3 e Tipo; números só no pacote privado A2-P2):
- toda barra de laje maciça tem b = 12·I/h³ = 0,35 (o espaçamento da malha), também a linha x = 4,90, a 0,025 da face
  da V6, e a linha y = 0,35, a 0,275 da face da V1; a mola G11 da laje no P2 sai com esse b:
  KTZ = E·0,35·0,18/3/4 = 14091 tf/m; a carga não segue a largura (aqui a carga continua pela tributária);
- no Piso 3 (P2 30 × 30 com 25 × 25 acima), as molas G7 da V1 e da V6 e a G11 da laje têm Σ = 2/L e a seção de
  baixo, iguais às do Tipo (seção constante);
- no Piso 2 (nervurada) a barra da linha x = 4,90 da face do P2 até a faixa de borda é a T da nervura (seção 5), e a
  faixa de borda vai da face da V1 (y = 0,075) ao primeiro vazio.
As três regras do TQS ficam em critérios com padrão 0 (o Estructo continua com a faixa tributária, a D-473 e o maciço
na faixa de borda) até o Eng. Rodrigo decidir; a face da faixa de borda achada num pilar é erro e sai sempre.

Contas à mão nos testes: Ecs da C30 granito, (0,8 + 0,2·30/80)·5600·√30 MPa (NBR 6118:2023, 8.2.8), só nos
coeficientes por E (as molas do contrato são guardadas divididas por E).
"""
import math

import pytest

from estructo.analitico import grelha
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from test_grelha_pavimento import _caso, _gerar, _pilar
from test_mola_g7_s2b2b4 import ECS, _molas, _vinculo
from tools.edificio_teste_tqs import projeto_teste

pytestmark = pytest.mark.usefixtures("celulas_antes_d2414_modulo")   # D-2414: oráculos sem as células sem fôrma

E_SPACO = 0.35


def _coef(v):
    return {(a, b): k for a, b, k in v.mola_regra.coeficientes}


def _secao(s, b):
    return next(x for x in s.secoes if x.id == b.secao_id)


def _barra_laje(s, xa, ya, xb, yb):
    for b in s.barras:
        if b.tipo != "grelha_laje":
            continue
        ni, nj = s.no(b.no_i), s.no(b.no_j)
        pts = {(round(ni.x, 4), round(ni.y, 4)), (round(nj.x, 4), round(nj.y, 4))}
        if pts == {(round(xa, 4), round(ya, 4)), (round(xb, 4), round(yb, 4))}:
            return b
    raise AssertionError(f"barra ({xa}; {ya})–({xb}; {yb}) não achada")


# --- D-1085: faixa junto da viga, laje simples ----------------------------------------------------------------------
def _laje_com_vigas(ligado):
    proj, ed, cob, _laje = _caso(espacamento=E_SPACO)
    proj.criterios.append(Criterio("grelha_largura_faixa_malha", 1.0 if ligado else 0.0, "edifício", ed.id))
    return _gerar(proj, ed, cob)


@pytest.mark.parametrize("ligado", [True, False])
def test_linha_junto_da_viga_rigidez_com_meio_espacamento_do_lado_da_viga(ligado):
    """Laje 4,0 × 2,5 entre vigas de 0,20 (faces em x = 0,10 e y = 0,10), malha de 0,35 a partir de 0: a linha
    y = 0,35 fica a 0,25 da face da V1 e a 0,35 da paralela y = 0,70.
    - Carga (tributária, os dois critérios): 0,25 (até a face) + 0,35/2 = 0,425.
    - Rigidez com o critério ligado: o lado da V1 dá meio espaçamento, 0,175, + 0,175 = 0,35 (I = 0,35·0,12³/12);
      com o critério 0, a própria tributária, 0,425."""
    s = _laje_com_vigas(ligado)
    b = _barra_laje(s, 1.05, 0.35, 1.40, 0.35)
    assert b.largura_tributaria == pytest.approx(0.25 + 0.175)
    largura = 0.35 if ligado else 0.425
    sec = _secao(s, b)
    assert dict(sec.dimensoes)["b"] == pytest.approx(largura)
    assert sec.iy == pytest.approx(largura * 0.12 ** 3 / 12, rel=1e-9)


@pytest.mark.usefixtures("carga_laje_tributaria_antes_d2324")     # D-2324: com a regra do TQS a carga segue a malha
def test_carga_da_laje_nao_muda_com_a_largura_da_rigidez():
    """A faixa da rigidez não mexe na carga: a soma das cargas das barras de laje é a mesma nos dois critérios."""
    totais = []
    for ligado in (True, False):
        proj, ed, cob, _laje = _caso(espacamento=E_SPACO)
        proj.criterios.append(Criterio("grelha_largura_faixa_malha", 1.0 if ligado else 0.0, "edifício", ed.id))
        s = grelha.carregada(proj, ed, cob.id, 1, 0)
        barras = {b.id: b for b in s.barras}
        totais.append(sorted((c.caso, round(c.q[2] * math.dist(*[(s.no(n).x, s.no(n).y) for n in
                                                                   (barras[c.barra_id].no_i, barras[c.barra_id].no_j)]), 9))
                             for c in s.cargas if barras[c.barra_id].tipo == "grelha_laje"))
    assert totais[0] == totais[1]


# --- D-1085 e D-1086 no P2 do edifício de teste (Piso 3, Tipo) -------------------------------------------------------
@pytest.fixture(scope="module")
def edificio_p2():
    proj = projeto_teste(parte2=True)
    ed = proj.edificios[0]
    for nome in ("grelha_largura_faixa_malha", "grelha_mola_secao_varia_tqs", "grelha_nervura_ate_a_face"):
        proj.criterios.append(Criterio(nome, 1.0, "edifício", ed.id))       # as três regras do TQS ligadas
    pav = {p.nome: p for p in ed.pavimentos}
    return proj, ed, pav


def _apoios_p2(s, ed):
    p2 = next(p for p in ed.pilares if p.nome == "P2")
    return [v for v in s.vinculos if v.origem[0].elemento_id == p2.id]


def test_mola_g11_da_laje_no_p2_do_piso_3_com_b_da_malha(edificio_p2):
    """Linha x = 4,90 na face do P2 (y = 0,15), b = 0,35, d = mín(0,30; 1,5·0,12) = 0,18, L = 3,0, Σ = 2/L (D-1086:
    o P2 continua acima com 25 × 25), divisores 4 e 4. No nó do meio (braço da face r = (0; −0,09)):
    kz = 0,35·0,18/3/4 = 0,00525·E (TQS: 14091 tf/m com E = 2,684E6); giro em torno da barra (RY) =
    4·(0,18·0,35³/12)·(2/3)/4; flexão (RX) = 4·(0,35·0,18³/12)·(2/3)/4, levada à face: + kz·0,09²; acoplado
    UZ–RX = kz·(−0,09)."""
    proj, ed, pav = edificio_p2
    s = grelha.gerar(proj, ed, pav["Piso 3"].id, 1)
    (laje,) = [v for v in _apoios_p2(s, ed) if v.origem[0].motivo == "apoio_laje_grelha"]
    k = _coef(laje)
    kz = 0.35 * 0.18 / 3.0 / 4.0
    assert k[("UZ", "UZ")] == pytest.approx(kz, rel=1e-9)
    assert k[("RY", "RY")] == pytest.approx(4 * (0.18 * 0.35 ** 3 / 12) * (2 / 3.0) / 4, rel=1e-9)
    assert k[("RX", "RX")] == pytest.approx(4 * (0.35 * 0.18 ** 3 / 12) * (2 / 3.0) / 4 + kz * 0.09 ** 2, rel=1e-9)
    assert abs(k[("UZ", "RX")]) == pytest.approx(kz * 0.09, rel=1e-9)


def test_molas_g7_do_p2_no_piso_3_com_dois_lances(edificio_p2):
    """D-1086: pilar 30 × 30 com 25 × 25 acima. TQS (GREFOR e .GRE): KTZ = E·a²/L, KRX = 2·E·a⁴/12/L,
    KRY = 2·E·(0,15·a³/12)/L, a = 0,30, L = 3 (por E: 0,03; 4,5E-4; 2,25E-4), os mesmos do Tipo com seção constante.
    A V1 corre em x e a V6 em y: o giro em torno da viga é o do pilar inteiro e a flexão, a da largura da viga."""
    proj, ed, pav = edificio_p2
    s = grelha.gerar(proj, ed, pav["Piso 3"].id, 1)
    vigas = [v for v in _apoios_p2(s, ed) if v.origem[0].motivo == "apoio_viga_grelha"]
    assert len(vigas) == 2
    giros = sorted(sorted((_coef(v)[("RX", "RX")], _coef(v)[("RY", "RY")])) for v in vigas)
    a, L = 0.30, 3.0
    for menor, maior in giros:
        assert maior == pytest.approx(2 * a ** 4 / 12 / L, rel=1e-9)
        assert menor == pytest.approx(2 * 0.15 * a ** 3 / 12 / L, rel=1e-9)
    assert all(_coef(v)[("UZ", "UZ")] == pytest.approx(a * a / L, rel=1e-9) for v in vigas)
    assert not any(d.codigo == "K3-MOLA-SECAO-VARIA" for d in s.diagnosticos)


def test_mola_secao_varia_com_criterio_zero_volta_a_d473():
    """Com `grelha_mola_secao_varia_tqs` = 0, a hipótese D-473 (só o lance de baixo, com aviso). Pilar 20 × 40 embaixo
    (L = 3,0) e 20 × 20 em cima (L = 2,5), V1 em X: giro em torno de X = 4·E·(0,20·0,40³/12)·Σ/4 com Σ = 1/3,0; com o
    critério 1 (regra do TQS, D-1086), a seção de baixo nos dois lances, como no G7 de seção constante (D-183, cada lance com o
    comprimento dele): Σ = 1/3,0 + 1/2,5."""
    giros = {}
    for valor in (0.0, 1.0):
        ed = Edificio("G", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Tipo", 3.0, 2.5, "Tipo"),
                                                      Pavimento("Cobertura", 5.5, 2.5, "Cobertura")])
        proj = Projeto(edificios=[ed])
        proj.criterios.append(Criterio("grelha_mola_secao_varia_tqs", valor, "edifício", ed.id))
        fund, tipo, _cob = ed.pavimentos
        for i, (x, y) in enumerate(((0.0, 0.0), (4.0, 0.0)), start=1):
            p = _pilar(ed, f"P{i}", x, y, fund, tipo)
            p.lances[0].h = 0.40
        tipo.vigas.append(el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (4.0, 0.0)]))
        s = grelha.gerar(proj, ed, tipo.id)
        assert s.erros == []
        assert any(d.codigo == "K3-MOLA-SECAO-VARIA" for d in s.diagnosticos) == (valor == 0.0)
        giros[valor] = _molas(s, _vinculo(s, 0.0, 0.0, True))[("RX", "RX")]
    assert giros[0.0] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) / 3.0 / 4, rel=1e-9)
    assert giros[1.0] == pytest.approx(4 * ECS * (0.20 * 0.40 ** 3 / 12) * (1 / 3.0 + 1 / 2.5) / 4, rel=1e-9)


# --- D-1087: nervura até a face, faixa de borda da face da viga (Piso 2) ---------------------------------------------
@pytest.mark.usefixtures("faixa_nervurada_na_base_antes_d2333")
def test_piso2_nervura_ate_a_face_do_p2_e_faixa_de_borda_da_face_da_v1(edificio_p2):
    """Fôrma de teste 60 × 60 (base 0,48 embaixo), nervuras em y = 0,20 + 0,60k: primeiro vazio de y = 0,26; face da V1
    (15 cm, eixo y = 0) em 0,075. Faixa de borda: w = 0,26 − 0,075 = 0,185, uma linha em 0,075 + 0,185/2 = 0,1675,
    retângulo 0,185 × 0,30. A amostra pelo meio dos vazios em x = 10 cruza o P3 (face em y = 0,15), que não é a face
    da faixa. A barra da linha x = 4,90 da face do P2 (y = 0,15) à faixa é a T da nervura, não o retângulo maciço."""
    proj, ed, pav = edificio_p2
    s = grelha.gerar(proj, ed, pav["Piso 2"].id, 1)
    face = _barra_laje(s, 4.90, 0.15, 4.90, 0.1675)
    assert _secao(s, face).forma == "T_nervura"
    faixa = _barra_laje(s, 4.30, 0.1675, 4.90, 0.1675)
    sec = _secao(s, faixa)
    assert sec.forma == "Retangular" and dict(sec.dimensoes)["b"] == pytest.approx(0.185)


@pytest.mark.usefixtures("faixa_nervurada_na_base_antes_d2333")
def test_faixa_de_borda_nao_toma_a_face_do_pilar_com_o_criterio_desligado():
    """Com `grelha_nervura_ate_a_face` 0 (padrão até a D-2240): a faixa de borda do Piso 2 também sai da face da V1
    (linha em 0,1675, b 0,185); a barra da face do P2 até ela fica maciça."""
    proj = projeto_teste(parte2=True)
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("grelha_nervura_ate_a_face", 0.0, "edifício", ed.id))
    s = grelha.gerar(proj, ed, next(p for p in ed.pavimentos if p.nome == "Piso 2").id, 1)
    sec = _secao(s, _barra_laje(s, 4.30, 0.1675, 4.90, 0.1675))
    assert sec.forma == "Retangular" and dict(sec.dimensoes)["b"] == pytest.approx(0.185)
    assert _secao(s, _barra_laje(s, 4.90, 0.15, 4.90, 0.1675)).forma == "Retangular"
