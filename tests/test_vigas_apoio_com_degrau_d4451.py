"""VI.11j14 (D-4451): o negativo do apoio onde a altura da viga muda, armado pelo lado que pede mais.

Oráculos à mão (NBR 6118:2023), fora do motor:

1. Mínima do lado alto (17.3.5.2.1). Viga de 14 cm, C25, h = 50 cm à esquerda do P2 e 100 cm à direita, Md = −8 kN·m no
   apoio. ρmín = 0,15 % (Tabela 17.3, C25): lado baixo 0,0015·14·50 = 1,05 cm²; lado alto 0,0015·14·100 = 2,10 cm².
   O Md,mín do lado alto não manda: W0 = 14·100²/6 = 23.333 cm³, fctk,sup = 1,3·0,3·25^(2/3) = 3,334 MPa,
   0,8·W0·fctk,sup = 62,2 kN·m, As ≈ 62,2/(0,957·43,48) = 1,50 cm². O apoio leva 2,10 cm², não 1,05.
2. Altura que muda no meio do vão, 3 m antes do pilar (como a V114 da OBRA-3): 45 cm até s = 2 m e 80 cm daí em diante.
   Nas duas faces do P2 a viga tem 80 cm. 14/80, C40, d = 80 − 4,3 = 75,7 cm, Md = −242,62 kN·m. Com λ = 0,8, αc = 0,85 e
   fcd = 2,857 kN/cm²: 24.262 = 0,85·2,857·14·0,8·x·(75,7 − 0,4·x) → x = 12,63 cm; As = 24.262/((75,7 − 5,05)·43,478) =
   7,90 cm². Com a menor altura do vão (45 cm, d = 40,7) a conta do lado passa do dobro disso."""
from __future__ import annotations

import math
from dataclasses import replace

import pytest

from estructo.vigas import armacao as am
from estructo.vigas import central
from estructo.vigas import dimensionamento as dm
from estructo.vigas.entrada import PILAR, ApoioViga, VaoViga, VigaEntrada
from estructo.vigas.esforcos import DIGITADO, ELU, DiagramaViga, EsforcoViga

XS = (0.0, 2.5, 4.5, 5.0, 5.5, 7.5, 10.0)


def _entrada(b, h, secoes):
    ap = (ApoioViga("P1", PILAR, -0.1, 0.1), ApoioViga("P2", PILAR, 4.8, 5.2), ApoioViga("P3", PILAR, 9.9, 10.1))
    vaos = (VaoViga(1, 0.1, 4.8, ap[0], ap[1]), VaoViga(2, 5.2, 9.9, ap[1], ap[2]))
    return VigaEntrada("V1", "V1", b, h, 10.0, ap, vaos, secoes=secoes)


def _res(ent, ms, por_lado=True, fck=25.0, xs=XS):
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, xs, ms, tuple(0.0 for _ in xs)),))
    return dm.dimensionar_viga(ent, esf, replace(dm.ParametrosViga(fck=fck), negativo_por_lado=por_lado))


def _apoio(res, nome="Apoio P2"):
    return {s.rotulo: s for s in res.flexao}[nome]


BAIXA_ALTA = ((0.0, 0.14, 0.50), (5.2, 0.14, 1.00))
ALTA_BAIXA = ((0.0, 0.14, 1.00), (4.8, 0.14, 0.50))
MS_MINIMA = (0.0, 8.0, -7.0, -8.0, -7.0, 8.0, 0.0)


@pytest.mark.parametrize("secoes,lado", [(BAIXA_ALTA, "direito"), (ALTA_BAIXA, "esquerdo")])
def test_minima_do_lado_alto_no_apoio(secoes, lado):
    res = _res(_entrada(0.14, 0.50, secoes), MS_MINIMA)
    sf = _apoio(res)
    assert sf.resultado.as_adotada == pytest.approx(0.0015 * 14 * 100, abs=1e-6)
    assert sf.lado_que_manda == f"lado {lado}, 14/100"


