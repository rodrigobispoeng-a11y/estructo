"""LP.8b: colisão dos cabos das lajes protendidas com a armadura passiva (positivos, negativos, barras sobre o pilar e
armadura de punção). Oráculos à mão: a geometria do cruzamento (distância vertical entre eixos no cruzamento em planta,
soma dos raios da capa de 15 mm e da barra), o quanto o cabo sobe ou desce e a altura nova contra o cobrimento da
tabela 7.2 (laje protendida, CAA II: 30 mm); a punção pelo giro do sistema do pilar."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from estructo.colisao import barra3d as b3
from estructo.lajes import colisao_passiva as cp

CAPA = 15.0                     # mm, envolvente da monocordoalha engraxada (D_CAPA_MM)


def _cordoalha(z: float, id_="F5.1 C1", y: float = 0.0):
    return b3.Barra3D(id_, ((0.0, y, z), (4.0, y, z)), bitola=12.7, papel="cordoalha", uso="cordoalha",
                      envolvente=CAPA, elemento="F5")


def _barra(id_, pontos, phi=10.0, elemento="L1"):
    return b3.Barra3D(id_, tuple(pontos), bitola=phi, envolvente=phi, elemento=elemento, sem_c2=True)


def _laje(z0=-0.20, z1=0.0):
    return SimpleNamespace(tipo="Laje", contorno=((-1.0, -1.0), (5.0, -1.0), (5.0, 1.0), (-1.0, 1.0)), z0=z0, z1=z1,
                           elemento_id="l1")


def test_negativo_por_cima_pede_abaixar_o_cabo():
    """Laje de 20 cm (fundo −0,20, topo 0). Cabo ao longo de x com o eixo a 16,5 cm do fundo (z = −0,035). Negativo ø10
    ao longo de y em z = −0,030 (eixo 5 mm acima do cabo). Mínimo entre eixos = 15/2 + 10/2 = 12,5 mm; faltam
    12,5 − 5 = 7,5 mm: abaixar o cabo 7,5 mm, altura 16,5 → 15,75 cm. Cobrimento 30 mm: o eixo pode ir de
    −0,20 + 0,030 + 0,0075 = −0,1625 a −0,0375; o novo eixo −0,0425 cabe."""
    neg = _barra("negativa N3#1", [(2.0, -0.5, -0.030), (2.0, 0.5, -0.030)])
    r = cp.colisoes([_cordoalha(-0.035)], [neg], [_laje()], 0.030)
    assert len(r) == 1
    c = r[0]
    assert c.barra == "negativa N3#1" and c.posicao == "N3 negativa" and not c.vertical and c.acima
    assert c.distancia == pytest.approx(0.005) and c.limite == pytest.approx(0.0125)
    assert c.folga == pytest.approx(-0.0075) and c.ajuste == pytest.approx(-0.0075)
    assert c.altura_atual == pytest.approx(16.5) and c.altura_proposta == pytest.approx(15.75)
    assert c.cabe and c.ponto == pytest.approx((2.0, 0.0, -0.0325))
    assert c.mensagem() == ("Cabo F5.1 C1 × N3 negativa (L1): faltam 7,5 mm entre a capa e a barra; abaixar o cabo "
                            "7,5 mm (altura 16,5 → 15,8 cm).")


def test_positivo_por_baixo_pede_levantar_e_avisa_quando_nao_cabe():
    """Cabo a 4 cm do fundo (z = −0,16) sobre um positivo ø12,5 com eixo a 3,6 cm (z = −0,164): distância 4 mm, mínimo
    7,5 + 6,25 = 13,75 mm → levantar 9,75 mm (4,0 → 4,975 cm). Com cobrimento de 60 mm (eixo mínimo −0,20 + 0,060 +
    0,0075 = −0,1325) o novo eixo −0,15025 não cabe."""
    pos = _barra("positiva N1#4", [(1.0, -0.5, -0.164), (1.0, 0.5, -0.164)], phi=12.5)
    c, = cp.colisoes([_cordoalha(-0.16)], [pos], [_laje()], 0.030)
    assert not c.acima and c.ajuste == pytest.approx(0.00975) and c.altura_proposta == pytest.approx(4.975)
    assert c.cabe
    c2, = cp.colisoes([_cordoalha(-0.16)], [pos], [_laje()], 0.060)
    assert not c2.cabe and c2.mensagem().endswith("fere o cobrimento do cabo: rever a passiva.")


def test_passa_para_o_outro_lado_quando_afastar_fere_o_cobrimento():
    """Cabo com eixo em −0,040 (laje de 20 cm) sobre uma barra ø10 com eixo em −0,042 (2 mm abaixo). Levantar 12,5 − 2
    = 10,5 mm leva o eixo a −0,0295, acima do limite −0,0375 (30 mm + 7,5 mm de capa): não cabe. Passar por baixo da
    barra: 2 + 12,5 = 14,5 mm → eixo −0,0545, cabe. Vale esse."""
    bar = _barra("negativa N7#1", [(2.0, -0.5, -0.042), (2.0, 0.5, -0.042)])
    c, = cp.colisoes([_cordoalha(-0.040)], [bar], [_laje()], 0.030)
    assert not c.acima and c.cabe and c.ajuste == pytest.approx(-0.0145)
    assert c.altura_proposta == pytest.approx(14.55)
    assert c.mensagem().endswith("abaixar o cabo 14,5 mm (altura 16,0 → 14,6 cm), por baixo da barra; confira a "
                                 "camada seguinte.")


def test_sem_choque_com_a_folga_exata_e_pares_que_nao_sao_cabo_passiva():
    """Eixos a 12,5 mm (exatamente o mínimo): encostar não é choque. Duas cordoalhas cruzadas (cabo × cabo, LP.8) e
    duas barras passivas que se cruzam no mesmo plano (passiva × passiva, o detalhe da laje) ficam fora."""
    neg = _barra("negativa N3#1", [(2.0, -0.5, -0.0225), (2.0, 0.5, -0.0225)])
    assert cp.colisoes([_cordoalha(-0.035)], [neg], [_laje()]) == []
    outro_cabo = b3.Barra3D("F6.1 C1", ((1.0, -0.5, -0.035), (1.0, 0.5, -0.035)), bitola=12.7, papel="cordoalha",
                            envolvente=CAPA)
    a = _barra("positiva N1#1", [(0.5, -0.5, -0.17), (0.5, 0.5, -0.17)])
    b = _barra("positiva N2#1", [(0.0, 0.3, -0.17), (2.0, 0.3, -0.17)])
    assert cp.colisoes([_cordoalha(-0.035), outro_cabo], [a, b], [_laje()]) == []


def test_perna_vertical_da_puncao_pede_desvio_em_planta():
    """Perna ø8 vertical em (2,0; 0,006) de z = −0,166 a −0,034 (laje de 20 cm, c = 3 cm). O cabo em y = 0 a z = −0,10:
    distância horizontal 6 mm, mínimo 7,5 + 4 = 11,5 mm → desviar 5,5 mm em planta; mudar a altura não resolve."""
    perna = b3.Barra3D("punção P12 N1 perna 3", ((2.0, 0.006, -0.166), (2.0, 0.006, -0.034)), bitola=8.0,
                       envolvente=8.0, papel="estribo", elemento="P12")
    c, = cp.colisoes([_cordoalha(-0.10)], [perna], [_laje()])
    assert c.vertical and c.posicao == "N1 punção P12" and c.ajuste == pytest.approx(0.0055)
    assert c.altura_proposta is None and "desviar o cabo em planta pelo menos 5,5 mm" in c.mensagem() and c.mensagem().endswith("deslocar a perna.")


def test_pecas_da_puncao_no_mundo_e_na_altura():
    """`geometria_3d`: perna em (10; 0) cm no sistema do pilar girado de 90° com o centro em (3; 2) m → mundo
    (3 + 0; 2 + 0,10) = (3,00; 2,10). Na passiva: laje de 20 cm com topo 0, c = 3 cm, ø8: eixo de −0,20 + 0,03 +
    0,004 = −0,166 a −0,034. Porta-estribo ø10 em 2 camadas por dentro das pernas ø8: eixos a −0,03 − 0,008 − 0,005 =
    −0,043 e −0,20 + 0,043 = −0,157."""
    from estructo.aplicacoes import puncao_desenho as pd
    from estructo.puncao.calcpunc import detalhamento as cdt
    perna = cdt.Perna(10.0, 0.0, 1)
    det = SimpleNamespace(
        posicoes=[SimpleNamespace(nome="N1", phi=8.0), SimpleNamespace(nome="N2", phi=10.0)],
        pecas=[cdt.Peca(cdt.F_FECHADO, "N1", [perna, cdt.Perna(10.0, 20.0, 1)], [(10.0, 0.0), (10.0, 20.0)]),
               cdt.Peca(cdt.F_PENTE, "N1", [perna], [(10.0, 0.0)]),                 # perna comum: uma vez só
               cdt.Peca(cdt.F_RETA, "N2", [], [(0.0, 0.0), (50.0, 0.0)], camadas=2)],
        phi=8.0, phi_porta=10.0, h=20.0, cobrimento=3.0, estilo="fechado")
    pp = SimpleNamespace(detalhamento=det, angulo=math.pi / 2, centro=(3.0, 2.0), laje_id="l1")
    g = pd.geometria_3d(pp)
    assert len(g["pernas"]) == 2
    assert g["pernas"][0][:2] == pytest.approx([3.0, 2.10]) and g["pernas"][1][:2] == pytest.approx([2.80, 2.10])
    assert g["retas"][0][:2] == [pytest.approx([3.0, 2.0]), pytest.approx([3.0, 2.5])]
    doc = SimpleNamespace(nome="Punção P12", aplicacao={"tipo": "puncao", "pecas_3d": g}, pavimento_id="p")
    pas = cp.passiva_do_pavimento(None, None, [_laje()], [doc])
    pernas = [b for b in pas.barras if "perna" in b.id]
    assert [q for p in pernas[0].pontos for q in p] == pytest.approx([3.0, 2.1, -0.166, 3.0, 2.1, -0.034])
    portas = sorted(b.pontos[0][2] for b in pas.barras if "porta" in b.id)
    assert portas == pytest.approx([-0.157, -0.043])
    assert pas.documentos == 1 and pas.avisos == []
    assert {b.id for b in pas.barras} == {"punção P12 N1 perna 1", "punção P12 N1 perna 2", "punção P12 N2 porta 1a",
                                          "punção P12 N2 porta 1b"}


def test_agrupar_uma_linha_por_cabo_e_posicao():
    """Duas barras da mesma faixa N3 cruzam o cabo: um grupo, com o pior primeiro e «2 barras da posição»."""
    b1 = _barra("negativa N3#1", [(1.0, -0.5, -0.030), (1.0, 0.5, -0.030)])
    b2 = _barra("negativa N3#2", [(1.2, -0.5, -0.028), (1.2, 0.5, -0.028)])
    lista = cp.colisoes([_cordoalha(-0.035)], [b1, b2], [_laje()])
    g, = cp.agrupar(lista)
    assert g[1] == "N3 negativa" and g[2][0].barra == "negativa N3#1"
    assert cp.resumo(g[2]).endswith("2 barras da posição cruzam o feixe.")


# --- no edifício: as plantas de armação gravadas, no mundo -------------------------------------------------------
@pytest.fixture(scope="module")
def com_passiva():
    """Edifício-exemplo (lajes de 10 cm, topo do Térreo em 0) com as plantas positiva e negativa do Térreo gravadas
    e um cabo de 2 cordoalhas na L1, ao longo de x a 0,50 m da viga de y = 0 (onde os negativos dela cruzam), com o
    eixo a 6 cm do fundo (z = −0,04 m)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.modelo import comandos as cm
    from estructo.modelo import protensao_lajes as pl
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.lajes)
    docs, _av = ld.documentos(proj, ed, grelhas={}, pavimentos={pav.id})
    ed.documentos.extend(docs)
    la = pav.lajes[0]
    xs, ys = [p[0] for p in la.contorno], [p[1] for p in la.contorno]
    y = round(min(ys) + 0.5, 3)
    c = pl.CaboLaje(nome="Cabo 5", numero=5, indice=1, rpu_id="r5", pontos=[(min(xs) + 0.5, y), (max(xs) - 0.5, y)],
                    cordoalhas=2, bitola=12.7, forca_p0=300.0, ancoragem_inicio="Ativa", ancoragem_fim="Passiva",
                    alturas=[(0.0, 6.0), (1.0, 6.0)])
    cm.aplicar(ed, cm.criar(ed, c, pav.id))
    return proj, ed, pav, docs


