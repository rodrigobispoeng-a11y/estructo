"""PRE.23o (26/12/2026, D-4108): o piso ligado ao topo do pilar pré-moldado que termina nele. Oráculos: contas à mão nas docstrings."""
import copy
import math
import sys
from dataclasses import replace
from pathlib import Path

import pytest
from shapely.geometry import LineString, Polygon, box

from estructo.aplicacoes import detalhar, ligacoes_do_pilar, pilares_do_modelo
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.aplicacoes import trelicada_desenho as td
from estructo.colisao import colocacao, propostas
from estructo.desenho import documento as dd
from estructo.geometria import solidos
from estructo.lajes import diafragma_armadura as da
from estructo.lajes import diafragma_pre as dg
from estructo.modelo import NivelAuxiliar
from estructo.modelo import elementos as el
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.modelo import pre_moldado as pm
from estructo.modelo import topo_na_capa

sys.path.append(str(Path(__file__).resolve().parents[1] / "tools" / "bench"))
from capturar_pre23j import XS, montar  # noqa: E402

FYD = 50.0 / 1.15                                            # kN/cm²


@pytest.fixture(scope="module")
def galpao():
    """Dois pisos, pilares de 50 × 50 que terminam na cobertura (nível 9,00), capa de 5 cm C30 e pilar C40."""
    projeto, e = montar(parede=0.50)
    lista = dg.do_modelo(projeto, e)
    return projeto, e, lista, da.do_edificio(projeto, e, lista)


def _pilar(e, nome):
    return next(p for p in e.pilares if p.nome == nome)


def _na_cobertura(projeto, e, lista, nome="P2"):
    return next(x for x in da.do_edificio(projeto, e, lista)[-1].ligacoes if x.nome == nome)


def _com_forca(e, lista, nome, *casos):
    alvo = _pilar(e, nome).id
    return [replace(d, por_pilar=tuple((k, casos if k == alvo else f) for k, f in d.por_pilar)) for d in lista]


def _com_capa_de(e, capa):
    e = copy.deepcopy(e)
    for laje in e.pavimentos[-1].lajes:
        laje.nervura.capa = capa
    return e


# --- contas ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("n, v, lados, area", [
    (43.478, 0.0, 1, 1.6667),        # face: 43,478/43,478 = 1,00; topo: 43,478/(0,6 · 43,478) = 1,667
    (0.0, 52.174, 1, 2.0),           # as duas dão 52,174/26,087 = 2,00
    (-43.478, 26.087, 1, 2.0),       # face: 1,00 + 1,00; topo: √(43,478² + 26,087²)/26,087 = 1,94
    (43.478, -52.174, 2, 2.0),       # face, de cada lado: 1,00 + 1,00; topo: 67,92/26,087/2 = 1,30
    (130.434, 0.0, 2, 3.0),          # face: a tração toda num lado, 3,00; topo: 5,00/2 = 2,50
])
def test_aco_de_cada_lado(n, v, lados, area):
    assert da.as_no_topo(n, v, lados) == pytest.approx(area, abs=1e-3)


def test_comprimento_de_corte():
    """ø8: eixo da dobra a 24 mm. 35 + 2,5 + 40 − (2 − π/2) · 2,4 = 76,5 → 77 cm, 42 para fora do topo."""
    x = da.EsperaDoTopo(0.1, 0.1, "u", 1.0, 8.0, 0.35, 0.025, 0.40)
    assert x.comprimento == pytest.approx(0.77) and x.para_fora == pytest.approx(0.42)


def test_barras_da_cobertura(galpao):
    """P4, no canto: laje de um lado só. lb do ø8 na capa C30: 2 · 434,8/3,26 = 267 mm → 30 cm; no pilar C40, concretado deitado (0,7): 2 · 434,8/2,76 = 315 mm
    → 35 cm. Aba: 10 + 30 = 40 cm. Barras a 10 cm das faces; 2 ø8 = 1,005 cm²."""
    _p, e, lista, (_piso, cob) = galpao
    assert len(cob.ligacoes) == 8 and not any(x.motivo for x in cob.ligacoes) and not any("não detalhada" in a for a in cob.avisos)
    x = next(x for x in cob.ligacoes if x.nome == "P4")
    casos = [f for d in lista if d.pavimento_id == cob.pavimento_id for k, fs in d.por_pilar if k == x.pilar_id for f in fs]
    ao_longo = 0 if x.eixo == "u" else 1
    assert x.necessaria == pytest.approx(max(max((abs(f[ao_longo]) + abs(f[1 - ao_longo]) / 0.6) / FYD, math.hypot(*f) / 0.6 / FYD) for f in casos))
    assert x.necessaria <= 2 * math.pi * 0.16
    assert (x.eixo, x.n, x.phi, x.passa, x.bainhas) == ("u", 2, 8.0, False, ())
    assert [(q.u, q.v, q.sentido) for q in x.esperas] == [(0.1, 0.1, -1.0), (0.1, 0.4, -1.0)]
    assert {(q.embutida, q.altura, q.aba, q.comprimento) for q in x.esperas} == {(0.35, 0.025, 0.40, 0.77)}


