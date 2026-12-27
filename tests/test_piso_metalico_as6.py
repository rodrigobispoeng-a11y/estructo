"""AS.6: o piso de grade e de chapa xadrez sobre as vigas. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import copy
import math
from collections import Counter

import pytest

from estructo.aco import fabricacao as fb
from estructo.aco import pisos
from estructo.aco import verificacao_edificio as ve
from estructo.aplicacoes import exportar_cnc
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import pisos_metalicos as pc
from estructo.cargas import somatorios as som
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import ERRO, Edificio, Material, Pavimento, Projeto, validar
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_piso as mp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import pre_moldado as pm
from tests.test_barras_no_portico_met20c2 import _snap
from tests.test_macros_metalicas_met20d import _por

COTA = 3.0
CANTOS = [(0.0, 0.0, COTA), (6.0, 0.0, COTA), (6.0, 4.0, COTA), (0.0, 4.0, COTA)]
PERFIL = "W 200 × 15,0"                                  # b = 100 mm
G_ACO = 77.0                                             # kN/m³, o peso específico do aço do programa


def _mezanino(xs=(0.0, 1.5, 3.0, 4.5, 6.0)):
    """Vigas de 4 m na direção y, uma em cada `xs`, com a face de cima a 3,00 m; sem pilar no caminho do piso."""
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", COTA, COTA, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    p = Projeto(edificios=[e], materiais=[Material("C30", 30.0)])
    for k, x in enumerate(xs, 1):
        ids = []
        for y in (-0.5, 4.5):
            q = el.Pilar(nome=f"P{len(e.pilares) + 1}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id,
                         lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")])
            e.pilares.append(q)
            ids.append(q.id)
        pavs[1].vigas.append(el.Viga(nome=f"V{k}", pontos=[(x, -0.5), (x, 4.5)], perfil=PERFIL, apoios=ids))
    return p, e


def _abertura(x0, y0, x1, y1):
    return [(x0, y0, COTA), (x1, y0, COTA), (x1, y1, COTA), (x0, y1, COTA)]


def _pecas(e, c) -> dict:
    por_id = {x.id: x for x in e.chapas_metalicas}
    return {k: por_id[i] for k, i in c.criadas.items() if i in por_id and pc.E_PECA.fullmatch(k)}


def _peso(e, c) -> float:
    """kN de tudo o que é chapa na macro, pela área e pelo cheio de cada uma."""
    por_id = {x.id: x for x in e.chapas_metalicas}
    return sum(por_id[i].area * por_id[i].espessura / 1000 * por_id[i].cheio * G_ACO for i in c.criadas.values() if i in por_id)


def _resolvido(e, c):
    return mp.resolver(c, cj.conferir(c.tipo, c.parametros), e)


# --- divisão ------------------------------------------------------------------------------------------------------------------------
def test_quatro_tiras_iguais_com_as_portantes_de_viga_a_viga():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS)
    q = _pecas(e, c)
    # vigas em y: o vão corre em x. 4,00 m em peças de até 1,00 com 5 mm entre elas: (4000 + 5)/(1000 + 5) = 3,99 → 4 de (4000 − 15)/4 = 996,25
    assert set(q) == {"PL1.1", "PL2.1", "PL3.1", "PL4.1"}
    for x in q.values():
        assert x.medidas == (pytest.approx(6.0), pytest.approx(0.99625))
        assert abs(x.u[0]) == pytest.approx(1.0) and x.grade
        # a grade de 30 mm assenta na mesa: o plano do meio dela fica a 3,000 + 0,015
        assert x.origem[2] == pytest.approx(3.015)


def test_medida_cheia_e_sobra():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS, divisao=cj.MEDIDA_E_SOBRA, largura=1.2)
    # 3 × 1200 + 3 × 5 = 3615; sobram 385
    assert sorted(round(1000 * x.medidas[1]) for x in _pecas(e, c).values()) == [385, 1200, 1200, 1200]


def test_emenda_so_em_cima_de_viga():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS, comprimento=4.0)
    # até 4,00 m a viga mais longe é a de x = 3,00 (a de 4,50 passa): duas peças de 3000 − 2,5
    q = _pecas(e, c)
    assert len(q) == 8 and all(x.medidas[0] == pytest.approx(2.9975) for x in q.values())
    with pytest.raises(cm.ComandoRecusado, match="não alcança viga"):
        _por(e, cj.PISO, CANTOS, comprimento=1.2)


def test_o_vao_corre_para_o_lado_das_vigas_e_se_pode_forcar():
    _p, e = _mezanino()
    girado = [(CANTOS[k][0], CANTOS[k][1], COTA) for k in (1, 2, 3, 0)]              # o primeiro lado agora é y
    q = _pecas(e, _por(e, cj.PISO, girado))
    assert all(abs(x.u[0]) == pytest.approx(1.0) for x in q.values())
    with pytest.raises(cm.ComandoRecusado, match="nesta direção"):
        _por(e, cj.PISO, CANTOS, direcao=cj.NA_VERTICAL)


def test_viga_mais_baixa_nao_apoia():
    _p, e = _mezanino()
    e.pavimentos[1].vigas[2].dfs = 0.05                       # a do meio desce 5 cm
    c = _por(e, cj.PISO, CANTOS)
    s = _resolvido(e, c)
    assert [round(x.s, 3) for x in s.apoios] == [0.0, 1.5, 4.5, 6.0]
    assert max(b - a for p in s.pecas for f in p.faixas for a, b in f.vaos) == pytest.approx(3.0)


# --- aberturas e recortes -----------------------------------------------------------------------------------------------------------
def test_abertura_recorta_e_leva_rodape():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.5, 1.2, 3.0, 1.8)])
    q = _pecas(e, c)
    # tudo dentro da segunda tira (de 1,00125 a 1,9975): ela se parte em duas ao longo do vão, pelo meio da abertura (y = 1,50)
    assert len(q) == 5
    s = _resolvido(e, c)
    fora = sum(p.forma.area for p in s.pecas)
    # 4 tiras × 6,00 × 0,99625 menos a abertura de 1,50 × 0,60, menos a folga de 5 mm nos 4,50 m do corte pelo meio
    assert fora == pytest.approx(4 * 6.0 * 0.99625 - 0.9 - 4.5 * 0.005)
    rodapes = [x for x in e.chapas_metalicas if "R" in x.nome.rpartition(".")[2]]
    # cada metade tem o lado comprido e os dois curtos: 6 chapas, com 100 mm acima da grade de 30 → 130 de altura
    assert len(rodapes) == 6
    assert all(min(x.medidas) == pytest.approx(0.130) and x.espessura == 4.75 for x in rodapes)
    assert sum(x.medidas[0] for x in rodapes) == pytest.approx(2 * 1.5 + 2 * 0.595, abs=0.03)
    assert not [f for f in rodapes if pa.furos_da_chapa(e, f)]


def test_pilar_que_sobe_recorta_a_peca():
    p, e = _mezanino()
    alto = Pavimento("Cobertura", 6.0, 3.0, "Cobertura")
    e.pavimentos[1].tipo = "Tipo"
    e.pavimentos.append(alto)
    # HP 250 × 62,0: 246 de altura por 256 de mesa, no eixo da viga de x = 3,00
    e.pilares.append(el.Pilar(nome="PX", x=3.0, y=2.5, nasce_pavimento_id=e.pavimentos[1].id, morre_pavimento_id=alto.id,
                              lances=[el.LancePilar(alto.id, perfil="HP 250 × 62,0")]))
    c = _por(e, cj.PISO, CANTOS, folga_pilar=20.0)
    falta = 4 * 6.0 * 0.99625 - sum(q.forma.area for q in _resolvido(e, c).pecas)
    corte = (0.246 + 0.04) * (0.256 + 0.04)
    assert corte <= falta <= corte + 6.0 * 0.005 + 1e-6      # mais a folga onde a peça se divide em volta dele
    # a faixa que perdeu a viga do meio atrás do pilar tem 29,6 cm: o resto da peça segura, e a macro não avisa
    assert not [a for a in _resolvido(e, c).avisos if "borda" in a]


def test_abertura_larga_sem_viga_na_borda_avisa():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(2.0, 1.1, 2.8, 1.9)])
    # de 1,5 a 2,0 e de 2,8 a 3,0 a peça vai em balanço, com outra viga atrás: assenta
    s = _resolvido(e, c)
    assert not s.avisos
    assert {(0.5, 1.5), (0.2, 1.5)} <= {(round(b, 3), round(L, 3)) for p in s.pecas for f in p.faixas for b, L in f.balancos}
    # de 1,0 a 3,2 a faixa da esquerda só pisa na viga de 0: 0,3975 m em cada metade da tira partida (0,80 − 0,005)/2
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.0, 1.1, 3.2, 1.9)], requadro=cj.SEM_REQUADRO)
    (aviso,) = _resolvido(e, c).avisos
    assert "borda sem apoio de até 0,40 m" in aviso


# --- fixação e peso -------------------------------------------------------------------------------------------------------------------
def test_grampos_da_grade_passam_entre_as_barras_e_apertam():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS)
    # 4 peças × 5 vigas; em cada apoio 2 × 60 mm de borda deixam 876 mm: ⌈876/600⌉ + 1 = 3 grampos
    grupos = [x for x in e.parafusos_metalicos]
    assert sum(len(g.lugares) for g in grupos) == 4 * 5 * 3
    for g in grupos:
        for p in pa.pegas(e, g):
            # a chapinha de 4,75, a grade de 30 e a mesa de 5,2 do W 200 × 15,0
            assert 1000 * p.espessura == pytest.approx(4.75 + 30.0 + 5.2, abs=0.05)
    assert not [q for q in _pecas(e, c).values() if pa.furos_da_chapa(e, q)]
    for q in _pecas(e, c).values():
        barras = [min(b for _a, b in f[0]) + 0.0025 for f in pa._da_grade(q) if max(a for a, _b in f[0]) - min(a for a, _b in f[0]) > 1.0]  # noqa: SLF001
        for g in grupos:
            for lugar in g.lugares:
                s, t, _n = q.no_plano(lugar)
                if 0 <= t <= q.medidas[1]:
                    assert min(abs(t - b) for b in barras) == pytest.approx(0.015, abs=1e-6)


def test_chapa_xadrez_soldada_com_o_peso_de_tabela():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, chapa="6,3 mm", largura=1.2, comprimento=3.0)
    q = _pecas(e, c)
    # 4000 em peças de até 1200: 4 de 996,25; emenda em x = 3,00
    assert len(q) == 8 and all(x.xadrez and not x.grade for x in q.values())
    assert not e.parafusos_metalicos
    soldas = [s for s in e.soldas_metalicas if s.uniao == ps.OBRA]
    assert {s.principal for s in soldas} == {v.id for v in e.pavimentos[1].vigas}
    # a da emenda segura as 8; as outras, as 4 do lado dela
    assert sorted(len(s.secundarias) for s in soldas) == [4, 4, 4, 4, 8]
    # 54 kg/m² × 7,85 kN/m³ do aço: a massa vem do cheio, 54/(0,0063 × 7850) = 1,0919
    x = next(iter(q.values()))
    assert ps.massa(e, ps.CHAPA, x) == pytest.approx(2.9975 * 0.99625 * 54.0, rel=1e-6)
    assert "Xadrez" in x.descricao


@pytest.mark.parametrize("piso", (cj.DE_GRADE, cj.DE_XADREZ))
def test_a_fabrica_conta_as_mesmas_pecas_e_o_mesmo_peso(piso):
    _p, e = _mezanino()
    antes = fb.fabricacao(e, ()).peso
    _por(e, cj.PISO, [*CANTOS, *_abertura(1.5, 1.2, 3.0, 1.8)], piso=piso, nervura=cj.SEM_NERVURA)
    f = fb.fabricacao(e, ())
    furos_nas_mesas = sum(len(g.lugares) for g in e.parafusos_metalicos) * math.pi * 0.0055 ** 2 * 0.0052 * 7850
    assert f.peso == pytest.approx(antes + sum(ps.massa(e, ps.CHAPA, x) for x in e.chapas_metalicas), abs=furos_nas_mesas + 1.0)
    assert not [a for a in f.avisos if "PM1" in a]
    # a peça com rodapé soldado é um conjunto; as outras vão soltas: 3 tiras inteiras e, na grade, os grampos
    assert sum(n for x, n in f.avulsas.items() if x.grade or x.xadrez) == 3
    # a grade se compra pronta; a xadrez sai do corte
    cortes = [x.descricao for x in exportar_cnc.linhas(e, (), f)]
    assert any("Xadrez" in d for d in cortes) == (piso == cj.DE_XADREZ) and not any("Grade" in d for d in cortes)


def test_viga_de_concreto_leva_chumbador():
    p, e = _mezanino()
    for v in e.pavimentos[1].vigas:
        v.perfil, v.b, v.h = "", 0.20, 0.40
    c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ)
    assert e.parafusos_metalicos and all(g.chumbador for g in e.parafusos_metalicos)
    assert not [s for s in e.soldas_metalicas if s.uniao == ps.OBRA] and _pecas(e, c)


# --- cargas ---------------------------------------------------------------------------------------------------------------------------
def test_carga_de_cada_viga_a_mao():
    p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS, permanente=0.5, variavel=3.0)
    area = 4 * 6.0 * 0.99625
    por_viga: dict[str, list] = {}
    for x in pc.cargas(e):
        por_viga.setdefault(x.id, []).append(x)
    ids = [v.id for v in e.pavimentos[1].vigas]
    # faixa de 0,75 nas pontas e de 1,50 no meio, em 4 × 0,99625 m de viga
    for i, faixa in zip(ids, (0.75, 1.5, 1.5, 1.5, 0.75)):
        assert sum(x.total("Variável") for x in por_viga[i]) == pytest.approx(3.0 * faixa * 3.985)
        assert all(x.variavel == pytest.approx(3.0 * faixa) for x in por_viga[i])
    assert sum(x.total("Permanente") for x in pc.cargas(e)) == pytest.approx(_peso(e, c) + 0.5 * area)
    # o somatório do pavimento e o pórtico levam o mesmo
    antes = _somas(p, _sem_piso(e))
    depois = _somas(p, e)
    assert depois["Variável"] - antes.get("Variável", 0.0) == pytest.approx(3.0 * area)
    assert depois["Permanente"] - antes.get("Permanente", 0.0) == pytest.approx(_peso(e, c) + 0.5 * area)
    s = _snap(p, e)
    compr = {b.id: b for b in s.barras}
    total = sum(-q.q[2] * (q.trecho[1] - q.trecho[0] if q.trecho else _comprimento(s, compr[q.barra_id])) for q in s.cargas if q.caso == "Variável")
    assert total == pytest.approx(3.0 * area)


def _reacao(p, e, caso) -> float:
    from estructo.analitico.solver.snapshot import resolver_snapshot
    return sum(x[2] for x in resolver_snapshot(_snap(p, e), caso).reacoes.values())


def _comprimento(s, b) -> float:
    from estructo.analitico.cargas import _Geometria
    return _Geometria(s).trecho(b.id)[2]


def _somas(p, e) -> dict:
    s = som.somar(p, e, e.pavimentos[1].id)
    saida: dict[str, float] = {}
    for q in s.parcelas:
        saida[q.caso] = saida.get(q.caso, 0.0) + q.total
    return saida


def _sem_piso(e):
    x = copy.deepcopy(e)
    x.conjuntos_metalicos, x.chapas_metalicas, x.parafusos_metalicos, x.soldas_metalicas = [], [], [], []
    return x


def test_carga_so_no_trecho_que_o_piso_ocupa():
    p, e = _mezanino()
    _por(e, cj.PISO, [(0.0, 0.0, COTA), (6.0, 0.0, COTA), (6.0, 1.0, COTA), (0.0, 1.0, COTA)], variavel=4.0)
    s = _snap(p, e)
    v3 = e.pavimentos[1].vigas[2]
    (x,) = [q for q in s.cargas if q.caso == "Variável" and q.origem[0].elemento_id == v3.id]
    # 4,0 kN/m² × 1,50 m de faixa em 1,00 m de viga, a partir de y = 0
    assert x.q[2] == pytest.approx(-6.0) and x.trecho[1] - x.trecho[0] == pytest.approx(1.0)
    # as reações somam a sobrecarga inteira, 4 × 6,00 × 1,00, e a viga aparece na verificação com ela
    assert _reacao(p, e, "Variável") == pytest.approx(24.0, rel=1e-3)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    assert {"Viga", "Peça de piso"} <= {x.tipo for x in r.perfis} and all(x.verificado for x in r.perfis)


def test_barra_solta_tambem_recebe():
    p, e = _mezanino((0.0, 3.0, 6.0))
    h = 0.200                                                # W 200 × 15,0: a face de cima do perfil a 3,00 m
    for x in (1.5, 4.5):
        cm.aplicar(e, cm.criar(e, bm.BarraMetalica(f"B{x:g}", inicio=(x, 0.0, COTA - h / 2), fim=(x, 4.0, COTA - h / 2), perfil=PERFIL)))
    c = _por(e, cj.PISO, CANTOS, variavel=2.0)
    s = _resolvido(e, c)
    assert [round(x.s, 3) for x in s.apoios] == [0.0, 1.5, 3.0, 4.5, 6.0]
    b = next(x for x in e.barras_metalicas if x.nome == "B1.5")
    assert sum(x.total("Variável") for x in pc.cargas(e) if x.id == b.id) == pytest.approx(2.0 * 1.5 * 3.985)


def test_o_piso_sem_viga_embaixo_e_avisado():
    p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS)
    for v in e.pavimentos[1].vigas:
        v.dfs = 0.30
    ((macro, perdido, sobrecarga),) = pc.sem_apoio(e)
    assert macro.id == c.id and perdido == pytest.approx(_peso(e, c))
    assert sobrecarga == pytest.approx(3.0 * 6.0 * 3.985)                 # quatro peças com três folgas de 5 mm
    assert any("sem viga embaixo" in d.mensagem for d in _snap(p, e).diagnosticos)


# --- verificação ----------------------------------------------------------------------------------------------------------------------
GAMAS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.50, "gama_variavel": 1.50, "flecha_viga": 350.0}


def test_grade_a_mao():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS, grade="25 × 5 / 30 × 100", variavel=3.0, permanente=0.2, concentrada=1.0)
    (r,) = pisos.verificar(e, GAMAS)
    por = {(v.nome, v.combinacao): v for v in r.verificacoes}
    # 5 × 25³/12 = 6510,4 mm⁴ e 5 × 25²/6 = 520,83 mm³ por barra; a cada 30 mm: 21,701 cm⁴/m e 17,361 cm³/m
    assert pisos.secao_da_grade("25 × 5 / 30 × 100") == (pytest.approx(21.701e-8, rel=1e-4), pytest.approx(17.361e-6, rel=1e-4))
    pp = _peso(e, c) / (4 * 6.0 * 0.99625)
    distribuida = (1.25 * pp + 1.5 * 0.2 + 1.5 * 3.0) * 1.5 ** 2 / 8
    # 1 kN em 6 barras (18 cm): 1,5 × 1 × 1,5/4 ÷ 0,18 = 3,125, mais a permanente
    concentrada = (1.25 * pp + 1.5 * 0.2) * 1.5 ** 2 / 8 + 3.125
    (flexao,) = [v for k, v in por.items() if k[0] == "Flexão do piso"]
    assert flexao.solicitante == pytest.approx(max(distribuida, concentrada))
    assert flexao.resistente == pytest.approx(17.361e-6 * 250e3 / 1.10, rel=1e-4)
    (flecha,) = [v for k, v in por.items() if k[0] == "Flecha do piso"]
    # 5qL⁴/(384EI), com EI = 200 000 MPa × 21,701 cm⁴ = 43,40 kN·m² por metro
    assert flecha.solicitante == pytest.approx(5 * (pp + 3.2) * 1.5 ** 4 / 384 / 43.403 * 1000, rel=1e-4)
    assert flecha.resistente == pytest.approx(1500 / 350)


def test_chapa_a_mao():
    _p, e = _mezanino((0.0, 0.75, 1.5, 2.25, 3.0, 3.75, 4.5, 5.25, 6.0))
    c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, chapa="8 mm", variavel=5.0, concentrada=0.0, nervura=cj.SEM_NERVURA)
    (r,) = pisos.verificar(e, GAMAS)
    assert r.comprimento == pytest.approx(0.75)
    # W = 8²/6 = 10,667 cm³/m; I = 8³/12 = 4,2667 cm⁴/m; peso de tabela 68 kg/m²
    pp = 68.0 * G_ACO / 7850
    assert _peso(e, c) / (4 * 6.0 * 0.99625) == pytest.approx(pp, rel=1e-3)
    flexao = next(v for v in r.verificacoes if v.nome == "Flexão do piso")
    assert flexao.aproveitamento == pytest.approx((1.25 * pp + 7.5) * 0.75 ** 2 / 8 / (10.667e-6 * 250e3 / 1.10), rel=1e-3)
    flecha = next(v for v in r.verificacoes if v.nome == "Flecha do piso")
    assert flecha.solicitante == pytest.approx(5 * (pp + 5.0) * 0.75 ** 4 / 384 / (200e6 * 4.2667e-8) * 1000, rel=1e-3)


def test_balanco_a_mao():
    # o piso passa 0,40 m da última viga: M = q·c²/2 e a flecha com o giro do vão de trás
    _p, e = _mezanino((0.0, 1.5))
    _por(e, cj.PISO, [(0.0, 0.0, COTA), (1.9, 0.0, COTA), (1.9, 1.0, COTA), (0.0, 1.0, COTA)], variavel=3.0, concentrada=0.0, permanente=0.0)
    s = _resolvido(e, e.conjuntos_metalicos[0])
    assert {(round(c, 3), round(L, 3)) for p in s.pecas for f in p.faixas for c, L in f.balancos} == {(0.0, 1.5), (0.4, 1.5)}
    # q = 1 kN/m, c = 0,4, L = 1,5, EI = 10: 0,064 × (6 + 1,2)/240 = 1,92 mm. Conferência: giro do apoio q·c²·L/(6EI) = 0,004 × 0,4 = 1,6 mm
    # mais o balanço engastado q·c⁴/(8EI) = 0,32 mm
    assert 1000 * pisos.flecha_do_balanco(1.0, 0.4, 1.5, 10.0) == pytest.approx(1.6 + 0.32)


def test_recorte_pendura_a_faixa_sem_apoio_nas_outras():
    # peça de 1,00 × 1,50 entre duas vigas, com um canto de 0,20 × 0,30 a menos no apoio da esquerda
    from shapely.geometry import box
    forma = box(0.0, 0.0, 1.5, 1.0).difference(box(0.0, 0.0, 0.3, 0.2))
    vigas = [mp.Viga(f"v{x}", 1, (x, -1.0), (x, 2.0), 0.0, 0.05, PERFIL) for x in (0.0, 1.5)]
    import numpy as np
    fs = mp.faixas(forma, mp.apoios(vigas, np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 0.0))
    fator, borda = mp.fator_do_recorte(fs)
    # os 20 cm soltos vão para os 30 cm do único lado que assenta: 1 + 0,20/0,30
    assert (fator, borda) == (pytest.approx(1 + 2 / 3), pytest.approx(0.2))
    # recorte no meio da largura: 60 cm de vizinhas, 30 de cada lado
    fs = mp.faixas(box(0.0, 0.0, 1.5, 1.0).difference(box(0.0, 0.4, 0.3, 0.6)), mp.apoios(vigas, np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 0.0))
    assert mp.fator_do_recorte(fs) == (pytest.approx(1 + 0.2 / 0.6), pytest.approx(0.2))


def test_pilar_no_canto_nao_vira_balanco():
    # três vigas a cada 1,00 m e um canto de 0,15 × 0,15 a menos: a faixa ainda pisa em duas, mas a ponta de 0,85 m se pendura na vizinha
    import numpy as np
    from shapely.geometry import box
    vigas = [mp.Viga(f"v{x}", 1, (x, -1.0), (x, 2.0), 0.0, 0.05, PERFIL) for x in (0.0, 1.0, 2.0)]
    eixos = (np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 0.0)
    fs = mp.faixas(box(0.0, 0.0, 2.0, 1.0).difference(box(0.0, 0.0, 0.15, 0.15)), mp.apoios(vigas, *eixos))
    assert max(c for f in fs for c, _L in f.balancos) == pytest.approx(0.0)
    assert mp.fator_do_recorte(fs) == (pytest.approx(1.5), 0.0)
    # com 0,50 m de largura ela já é balanço de verdade
    fs = mp.faixas(box(0.0, 0.0, 2.0, 1.0).difference(box(0.0, 0.0, 0.15, 0.5)), mp.apoios(vigas, *eixos))
    assert max(c for f in fs for c, _L in f.balancos) == pytest.approx(0.85) and mp.fator_do_recorte(fs)[0] == 1.0


# --- no modelo ------------------------------------------------------------------------------------------------------------------------
def test_vai_e_volta_do_arquivo_e_valida(tmp_path):
    p, e = _mezanino()
    antes = validar(p)
    _por(e, cj.PISO, [*CANTOS, *_abertura(1.5, 1.2, 3.0, 1.8)], piso=cj.DE_XADREZ)
    assert [x for x in validar(p) if x.severidade == ERRO] == [x for x in antes if x.severidade == ERRO]
    caminho = tmp_path / "piso.estructo"
    arq.salvar(p, caminho)
    lido = arq.abrir(caminho).edificios[0]
    assert lido.conjuntos_metalicos == e.conjuntos_metalicos and lido.chapas_metalicas == e.chapas_metalicas


def test_mudar_guarda_os_ids_e_desfaz():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS)
    antes, ids = copy.deepcopy(e), dict(c.criadas)
    dif = cj.lancar(e, copy.replace(c, parametros={**c.parametros, "rodape": 0.0, "grade": "40 × 5 / 30 × 100"}))
    cm.aplicar(e, dif)
    d = e.conjuntos_metalicos[0]
    assert {k: d.criadas[k] for k in ("PL1.1", "PL4.1")} == {k: ids[k] for k in ("PL1.1", "PL4.1")}
    assert all(x.espessura == 40.0 for x in _pecas(e, d).values())
    cm.reverter(e, dif)
    assert e.chapas_metalicas == antes.chapas_metalicas and e.conjuntos_metalicos == antes.conjuntos_metalicos


def test_copiar_mover_e_apagar_levam_a_macro():
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.5, 1.2, 3.0, 1.8)])
    pecas = [x.id for x in e.chapas_metalicas]
    assert c.id in cj.inteiros(e, pecas) and c.id not in cj.inteiros(e, pecas[:3])
    assert cj.da_barra(e, pecas[0]) is c
    tudo = [*pecas, *cj.inteiros(e, pecas)]
    n = len(tudo)
    cm.aplicar(e, cm.copiar(e, tudo, 0.0, 10.0))
    novo = next(x for x in e.conjuntos_metalicos if x.id != c.id)
    assert len(novo.criadas) == len(c.criadas) and novo.pontos[4][1] == pytest.approx(11.2)
    assert not set(novo.criadas.values()) & set(c.criadas.values())
    cm.aplicar(e, cm.apagar(e, [x for x in tudo if x in {*c.criadas.values(), c.id}], propagar=True))
    assert [x.id for x in e.conjuntos_metalicos] == [novo.id] and n > 10
    assert {x.id for x in e.chapas_metalicas} == {i for i in novo.criadas.values()} & {x.id for x in e.chapas_metalicas}


def test_mudar_a_macro_desatualiza_o_calculo():
    from estructo.modelo import revisoes
    p, e = _mezanino()
    c = _por(e, cj.PISO, CANTOS)
    antes = revisoes.calcular_hash(p, e)
    cm.aplicar(e, cj.lancar(e, copy.replace(c, parametros={**c.parametros, "variavel": 5.0})))
    assert revisoes.calcular_hash(p, e) != antes


def test_recusas():
    _p, e = _mezanino()
    for pontos, motivo in (([(20.0, 0.0, COTA), (22.0, 0.0, COTA), (22.0, 2.0, COTA), (20.0, 2.0, COTA)], "nenhuma viga"),
                           ([(0.0, 0.0, 0.0), (6.0, 0.0, 0.0), (6.0, 0.0, 3.0), (0.0, 0.0, 3.0)], "numa planta"),
                           ([(0.0, 0.0, COTA), (1.0, 0.0, COTA), (1.0, 2.0, COTA), (0.0, 2.0, COTA)], "duas vigas"),
                           ([*CANTOS, *CANTOS], "piso inteiro")):
        with pytest.raises(cm.ComandoRecusado, match=motivo):
            _por(e, cj.PISO, pontos)


# --- o que a revisão achou ------------------------------------------------------------------------------------------------------------
def test_viga_que_acaba_no_meio_da_peca_so_apoia_o_que_esta_nela():
    import numpy as np
    from shapely.geometry import box
    vigas = [mp.Viga(f"v{x}", 1, (x, -0.5), (x, y), 0.0, 0.05, PERFIL) for x, y in ((0.0, 2.0), (1.5, 0.40), (3.0, 2.0))]
    fs = mp.faixas(box(0.0, 0.0, 3.0, 1.0), mp.apoios(vigas, np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 0.0))
    assert [(f.t0, f.t1, max(b - a for a, b in f.vaos)) for f in fs] == [(0.0, 0.4, 1.5), (0.4, 1.0, 3.0)]


def test_carga_na_viga_em_u_fica_no_trecho_embaixo_do_piso():
    from estructo.analitico import cargas as ac
    p, e = _mezanino((0.0, 3.0, 6.0))
    pav, v = e.pavimentos, e.pavimentos[1].vigas[2]
    q = el.Pilar(nome="PX", x=8.0, y=-0.5, nasce_pavimento_id=pav[0].id, morre_pavimento_id=pav[1].id, lances=[el.LancePilar(pav[1].id, perfil="HP 250 × 62,0")])
    e.pilares.append(q)
    v.pontos, v.apoios = [(6.0, -0.5), (6.0, 4.5), (8.0, 4.5), (8.0, -0.5)], [*v.apoios, q.id]
    _por(e, cj.PISO, CANTOS, variavel=3.0)
    s = _snap(p, e)
    geo, total = ac._Geometria(s), 0.0
    for c in s.cargas:
        if c.caso == "Variável" and c.origem[0].elemento_id == v.id:
            a, b, comp = geo.trecho(c.barra_id)[:3]
            assert a[0] == pytest.approx(6.0, abs=0.01) and b[0] == pytest.approx(6.0, abs=0.01)
            t0, t1 = c.trecho or (0.0, comp)
            total -= c.q[2] * (t1 - t0)
    assert total == pytest.approx(3.0 * 1.5 * 3.985)                      # meio vão de 3 m


def test_andar_repetido_com_o_piso_noutro_lugar_nao_reaproveita_a_grelha():
    from estructo.analitico import grelha_repetida as gr
    p, e = _mezanino()
    e.pavimentos[1].repeticoes = 2
    z0, z1 = (i.cota for i in e.instancias() if i.pavimento_id == e.pavimentos[1].id)
    canto = lambda y, z: [(0.0, y, z), (6.0, y, z), (6.0, y + 1.0, z), (0.0, y + 1.0, z)]
    _por(e, cj.PISO, canto(0.0, z0))
    _por(e, cj.PISO, canto(3.0, z1))
    a, b = ([c for c in pc.cargas(e) if c.ocorrencia == k] for k in (1, 2))
    assert a and b and sum(x.total("Variável") for x in a) == pytest.approx(sum(x.total("Variável") for x in b))
    assinar = lambda k: gr.assinatura(p, e, e.pavimentos[1].id, k)
    assert assinar(1) != assinar(2)


def test_forca_concentrada_na_tira_estreita_conta_so_as_barras_dela():
    # sobram duas tiras de 10 cm, com 3 portantes a cada 30 mm cada uma: 1,5 · 1 · 1,5/4 = 0,5625 kN·m em 9 cm
    p, e = _mezanino()
    _por(e, cj.PISO, [(0.0, 0.0, COTA), (6.0, 0.0, COTA), (6.0, 1.0, COTA), (0.0, 1.0, COTA), *_abertura(-0.1, 0.10, 6.1, 0.90)], rodape=0.0)
    (r,) = [x for x in pisos.verificar(e, GAMAS)]
    c = next(x for x in r.verificacoes if x.modo == "Escoamento" and x.combinacao == "Concentrada")
    assert c.solicitante > 1.5 * 1.0 * 1.5 / 4 / 0.09 and c.aproveitamento > 1.0
    assert next(x.valor for x in c.passos if x.simbolo == "largura que ajuda") == pytest.approx(9.0)


def test_dois_recortes_dividem_a_mesma_vizinha():
    import numpy as np
    from shapely.geometry import box
    vigas = [mp.Viga(f"v{x}", 1, (x, -1.0), (x, 2.0), 0.0, 0.05, PERFIL) for x in (0.0, 1.0)]
    forma = box(0.0, 0.0, 1.0, 0.6).difference(box(0.0, 0.0, 0.3, 0.25)).difference(box(0.0, 0.35, 0.3, 0.6))
    fs = mp.faixas(forma, mp.apoios(vigas, np.zeros(3), np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), 0.0))
    assert mp.fator_do_recorte(fs)[0] == pytest.approx(0.60 / 0.10)        # os 10 cm do meio levam a peça inteira


def test_viga_mais_alta_corta_o_piso():
    p, e = _mezanino()
    e.pavimentos[1].vigas[2].dfs = -0.05
    c = _por(e, cj.PISO, CANTOS)
    b = 0.05 + 0.015                                                       # meia mesa do W 200 × 15,0 e a folga do pilar, com 1 mm de sobra
    for q in _pecas(e, c).values():
        xs = [q.ponto(*x)[0] for x in q.contorno]
        assert max(xs) <= 3.0 - b + 0.001 or min(xs) >= 3.0 + b - 0.001


# --- na tela --------------------------------------------------------------------------------------------------------------------------
def _janela(qtbot, p, e):
    from estructo_ui.vista_trabalho.janela import JanelaVistaTrabalho

    def executor(dif):
        cm.aplicar(e, dif)
        return True
    w = JanelaVistaTrabalho(p, e, executor)
    qtbot.addWidget(w)
    w.recarregar()
    return w


def test_na_janela_marca_o_piso_a_abertura_e_apaga(qtbot):
    from estructo.modelo import vistas_trabalho as vt
    from estructo_ui.vista_trabalho import quadro as qd
    p, e = _mezanino()
    w = _janela(qtbot, p, e)
    w.abrir_vista(next(v for v in w.vistas if v.vertical))
    w.usar(cj.PISO)
    assert w.vista.grupo == vt.PLANTA and not w.vista.vertical          # a ferramenta leva para a planta
    w.quadro.marcar((0.0, 0.0, COTA))
    assert len(w._previa_do_traco((0.0, 0.0, COTA), (6.0, 4.0, COTA))) == 16             # os quatro lados das quatro peças
    w.quadro.marcar((6.0, 4.0, COTA))
    (c,) = e.conjuntos_metalicos
    assert w.macro is c and w.quadro.ferramenta == qd.SELECIONAR
    assert "4 painéis, 23,91 m²" in w.painel.resumo.text() and "barras" not in w.painel.resumo.text()
    assert not w.painel.botao_abertura.isHidden() and w.painel.botao_sem_abertura.isHidden()
    w.marcar_abertura()
    w.quadro.marcar((1.5, 1.2, COTA))
    w.quadro.marcar((3.0, 1.8, COTA))
    (c,) = e.conjuntos_metalicos
    assert len(c.pontos) == 8 and w.quadro.ferramenta == qd.SELECIONAR and len(_pecas(e, c)) == 5
    # Esc desiste da abertura e a macro continua no painel
    w.marcar_abertura()
    w._esc()
    assert w.macro is not None and w.quadro.ferramenta == qd.SELECIONAR
    w.tirar_abertura()
    assert len(e.conjuntos_metalicos[0].pontos) == 4 and len(_pecas(e, e.conjuntos_metalicos[0])) == 4
    # clicar numa peça abre a macro dela
    w._peca_clicada("", False)
    assert w.macro is None
    w._peca_clicada(next(iter(_pecas(e, e.conjuntos_metalicos[0]).values())).id, False)
    assert w.macro is e.conjuntos_metalicos[0]
    w.apagar_macro()
    assert not (e.conjuntos_metalicos or e.chapas_metalicas or e.parafusos_metalicos or e.soldas_metalicas)


def test_o_botao_so_aparece_no_edificio_metalico():
    from estructo_ui import ferramentas_metalicas as fm
    assert "metalica.piso" in fm.SO_NO_METALICO


def test_abertura_na_janela_com_desfazer_elevacao_e_fora_do_piso(qtbot):
    from estructo_ui.vista_trabalho import quadro as qd
    p, e = _mezanino()
    w = _janela(qtbot, p, e)
    w.abrir_vista(next(v for v in w.vistas if v.em_planta))
    _por(e, cj.PISO, CANTOS)
    w.recarregar()
    w._mostrar_macro(e.conjuntos_metalicos[0])
    # da elevação, o botão leva para a planta do piso
    w.abrir_vista(next(v for v in w.vistas if v.vertical))
    w.marcar_abertura()
    assert w.vista.em_planta and w.vista.origem[2] == pytest.approx(COTA)
    w._pontos_marcados(qd.MACRO, [(8.0, 1.0, COTA), (9.0, 2.0, COTA)])
    assert len(e.conjuntos_metalicos[0].pontos) == 4 and w._abertura       # fora do piso: avisa e continua marcando
    w._pontos_marcados(qd.MACRO, [(1.5, 1.0, COTA), (3.0, 2.0, COTA)])
    assert not w.painel.botao_sem_abertura.isHidden()
    # a abertura desfeita noutra tela tira o botão
    com = e.conjuntos_metalicos[0].pontos
    e.conjuntos_metalicos[0].pontos = com[:4]
    w.recarregar()
    assert w.painel.botao_sem_abertura.isHidden()
    # o piso some enquanto a abertura é marcada
    w.marcar_abertura()
    cm.aplicar(e, cm.apagar(e, [e.conjuntos_metalicos[0].id]))
    w.recarregar()
    assert w.macro is None and not w._abertura and w.quadro.ferramenta == qd.SELECIONAR


# --- AS.6b: as nervuras da chapa xadrez --------------------------------------------------------------------------------------------------
UM_METRO = (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0)


def _xadrez(**k):
    p, e = _mezanino(UM_METRO)
    return p, e, _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, **k)


def _das_nervuras(e, c) -> dict:
    todas = {x.id: x for x in (*e.chapas_metalicas, *e.barras_metalicas)}
    return {k: todas[i] for k, i in {**c.criadas, **c.barras}.items() if i in todas and "N" in k}


def test_conta_da_nervura_a_mao():
    """Chapa de 6,3 mm com barra chata de 50 × 6,3 a cada 0,40 m, vão de 1,00 m, fy = 250 MPa.

    Chapa que trabalha: o menor entre 400, 1000/4 = 250 e 1,49·√(200000/250)·6,3 = 265,5 mm → 250 mm, 15,75 cm². Barra: 3,15 cm², centro a 25 mm.
    y = (15,75 · 0,315 + 3,15 · (0,63 + 2,5))/18,9 = 0,784167 cm da face de cima
    I = 25 · 0,63³/12 + 15,75 · 0,469167² + 0,63 · 5³/12 + 3,15 · 2,345833² = 0,520931 + 3,466833 + 6,5625 + 17,334349 = 27,884614 cm⁴
    W = 27,884614/(5,63 − 0,784167) = 5,754370 cm³"""
    from estructo.aco import nervuras as nv
    from estructo.aco.materiais import aco as buscar_aco
    n = nv.Nervura(0.050, 0.0063)
    s = nv.conjunta(n, 0.0063, 0.40, 1.0, 250.0)
    assert s.b == pytest.approx(0.25) and s.y == pytest.approx(0.00784167, rel=1e-5)
    assert s.i == pytest.approx(27.884614e-8, rel=1e-5) and s.w == pytest.approx(5.754370e-6, rel=1e-5)
    # nervuras a 0,10, 0,50 e 0,90 numa peça de 1,00 m; a do meio leva 0,40 m; 1,5 · 3 = 4,5 e 1,25 · 0,6 = 0,75 kN/m² de cálculo, 3,6 em serviço
    x = nv.Trecho(1.0, 0.0, 1.0, (0.1, 0.5, 0.9), 0.06)
    casos = {(c.nome, c.combinacao): c for c in nv.casos(x, n, 0.0063, buscar_aco("ASTM A36"), nv.Carga(0.75, 4.5, 3.6, 1.5), 350.0)}
    v = lambda nome, comb="Distribuída": casos[nome, comb]
    # chapa: W = 6,615 cm³/m → 6,615 · 25/1,1/100 = 1,503409 kN·m/m
    assert v("Flexão da chapa entre as nervuras").resistente == pytest.approx(1.503409, rel=1e-5)
    assert v("Flexão da chapa entre as nervuras").solicitante == pytest.approx(5.25 * 0.4 ** 2 / 8)
    # a força de 1,5 kN em 20 × 20 cm no vão de 40 cm: 1,5/0,2 · (0,4/4 − 0,2/8) = 0,5625
    assert v("Flexão da chapa entre as nervuras", "Concentrada").solicitante == pytest.approx(0.75 * 0.4 ** 2 / 8 + 0.5625)
    # 5 · 3,6 · 0,4⁴/(384 · 4,16745) m, com EI = 2·10⁸ · 0,0063³/12 = 4,16745 kN·m²/m
    assert v("Flecha da chapa entre as nervuras").solicitante == pytest.approx(5 * 3.6 * 0.4 ** 4 / 384 / 4.16745 * 1000, rel=1e-5)
    assert v("Flexão da borda da chapa").solicitante == pytest.approx(5.25 * 0.1 ** 2 / 2)
    # da viga à ponta da nervura, 6 cm: 5,25 · 0,06 · 0,94/2
    assert v("Flexão da chapa junto da viga").solicitante == pytest.approx(0.148050)
    # nervura: 5,25 · 0,4/8 = 0,2625 e 0,75 · 0,4/8 + 1,5/4 = 0,4125 kN·m; resiste 5,754370 · 25/1,1/100 = 1,307811
    assert v("Flexão da nervura").solicitante == pytest.approx(26.25) and v("Flexão da nervura", "Concentrada").solicitante == pytest.approx(41.25)     # kN·cm
    assert v("Flexão da nervura").resistente == pytest.approx(130.7811, rel=1e-5)
    # 5 · 3,6 · 0,4/(384 · 2·10⁸ · 27,884614·10⁻⁸) = 0,336 mm
    assert v("Flecha da nervura").solicitante == pytest.approx(5 * 3.6 * 0.4 / 384 / 55.769228 * 1000, rel=1e-5)
    # solda: V = 0,75 · 0,4/2 + 1,5 = 1,65 kN; S = 15,75 · 0,469167 = 7,389375 cm³; em 15 cm, 1,65 · 7,389375/27,884614 · 15 = 6,558692 kN
    # dois filetes de 3 mm com 40 mm: 0,6 · 48,5 · 2 · 4 · 0,3/√2/1,35 = 36,581 kN; a barra entre eles escoa antes: 0,6 · 25 · 4 · 0,63/1,1 = 34,364 kN
    solda = casos["Solda da nervura", ""]
    assert solda.solicitante == pytest.approx(6.558692, rel=1e-5) and solda.resistente == pytest.approx(34.364, rel=1e-4) and solda.modo == "Metal-base"


def test_cantoneira_pela_secao_do_catalogo():
    from estructo.aco import nervuras as nv
    from estructo.aco.secoes import secao
    from estructo.modelo.perfis_metalicos import perfil
    for nome in cj.CANTONEIRAS:
        p, s = perfil(nome), secao(nome)
        n = nv.Nervura(p.h / 1000, p.tw / 1000, nome)
        assert n.area == pytest.approx(s.area, rel=0.03) and n.inercia == pytest.approx(s.ix, rel=0.01) and n.centro == pytest.approx(p.h / 1000 - s.yg, rel=0.01)


@pytest.mark.parametrize("tipo", [cj.AUTOMATICO, cj.CANTONEIRA])
def test_nervuras_deixam_a_chapa_xadrez_passar(tipo):
    _p, e, sem = _xadrez(nervura=cj.SEM_NERVURA)
    assert not _das_nervuras(e, sem) and pisos.verificar(e, GAMAS)[0].aproveitamento > 3.0
    _p, e, c = _xadrez(nervura=tipo)
    (r,) = pisos.verificar(e, GAMAS)
    assert r.aproveitamento <= 1.0 and {"Flexão da nervura", "Flecha da nervura", "Solda da nervura"} <= {x.nome for x in r.verificacoes}
    ns = _das_nervuras(e, c)
    assert ns and all(isinstance(n, bm.BarraMetalica) == (tipo == cj.CANTONEIRA) for n in ns.values())
    meia = 0.05 + mp.DA_MESA
    for n in ns.values():                                     # encostam embaixo da chapa, sem entrar na mesa das vigas
        pts = [p for q in pa.prismas(e, {n.id}) for f in q.faces for p in f]
        xs, zs = [p[0] for p in pts], [p[2] for p in pts]
        assert max(zs) == pytest.approx(COTA, abs=1e-4) and min(zs) < COTA - 0.03
        assert min(abs(x - v) for v in UM_METRO for x in xs) >= meia - 1e-4
    soldas = [s for s in e.soldas_metalicas if s.passo]
    assert len(soldas) == len(_pecas(e, c)) and all((s.trecho, s.passo, s.uniao, s.lados) == (40.0, 150.0, ps.FABRICA, ps.DOIS_LADOS) for s in soldas)
    assert not [x for x in validar(_p) if x.severidade == ERRO and ("olda" in x.mensagem or "hapa" in x.mensagem)]


def test_automatico_nao_poe_nervura_onde_a_chapa_basta():
    p, e = _mezanino(tuple(0.4 * k for k in range(16)))
    c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ)
    assert not _das_nervuras(e, c) and pisos.verificar(e, GAMAS)[0].aproveitamento <= 1.0


def test_espacamento_e_secao_pedidos_valem():
    _p, e, c = _xadrez(nervura=cj.BARRA_CHATA, chata="75 × 8 mm", passo_nervura=0.30)
    (r,) = [x for x in pisos.verificar(e, GAMAS)]
    ts = sorted({round(n.origem[1], 4) for k, n in _das_nervuras(e, c).items() if k.startswith("PL1.1N")})
    assert max(b - a for a, b in zip(ts, ts[1:])) <= 0.30 + 1e-6
    n = next(iter(_das_nervuras(e, c).values()))
    assert n.espessura == 8.0 and max(y for _x, y in n.contorno) - min(y for _x, y in n.contorno) == pytest.approx(0.075)


def test_nervura_que_nao_basta_avisa():
    _p, e = _mezanino((0.0, 3.0, 6.0))
    c = cj.ConjuntoMetalico("PM1", cj.PISO, CANTOS, (1, 0, 0), (0, 0, 1), [], cj.conferir(cj.PISO, {**cj.padroes(cj.PISO), "piso": cj.DE_XADREZ, "chata": "40 × 4,75 mm"}))
    g = cj.gerar(c, (), **cj.entorno(e))
    assert any("Engrosse a chapa ou a nervura" in x for x in g.avisos)


@pytest.mark.parametrize("tipo", [cj.BARRA_CHATA, cj.CANTONEIRA])
def test_peso_das_nervuras_vai_as_vigas_e_a_lista(tipo):
    p0, e0, c0 = _xadrez(nervura=cj.SEM_NERVURA)
    p, e, c = _xadrez(nervura=tipo)
    from estructo.aco.secoes import secao
    ns = _das_nervuras(e, c).values()
    peso = sum(n.comprimento * secao(n.perfil).area if tipo == cj.CANTONEIRA else n.area * n.espessura / 1000 for n in ns) * G_ACO
    total = lambda ed: sum(x.total("Permanente") for x in pc.cargas(ed))
    assert total(e) - total(e0) == pytest.approx(peso, rel=1e-6)
    # no pórtico entra uma vez só: a cantoneira não é barra dele
    assert _reacao(p, e, "Permanente") - _reacao(p0, e0, "Permanente") == pytest.approx(peso, rel=1e-3)
    assert _reacao(p, e, "PP") == pytest.approx(_reacao(p0, e0, "PP"), rel=1e-9)
    kg = lambda ed: fb.fabricacao(ed).peso
    assert kg(e) - kg(e0) == pytest.approx(peso / G_ACO * 7850, rel=0.02)


def test_nervura_nao_entra_na_abertura_nem_na_viga_ao_longo():
    p, e = _mezanino(UM_METRO)
    e.pavimentos[1].vigas.append(el.Viga(nome="VL", pontos=[(0.0, 2.0), (6.0, 2.0)], perfil=PERFIL))
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(2.3, 0.5, 2.7, 1.5)], piso=cj.DE_XADREZ, nervura=cj.BARRA_CHATA)
    for n in _das_nervuras(e, c).values():
        xs, y = [n.ponto(*q)[0] for q in n.contorno], n.origem[1]
        assert abs(y - 2.0) >= 0.05 + mp.DA_MESA
        assert not (max(xs) > 2.3 and min(xs) < 2.7 and 0.5 < y < 1.5)


def test_apagar_desfazer_e_salvar_o_piso_com_cantoneira(tmp_path):
    _p, e, c = _xadrez(nervura=cj.CANTONEIRA)
    antes = copy.deepcopy(e)
    b = next(iter(c.barras.values()))
    assert cj.da_barra(e, b).id == c.id == cj.da_barra(e, next(iter(c.criadas.values()))).id
    dif = cm.apagar(e, [*c.barras.values(), *c.criadas.values()])
    cm.aplicar(e, dif)
    assert not (e.barras_metalicas or e.chapas_metalicas or e.soldas_metalicas or e.conjuntos_metalicos)
    cm.reverter(e, dif)
    assert e.barras_metalicas == antes.barras_metalicas and e.soldas_metalicas == antes.soldas_metalicas
    # de volta à grade, as nervuras somem
    q = copy.deepcopy(e.conjuntos_metalicos[0])
    q.parametros["piso"] = cj.DE_GRADE
    cm.aplicar(e, cj.lancar(e, q))
    assert not e.barras_metalicas and not [s for s in e.soldas_metalicas if s.passo]


def test_solda_intermitente_na_nota_e_no_simbolo():
    from estructo.aplicacoes import pecas_e_conjuntos as pec
    _p, e, _c = _xadrez(nervura=cj.BARRA_CHATA)
    s = next(s for s in e.soldas_metalicas if s.passo)
    assert "3 mm" in pec.descrever(e, s) and "40 mm a cada 150 mm" in pec.descrever(e, s)
    s.trecho = 200.0
    assert any("trecho é menor que o passo" in t for _k, t in ps._erros_da_solda(s))


def test_na_planta_a_abertura_aparece_aberta():
    from shapely.geometry import Point, Polygon

    from estructo.aplicacoes import vista_de_trabalho as av
    from estructo.modelo import vistas_trabalho as vt
    _p, e = _mezanino()
    c = _por(e, cj.PISO, [*CANTOS, *_abertura(1.5, 1.2, 3.0, 1.8)], piso=cj.DE_XADREZ)
    planta = next(v for v in vt.prontas(e) if v.em_planta and abs(v.origem[2] - COTA) < 1e-6)
    ids = {x.id for x in _pecas(e, c).values()}
    formas = [Polygon(x.contorno) for x in av.conteudo(e, planta).pecas if x.peca.id in ids]
    assert len(formas) == len(ids)
    for x, y in ((1.55, 1.25), (2.95, 1.25), (1.55, 1.75), (2.95, 1.75)):               # os cantos dela, que o contorno convexo cobria
        assert not any(q.contains(Point(x, y)) for q in formas)


@pytest.mark.parametrize("tipo", [cj.BARRA_CHATA, cj.CANTONEIRA])
def test_prancha_da_chapa_com_nervuras(tipo):
    """A peça leva o nome da chapa, os cortes cotam onde cada nervura começa e a solda intermitente vai no símbolo."""
    from estructo.aplicacoes import metalica_desenho as md
    from estructo.aplicacoes import metalica_editor as me
    p, e, _c = _xadrez(nervura=tipo)
    doc = next(d for d in md.documentos(e, p.criterios)[0] if d.nome.startswith("CJ"))
    tudo = " | ".join(str(getattr(o.anotacao, "texto", "") or "") + str(getattr(o, "texto", "") or "") for o in doc.objetos)
    assert "Ch Xadrez" in tudo and "CORTE A-A" in tudo
    # a solda que tem símbolo no desenho não se repete na nota (MET.25b)
    simbolos = [o.anotacao.conteudo for o in doc.objetos if getattr(o.anotacao, "tipo", "") == "Solda"]
    assert simbolos and all((s[k]["comprimento"], s[k]["passo"]) == ("40", "150") for s in simbolos for k in ("abaixo", "acima"))
    pecas = me.pecas(doc)
    assert len(pecas) >= 2 and all(q["marcada"] for q in pecas) and any(q["solda"] for q in pecas)
    if tipo == cj.CANTONEIRA:
        assert any(q["marca"].startswith("L ") and " C=" in q["marca"] for q in pecas)


def test_cantoneira_vale_o_aco_dos_criterios():
    """Piso de A572 Gr. 50 com cantoneira de A36: a nervura resiste com 250 MPa e a prancha diz os dois aços."""
    from estructo.aplicacoes import metalica_desenho as md
    p, e, _c = _xadrez(nervura=cj.CANTONEIRA, aco="ASTM A572 Gr. 50")
    (r,) = pisos.verificar(e, GAMAS)
    fy = lambda r: {x.simbolo: x.valor for v in r.verificacoes if v.nome == "Flexão da nervura" for x in v.passos}["fy"]
    assert fy(r) == 250.0 and r.aproveitamento <= 1.0
    from estructo.aco.materiais import aco as buscar_aco
    assert fy(pisos.verificar(e, GAMAS, lambda _n: buscar_aco("ASTM A572 Gr. 50"))[0]) == 345.0
    doc = next(d for d in md.documentos(e, p.criterios)[0] if d.nome.startswith("CJ"))
    assert "ASTM A572 Gr. 50 na chapa e ASTM A36 nos perfis" in " ".join(str(getattr(o, "texto", "") or "") + str(getattr(o.anotacao, "texto", "") or "") for o in doc.objetos)


def test_metal_base_da_solda_a_mao():
    """Trecho de 40 mm. Cantoneira de 3,18 mm em A36: 0,6 · 25/1,1 · 4 · 0,318 = 17,345 kN (a ruptura, 0,6 · 40/1,35, é maior). Chapa de 3 mm, dos dois
    lados, com nervura de 8 mm: 0,6 · 25/1,1 · 2 · 4 · 0,3 = 32,727 kN."""
    from estructo.aco import nervuras as nv
    from estructo.aco.materiais import aco as buscar_aco
    a36, gr50 = buscar_aco("ASTM A36"), buscar_aco("ASTM A572 Gr. 50")
    assert nv.metal_base(nv.Nervura(0.0381, 0.00318, "L", a36), 0.0063, 40.0, gr50) == (pytest.approx(17.345, rel=1e-4), 250.0)
    assert nv.metal_base(nv.Nervura(0.075, 0.008), 0.003, 40.0, a36) == (pytest.approx(32.727, rel=1e-4), 250.0)


def test_balanco_que_nao_passa_avisa():
    _p, e = _mezanino(UM_METRO)
    cantos = [(-0.4, 0.0, COTA), (6.0, 0.0, COTA), (6.0, 4.0, COTA), (-0.4, 4.0, COTA)]
    c = cj.ConjuntoMetalico("PM1", cj.PISO, cantos, (1, 0, 0), (0, 0, 1), [], cj.conferir(cj.PISO, {**cj.padroes(cj.PISO), "piso": cj.DE_XADREZ}))
    assert any("a chapa em balanço" in x and "%" in x for x in cj.gerar(c, (), **cj.entorno(e)).avisos)
    c.pontos = list(CANTOS)
    assert not cj.gerar(c, (), **cj.entorno(e)).avisos


@pytest.mark.parametrize("perfis", [(PERFIL, "HP 250 × 62,0"), ("HP 250 × 62,0", PERFIL)])
def test_nervura_para_antes_da_mesa_mais_larga(perfis):
    """A viga do eixo x = 3 m muda de perfil no meio de uma peça: a nervura para antes da mesa de cada uma."""
    from estructo.modelo.perfis_metalicos import perfil
    _p, e = _mezanino(UM_METRO)
    v = next(v for v in e.pavimentos[1].vigas if v.pontos[0][0] == 3.0)
    v.pontos, v.perfil = [(3.0, -0.5), (3.0, 1.5)], perfis[0]
    e.pavimentos[1].vigas.append(el.Viga(nome="VW", pontos=[(3.0, 1.5), (3.0, 4.5)], perfil=perfis[1]))
    c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, nervura=cj.BARRA_CHATA)
    for n in _das_nervuras(e, c).values():
        xs, y = [n.ponto(*q)[0] for q in n.contorno], n.origem[1]
        meia = perfil(perfis[0] if y < 1.5 else perfis[1]).b / 2000
        assert max(xs) <= 3.0 - meia or min(xs) >= 3.0 + meia


def test_peca_baixa_num_canto_tira_so_a_nervura_dali():
    _p, e = _mezanino(UM_METRO)
    e.barras_metalicas.append(bm.BarraMetalica("BX", inicio=(0.0, 2.0, COTA - 0.03), fim=(1.0, 2.5, COTA - 0.03), perfil='L 2" × 1/8"', funcao="Contraventamento"))
    c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, nervura=cj.BARRA_CHATA)
    assert len(_das_nervuras(e, c)) > 60


def test_espacamento_das_nervuras_e_o_de_cada_peca():
    """O pilar que para no piso, no meio de um vão, encurta as nervuras dali; as outras peças ficam com o espaçamento delas."""
    _p, e = _mezanino(UM_METRO)
    livre = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, nervura=cj.BARRA_CHATA)
    por_peca = lambda ed, c: Counter(k.split("N")[0] for k in _das_nervuras(ed, c))
    antes = por_peca(e, livre)
    _p, e = _mezanino(UM_METRO)
    f, m = e.pavimentos[0], e.pavimentos[1]
    e.pilares.append(el.Pilar(nome="PX", x=2.5, y=1.5, nasce_pavimento_id=f.id, morre_pavimento_id=m.id, lances=[el.LancePilar(m.id, perfil="HP 250 × 62,0")]))
    c = _por(e, cj.PISO, CANTOS, piso=cj.DE_XADREZ, nervura=cj.BARRA_CHATA)
    mudou = {k for k, n in por_peca(e, c).items() if n != antes[k]}
    assert mudou and mudou <= {p.chave for p in _resolvido(e, c).pecas if p.forma.bounds[0] < 2.5 < p.forma.bounds[2] and p.forma.bounds[1] < 1.65 and p.forma.bounds[3] > 1.35}
