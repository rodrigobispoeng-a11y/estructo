"""AS.5k: a chegada da escada numa viga de viés, o montante na alma do U e os casos de geometria que faltavam. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

from estructo.aco import ligacoes_escada as le
from estructo.aco import pe_topo_escada as pt
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import Edificio, Material, Pavimento, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_escada as me
from estructo.modelo import macros_guarda_corpo as mg
from estructo.modelo import pre_moldado as pm
from tests.test_escada_metalica_as5 import VIGA, _resolvida
from tests.test_escada_pe_topo_torcao_as5c import _resolver, _uma
from tests.test_macros_metalicas_met20d import _galpao, _por

A36 = aco("ASTM A36")


def _de_vies(topo: str, graus: float, **v):
    """O galpão com a viga do topo ao longo de x, na cota 6 m, e a escada de 8 m que chega a ela girada: positivo, o lado esquerdo de quem sobe é o comprido."""
    p, e = _galpao(2)
    viga = {"perfil": VIGA} if topo == "aço" else {"b": 0.20, "h": 0.50}
    e.pavimentos[-1].vigas.append(el.Viga(nome="V9", pontos=[(0.0, 0.0), (12.0, 0.0)], apoios=[e.pilares[0].id, e.pilares[1].id], **viga))
    a = math.radians(graus)
    c = _por(e, cj.ESCADA, [(6 + 8 * math.sin(a), -8 * math.cos(a), 0.0), (6.0, 0.0, 6.0)], **{"t_topo": 8.0, **v})
    return p, e, c


def _pecas(e, c) -> dict:
    por = {x.id: x for x in (*e.chapas_metalicas, *e.parafusos_metalicos, *e.soldas_metalicas, *e.barras_metalicas)}
    return {k: por[i] for k, i in {**c.criadas, **c.barras}.items()}


def _entra(e, chapa, ident: str) -> bool:
    """Se um ponto da chapa, na meia espessura dela, está dentro da outra peça."""
    from shapely.geometry import Point, Polygon
    O, u, w = (np.array(x, float) for x in (chapa.origem, chapa.u, chapa.v))
    n, contorno = np.cross(u, w), Polygon(chapa.contorno)
    x0, y0, x1, y1 = contorno.bounds
    pontos = [O + x * u + y * w for x in np.linspace(x0 + 1e-4, x1 - 1e-4, 31) for y in np.linspace(y0 + 1e-4, y1 - 1e-4, 9) if contorno.contains(Point(x, y))]
    return any(a < -8e-4 and b > 8e-4 for q in pa.prismas(e, {ident}) for p in pontos for a, b in q.trechos(p, n))


# ---------------------------------------------------------------------------------------------------- viés
@pytest.mark.parametrize("topo, graus, prender, degrau", [
    ("aço", 12.0, cj.PARAFUSADO, cj.DE_CHAPA), ("aço", -25.0, cj.SOLDADO, cj.DE_GRADE), ("concreto", 12.0, cj.SOLDADO, cj.DE_CHAPA), ("concreto", -25.0, cj.PARAFUSADO, cj.DE_GRADE)])
def test_chegada_de_vies_encosta_na_viga(topo, graus, prender, degrau):
    _p, e, c = _de_vies(topo, graus, prender=prender, degrau=degrau)
    s, q = _resolvida(e, c), _pecas(e, c)
    assert math.degrees(math.atan(s.tan)) == pytest.approx(graus)
    assert sem_contato(e) == []
    fim = f"DG{s.degraus[-1].k}"
    # a traseira do último degrau é paralela à viga, que corre em x
    assert abs(q[fim + "T"].u[1]) < 1e-6
    # o lado comprido passa do curto por largura · tan
    lados = [math.dist(q[f"L{x}{len(s.trechos)}"].fim[:2], s.O[:2]) for x in "ED"]
    eixos = [s.fim(1), s.fim(-1)]
    assert (eixos[0] - eixos[1]) == pytest.approx(2 * s.mesa[0] * math.tan(math.radians(graus)))
    assert (lados[0] > lados[1]) == (graus > 0)
    # as duas chegam ao eixo da viga, em y = 0
    assert all(q[f"L{x}{len(s.trechos)}"].fim[1] == pytest.approx(0.0, abs=1e-6) for x in "ED")
    # nada do último degrau entra na chapa do topo nem na lateral
    juntas = [q[k] for k in (fim, *(fim + x for x in "TEDR")) if k in q]
    assert not [(a.nome, b.nome) for a in juntas for b in (*juntas[1:], q["CTE"], q["CTD"]) if a is not b and _entra(e, a, b.id)]
    if prender == cj.PARAFUSADO:                             # os parafusos do degrau apertam a lateral e a alma nos dois lados
        assert all(len(pega.ids) == 2 for x in "ED" for pega in pa.pegas(e, q[f"P{x}{s.degraus[-1].k}"]))
    if topo == "aço":
        assert all(len(pega.ids) == 2 for x in "ED" for pega in pa.pegas(e, q[f"PT{x}"]))


def test_carga_do_ultimo_degrau_de_vies_vai_mais_para_o_lado_comprido():
    _p, e, c = _de_vies("aço", 20.0, variavel=3.0, permanente=0.5, patamares=cj.SEM_PATAMAR, longarina='U 12" × 30,80')
    s, barras = _resolvida(e, c), {b.id: b for b in e.barras_metalicas}
    total = [sum(barras[i].carga_variavel * barras[i].comprimento for k, i in c.barras.items() if k.startswith(f"L{x}")) for x in "ED"]
    # os degraus retos dão metade a cada lado; o triângulo, de 1,00 × 1,00 · tan 20° / 2 = 0,18199 m², vai 2/3 para a esquerda e 1/3 para a direita
    retos = 3.0 * sum(g.comprimento for g in s.degraus) * 1.0 / 2
    assert total == [pytest.approx(retos + 3.0 * 0.181985 * 2 / 3, rel=1e-4), pytest.approx(retos + 3.0 * 0.181985 / 3, rel=1e-4)]


def test_vies_grande_demais():
    # 8 mm · tan 30° = 4,6 mm cabem no filete; 9,5 mm · tan 29° = 5,3, não
    with pytest.raises(cm.ComandoRecusado, match="a chapa do topo tem de ter até 9,0 mm"):
        _de_vies("aço", 29.0, t_topo=9.5)
    _p, _e, c = _de_vies("aço", 34.0)
    assert not [k for k in c.criadas if k.startswith("CT")]
    assert me.escada(c, cj.conferir(c.tipo, c.parametros), _e).avisos[0].startswith("nenhuma viga no topo, até 30° fora do esquadro")


def test_solda_do_topo_no_canto_aberto_a_mao():
    # chapa de 9,5 a 20°: fresta de 3,458; da perna de 8 sobram 4,542, num canto de 110°: garganta de 4,542 · cos 55° = 2,605, a de uma perna de 3,684 no esquadro
    assert pt.perna_do_vies(8.0, 9.5, math.radians(20.0)) == pytest.approx(3.6845, rel=1e-3)
    assert pt.perna_do_vies(8.0, 9.5, 0.0) == 8.0
    r = pt.topo_no_aco((2.0, 4.0, -30.0), [35.0, 75.0, 115.0], 150.0, 35.0, 60.0, 65.0, 9.5, '5/8"', 8.0, 485.0, (5.59, 400.0), (6.1, 345.0), A36, math.radians(-20.0))
    assert _uma(r, "Solda da chapa do topo").rd == pytest.approx(0.6 * 485 * 2.6053 / 1.35, rel=1e-3)
    # a alma da viga leva a força na normal dela: 2 · cos 20° + 4 · sen 20° = 3,247 kN
    assert _uma(r, "Flexão da alma da viga do topo").sd == pytest.approx(3.2475, rel=1e-3)


def test_topo_no_concreto_de_vies_a_mao():
    furos = [(i * 100.0, j * 65.0) for i in (-1, 1) for j in (-1, 1)]
    r = pt.topo_no_concreto((1.0, 0.0, -20.0), furos, (300.0, 200.0), 9.5, 57.4, 240.0, 150.0, 5.0, 485.0, 12.0, 70.0, (600.0, 3000.0, 300.0), 25.0, A36, math.radians(20.0))
    # a articulação fica 150 · tan 20° = 54,6 mm ao lado: torção de 20 · 0,0546 = 1,0919 kN·m; Σr² = 4 · (100² + 65²) = 56900
    # no chumbador mais carregado, 20/4 + 1091,9 · 65/56900 = 6,247 na vertical e 1091,9 · 100/56900 = 1,919 de lado
    assert max(c.sd for c in r if c.titulo == "Chumbadores do topo: cortante no chumbador") == pytest.approx(math.hypot(6.2474, 1.9190), rel=1e-3)
    # a tração é a mesma do esquadro: 3,0 kN·m em 200 mm, dois em cada fila
    assert max(c.sd for c in r if c.titulo == "Chumbadores do topo: tração no chumbador") == pytest.approx(7.5)
    # solda: 1000 · 20,02/240 + 6 · √(3,0² + 1,0919²) · 1e6/240²
    assert _uma(r, "Solda da chapa do topo").sd == pytest.approx(1000 * math.hypot(20, 1) / 240 + 6e6 * math.hypot(3.0, 1.0919) / 57600, rel=1e-3)


def test_ultimo_degrau_de_vies_se_verifica_com_a_largura_maior():
    p, e, c = _de_vies("concreto", 20.0, variavel=5.0, permanente=0.5, longarina='U 12" × 30,80')
    s = _resolvida(e, c)
    _v, r = _resolver(p, e)
    casos = {x.nome: x for y in r.perfis if y.nome.startswith("ES1-DG") for x in y.verificacoes}
    assert casos["Parafuso do degrau"].combinacao == "Último degrau"
    # manda o lado curto, com os parafusos mais juntos: a lateral vai até a chapa do topo, 8/cos 20° = 8,5 mm antes da viga, com os furos a 45 mm das pontas
    curto = s.p + s.bocel - 0.008 / math.cos(math.radians(20))
    forca = 1.5 * 2.5 * (0.5 + curto / 2 / (curto - 0.09))
    # e mais metade da reação permanente, com a largura do lado comprido, a 9 mm da longarina: 0,991 · tan 20° a mais; o peso do degrau soma menos de 0,15 kN
    permanente = 1.5 * 0.5 * (curto + 0.991 * math.tan(math.radians(20))) / 2 / 2
    assert 0.03 < casos["Parafuso do degrau"].solicitante - forca - permanente < 0.15
    assert not [a for a in r.avisos if "Escada" in a]        # a placa do pé, a chapa do topo e os degraus têm conta


def test_na_viga_de_concreto_o_degrau_para_antes_da_chapa_do_topo():
    _p, e, c = _de_vies("concreto", 0.0, t_topo=9.5)
    s, q = _resolvida(e, c), _pecas(e, c)
    fim = f"DG{s.degraus[-1].k}"
    # a face da viga está em y = −0,10; o degrau acaba a 9,5 mm dela
    assert q[fim].origem[1] + max(y for _x, y in q[fim].contorno) == pytest.approx(-0.10 - 0.0095)
    assert not [k for k in (fim, fim + "T", fim + "E", fim + "D") if _entra(e, q[k], q["CTE"].id) or _entra(e, q[k], q["CTD"].id)]


# ---------------------------------------------------------------------------------------------------- o pé
def test_primeiro_degrau_nao_entra_na_placa_do_pe():
    p, e, c = _de_vies("aço", 0.0, frente=150.0, graute=40.0, longarina='U 12" × 30,80')
    s, q = _resolvida(e, c), _pecas(e, c)
    # placa de 12,5 com graute de 40 e 5 de folga: a frente para a 57,5 mm do piso; as outras têm os 150 inteiros
    alto = {k: max(y for _x, y in q[k].contorno) for k in ("DG1F", "DG1T", "DG1E", "DG2F", "DG2E")}
    piso = 1000 * s.e - 57.5
    assert 1000 * alto["DG1E"] == pytest.approx(piso) and piso < 150.0
    assert 1000 * alto["DG1F"] == 1000 * alto["DG1T"] == pytest.approx(piso - 4.75)
    assert 1000 * alto["DG2E"] == pytest.approx(150.0)
    _v, r = _resolver(p, e)
    # é ele que se verifica, com a seção menor
    from estructo.aco import escadas
    verificado = next(x for x in r.perfis if x.nome.startswith("ES1-DG"))
    assert verificado.nome == "ES1-DG1"
    _i, w, _passos = escadas.degrau_de_chapa(s.p + s.bocel, 0.00475, piso / 1000, A36)
    assert next(x for x in verificado.verificacoes if x.nome == "Flexão do degrau").resistente == pytest.approx(w * 250e3 / 1.10)
    with pytest.raises(cm.ComandoRecusado, match="não cabe em cima da placa do pé"):
        _de_vies("aço", 0.0, t_pe=50.0, graute=100.0, espelhos=34)


def test_a_forca_ao_longo_no_pe_some_com_a_folga_do_furo():
    """O par de longarinas, fletido de lado, só puxa um pé e empurra o outro se eles não andarem: a força é de compatibilidade (D-3726)."""
    sys.path.insert(0, str(Path(__file__).parent.parent / "tools" / "bench"))
    try:
        import cascas_do_corrimao as cc
    finally:
        sys.path.pop(0)
    caso = cc.CASOS["curta de 4, soldada"]
    preso, solto = cc.cascas(caso), cc.cascas(caso, 1.0)
    forca = preso["pé"][0]
    assert forca[0] == pytest.approx(-forca[1], rel=1e-6)    # um puxa o que o outro empurra
    assert 2.5 < abs(forca[0]) < 3.5
    # solto, um pé anda menos de 0,3 mm em relação ao outro; o furo de 14 mm do chumbador de 1/2" tem 1,3 mm de folga
    assert abs(solto["pé"][0][0]) < 0.01 and solto["pé"][1] < 0.0003
    # e o que a escada leva ao topo quase não muda
    assert np.abs(solto["mesa"]).max() == pytest.approx(np.abs(preso["mesa"]).max(), rel=0.10)


# ---------------------------------------------------------------------------------------------------- pano curto
def _pano(*trechos, falta: float = 0.0):
    """Trechos (comprimento em planta, inclinação) seguidos, com a face de cima e o piso de alturas diferentes entre eles."""
    p, apoios = np.zeros(3), []
    for k, (L, m) in enumerate(trechos):
        q = p + np.array([L, 0.0, m * L])
        apoios.append(mg.Apoio(str(k), p, q, 0.18 - 0.03 * (k % 2), 0.12 - 0.08 * (k % 2), "x", 0.07, (0.0, falta if k == len(trechos) - 1 else 0.0), 1))
        p = q
    v = cj.conferir(cj.GUARDA_CORPO, {})
    return mg._Pano(apoios, v), v  # noqa: SLF001


@pytest.mark.parametrize("a", [0.05, 0.15, 0.25, 0.35, 0.45, 0.60])
@pytest.mark.parametrize("b", [0.05, 0.15, 0.25, 0.35, 0.45, 0.60])
@pytest.mark.parametrize("falta", [0.0, 0.0925])
def test_pano_curto_com_dobra_no_meio(a, b, falta):
    q, v = _pano((a, 0.7), (b, 0.0), falta=falta)
    # à esquerda da dobra cabe montante de 9 a a − 12 cm; à direita, de a + 12 a L − falta − 9 cm; o encontro dos tubos ainda tira 6 cm de cada lado dele
    dos_tubos = q.quebras[1]
    cabe = [x for x in np.arange(0.09, a + b - falta - 0.09 + 1e-9, 0.005) if abs(x - a) >= 0.12 - 1e-9 and abs(x - dos_tubos) >= 0.06 - 1e-9]
    if not cabe:
        try:
            meio, = q.montantes(v)                           # sem lugar entre as pontas, o meio, se ficar longe da dobra
        except cj.ConjuntoInvalido as erro:
            assert "não tem lugar para um montante" in str(erro)
            return
        assert meio == pytest.approx((a + b) / 2)
        cabe = [meio]
    onde = q.montantes(v)
    assert onde and all(abs(x - a) >= 0.12 - 1e-6 and abs(x - dos_tubos) >= 0.06 - 1e-6 for x in onde)
    assert all(d - c >= 0.16 - 1e-6 for c, d in zip(onde, onde[1:]))
    assert onde[0] >= cabe[0] - 0.006 and onde[-1] <= cabe[-1] + 0.006


# ---------------------------------------------------------------------------------------------------- montante na alma do U
P4 = ((0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0))


def _quadra(perfil: str = 'U 10" × 22,77', para_dentro: bool = False, **v):
    """Quatro vigas em volta de um piso, com o guarda-corpo em três; `para_dentro`: as costas do U viradas para o piso."""
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", 3.4, 3.4, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    for k, (x, y) in enumerate(P4, 1):
        e.pilares.append(el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id, lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    for k in range(4):
        a, b = (k, (k + 1) % 4)[::-1 if para_dentro else 1]
        pavs[1].vigas.append(el.Viga(nome=f"V{k + 1}", pontos=[P4[a], P4[b]], perfil=perfil, apoios=[e.pilares[a].id, e.pilares[b].id]))
    return p, e, _por(e, cj.GUARDA_CORPO, base=[x.id for x in pavs[1].vigas[:3]], **{"fixacao": cj.NA_ALMA, **v})


@pytest.mark.parametrize("para_dentro", [False, True])
def test_montante_na_alma_do_u(para_dentro):
    _p, e, g = _quadra(para_dentro=para_dentro)
    q = _pecas(e, g)
    # as costas do U 10" ficam a 33 mm do eixo; mais a placa de 12,5 e meio tubo de 50: 70,5 mm
    fora = (-1 if para_dentro else 1) * (secao('U 10" × 22,77').b / 2 + 0.0125 + 0.025)
    da_v1, dela = (("3", "fim") if para_dentro else ("1", "inicio"))                # a linha segue o rumo das vigas
    assert all(b.inicio[1] == pytest.approx(-fora) for k, b in q.items() if k.startswith(f"{da_v1}.M"))
    assert all(b.inicio[0] == pytest.approx(5.0 + fora) for k, b in q.items() if k.startswith("2.M"))
    # os corrimãos se encontram no canto deslocado
    no_canto = "inicio" if para_dentro else "fim"
    assert getattr(q[f"{da_v1}.CM"], no_canto)[:2] == pytest.approx((5.0 + fora, -fora))
    assert getattr(q["2.CM"], dela) == pytest.approx(getattr(q[f"{da_v1}.CM"], no_canto))
    # o rodapé fica do lado das mesas
    assert (q[f"{da_v1}.RD1"].origem[1] + fora) * fora > 0
    assert sem_contato(e) == []
    assert all(len(x.ids) == 2 for k, grupo in q.items() if ".PM" in k for x in pa.pegas(e, grupo))
    viga = e.pavimentos[-1].vigas[0].id
    assert not [k for k, x in q.items() if k.startswith((f"{da_v1}.PL", f"{da_v1}.RD")) and _entra(e, x, viga)]


def test_ligacao_do_montante_na_alma_a_mao():
    poste, u = secao("TQ 50 × 3,00"), secao('U 10" × 22,77')
    r = le.montante_na_alma(2.0, 1.8, 50.0, 80.0, 105.0, 12.5, '1/2"', poste, 5.0, 485.0, A36, u, A36)
    # 2,0 kN·m entre filas a 160 mm: 12,5 kN em cada uma, 6,25 por parafuso, mais 1,8/4
    assert _uma(r, "Parafusos do montante").sd == pytest.approx(6.70)
    assert _uma(r, "Parafusos do montante").rd == pytest.approx(0.75 * math.pi * 12.7 ** 2 / 4 * 825 / 1350)
    # solda: dois filetes de 210 mm: W = 210²/3 = 14700; 2e6/14700 + 1800/420
    assert _uma(r, "Solda do montante").sd == pytest.approx(136.054 + 4.286, rel=1e-4)
    # placa: b = 50 − 25 = 25 e p = min(43,75; 25) + min(43,75; 80) = 68,75
    assert _uma(r, "Flexão da placa do montante").rd == pytest.approx(12.5 ** 2 * 68.75 * 400 / (4 * (25 - 6.35) * 1.10) / 1000)
    # alma: vão entre os meios das mesas de 254 − 11,1 = 242,9; da fila à mesa, 41,45; reação de 2000/242,9 + 0,9 = 9,134 kN; faixa de 100 + 82,9
    vao = 1000 * (u.h - u.tf)
    c = _uma(r, "Flexão da alma do apoio")
    assert c.sd == pytest.approx((2000 / vao + 0.9) * (vao / 2 - 80) / 1000)
    assert c.rd == pytest.approx((100 + vao - 160) * (1000 * u.tw) ** 2 / 4 * 250 / 1.10 / 1e6)
    # a porca contra a alma: 0,6 · π · 19,05 · tw · 400/1,35
    assert _uma(r, "Alma do apoio atravessada pela porca").rd == pytest.approx(0.6 * math.pi * 19.05 * 1000 * u.tw * 400 / 1.35 / 1000)


def test_montante_na_alma_entra_na_verificacao_e_na_torcao_da_viga():
    p, e, g = _quadra()
    v, r = _resolver(p, e)
    pior = next(x for x in r.perfis if x.nome.startswith("GC1") and ".M" in x.nome)
    casos = {x.nome: x for x in pior.verificacoes}
    assert {"Flexão da alma do apoio", "Parafusos do montante", "Solda do montante", "Flexão da placa do montante"} <= set(casos)
    # vão de 1,20 m, 1,0 kN/m com 1,5; do centro da placa, no eixo da viga, ao eixo do corrimão: 1,10 − 0,0211 + 0,127 = 1,2059 m
    assert casos["Flexão no pé do montante"].solicitante == pytest.approx(1.5 * 1.20 * (1.10 - 0.0211 + 0.127), rel=1e-3)
    # a viga gira com ela: V1 está entre as que recebem a torção
    assert e.pavimentos[-1].vigas[0].id in v.corrimao.somados
    # sem um parafuso, a ligação não se verifica
    q = _pecas(e, g)
    q["1.PM1"].lugares.pop()
    assert le.do_montante(e, g, cj.conferir(g.tipo, g.parametros), "1.M1", q["1.M1"], next(a for a in mg._apoios(g, e.barras_metalicas, e, e.conjuntos_metalicos)), 1.0, 1.0, 1.0,  # noqa: SLF001
                          {x.id: x for x in q.values()}, lambda _p: A36, 1.5) == ([], ["a placa, os quatro parafusos ou a solda do montante não estão no modelo"])


def test_onde_o_montante_na_alma_nao_vai():
    with pytest.raises(cm.ComandoRecusado, match="só vai na alma de um perfil U"):
        _quadra("W 250 × 32,7")
    with pytest.raises(cm.ComandoRecusado, match="tubo quadrado ou retangular"):
        _quadra(montante="TC 48,30 × 3,00")
    with pytest.raises(cm.ComandoRecusado, match="é baixa para duas filas"):
        _quadra("U 75 × 40 × 3,00")
    _p, e, c = _de_vies("aço", 0.0)
    with pytest.raises(cm.ComandoRecusado, match="os degraus ocupam as costas do U"):
        _por(e, cj.GUARDA_CORPO, base=[c.barras["LE1"]], fixacao=cj.NA_ALMA)


@pytest.mark.parametrize("desvio", [0.03, -0.03])
def test_corrimao_afastado_do_eixo_fecha_no_canto(desvio):
    _p, e, g = _quadra("W 250 × 32,7", fixacao=cj.EM_CIMA, desvio=desvio)
    q = _pecas(e, g)
    assert q["2.CM"].inicio == pytest.approx(q["1.CM"].fim)
    assert q["1.CM"].fim[:2] == pytest.approx((5.0 - desvio, desvio))
    assert sem_contato(e) == []


def test_cb_no_trecho_menor_que_o_passo_das_estacoes():
    """Momento em linha reta de −4 (x = 3,5) a 0 (x = 4,0) e trecho de 3,8 a 4,0, só com a estação da ponta: Mmax = 1,6; quartos 1,2, 0,8 e 0,4:
    Cb = 12,5 · 1,6/(2,5 · 1,6 + 3 · 1,2 + 4 · 0,8 + 3 · 0,4) = 20/12 = 1,667, para baixo de 0,05 em 0,05. Sem estação nenhuma, o mesmo."""
    from estructo.aco import verificacao_edificio as ve
    assert ve._cb(secao("W 310 × 38,7"), np.array([3.0, 3.5, 4.0]), np.array([-1.0, -4.0, 0.0]), 3.8, 4.0) == pytest.approx(1.65)
    assert ve._cb(secao("W 310 × 38,7"), np.array([3.5, 4.0]), np.array([-4.0, -4.0]), 3.6, 3.9) == pytest.approx(1.0)


def test_escada_de_vies_com_trecho_curto_na_longarina_verifica():
    """O último trecho da longarina, de 0,30 m, é menor que o passo das estações: o edifício ficava sem verificação."""
    p, e = _galpao(2)
    e.pavimentos[-1].vigas.append(el.Viga(nome="V9", pontos=[(0.0, 0.0), (12.0, 0.0)], apoios=[e.pilares[0].id, e.pilares[1].id], b=0.20, h=0.50))
    a = math.radians(14.0)
    _por(e, cj.ESCADA, [(6 + 7 * math.sin(a), -7 * math.cos(a), 0.0), (6.0, 0.0, 6.0)], largura=0.80, ultimo=True, t_topo=8.0)
    r = _resolver(p, e)[1]
    assert any("Flexão" in v.nome for x in r.perfis if x.nome.startswith("ES1") for v in x.verificacoes)
