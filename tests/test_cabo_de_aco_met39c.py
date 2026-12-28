"""MET.39c: o tirante de cabo de aço 6×19 AACI, com laço, esticador, manilha e chapa de olhal (D-4304 e D-4305).

Oráculos à mão: carga de ruptura 0,356·d²·R (ISO 2408) e 80 % dela no laço com grampos, dividida por 1,5 (EN 1993-1-11, 6.2); área metálica
0,56·π·d²/4 e E de 100 GPa (EN 1993-1-11, 2.3.1 e Tabela 3.1); esticador e manilha com 1,5 vez a carga de trabalho do catálogo (D-3355); chapa de
olhal pelas fórmulas da NBR 8800:2024, 5.2.6 e 6.6.2.
"""
import math

import numpy as np
import pytest

from estructo.aco import biblioteca, cabo, materiais, secoes
from estructo.aco import cnc_pecas as cnc
from estructo.aco import fabricacao as fb
from estructo.aco import verificacao_edificio as ve
from estructo.analitico import aco as an
from estructo.aplicacoes import exportar_cnc
from estructo.aplicacoes import metalica_cena as mc
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
from estructo.criterios.catalogo.metalicas import CRITERIOS
from estructo.desenho import etapas_detalhamento as ed
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import Criterio
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import cabos
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import perfis_metalicos as pf
from estructo.tekla import perfis as tp
from tests.test_barras_no_portico_met20c2 import _barra
from tests.test_pontas_do_tirante_met39b import TIRANTE, _em_x, _lancar, _textos, galpao
from tests.test_tirantes_flexiveis_met39 import _com_vento
from tests.test_vistas_de_trabalho_met20c import _galpao

CABO = "Cabo 13 mm"
DE_1770, DE_1960 = "NBR ISO 2408 6×19 AACI 1770", "NBR ISO 2408 6×19 AACI 1960"
TODOS = {6.4: "Cabo 6,4 mm", 8.0: "Cabo 8 mm", 9.5: "Cabo 9,5 mm", 13.0: CABO, 16.0: "Cabo 16 mm", 19.0: "Cabo 19 mm"}
LBF = 4.4482216e-3               # kN


# --- o cabo ----------------------------------------------------------------------------------------------------------
def test_serie_no_catalogo_dos_tirantes():
    assert {n for n, p in pf.catalogo().items() if p.familia == pf.CABO} == set(TODOS.values())
    assert all(pf.flexivel(n) and pf.do_cabo(n) == d for d, n in TODOS.items())
    assert pf.do_cabo('Ø 3/4"') == 0 and pf.do_cabo("W 310 × 38,7") == 0


@pytest.mark.parametrize("d, fmin, rd", [(6.4, 25.81, 13.76), (8.0, 40.33, 21.51), (9.5, 56.87, 30.33), (13.0, 106.49, 56.79), (16.0, 161.31, 86.03), (19.0, 227.47, 121.32)])
def test_resistencia_do_cabo_a_mao(d, fmin, rd):
    """13 mm: 0,356 × 169 × 1,77 = 106,49 kN; × 0,8 ÷ 1,5 = 56,79 kN."""
    aco = materiais.aco(DE_1770)
    assert cabos.ruptura(d, 1770) == pytest.approx(fmin, abs=0.01)
    assert cabo.tracao(TODOS[d], aco).rd == pytest.approx(rd, abs=0.01)
    assert cabo.tracao(TODOS[d], materiais.aco(DE_1960)).rd == pytest.approx(rd * 1960 / 1770, rel=1e-3)


@pytest.mark.parametrize("d, do_catalogo", [(13.0, 0.685), (16.0, 1.05), (19.0, 1.49)])
def test_massa_perto_da_do_fabricante(d, do_catalogo):
    """CIMAF, 6×19 AACI de 1/2", 5/8" e 3/4": as polegadas têm até 5 % a mais ou a menos que o milímetro redondo."""
    assert cabos.massa(d) == pytest.approx(do_catalogo, rel=0.05)