def test_abas_dentro_da_laje(galpao):
    projeto, e, _l, (_piso, cob) = galpao
    from estructo.aplicacoes.diafragma_desenho import _Desenho
    tudo = dg.Piso(e, e.pavimentos[-1], 1).tudo
    folha = _Desenho(e, e.pavimentos[-1], cob, 50)
    for x in cob.ligacoes:
        q = _pilar(e, x.nome)
        fora = [LineString(s).difference(Polygon(solidos.solidos_do_pilar(e, q)[0].contorno)) for s in folha._abas(q, x)]
        assert len(fora) == x.n and all(tudo.covers(s.buffer(da.COBRIMENTO - 0.001, cap_style=2)) and s.length == pytest.approx(0.30) for s in fora)


def test_laje_dos_dois_lados(galpao):
    """Pilar no meio da L1, 130,434 kN só em u, com ø8 (0,503 cm²), o único que dobra na capa de 5 cm. Barras em u: 130,434/43,478 = 3,00 cm² de cada lado,
    6 ø8. Barras em v: a força fica de través, 130,434/(2 · 0,6 · 43,478) = 2,50 cm² de cada lado, 5 ø8 (2,51): menos aço, 10 barras a 30/4 = 7,5 cm."""
    projeto, e, lista, _a = galpao
    e = copy.deepcopy(e)
    p2 = _pilar(e, "P2")
    p2.x, p2.y = (XS[0] + XS[1]) / 2, 4.5
    x = _na_cobertura(projeto, e, _com_forca(e, lista, "P2", (130.434, 0.0)))
    assert (x.passa, x.phi, x.n, x.eixo) == (True, 8.0, 10, "v") and x.necessaria == pytest.approx(5.0, abs=1e-3)
    assert sorted({(q.v, q.sentido) for q in x.esperas}) == [(0.1, -1.0), (0.4, 1.0)]
    assert sorted({q.u for q in x.esperas}) == pytest.approx([0.10, 0.175, 0.25, 0.325, 0.40])


def test_bitola_pela_capa(galpao):
    """A dobra, com o eixo a 3 φ, cabe na metade da capa: 4 cm → 20 mm, só ø6,3 (18,9); 8 cm → 40 mm, ø12,5 (37,5); 3 cm → nenhuma. O topo desce com a capa."""
    projeto, e, lista, _a = galpao
    fina = _com_capa_de(e, 0.04)
    assert _na_cobertura(projeto, fina, lista).phi == 6.3
    assert max(p.z1 for p in topo_na_capa.solidos(fina, _pilar(fina, "P2"))) == pytest.approx(8.96)
    grossa = _na_cobertura(projeto, _com_capa_de(e, 0.08), _com_forca(e, lista, "P2", (0.0, 150.0)))
    assert not grossa.motivo and grossa.phi in (8.0, 10.0, 12.5) and grossa.esperas[0].altura == 0.04
    assert "use pelo menos 4 cm" in _na_cobertura(projeto, _com_capa_de(e, 0.03), lista).motivo


def test_o_que_nao_se_detalha(galpao):
    """Biela da capa C30 de 5 cm: 254,6 kN/m · 0,50 = 127 kN de um lado só; 300 kN nas duas direções não passam."""
    projeto, e, lista, _a = galpao
    assert _na_cobertura(projeto, e, _com_forca(e, lista, "P2", (300.0, 300.0))).motivo.startswith("o concreto da capa encostado")
    # a força de través maior manda na biela mesmo quando o aço vem de outro caso
    assert _na_cobertura(projeto, e, _com_forca(e, lista, "P2", (290.0, 290.0), (5.0, 300.0), (300.0, 5.0))).motivo.startswith("o concreto da capa encostado")
    baixo = copy.deepcopy(e)
    _pilar(baixo, "P2").desnivel_topo = 0.30
    assert "não está no fundo da capa" in _na_cobertura(projeto, baixo, lista).motivo
    repetido = copy.deepcopy(e)
    repetido.pavimentos[-1].repeticoes = 2
    assert "numa das repetições" in _na_cobertura(projeto, repetido, lista).motivo