def test_as_barras_cobrem_as_duas_faces():
    res = _res(_entrada(0.14, 0.50, BAIXA_ALTA), MS_MINIMA)
    arm = am.armar_viga(res)
    for x, pede in ((4.8, 1.05), (5.2, 2.10)):
        tem = sum(b.qtd * math.pi * (b.phi / 10) ** 2 / 4 for b in arm.barras
                  if b.face == am.SUPERIOR and b.papel == am.PRINCIPAL and b.s0 <= x <= b.s1)
        assert tem >= pede
    assert am.falta_no_apoio(arm.barras, res) == ()


def test_altura_que_muda_no_meio_do_vao_usa_a_da_face():
    ent = _entrada(0.14, 0.80, ((0.0, 0.14, 0.45), (2.0, 0.14, 0.80)))
    # diagrama constante no apoio: os dois eixos efetivos leem os mesmos −242,62
    res = _res(ent, (0.0, 60.0, -242.62, -242.62, -242.62, 30.0, 0.0), fck=40.0)
    d, md, fcd = 80 - 4.3, 24262.0, 4.0 / 1.4
    k = 0.85 * fcd * 14 * 0.8
    x = (d - math.sqrt(d * d - 4 * 0.4 * md / k)) / 0.8
    as_mao = md / ((d - 0.4 * x) * 50 / 1.15)
    assert x == pytest.approx(12.63, abs=0.02) and as_mao == pytest.approx(7.90, abs=0.01)
    assert _apoio(res).resultado.as_adotada == pytest.approx(as_mao, rel=2e-3)
    assert _apoio(res).lado_que_manda == ""
    faces = {s.rotulo: s for s in res.flexao_faces}
    assert faces["Apoio P2 (esq.)"].resultado.sec.h == pytest.approx(80.0)
    assert faces["Apoio P2 (esq.)"].resultado.as_adotada == pytest.approx(as_mao, rel=2e-3)
    # a leitura por lado que se compara com o TQS segue com a menor altura do vão (D-411)
    lados = {s.rotulo: s for s in res.flexao_lados}
    assert lados["Apoio P2 (esq.)"].resultado.sec.h == pytest.approx(45.0)
    assert lados["Apoio P2 (esq.)"].resultado.as_adotada > 2 * as_mao


def test_leitura_por_lado_desligada_nao_dispensa_a_face():
    sf = _apoio(_res(_entrada(0.14, 0.50, BAIXA_ALTA), MS_MINIMA, por_lado=False))
    assert sf.resultado.as_adotada == pytest.approx(2.10, abs=1e-6)
    assert sf.do_meio.resultado.as_adotada == pytest.approx(1.05, abs=1e-6)


def test_lado_sem_negativo_e_comparado_com_a_secao_do_meio():
    """Negativo só no lado alto (esquerdo): o lado direito não tem linha própria, e a comparação com o TQS e o relatório
    geral leem a seção do meio (1,05 cm²), sem os 2,10 cm² que o detalhe leva por causa do outro lado."""
    from estructo.relatorio_geral_vigas import _secao_do_apoio
    # eixos efetivos (14.6.2.4): esquerdo em 4,8 + mín(0,20; 0,3·1,00) = 5,00 m; direito em 5,2 − mín(0,20; 0,3·0,50) = 5,05 m
    res = _res(_entrada(0.14, 0.50, ALTA_BAIXA), (0.0, 8.0, -7.0, -1.0, 0.5, 2.0, 8.0, 0.0), xs=(0.0, 2.5, 4.5, 5.0, 5.04, 5.5, 7.5, 10.0))
    assert [s.rotulo for s in res.flexao_lados if "P2" in s.rotulo] == ["Apoio P2 (esq.)"]
    assert _apoio(res).resultado.as_adotada == pytest.approx(2.10, abs=1e-6)
    assert _secao_do_apoio(res, "P2", 5.2, "dir.").resultado.as_adotada == pytest.approx(1.05, abs=1e-6)