def test_rigidez_e_peso_do_cabo_no_portico():
    """EA de 0,56 × 132,73 mm² × 100 GPa = 7.433 kN, e 0,676 kg/m."""
    ea = 0.56 * math.pi * 13 ** 2 / 4 * 100_000
    assert ea == pytest.approx(7.433e6, rel=1e-3)
    assert secoes.secao(CABO).area * 1e6 * materiais.E == pytest.approx(ea, rel=1e-3)
    assert an.peso_por_metro(CABO) == pytest.approx(0.676 * 9.80665e-3, rel=1e-3)


@pytest.mark.parametrize("d, esticador, manilha", [(6.4, 2200, 1.0), (8.0, 3500, 2.0), (9.5, 5200, 3.25), (13.0, 10000, 4.75), (16.0, 15200, 6.5), (19.0, 21400, 8.5)])
def test_terminal_nunca_governa_o_cabo_comum(d, esticador, manilha):
    aco, r = materiais.aco(DE_1770), cabo.terminais(TODOS[d])
    assert r["Esticador"].rd == pytest.approx(1.5 * esticador * LBF) and r["Manilha"].rd == pytest.approx(1.5 * manilha * 9.80665)
    assert cabo.resistencia(TODOS[d], aco).rd == cabo.tracao(TODOS[d], aco).rd


# --- a verificação ---------------------------------------------------------------------------------------------------
def _verificar(perfil, classe=""):
    p, e = _com_vento()
    a, _b = _em_x(e, perfil)
    if classe:
        p.criterios = [*(c for c in p.criterios if c.chave != "metalicas_perfil_cabo"), Criterio("metalicas_perfil_cabo", classe, "edifício", e.id)]
    r = ve.verificar(p, e, portico_resolvido(p, e, "teste"))
    q = next(x for x in r.perfis if x.elemento_id == a.id)
    return r, a, q, {y.nome: y for y in q.verificacoes}


@pytest.fixture(scope="module")
def verificada():
    return _verificar(CABO)


def test_verificacao_so_a_tracao(verificada):
    _r, _a, q, v = verificada
    assert set(v) == {"Tração", "Esticador", "Manilha", "Força de travamento", "Rigidez do travamento"}
    assert v["Tração"].resistente == pytest.approx(56.79, abs=0.01) and v["Esticador"].resistente == pytest.approx(66.72, abs=0.01)
    assert v["Manilha"].resistente == pytest.approx(69.87, abs=0.01) and v["Força de travamento"].resistente == pytest.approx(56.79, abs=0.01)
    assert v["Tração"].solicitante == v["Esticador"].solicitante == v["Manilha"].solicitante > 1.0
    assert any("EN 1993-1-11" in t for t in q.avisos)


def test_classe_1960_pelo_criterio():
    *_x, v = _verificar(CABO, DE_1960)
    assert v["Tração"].resistente == pytest.approx(0.8 * 0.356 * 169 * 1.96 / 1.5, abs=0.01)


def test_chapa_de_olhal_a_mao(verificada):
    """Ponta de baixo do cabo de 13 mm: chapa de 9,5 em ASTM A36, 80 no pino de 22,4 com furo de 23, e 45 do centro à ponta."""
    r, a, *_ = verificada
    c = next(x for x in r.chapas if x.nome.startswith(a.nome) and any(abs(y.resistente - 70.93) < 0.1 for y in x.verificacoes))
    v = {y.nome: y for y in c.verificacoes}
    distancia = 45 - 23 / 2                                                     # 33,5, do furo à ponta
    bef = min(2 * 9.5 + 16, (80 - 23) / 2, distancia / 1.33)                    # 35; 28,5; 25,2
    esperadas = {
        "Chapa de olhal, escoamento": 80 * 9.5 * 250 / 1.10 / 1e3,                                         # 172,7 kN
        "Chapa de olhal, ruptura no pino": 2 * 9.5 * bef * 400 / 1.35 / 1e3,                               # 141,8 kN
        "Chapa de olhal, rasgamento na ponta": 0.6 * 2 * 9.5 * (distancia + 22.4 / 2) * 400 / 1.35 / 1e3,  # 151,0 kN
        "Chapa de olhal, pressão do pino": 1.8 * 22.4 * 9.5 * 250 / 1.35 / 1e3,                            # 70,9 kN
    }
    assert bef == pytest.approx(25.19, abs=0.01)
    for nome, rd in esperadas.items():
        assert v[nome].resistente == pytest.approx(rd, rel=1e-3), nome
    n = v["Chapa de olhal, escoamento"].solicitante
    assert v["Cisalhamento no parafuso"].solicitante == pytest.approx(n / 2)


