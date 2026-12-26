"""VI.11j7: a viga junto do pilar no Modelo VI, em casos montados à mão com o arranjo lido no TQS (dados só na pasta privada).

- D-4087 (FOR0001.POR/.RSX e FOR0007MSE.GRE da OBRA-15): só o vão em que o pilar nasce fica no pórtico; os outros vãos da
  mesma viga ficam no superelemento. No pilar entre os dois cada lado chega pela sua P1, sem continuidade direta.
- D-4088 (OBRA-15, V907 no P44): recebe o pilar também a viga com o centro dele 1 cm além da largura dela.
- D-4089 (FOR0001SE.POR da OBRA-15, V907 no P23, e da OBRA-9, V211 no P12): a viga que liga no cruzamento com outra segue
  contínua no nó do superelemento, com a P1 em dobro (giro do pilar 0,22 mrad no TQS, 0,23 em dobro).
Caso: VT 30 × 100 em y = 0, de x = 0 a 12, sobre pilares 30 × 30 em x = 0, 6 e 12, com o PN nascendo nela em x = 3."""
import math

import pytest

from estructo import criterios as cr
from estructo.analitico import grelha, modelo_vi, portico
from estructo.analitico import pilares_nascendo as pn
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _pilar

CHAVE = "portico_vi_transicao_por_vao"


def _vi(por_vao=None, y_p2=0.0, nasce_x=(3.0,), x_v7=None, extensao=None):
    """(modelo VI, planta da transição, viga VT). `y_p2`: afastamento do P2; `x_v7`: viga que cruza a VT em x_v7."""
    ed = Edificio("Transição", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Transição", 3.0, 3.0, "Tipo"),
                                                          Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural = "VI"
    proj = Projeto(edificios=[ed])
    fund, tra, cob = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, y_p2), ("P3", 12.0, 0.0), ("P4", 0.0, 6.0), ("P5", x_v7 or 6.0, 6.0), ("P6", 12.0, 6.0)):
        _pilar(ed, nome, x, y, fund, fund, b=0.30, h=0.14 if nome == "P2" and y_p2 else 0.30)
    for k, x in enumerate(nasce_x):
        _pilar(ed, f"PN{k}", x, 0.0, tra, tra, nasce_em="Viga")
    for pav, h_t in ((tra, 1.00), (cob, 0.50)):
        vigas = [("VT", [(0.0, 0.0), (12.0, 0.0)], 0.30, h_t), ("V2", [(0.0, 6.0), (12.0, 6.0)], 0.20, 0.50),
                 ("V3", [(0.0, 0.0), (0.0, 6.0)], 0.20, 0.50), ("V4", [(12.0, 0.0), (12.0, 6.0)], 0.20, 0.50)]
        if x_v7:
            vigas.append(("V7", [(x_v7, 0.0), (x_v7, 6.0)], 0.20, 0.50))
        pav.vigas += [el.Viga(nome, b=b, h=h, pontos=pts) for nome, pts, b, h in vigas]
        if pav is tra and y_p2:                         # escolhido como apoio, fora do eixo da viga (D-3854)
            pav.vigas[0].apoios = [next(p.id for p in ed.pilares if p.nome == nome) for nome in ("P1", "P2", "P3")]
        pav.lajes.append(el.Laje("L1", contorno=[(0.0, 0.0), (12.0, 0.0), (12.0, 6.0), (0.0, 6.0)], espessura=0.12))
    for chave, valor in ((CHAVE, por_vao), ("portico_transicao_extensao", extensao)):
        if valor is not None:
            proj.criterios.append(Criterio(chave, valor, "edifício", ed.id))
    pav, oc, nv = next(k for k in grelha.grelhas_da_transferencia(ed) if k[0] == tra.id)
    g = grelha.gerar(proj, ed, pav, oc, nv)
    s = portico.gerar(proj, ed)
    assert s.erros == []
    return modelo_vi.incorporar_lajes(proj, ed, s, grelhas=[(pav, oc, nv, g)], mapas={}), next(v for v in tra.vigas if v.nome == "VT")


def _no_p2(vi, vt, y=0.0):
    """Das barras da VT que chegam ao P2: {lado: nó}, {lado: nº de P1 até o pilar} (a mola da barra ou as ligações do nó central)."""
    nos = {n.id: n for n in vi.nos}
    pilar = next(no for b in vi.barras if b.origem and b.origem[0].motivo == "lance_pilar" for no in (b.no_i, b.no_j)
                 if math.dist((nos[no].x, nos[no].y, nos[no].z), (6.0, y, 3.0)) < 1e-6)
    centrais = [(b.no_j, b.no_i) for b in vi.barras if any(o.motivo == "vi_viga_p1_central" for o in b.origem)]
    fim, p1 = {}, {}
    for b in vi.barras:
        if b.tipo != "portico" or not any(o.elemento_id == vt.id and o.motivo == "trecho_viga" for o in b.origem):
            continue
        for no, outro, mola in ((b.no_i, b.no_j, b.mola_i), (b.no_j, b.no_i, b.mola_j)):
            n = int(mola is not None and mola.comprimento > 0.0) if no == pilar else centrais.count((no, pilar))
            if n:
                lado = "esq" if nos[outro].x < 6.0 else "dir"
                fim[lado], p1[lado] = no, n
    return fim, p1