# --- peça ------------------------------------------------------------------------------------------------------------------
def test_a_peca_para_no_fundo_da_capa_e_o_calculo_nao(galpao):
    """Da base do cálice, 0,60 abaixo do nível 0,00, ao fundo da capa, 8,95: 9,55 m. O lance do cálculo segue até 9,00."""
    projeto, e, _l, _a = galpao
    pilares = [x for x in pc.pecas(e, projeto.criterios) if x.elemento == pc.PILAR]
    assert {round(x.comprimento, 4) for x in pilares} == {9.55}
    q = _pilar(e, "P1")
    assert max(p.z1 for p in solidos.solidos_do_pilar(e, q)) == pytest.approx(9.0)
    # no 3D o concreto da capa em cima do pilar vai com ele: o contorno das lajes e das vigas não cobre os pilares de canto
    assert max(p.z1 for p in solidos._pilar_na_vista(e, q)) == pytest.approx(9.0)


def test_onde_o_topo_fica_como_esta(galpao):
    _p, e, _l, _a = galpao

    def topo(e):
        return max(p.z1 for p in topo_na_capa.solidos(e, _pilar(e, "P1")))
    assert topo(_com_capa_de(e, 0.0)) == pytest.approx(9.0)
    for digitado, z in ((0.30, 8.70), (0.05, 8.95), (-0.50, 9.50), (0.02, 8.95)):
        outro = copy.deepcopy(e)
        _pilar(outro, "P1").desnivel_topo = digitado
        assert topo(outro) == pytest.approx(z)
    longe = copy.deepcopy(e)
    _pilar(longe, "P1").x -= 3.0                                # a laje não chega nele
    assert topo(longe) == pytest.approx(9.0)
    moldado = copy.deepcopy(e)
    moldado.tipo_estrutura = next(t for t in pm.TIPOS_ESTRUTURA if t != pm.PRE_MOLDADA)
    assert topo(moldado) == pytest.approx(9.0)


def test_lajes_diferentes_em_volta_ou_pilar_em_cima(galpao):
    """Não há um fundo de capa só para o topo do pilar parar nele: fica no nível do piso, e a ligação sai com o motivo."""
    projeto, e, lista, _a = galpao

    def rebaixada(e):
        e.pavimentos[-1].lajes[1].rebaixo = 0.30

    def capa_maior(e):
        e.pavimentos[-1].lajes[1].nervura.capa = 0.08

    def nivel_auxiliar(e):
        e.pavimentos[-1].niveis_auxiliares = [NivelAuxiliar(1, 0.30)]
        for laje in e.pavimentos[-1].lajes:
            laje.nivel_auxiliar = 1
    for mudar in (rebaixada, capa_maior, nivel_auxiliar):
        outro = copy.deepcopy(e)
        mudar(outro)
        assert max(p.z1 for p in topo_na_capa.solidos(outro, _pilar(outro, "P2"))) == pytest.approx(9.0), mudar.__name__
    outro = copy.deepcopy(e)
    rebaixada(outro)
    assert max(p.z1 for p in topo_na_capa.solidos(outro, _pilar(outro, "P1"))) == pytest.approx(8.95)     # só a L1 chega nele
    em_cima = copy.deepcopy(e)
    p2 = _pilar(em_cima, "P2")
    p2.morre_pavimento_id = em_cima.pavimentos[1].id
    el.sincronizar_lances(em_cima, p2)
    de_cima = copy.deepcopy(_pilar(e, "P2"))
    de_cima.id, de_cima.nome, de_cima.nasce_pavimento_id = "de-cima", "P2B", em_cima.pavimentos[1].id
    el.sincronizar_lances(em_cima, de_cima)
    em_cima.pilares.append(de_cima)
    assert max(p.z1 for p in topo_na_capa.solidos(em_cima, p2)) == pytest.approx(4.5)
    x = next(x for x in da.do_edificio(projeto, em_cima, lista)[0].ligacoes if x.nome == "P2")
    assert "outro pilar em cima dele" in x.motivo and not x.esperas