@pytest.mark.parametrize("d", cabos.DIAMETROS)
def test_chapa_de_olhal_resiste_ao_cabo(d):
    """Com o ASTM A36, a chapa e o pino levam o cabo de 1770 no limite dele."""
    q, rd = cabos.TERMINAIS[d].olhal, 0.8 * 0.356 * d * d * 1.77 / 1.5
    for pino in (cabos.TERMINAIS[d].esticador.pino, cabos.TERMINAIS[d].manilha.pino):
        furo = cabos.furo_do_pino(pino)
        a = q.ponta - furo / 2
        assert pino < furo <= pino + 1.0
        assert min(q.nariz * q.t * 250 / 1.1, 2 * q.t * min(2 * q.t + 16, (q.nariz - furo) / 2, a / 1.33) * 400 / 1.35, 0.6 * 2 * q.t * (a + pino / 2) * 400 / 1.35,
                   1.8 * pino * q.t * 250 / 1.35) / 1e3 > rd


@pytest.mark.parametrize("d", cabos.DIAMETROS)
def test_terminais_encaixam(d):
    """A chapa de olhal entra no garfo e na manilha com folga, e o laço no olhal e no arco."""
    t = cabos.TERMINAIS[d]
    assert t.olhal.t < t.esticador.vao and t.olhal.t < t.manilha.vao
    assert t.olhal.ponta < t.esticador.fundo and t.olhal.ponta < t.manilha.fundo
    assert t.laco.grossura < t.esticador.boca and t.laco.canal < d and t.laco.grossura < t.manilha.vao


# --- a geometria -----------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def obra():
    p, e, a, b = galpao(CABO)
    return p, e, a, b, fb.nos_da_fabricacao(e, p.criterios), fb.fabricacao(e, p.criterios), md.montar(e, p.criterios)


def _pinos(tipicos, barra):
    """m, os pinos dos dois terminais: a origem do contorno do esticador e a da manilha."""
    saida = []
    for feito in tipicos.contraventamentos:
        for no in feito.nos:
            for b in no.barras:
                if b.ident == barra.id:
                    k = next(k for k, c in feito.chapas.items() if c.esticador.startswith(("ES", "MA")) and np.linalg.norm(
                        np.array(c.ponto(0.0, 0.0)) - np.array(feito.chapas[b.chapa].ponto(0.0, 0.0))) < 0.5)
                    saida.append(np.array(feito.chapas[k].ponto(0.0, 0.0), float))
    return saida


def test_cabo_e_terminais_fecham_a_distancia_entre_os_pinos(obra):
    """Do pino ao fim do laço, embaixo: esticador de 1" fechado (19,03") com metade do curso (3"), até o fundo do sapatilho; daí o sapatilho e a volta."""
    _p, _e, a, _b, t, f, _o = obra
    pinos = _pinos(t, a)
    assert len(pinos) == 2
    total = 1000 * float(np.linalg.norm(pinos[1] - pinos[0]))
    livre = next(m.peca.comprimento for m in f.marcas if m.marca.startswith("CV"))
    baixo, cima = (cabos.na_ponta(13.0, x).fim for x in (True, False))
    assert livre == pytest.approx(total - baixo - cima, abs=0.3)
    # o esticador montado menos a manilha; a barra redonda do olhal e a da manilha entram no arco do sapatilho, cada uma com a sua flecha
    flecha = lambda w: 19.05 - math.sqrt(19.05 ** 2 - w * w / 4)  # noqa: E731
    assert baixo - cima == pytest.approx((19.03 + 3 - 2.81) * 25.4 - flecha(0.8 * 22.4) + flecha(19.05), abs=0.3)