def test_cada_vao_chega_ao_pilar_pela_sua_p1():
    fim, p1 = _no_p2(*_vi())
    assert set(fim) == {"esq", "dir"}
    assert fim["esq"] != fim["dir"] and p1 == {"esq": 1, "dir": 1}


def test_zero_volta_a_viga_inteira():
    fim, p1 = _no_p2(*_vi(por_vao=0.0))
    assert fim["esq"] == fim["dir"] and p1 == {"esq": 2, "dir": 2}


def test_com_pilar_nascendo_nos_dois_vaos_a_viga_segue_continua():
    fim, p1 = _no_p2(*_vi(nasce_x=(3.0, 9.0)))
    assert fim["esq"] == fim["dir"] and p1 == {"esq": 2, "dir": 2}


def test_viga_inteira_no_criterio_de_extensao_nao_separa():
    fim, _p1 = _no_p2(*_vi(extensao=pn.VIGA_INTEIRA))
    assert fim["esq"] == fim["dir"]


def test_no_cruzamento_com_outra_viga_segue_continua_d4089():
    """P2 30 × 14 em (6; 0,10): o eixo da VT passa 3 cm fora dele e cruza o da V7 em x = 6,10; a VT liga nesse ponto (D-2042)."""
    fim, p1 = _no_p2(*_vi(y_p2=0.10, x_v7=6.10), y=0.10)
    assert fim["esq"] == fim["dir"] and p1 == {"esq": 2, "dir": 2}


def test_fora_do_eixo_sem_cruzamento_cada_vao_chega_pela_sua_p1():
    """O mesmo P2 sem a V7: a VT liga na projeção do centro, e os vãos se separam (D-4087)."""
    fim, p1 = _no_p2(*_vi(y_p2=0.10), y=0.10)
    assert fim["esq"] != fim["dir"] and p1 == {"esq": 1, "dir": 1}


def test_criterio_no_catalogo_ligado():
    for chave in (CHAVE, "portico_p1_de_lado_secao_lancada"):
        d = cr.POR_CHAVE[chave]
        assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


@pytest.mark.parametrize("y, lados, recebe", [
    (0.11, (0.20, 0.20), True),      # centro 1 cm fora da VA (meia largura 0,10), como nos três casos do TQS
    (0.15, (0.20, 0.20), False),     # 5 cm fora: sem caso medido, fica como antes
    (0.11, (0.20, 0.02), False)])    # 1 cm fora e a face encostada na da viga
def test_pilar_em_parte_sobre_a_viga_d4088(y, lados, recebe):
    ed = Edificio("D-4088", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                       Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, piso, _cob = ed.pavimentos
    for nome, x in (("P1", 0.0), ("P2", 6.0), ("P4", 12.0)):
        _pilar(ed, nome, x, 0.0, fund, fund)
    _pilar(ed, "P3", 3.0, y, piso, piso, b=lados[0], h=lados[1], nasce_em="Viga")
    va = el.Viga("VA", b=0.20, h=0.50, pontos=[(0.0, 0.0), (12.0, 0.0)])
    piso.vigas.append(va)
    esperado = {(va.id, 1): ((pytest.approx(0.0), pytest.approx(6.0)),)} if recebe else {}
    assert pn.trechos_de_transicao(ed) == esperado


@pytest.mark.parametrize("ponta, recebe", [(0.31, False), (0.30, False), (0.25, True)])
def test_viga_que_so_encosta_a_ponta_no_pilar_nao_o_recebe_d4088(ponta, recebe):
    """PN 20 × 60 (0,30 de meio lado em y) nasce na VT; a VX, de 50 cm, acaba 1 cm antes dele, na face ou 5 cm dentro."""
    ed = Edificio("D-4088", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                       Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    fund, piso, _cob = ed.pavimentos
    for nome, x, y in (("P1", 0.0, 0.0), ("P2", 6.0, 0.0), ("P3", 3.0, 5.0)):
        _pilar(ed, nome, x, y, fund, fund)
    _pilar(ed, "PN", 3.0, 0.0, piso, piso, b=0.20, h=0.60, nasce_em="Viga")
    vt, vx = el.Viga("VT", b=0.20, h=0.80, pontos=[(0.0, 0.0), (6.0, 0.0)]), el.Viga("VX", b=0.50, h=0.50, pontos=[(3.0, ponta), (3.0, 5.0)])
    piso.vigas += [vt, vx]
    assert {v for v, _oc in pn.trechos_de_transicao(ed)} == ({vt.id, vx.id} if recebe else {vt.id})