def test_mudar_a_capa_avisa_que_a_armadura_mudou(galpao, pranchas):
    from estructo.bim import posicao_detalhe as psd
    _p, e, _l, _a = galpao
    ap = pranchas[0].aplicacao
    [antes], [depois] = (psd._posicao_das_pecas(x, ap)["elementos"] for x in (e, _com_capa_de(e, 0.08)))
    assert (antes["lances"][0][1], depois["lances"][0][1]) == pytest.approx((8.95, 8.92))


# --- pranchas --------------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def pranchas(galpao):
    projeto, e, lista, _a = galpao
    p4 = _pilar(e, "P4").id
    esforcos = [x for x in pilares_do_modelo.esforcos_do_dimensionamento(projeto, e)[0] if x.pilar == p4]
    [armacao] = pa.documentos(e, esforcos, ligacoes=ligacoes_do_pilar.do_modelo(projeto, e, diafragmas=lista))[0]
    docs, avisos = detalhar.gerar(projeto, e, ("diafragma", "pecas"), diafragmas=lista)
    return armacao, docs, avisos


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def test_forma_do_pilar(pranchas):
    _arm, docs, _av = pranchas
    forma = next(d for d in docs if d.nome.startswith("P4"))
    textos = _textos(forma)
    assert {"Topo", "2 barras ø 8", "42 cm para fora do topo", "Dobrar na obra, para o lado da seta"} <= set(textos)
    # os espelhados não saem na mesma forma: a barra dobra para lados diferentes
    assert not any("P1" in d.nome and "P4" in d.nome for d in docs)


def test_armacao_do_pilar(pranchas):
    """2 barras a mais que as da peça, com a última marca, na prancha e no quadro de ferros."""
    armacao, _d, _av = pranchas
    esperas = [o.ferro for o in armacao.objetos if o.ferro is not None and o.ferro.bitola == 8.0]
    marcas = {o.ferro.marca for o in armacao.objetos if o.ferro is not None}
    assert [(x.quantidade, x.marca) for x in esperas] == [(2, max(marcas))]
    assert sum(math.dist(p, q) for p, q in zip(esperas[0].pontos, esperas[0].pontos[1:])) > 0.0
    assert any("dobrar na obra" in t for t in _textos(armacao))


def test_ferros_em_3d(pranchas):
    """As duas em L, do topo − 35 cm ao meio da capa, sem encontrar as outras barras (só o cobrimento da nervura do estribo, C3)."""
    c = colocacao.do_documento(pranchas[0])
    das_esperas = [b for b in c.barras if b.bitola == 8.0]
    assert len(das_esperas) == 2
    for b in das_esperas:
        z = [p[2] for p in b.pontos]
        assert (min(z), max(z)) == pytest.approx((9.55 - 0.35, 9.55 + 0.025))
        assert math.dist(b.pontos[-2], b.pontos[-1]) == pytest.approx(0.40)
    itens = propostas.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens
    assert {(i[0] if isinstance(i, tuple) else i.ocorrencia).classe for i in itens} <= {"C3"}


def test_planta_do_diafragma(pranchas):
    """O aço é da prancha do pilar: na da cobertura as barras são só linhas, sem posição."""
    _arm, docs, avisos = pranchas
    cob = next(d for d in docs if d.nome.startswith("Cobertura - "))
    assert {round(math.dist(*o.ferro.pontos), 2) for o in cob.objetos if o.ferro is not None} == {12.0, 6.6, 9.54}      # só as barras de borda
    titulos = [t for t in _textos(cob) if t.startswith("LIGAÇÃO")]
    assert len(titulos) == 4 and all(t.startswith("LIGAÇÃO NO TOPO: ") for t in titulos)
    assert {o.anotacao.altura_texto for o in cob.objetos if o.anotacao is not None and (o.anotacao.texto or "").startswith("LIGAÇÃO")} == {4.0}
    assert not any("termina neste piso" in a for a in avisos)


def test_textos_nao_se_encostam_e_documentos_validos(pranchas):
    armacao, docs, _av = pranchas
    for doc in (armacao, *docs):
        assert dd.validar(doc) == []
        if doc is armacao or "Montagem" in doc.nome:
            continue
        caixas = [(o.anotacao.texto, box(*td._caixa(o.anotacao, doc.escala / 1000.0))) for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
        assert [(a, b) for i, (a, p) in enumerate(caixas) for b, q in caixas[i + 1:] if p.intersection(q).area > 1e-6] == []