def test_comprimento_de_corte_do_cabo(obra):
    """O trecho reto mais o que cada laço gasta: dois ramos e a meia volta no sapatilho."""
    p, e, *_r, f, _o = obra
    reto = 2 * (69.9 + 1.5 * (13 + 3.8) + 295 - 38.1 / 2)
    assert cabos.cabo_no_laco(13.0) == pytest.approx(reto + math.pi * (38.1 / 2 + 3.8 + 6.5), abs=1.0)
    livre = next(m.peca.comprimento for m in f.marcas if m.marca.startswith("CV"))
    assert f"Cortar o cabo com {livre + 2 * cabos.cabo_no_laco(13.0):.0f} mm" in _textos(ed.estrutura_metalica(p, e).diferenca)


@pytest.mark.parametrize("perfil", TODOS.values())
def test_x_de_cabos_sem_encontro_e_com_as_pecas(perfil):
    p, e, _a, _b = galpao(perfil)
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not (t.sem_no or t.sem_cruzamento or t.redondas_juntas or t.terminais_no_cruzamento)
    f = fb.fabricacao(e, p.criterios)
    quantas = {}
    for c in f.chapas:
        if c.esticador:
            quantas[c.esticador[:2]] = quantas.get(c.esticador[:2], 0) + f.quantas[c]
            assert c.pintura == 0.0
    assert quantas == {"ES": 2, "MA": 2, "LC": 4} and fb.perimetro(perfil) == 0.0


def test_massa_das_pecas_e_a_do_catalogo(obra):
    """Esticador de 1": 10 lb. Manilha de 3/4": 2,72 lb. Laço: sapatilho de 0,50 lb, três grampos de 0,80 lb e o cabo da volta."""
    m = {c.esticador[:2]: c.peso for c in obra[5].chapas if c.esticador}
    assert m["ES"] == pytest.approx(4.54, abs=0.05) and m["MA"] == pytest.approx(1.23, abs=0.02)
    assert m["LC"] == pytest.approx(0.227 + 3 * 0.363 + 0.676 * cabos.cabo_no_laco(13.0) / 1000, abs=0.02)


def test_esticador_embaixo_e_manilha_em_cima(obra):
    assert cabos.fica_embaixo(0.5, 1) and not cabos.fica_embaixo(-0.5, 0) and cabos.fica_embaixo(0.0, 0) and not cabos.fica_embaixo(0.0, 1)
    z = {c.esticador[:2]: c.ponto(0.0, 0.0)[2] for f in obra[4].contraventamentos for c in f.chapas.values() if c.esticador}
    assert z["ES"] < 1.0 < 3.0 < z["MA"]


def test_x_baixo_avisa_o_cruzamento_nos_terminais():
    """O cruzamento fica a 1,154 × 1,281 = 1,48 m do pé de um dos cabos de 19 mm, e o terminal de baixo dele tem 1,51 m."""
    p, e = _galpao()
    a, b = (_barra(e, i, f, perfil="Cabo 19 mm", **TIRANTE) for i, f in (((0.0, 0.0, 0.0), (0.0, 5.0, 1.2)), ((0.0, 5.0, 0.0), (0.0, 0.0, 4.0))))
    y = 4 / (4 / 5 + 1.2 / 5)
    assert (5 - y) * math.hypot(1, 4 / 5) == pytest.approx(1.478, abs=1e-3) and cabos.na_ponta(19.0, True).fim == pytest.approx(1515, abs=1)
    assert fb.nos_da_fabricacao(e, p.criterios).terminais_no_cruzamento == [a.nome, b.nome]
    assert any("se cruzam no esticador ou no laço" in x and a.nome in x and b.nome in x for x in fb.fabricacao(e, p.criterios).avisos)


def test_cabo_curto_fica_sem_no_e_avisa():
    p, e = _galpao()
    c = _barra(e, (0.0, 0.0, 3.0), (1.0, 0.0, 4.0), perfil="Cabo 19 mm", **TIRANTE)
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert t.sem_no and any(c.nome in x for x in fb.fabricacao(e, p.criterios).avisos)