def test_passiva_sobe_ao_topo_da_laje_e_bate_no_negativo(com_passiva):
    """A passiva entra no mundo com o topo da laje (0 no Térreo): as barras ficam onde a planta as põe. O cabo a 6 cm
    do fundo de uma laje de 10 cm (eixo z = −0,04) passa sob o negativo da L1 (camada de baixo com eixo em −0,0345,
    5,5 mm acima): os choques são todos com barras por cima, e a correção é abaixar o cabo a diferença entre o mínimo
    (15 + ø_env)/2000 e a distância vertical; a altura nova (≈ 5,5 cm, eixo ≈ −0,045) cabe no cobrimento de 30 mm
    (eixo entre −0,0625 e −0,0375)."""
    from estructo.colisao import colocacao as co
    from estructo.lajes import cabos_3d as c3
    _proj, ed, pav, docs = com_passiva
    res = c3.cabos_3d(ed, pav, ocorrencia=c3.PRIMEIRA)
    pas = cp.passiva_do_pavimento(ed, pav, res.concreto)
    assert pas.documentos == len(docs) == 2 and pas.avisos == []
    porid = {b.id: b for b in pas.barras}
    originais = {f"{'negativa' if d.aplicacao['face'] == 'superior' else 'positiva'} {b.id}": b
                 for d in docs for b in co.barras_laje(d)[0]}
    assert set(porid) == set(originais)
    assert all(porid[i].pontos == originais[i].pontos for i in porid)     # topo da laje em 0: sem deslocamento
    assert pas.contatos and all(len(p) == 2 for p in pas.contatos)
    v = cp.verificar_pavimento(ed, pav)
    assert v.colisoes and all(c.acima and not c.vertical and c.ajuste < 0 for c in v.colisoes)
    assert {c.posicao.split()[1] for c in v.colisoes} == {"negativa"}
    # à mão: as barras chocadas têm o eixo deitado em −0,0345 (camada de baixo do negativo, a da planta); cabo em −0,04:
    # 5,5 mm de distância vertical
    assert {round(porid[c.barra].pontos[1][2], 4) for c in v.colisoes} == {-0.0345}
    assert all(c.distancia == pytest.approx(0.0055, abs=2e-4) for c in v.colisoes if abs(c.ponto[1] - 0.5) < 0.05)
    for c in v.colisoes:
        bar = porid[c.barra]
        assert c.limite == pytest.approx((CAPA + bar.diametro(True)) / 2000.0)
        assert c.altura_atual == pytest.approx(6.0, abs=0.05) and c.cabe
        dv = abs(c.ponto[2] * 2 - 2 * bar.pontos[1][2])                    # o ponto é o meio: |Δz| = 2·|meio − barra|
        assert abs(c.ajuste) == pytest.approx(c.limite - dv, abs=1e-6)
        assert c.altura_proposta == pytest.approx(c.altura_atual + c.ajuste * 100.0)


def test_central_um_erro_por_cabo_e_posicao(com_passiva):
    from estructo import avisos as av
    proj, ed, pav, _docs = com_passiva
    lista = cp.avisos_de_colisao(proj, ed)
    grupos = cp.agrupar(cp.verificar_pavimento(ed, pav).colisoes)
    assert len(lista) == len(grupos) and all(a.gravidade == av.ERRO and a.codigo == cp.CODIGO for a in lista)
    assert all(a.pavimento_id == pav.id and a.ponto is not None and a.elemento_id for a in lista)
    assert lista[0].mensagem.startswith(f"{pav.nome}: Cabo F5.1 C")
    central = av.montar_central(proj, ed)
    assert len(central.avisos(origem=cp.ORIGEM)) == len(lista)


def test_sem_passiva_detalhada_nao_ha_aviso_nem_custo():
    from tools.exemplo_3d import projeto_exemplo
    proj = projeto_exemplo()
    ed = proj.edificios[0]
    assert cp.avisos_de_colisao(proj, ed) == []