def test_calculo_da_face_leva_as_e_as_comprimida():
    """Junto a balanço o apoio segue o momento entre as faces (D-3153); a face com o maior negativo até L/12 (D-2423) pede mais, com
    armadura dupla, e o detalhe leva as duas armaduras dela."""
    ap = (ApoioViga("P1", PILAR, -0.3, 0.3), ApoioViga("P2", PILAR, 3.93, 4.07))
    ent = VigaEntrada("V1", "V1", 0.30, 0.30, 5.0, ap,
                      (VaoViga(1, 0.3, 3.93, ap[0], ap[1]), VaoViga(2, 4.07, 5.0, ap[1], None)))
    esf = EsforcoViga("V1", DIGITADO, (DiagramaViga("ELU1", ELU, (0.0, 2.0, 3.3, 3.65, 3.9, 4.0, 4.1, 5.0),
                                                    (0.0, 40.0, -20.0, -150.0, -10.0, -8.0, -8.0, 0.0), (0.0,) * 8),))
    res = dm.dimensionar_viga(ent, esf, replace(dm.ParametrosViga(fck=25.0), negativo_por_lado=True, negativo_ponto_l12=True))
    face = {s.rotulo: s for s in res.flexao_faces}["Apoio P2 (esq.)"]
    assert face.resultado.armadura_dupla and face.resultado.as_comp > 0.0
    sf = _apoio(res)
    assert (sf.md, sf.resultado.as_adotada, sf.resultado.as_comp) == (face.md, face.resultado.as_adotada, face.resultado.as_comp)
    assert sf.do_meio.resultado.as_comp == 0.0


def test_sem_degrau_nada_muda():
    res = _res(_entrada(0.14, 0.50, ()), MS_MINIMA)
    assert _apoio(res).resultado.as_adotada == pytest.approx(1.05, abs=1e-6)
    assert _apoio(res).lado_que_manda == ""
    assert [s.resultado for s in res.flexao_faces] == [s.resultado for s in res.flexao_lados]


def test_estribo_entre_as_faces_e_o_maior_dos_vizinhos():
    """D-2320: ø6,3 no vão 1 e ø8 no vão 2. Entre as faces (s = 4,95) vale ø8; antes só na própria face."""
    ent = _entrada(0.14, 0.50, ())
    p2 = ent.apoios[1]
    for s in (p2.s0, 4.95, 5.0, p2.s1):
        assert dm._phi_estribo_da_secao(ent, s, None, {1: 6.3, 2: 8.0}, p2) == 8.0
    assert dm._phi_estribo_da_secao(ent, 4.95, ent.vaos[0], {1: 6.3, 2: 8.0}, p2) == 6.3
    assert dm._phi_estribo_da_secao(ent, 2.5, None, {1: 6.3, 2: 8.0}) == 6.3


def test_aviso_na_central_quando_a_barra_nao_cobre():
    from estructo.modelo import Edificio, Pavimento, Projeto
    from estructo.modelo import elementos as el
    res = _res(_entrada(0.14, 0.50, BAIXA_ALTA), MS_MINIMA)
    # 2 ø10 = 1,57 cm² retas sobre o apoio: cobrem o lado baixo (1,05) e não o alto (2,10)
    barras = [am.BarraViga(am.SUPERIOR, 2, 10.0, 3.0, 7.0, 0.0, 0.0, "negativo de P2 (longo)", 20.0, am.PRINCIPAL)]
    falta = [x for x in am.falta_no_apoio(barras, res) if x.startswith("P2")]
    assert falta == ["P2, lado direito (14/100): 1,57 cm² em cima, pede 2,10 cm²"]
    pav = Pavimento("Térreo", 3.0, 3.0, "Tipo")
    ed = Edificio("E", "Residencial", pavimentos=[pav])
    v = el.Viga("V1", b=0.14, h=0.50, pontos=[(0.0, 0.0), (10.0, 0.0)])
    pav.vigas.append(v)
    r = central.ResultadoVigaEdificio(pav.id, v.id, res, falta_no_apoio=tuple(falta))
    avisos = [a for a in central.avisos_de_vigas(Projeto(edificios=[ed]), ed, [r]) if a.codigo == "VIG-14"]
    assert len(avisos) == 1 and "pede 2,10 cm²" in avisos[0].mensagem