# --- a ligação lançada, as pranchas e as trocas ----------------------------------------------------------------------
def test_chapa_de_no_lancada_com_cabo():
    p, e, a, b = galpao(CABO)
    pilar = next(q for q in e.pilares if abs(q.x) < 0.01 and abs(q.y) < 0.01)
    f = gl.gerar(e, lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, a.id]))
    assert {c.esticador[:2] for c in f.chapas.values() if c.esticador} == {"ES", "LC"}
    with pytest.raises(gl.LigacaoInvalida, match="cabo de aço: parafuse a chapa de olhal"):
        gl.gerar(e, lm.LigacaoMetalica(tipo=lm.NO, pecas=[pilar.id, a.id], parametros={"prender": lm.SOLDADA}))
    for x, barra in ((0.0, a), (6.0, a), (6.0, b), (0.0, b)):
        _lancar(e, x, barra, espessura=12.5)
    t = fb.nos_da_fabricacao(e, p.criterios)
    assert not (t.sem_no or t.redondas_juntas)


def test_no_da_prancha_com_os_parafusos_da_chapa_de_olhal(obra):
    nos = [n for n in mc.nos(obra[6].cena) if n.tipo in mc.DAS_BARRAS]
    assert len(nos) == 4 and all(len(n.parafusos) == 2 for n in nos)


def test_prancha_traz_os_terminais(obra):
    t = _textos(ed.estrutura_metalica(*obra[:2]).diferenca)
    for texto in ("Esticador garfo e olhal 1\" × 6\"", "Manilha reta 3/4\"", "sapatilho e 3 grampos", DE_1770, "44,5 kN", "46,6 kN"):
        assert texto in t, texto


def test_cabo_e_pecas_compradas_fora_do_cnc(obra):
    p, e = obra[:2]
    assert not {"CV", "ES", "MA", "LC"} & {x.marca[:2] for x in exportar_cnc.linhas(e, p.criterios) if getattr(x, "nc", "") or x.marca[:2] != "CV"}
    assert issubclass(cnc.SemNC, Exception)


def test_ida_e_volta_no_tekla_separa_o_cabo_da_barra():
    for nome in (*TODOS.values(), 'Ø 3/4"', 'Ø 3/8"'):
        material = tp.aco_no_tekla(DE_1770 if pf.do_cabo(nome) else "ASTM A36", None)
        assert tp.perfil_do_estructo({"perfil": tp.nome_no_tekla(nome, None), "material": material}) == (nome, True)


def test_cabo_nao_se_copia_para_os_perfis_proprios():
    with pytest.raises(ValueError, match="o cabo de aço não tem cópia"):
        biblioteca.de_catalogo(pf.perfil(CABO), "Cópia")


def test_mensagens_falam_do_cabo():
    p, e = _galpao()
    c = _barra(e, (0.0, 0.0, 0.0), (6.0, 0.0, 4.0), perfil=CABO, **TIRANTE)
    c.funcao = "Terça"
    assert "o cabo de aço só trabalha" in bm.erro_do_tirante(c)
    assert bm.do_tirante(CABO) == dict(articulada_inicio=True, articulada_fim=True, so_tracao=True)


@pytest.mark.parametrize("sobe", [0.0, 2.0])
def test_cabos_em_linha_ficam_cada_um_com_os_seus_terminais(sobe):
    """Dois vãos seguidos: em cada ponta, a chapa de olhal, o esticador ou a manilha e o laço; e o parafuso de cada chapa prende o cabo dela."""
    p, e = _galpao()
    a, b = (_barra(e, i, f, perfil=CABO, **TIRANTE) for i, f in (((0.0, 0.0, 2.0 - sobe), (6.0, 0.0, 2.0)), ((6.0, 0.0, 2.0), (12.0, 0.0, 2.0 + sobe))))
    cena = md.montar(e, p.criterios).cena
    pecas = {x.elemento_id: x for x in cena.pecas if x.elemento_id in (a.id, b.id)}
    assert len(pecas) == 2
    for barra in (a, b):
        v = pecas[barra.id]
        assert sorted(c.dados.aco for c in v.terminais) == ["ASTM A36"] * 2 + ["ASTM F1145", "Forjado e cabo galvanizado", "Forjado e cabo galvanizado", "Forjado, grau 6"]
        assert sum(any(q is v for q in x.pecas) for x in cena.parafusos) == 4


def test_padrao_de_todo_criterio_de_escolha_esta_nas_opcoes():
    assert not [c.chave for c in CRITERIOS if c.tipo == "escolha" and c.opcoes and c.padrao not in c.opcoes]
