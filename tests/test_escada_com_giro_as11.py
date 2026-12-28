"""AS.11a: a escada em L e em U com patamar sobre pilaretes. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import ligacoes_escada as le
from estructo.aco import patamar_da_escada as pt
from estructo.aco import verificacao_edificio
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.materiais import aco
from estructo.aco.pe_topo_escada import CHUMBADORES
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import Edificio, Material, Pavimento, Projeto
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import elementos as el
from estructo.modelo import macros_escada_giro as eg
from estructo.modelo import pre_moldado as pm
from tests.test_macros_metalicas_met20d import _por

GAMAS = {"gama_peso_proprio": 1.25, "gama_permanente": 1.5, "gama_variavel": 1.5, "flecha_viga": 350.0}


def _mezanino(altura: float = 3.4, graus: float = 0.0, concreto: bool = False):
    """Um piso de 6 × 5 m; a escada chega na viga V1, ao longo de x em y = 0 ou a `graus` disso."""
    pavs = [Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Mezanino", altura, altura, "Cobertura")]
    e = Edificio("Mezanino", "Residencial", tipo_estrutura=pm.METALICA, pavimentos=pavs)
    sobe = 6.0 * math.tan(math.radians(graus))
    cantos = ((0.0, -sobe / 2), (6.0, sobe / 2), (6.0, 5.0), (0.0, 5.0))
    for k, (x, y) in enumerate(cantos, 1):
        e.pilares.append(el.Pilar(nome=f"P{k}", x=x, y=y, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[1].id, lances=[el.LancePilar(pavs[1].id, perfil="HP 250 × 62,0")]))
    for k in range(4):
        a, b = k, (k + 1) % 4
        viga = {"b": 0.20, "h": 0.50} if concreto and not k else {"perfil": "W 310 × 38,7"}
        pavs[1].vigas.append(el.Viga(nome=f"V{k + 1}", pontos=[cantos[a], cantos[b]], apoios=[e.pilares[a].id, e.pilares[b].id], **viga))
    return Projeto(edificios=[e], materiais=[Material("C30", 30.0)]), e


def _escada(e, forma=cj.EM_U, giro=cj.VIRA_A_ESQUERDA, **v):
    """Na planta: o pé e o rumo do primeiro lance. No U ele desce em y; no L corre em x e o segundo sobe em y."""
    para = 1 if giro == cj.VIRA_A_ESQUERDA else -1
    pe, rumo = ((3.0 - 0.6 * para, -0.5, 0.0), (0.0, -1.0)) if forma == cj.EM_U else ((3.0 - 3.0 * para, -3.2, 0.0), (para, 0.0))
    return _por(e, cj.ESCADA_LU, [pe, (pe[0] + 3 * rumo[0], pe[1] + 3 * rumo[1], 0.0)], forma=forma, giro=giro, **{"subida": cj.PELA_ALTURA, "altura": 3.4, **v})


def _resolvida(e, c):
    return eg.resolver(c, cj.conferir(c.tipo, c.parametros), e)


def _pecas(e, c) -> dict:
    por = {x.id: x for x in (*e.chapas_metalicas, *e.parafusos_metalicos, *e.soldas_metalicas, *e.barras_metalicas)}
    return {k: por[i] for k, i in {**c.criadas, **c.barras}.items()}


def _guarda_corpo(e, c, **v):
    """Por fora da escada em U que vira à esquerda, contornando o patamar."""
    return _por(e, cj.GUARDA_CORPO, base=[c.barras[k] for k in ("1.LD1", "VD", "V2", "VE", "2.LD1")], **v)


def _verificar(p, e):
    return verificacao_edificio.verificar(p, e, pdm.portico_resolvido(p, e))


# ---------------------------------------------------------------------------------------------------- geometria
def test_escada_em_u_a_mao():
    """3,40 m com piso de 28 cm: 19 espelhos (2e + p = 63,8 cm; com 20, 62,0). Dez no primeiro lance e nove no segundo: patamar a 10·3,40/19 = 1,789 m. O U 12" tem mesa de
    74 mm: cada lance mede 1,148 m por fora, e o patamar 2 × 1,148 + 0,10 = 2,396 m. O segundo lance tem um degrau no nível do patamar e oito acima: 8 × 0,28 = 2,24 m."""
    _p, e = _mezanino()
    c = _escada(e)
    g = _resolvida(e, c).viradas[0]
    assert (g.primeiro.n, g.segundo.n) == (10, 9) and g.primeiro.H == pytest.approx(34.0 / 19) and g.primeiro.H + g.segundo.H == pytest.approx(3.4)
    assert (g.comprimento, g.yb - g.ya) == (1.20, pytest.approx(2.396))
    assert g.primeiro.L == pytest.approx(2.52) and g.segundo.L == pytest.approx(2.24) and len(g.segundo.degraus) == 9
    # o último piso encosta na face da mesa da V1, de 165 mm; o segundo lance fica à esquerda de quem sobe o primeiro, que desce em y
    chega = g.segundo.ponto(g.segundo.L, 0.0, 0.0)
    assert chega[1] == pytest.approx(-0.0825, abs=1e-6) and chega[0] == pytest.approx(2.4 + 1.148 + 0.10)
    # o patamar fica do fim do primeiro lance para lá, com o segundo na mesma linha de frente
    pecas = _pecas(e, c)
    y = [pecas[k].inicio[1] for k in ("V1", "V2")]
    assert y[0] - y[1] == pytest.approx(1.20 - 0.06604) and all(pecas[k].inicio[2] == pytest.approx(34.0 / 19 - 0.00475 - 0.127) for k in ("V1", "V2", "VE", "VD"))
    assert all(pecas[f"P{k}"].inicio[2] == 0.0 for k in range(1, 5))


@pytest.mark.parametrize("giro, para", [(cj.VIRA_A_ESQUERDA, 1), (cj.VIRA_A_DIREITA, -1)])
def test_escada_em_l_a_mao(giro, para):
    """O segundo lance sai da lateral do patamar, a 90°, e o eixo dele passa a meio lance do fundo do patamar, menos o lugar da ligação: a chapa de
    9,5 mm fica a 74 − 7,2 − 9,5 = 57,3 mm da borda e tem de livrar as costas da viga do fundo, a 66,04 mm, e 15 mm de solda. 1,20 − 1,148/2 − 0,0237 = 0,602 m da frente."""
    _p, e = _mezanino()
    g = _resolvida(e, _escada(e, cj.EM_L, giro)).viradas[0]
    assert g.primeiro.d @ g.segundo.d == pytest.approx(0.0) and np.cross(g.primeiro.d, g.segundo.d)[2] == pytest.approx(para)
    assert g.yb - g.ya == pytest.approx(1.148) and g.saida == ("VE" if para > 0 else "VD")
    ao_longo = (g.segundo.O - g.primeiro.O) @ g.primeiro.d
    assert ao_longo - g.primeiro.L == pytest.approx(1.20 - 0.574 - 0.02374)
    assert g.segundo.ponto(g.segundo.L, 0.0, 0.0)[1] == pytest.approx(-0.0825, abs=1e-6)


@pytest.mark.parametrize("forma, giro, v", [
    (cj.EM_U, cj.VIRA_A_ESQUERDA, {}), (cj.EM_U, cj.VIRA_A_DIREITA, {"degrau": cj.DE_GRADE}), (cj.EM_L, cj.VIRA_A_ESQUERDA, {"prender": cj.SOLDADO}),
    (cj.EM_L, cj.VIRA_A_DIREITA, {"viga": 'U 12" × 30,80', "largura": 1.4, "patamar": 1.8})])
def test_tudo_encosta_e_todo_parafuso_aperta(forma, giro, v):
    _p, e = _mezanino()
    c = _escada(e, forma, giro, **v)
    pecas = _pecas(e, c)
    assert not sem_contato(e) and {"V1", "V2", "VE", "VD", "P1", "P2", "P3", "P4", "PT", "1.LE1", "2.LD1", "2.CVE", "2.CTE", "2.DG0"} <= set(pecas)
    with pa.lendo(e):
        for x in e.parafusos_metalicos:
            assert all(len(q.ids) >= (1 if x.chumbador else 2) for q in pa.pegas(e, x)), x.nome
        assert not any(pa.furos_na_borda(e, x) for x in e.chapas_metalicas)


def test_desliza_ate_a_viga_e_avisa_quando_nao_ha():
    """O pé marcado 40 cm mais longe não muda o topo: a escada inteira anda. A mais de 1,50 m, ela fica onde foi marcada."""
    _p, e = _mezanino()
    c = _escada(e)
    longe = cj.ConjuntoMetalico("EL9", cj.ESCADA_LU, [(2.4, -0.9, 0.0), (2.4, -4.0, 0.0)], c.u, c.normal, [], dict(c.parametros))
    g, outra = _resolvida(e, c), _resolvida(e, longe)
    assert outra.andou - g.andou == pytest.approx(0.40) and outra.lances[1].ponto(outra.lances[1].L, 0, 0)[1] == pytest.approx(g.lances[1].ponto(g.lances[1].L, 0, 0)[1])
    solta = _resolvida(e, cj.ConjuntoMetalico("EL8", cj.ESCADA_LU, [(2.4, -3.0, 0.0), (2.4, -4.0, 0.0)], c.u, c.normal, [], dict(c.parametros)))
    assert solta.andou == 0.0 and solta.lances[-1].apoio is None and "ficou solta" in solta.avisos[0]


def test_chega_numa_viga_de_vies_e_numa_de_concreto():
    """A 10° o canto do último degrau que chega antes encosta na face: ele cresce 1,00·tan 10° = 17,6 cm no outro lado. Na de concreto a chapa vai chumbada na face."""
    _p, e = _mezanino(graus=10.0)
    g = _resolvida(e, _escada(e)).viradas[0]
    s = g.segundo
    assert abs(s.tan) == pytest.approx(math.tan(math.radians(10.0)), rel=1e-6) and s.apoio.face == pytest.approx(s.L + 0.5 * abs(s.tan))
    assert abs(s.tras(s.degraus[-1], 0.5) - s.tras(s.degraus[-1], -0.5)) == pytest.approx(math.tan(math.radians(10.0)))
    assert not sem_contato(e)
    _p, e = _mezanino(concreto=True)
    pecas = _pecas(e, _escada(e))
    assert pecas["2.CCE"].chumbador and "2.PTE" not in pecas and not sem_contato(e)


@pytest.mark.parametrize("v, texto", [
    ({"viga": "W 310 × 38,7"}, "use um perfil U"), ({"pilarete": "HP 250 × 62,0"}, "tubo quadrado"), ({"espelhos": 19, "primeiro": 18}, "pelo menos dois espelhos"),
    ({"patamar": 0.8}, "patamar é mais curto"), ({"altura": 0.72, "espelhos": 0, "primeiro": 0, "viga": 'U 12" × 30,80'}, "pilarete")])
def test_recusas(v, texto):
    _p, e = _mezanino()
    with pytest.raises(cm.ComandoRecusado, match=texto):
        _escada(e, **v)


def test_acompanha_a_viga_e_volta_do_arquivo(tmp_path):
    from estructo.modelo import arquivo_provisorio as arq
    p, e = _mezanino()
    c = _escada(e)
    arq.salvar(p, tmp_path / "x.json")
    lido = arq.abrir(tmp_path / "x.json").edificios[0]
    assert lido.conjuntos_metalicos == e.conjuntos_metalicos and not sem_contato(lido)
    antes = {k: x.inicio for k, x in _pecas(e, c).items() if k in c.barras}
    cm.aplicar(e, cj.lancar(e, replace(c, parametros={**c.parametros, "entre": 0.30})))
    c = e.conjuntos_metalicos[0]
    depois = {k: x.inicio for k, x in _pecas(e, c).items() if k in c.barras}
    assert depois["2.LE1"][0] - antes["2.LE1"][0] == pytest.approx(0.20) and depois["1.LE1"] == pytest.approx(antes["1.LE1"])


# ---------------------------------------------------------------------------------------------------- cargas e pórtico
def test_carga_variavel_a_mao():
    """3,0 kN/m² em 9 + 9 degraus de 1,00 × 0,28 m e no patamar de 1,20 × 2,396 m: 15,12 + 8,63 = 23,75 kN."""
    _p, e = _mezanino()
    c = _escada(e)
    barras = {k: x for k, x in _pecas(e, c).items() if k in c.barras}
    assert sum(b.carga_variavel * b.comprimento for b in barras.values()) == pytest.approx(3.0 * (18 * 0.28 + 1.20 * 2.396), rel=1e-4)


def test_as_longarinas_se_apoiam_no_patamar():
    """O segundo lance e metade do primeiro descem pelos pilaretes: com a mesma carga, os dois da frente, onde os lances se prendem, levam mais que os de trás."""
    p, e = _mezanino()
    c = _escada(e)
    r = _verificar(p, e)
    por = {x.nome: x for x in r.perfis if x.tipo == "Pilar"}
    n = {k: next(v.solicitante for v in por[f"EL1-P{k}"].verificacoes if v.nome == "Compressão") for k in range(1, 5)}
    assert min(n[1], n[2]) > 2 * max(n[3], n[4])
    assert not any("não está no pórtico" in a or "aplique a macro de novo" in a for a in r.avisos), r.avisos
    # simétrica: os dois da frente levam quase o mesmo
    assert n[1] == pytest.approx(n[2], rel=0.10)
    nomes = {x.nome for x in r.perfis}
    assert {"EL1 lance 1-DG2", "EL1 lance 1-pé", "EL1 lance 1-topo", "EL1 lance 2-partida", "EL1 lance 2-topo", "EL1-PT", "EL1-quadro", "EL1-P4"} <= nomes
    assert "EL1 lance 2-pé" not in nomes and all(v.aproveitamento <= 1.0 for x in r.perfis if x.nome.startswith("EL1") for v in x.verificacoes)
    assert len(eg.lances(e.conjuntos_metalicos[0], e)) == 2 and c.barras


@pytest.mark.parametrize("forma", [cj.EM_U, cj.EM_L])
def test_a_carga_vertical_chega_aos_apoios(forma):
    """Pés do primeiro lance, pilaretes e topo do segundo levam 1,25 do peso dos perfis, 1,5 do que está em cima deles e 1,5 da carga variável."""
    p, e = _mezanino()
    c = _escada(e, forma=forma)
    v = verificacao_edificio.Verificador(p, e, pdm.portico_resolvido(p, e))
    barras = {k: x for k, x in _pecas(e, c).items() if k in c.barras}
    total = sum((1.25 * 78.5 * secao(x.perfil).area + 1.5 * (x.carga_permanente + x.carga_variavel)) * x.comprimento for x in barras.values())
    chega = 0.0
    for k, fim in (("1.LE1", False), ("1.LD1", False), ("2.LE1", True), ("2.LD1", True), *((f"P{k}", False) for k in range(1, 5))):
        nomes, f = v.no_apoio(c.barras[k], fim)
        chega -= f[nomes.index("ELU1"), 2]
    assert chega == pytest.approx(total, rel=0.01)


def test_a_forca_no_corrimao_do_patamar_desce_pelos_pilaretes():
    """A força vai aos pilaretes com a marca «O piso segura a viga» ou sem ela. As travessas soldadas seguram o giro das vigas, e o momento que elas tiram aparece na
    solda delas, na alma da viga e no alto dos pilaretes (D-4341 e D-4342)."""
    momentos, vistos = [], []
    for v in ({"horizontal": 0.0}, {"piso_segura": True}, {}):
        p, e = _mezanino()
        _guarda_corpo(e, _escada(e), **v)
        r = _verificar(p, e)
        do = {(x.nome, y.nome): y.solicitante for x in r.perfis if x.nome.startswith("EL1") for y in x.verificacoes}
        momentos.append([max(do[f"EL1-P{k}", "Solda do pilarete na placa"] for k in (3, 4)), do["EL1-quadro", "Alma da viga na travessa"], do["EL1-P4", "Solda do pilarete embaixo da alma"]])
        vistos.append(do)
        assert all(y.aproveitamento <= 1.0 for x in r.perfis if x.nome.startswith("EL1") for y in x.verificacoes)
        assert not any("piso do patamar junto de" in a.lower() or "pontas de EL1" in a for a in r.avisos), r.avisos
    assert all(com > 1.5 * sem for com, sem in zip(momentos[1], momentos[0])) and momentos[2] == pytest.approx(momentos[1], rel=1e-6)
    assert vistos[1].keys() == vistos[2].keys() and ("EL1-V2", "Torção com flexão") in vistos[1] and ("EL1-VE", "Torção com flexão") in vistos[1]


def test_pilarete_embaixo_das_almas():
    """As paredes de fora do tubo, a 47,6 mm do eixo dele, ficam no meio da alma das duas vigas do canto: U 10\" de 66 mm com alma de 6,1, a 66 − 3,05 = 62,95 mm da borda."""
    _p, e = _mezanino()
    c = _escada(e)
    g, b = _resolvida(e, c).viradas[0], _pecas(e, c)
    viga = secao('U 10" × 22,77')
    for k, x, y in ((1, 0.0, g.ya), (2, 0.0, g.yb), (3, g.comprimento, g.ya), (4, g.comprimento, g.yb)):
        onde = np.array(b[f"P{k}"].inicio) - g.primeiro.O
        for daqui in (abs(onde @ g.primeiro.d - g.frente - x), abs(onde @ g.primeiro.w - y)):
            assert daqui - (0.1 - 0.00475) / 2 == pytest.approx(viga.b - viga.tw / 2, abs=1e-4)


def test_guarda_corpo_de_um_lado_com_chegada_de_vies():
    """Só uma longarina do segundo lance leva a força no corrimão: as combinações das duas têm de casar na conta do travamento."""
    p, e = _mezanino(graus=8.0)
    c = _escada(e, forma=cj.EM_L)
    _por(e, cj.GUARDA_CORPO, base=[c.barras[k] for k in ("1.LD1", "VD", "V2", "2.LD1")])
    assert {"EL1 lance 1-travamento", "EL1 lance 2-travamento"} <= {x.nome for x in _verificar(p, e).perfis}


def test_degrau_de_grade_soldado_que_sai_da_viga():
    """A frente dele não chega às longarinas: uma chapa recuada leva a carga a elas, com 3,75·(1 + 50/200) = 4,69 kN num filete da altura dela."""
    p, e = _mezanino()
    c = _escada(e, degrau=cj.DE_GRADE, prender=cj.SOLDADO)
    pecas = _pecas(e, c)
    assert all(c.criadas["2.DG0R"] in pecas[f"2.SD{lado}1"].secundarias for lado in "ED") and not sem_contato(e)
    avisos = _verificar(p, e).avisos
    assert not any("frentes da grade" in a for a in avisos), avisos
    v = {**cj.conferir(cj.ESCADA_LU, c.parametros), "t_lateral": 6.35}
    from estructo.modelo.macros_escada import _frente
    assert le.do_degrau(v, 3.75, 0.0, 200.0, 4.75, None, 0.0, (6.1, 400.0), aco("ASTM A36"), 50.0)[0].sd == pytest.approx(4687.5 / _frente(v), rel=1e-3)


@pytest.mark.parametrize("chumbador", CHUMBADORES)
def test_todos_os_chumbadores_do_painel(chumbador):
    """O de 3/8", sem dado de catálogo, sai como «não verificado», como no pé da escada."""
    p, e = _mezanino()
    _escada(e, chumbador=chumbador)
    r = _verificar(p, e)
    tem = any(y.nome.startswith("Chumbadores do pé") for x in r.perfis if x.nome == "EL1-P1" for y in x.verificacoes)
    assert tem == (CHUMBADORES[chumbador] is not None) == (not any("placa do pé dos pilaretes" in a for a in r.avisos))


def test_guarda_corpo_contorna_o_patamar_por_cima_do_piso():
    """A placa do montante assenta no piso, e não dentro dele: 1,789 m, a cota do patamar. O corrimão de 0,92 m segue sem interrupção (NBR 9050)."""
    from estructo.aco import conferencia_modelo as conf
    _p, e = _mezanino()
    c = _escada(e)
    g = _guarda_corpo(e, c)
    pecas = _pecas(e, g)
    no_patamar = [x for k, x in pecas.items() if ".PL" in k and x.nome.startswith("GC1") and abs(x.normal[2]) > 0.999]
    assert no_patamar and all(x.origem[2] - x.espessura / 2000 == pytest.approx(34.0 / 19, abs=1e-6) for x in no_patamar)
    assert not [x for x in conf.conferir(e) if x.tipo == conf.CHOQUE and "EL1.PT" in x.nomes]
    altos = {round(x.inicio[2], 3) for k, x in pecas.items() if "CI" in k and k in g.barras and abs(x.inicio[2] - x.fim[2]) < 1e-6}
    assert any(abs(z - (34.0 / 19 + 0.92 - 0.0211)) < 0.002 for z in altos), altos


# ---------------------------------------------------------------------------------------------------- contas do patamar
def test_piso_do_patamar_a_mao():
    """Chapa de 4,75 mm a cada 0,60 m, com 0,40 kN/m² permanentes (0,50 de cálculo) e 3,0 de carga: q = 5,0 e 3,4 kN/m². M = 5,0·0,6²/8 = 0,225 kN·m/m;
    W = 1000·4,75²/6 = 3760 mm³/m, MRd = 3760·250/1,1 = 0,8546 kN·m/m. I = 1000·4,75³/12 = 8931 mm⁴/m; 3,4·600⁴/(200000·8931·145) = 1,701 mm, limite 600/350 = 1,714."""
    t = 4.75e-3
    m, f = pt.do_piso(0.60, 3, t ** 2 / 6, t ** 3 / 12, (0.50, 0.40), 3.0, aco("ASTM A36"), GAMAS)
    assert m.solicitante == pytest.approx(0.225) and m.resistente == pytest.approx(0.8546, rel=1e-3)
    assert f.solicitante == pytest.approx(1.701, rel=2e-3) and f.resistente == pytest.approx(1.714, rel=1e-3)
    _m, so = pt.do_piso(0.60, 1, t ** 2 / 6, t ** 3 / 12, (0.50, 0.40), 3.0, aco("ASTM A36"), GAMAS)
    assert so.solicitante / f.solicitante == pytest.approx(5 / 384 * 145)


@pytest.mark.parametrize("vao", (0.53, 0.60, 1.20))
def test_forca_concentrada_na_chapa_do_patamar(vao):
    """Placa longa apoiada nos dois lados, com a força num círculo no meio (Roark, Formulas for Stress and Strain, 7.ª ed., tabela 11.4, caso 1b, a/b infinito):
    M/P = [(1 + ν)·ln(2b/(π·r)) + 1]/(4π). O quadrado de lado s vale o círculo com a mesma média de ln r: ln(r/s) = ½·ln ½ + π/4 − 3/2 + ½, r = 0,5705·s."""
    r = 0.20 * math.exp(math.log(0.5) / 2 + math.pi / 4 - 1.0)
    assert pt.momento_na_chapa(vao) == pytest.approx((1.3 * math.log(2 * vao / (math.pi * r)) + 1) / (4 * math.pi), rel=0.01)


def test_piso_do_patamar_com_a_forca_concentrada_a_mao():
    """Grade 25 × 5 / 30 no vão de 0,53 m: em 20 cm cabem 6 barras, 0,18 m. M = 0,50·0,53²/8 + 1,5·2,5·0,53/4/0,18 = 0,0176 + 2,7604 = 2,7780 kN·m/m;
    W = 5·25²/6·1000/30 = 17361 mm³/m, MRd = 17361·250/1,1 = 3,9457: 0,704."""
    x = pt.do_piso_com_concentrada(0.53, 17361e-9, 0.50, 0.53 / 4 / 0.18, aco("ASTM A36"), GAMAS)
    assert x.solicitante == pytest.approx(2.7780, rel=1e-4) and x.aproveitamento == pytest.approx(0.704, abs=1e-3)


@pytest.mark.parametrize("v", ({}, {"degrau": cj.DE_GRADE}), ids=("chapa", "grade"))
def test_o_patamar_de_partida_atende_com_a_forca_concentrada(v):
    p, e = _mezanino()
    _escada(e, **v)
    r = _verificar(p, e)
    piso = next(x for x in r.perfis if x.nome == "EL1-PT")
    flexao = next(x for x in piso.verificacoes if x.nome == "Flexão do piso")
    assert flexao.combinacao == "Concentrada de 2,5 kN" and 0.5 < flexao.aproveitamento < 1.0
    assert not any("força concentrada" in a for a in r.avisos)


def test_flecha_do_vao_da_ponta_de_tres_continuos():
    """O 1/145 é o da viga de três vãos iguais e carga uniforme: a da ponta, com momento qℓ²/10 no apoio, y = q·x·(ℓ³/24 − x²ℓ/12·… ) integrada aqui por diferenças."""
    x = np.linspace(0.0, 1.0, 4001)
    momento = 0.4 * x - x ** 2 / 2                           # q = ℓ = 1: a reação da ponta é 0,4
    giro = np.concatenate([[0.0], np.cumsum((momento[1:] + momento[:-1]) / 2 * np.diff(x))])
    y = np.concatenate([[0.0], np.cumsum((giro[1:] + giro[:-1]) / 2 * np.diff(x))])
    assert np.abs(y - x * y[-1]).max() == pytest.approx(1 / 145, rel=0.01)


def test_tracao_no_chumbador_a_mao():
    """Chumbadores a 85 mm do centro, tubo de 100 × 4,75 (aperta a 47,6 mm). M = 2,0 kN·m: T = 2000/(2·132,6) = 7,54 kN cada um. Com 20 kN de compressão:
    (2000 − 20·47,6)/265,2 = 3,95 kN. Com 60 kN não puxa."""
    assert pt.tracao_no_chumbador(0.0, 2.0, 0.0, 85.0, 47.625) == pytest.approx(7.54, abs=0.01)
    assert pt.tracao_no_chumbador(20.0, 1.2, -0.8, 85.0, 47.625) == pytest.approx(3.95, abs=0.01)
    assert pt.tracao_no_chumbador(60.0, 2.0, 0.0, 85.0, 47.625) == 0.0


def test_soldas_do_pilarete_a_mao():
    """Em volta do tubo de 100 mm: 10 kN em 400 mm = 25 N/mm; 0,6 + 0,4 kN·m sobre 4·100²/3 = 13333 mm² = 75; 6 kN em dois lados = 30. √(100² + 30²) = 104,4 N/mm.
    Resiste, com E70XX e perna de 5 mm: 0,6·485·3,536/1,35 = 762 N/mm."""
    volta = pt.em_volta("Solda", -10.0, 0.6, -0.4, 6.0, 100.0, 5.0, 485.0)
    assert volta.sd == pytest.approx(104.4, abs=0.1) and volta.rd == pytest.approx(762.1, abs=0.2)


def test_solda_da_tampa_no_canto_a_mao():
    """Tampa de 40 a 160 mm embaixo de duas mesas de 60. Filetes de 120 em x = 40 e em y = 40, de 20 em x = 160 e em y = 160, e de 100 em x = 60 e em y = 60: 480 mm.
    Centro em (120·40 + 120·100 + 20·160 + 20·50 + 100·60 + 100·110)/480 = 79,17 mm. Σ∫x² = 120·39,17² + 120·20,83² + 120³/12 + 20·80,83² + 20·29,17² + 20³/12 +
    100·19,17² + 100·30,83² + 100³/12 = 744000 mm³; Σ∫xy = 2·120·(−39,17)·20,83 + 2·20·80,83·(−29,17) + 2·100·(−19,17)·30,83 = −408333 mm³.
    M = 1,0 kN·m em torno das duas, em sentidos opostos: o plano inclinado é 10⁶/(744000 + 408333) = 0,8678 N/mm por mm de x − y, e o canto (160, 40) tem 120: 104,1 N/mm.
    No mesmo sentido, 10⁶/(744000 − 408333) = 2,979 por mm de x + y, e o canto (40, 40) tem −78,33: 233,4 N/mm, o pior."""
    assert pt.da_tampa(0.0, 1.0, 1.0, 0.0, 40.0, 160.0, 60.0, 5.0, 485.0).sd == pytest.approx(233.4, rel=2e-3)
    # 48 kN a 20,83 mm do centro, nas duas direções: 100 + 2,979·(−78,33)·1,0 = −133,4 no canto; do outro lado, (160, 60): 100 + 2,979·61,67 = 283,7 N/mm
    assert pt.da_tampa(48.0, 0.0, 0.0, 0.0, 40.0, 160.0, 60.0, 5.0, 485.0).sd == pytest.approx(283.7, rel=2e-3)


def test_ponta_da_viga_do_lado_na_tampa_a_mao():
    """2,32 kN·m e 6 kN em dois filetes de 107 mm: 2,32·10⁶/(107²/3) + 6000/214 = 607,9 + 28,0 = 635,9 N/mm. Na escada, o comprimento é o da tampa além da mesa: 172,6 − 66."""
    assert pt.da_viga_do_lado(-6.0, 2.32, 107.0, 5.0, 485.0).sd == pytest.approx(635.9, abs=0.2)
    p, e = _mezanino()
    _guarda_corpo(e, _escada(e))
    casos = [y for x in _verificar(p, e).perfis if x.nome == "EL1-P4" for y in x.verificacoes if y.nome == "Solda da viga do lado na tampa"]
    assert 0.6 < casos[0].aproveitamento < 1.0 and next(q.valor for q in casos[0].passos if q.simbolo == "comprimento") == pytest.approx(2 * 106.6, abs=0.3)


def test_travessa_na_alma_da_viga_a_mao():
    """Travessa de 100 × 50 mm com mesa de 5 (alma de 90). Axial 10/280 mm = 35,7; M = 1,0 kN·m sobre 50·100 + 90³/300 = 7430 mm²: 134,6; de lado 2000/100 = 20 e a
    torção de 0,1 kN·m nas mesas, 10⁵/5000 = 20; cortante 6000/180 = 33,3. √(170,3² + 40² + 33,3²) = 178,1 N/mm.
    Na alma de 6,1 mm: 10/2 + 1/0,095 = 15,53 kN contra 4π·(6,1²/4)·250/1,1 = 26,57 kN."""
    s = SimpleNamespace(h=0.100, b=0.050, tf=0.005, tw=0.004)
    assert pt.da_travessa((10.0, 6.0, -2.0), (0.1, -1.0, 0.0), s, 5.0, 485.0).sd == pytest.approx(178.1, abs=0.1)
    x = pt.alma_da_viga(-10.0, 1.0, s, SimpleNamespace(tw=0.0061), aco("ASTM A36"))
    assert x.sd == pytest.approx(15.53, abs=0.01) and x.rd == pytest.approx(26.57, abs=0.01)


def test_pilarete_embaixo_da_alma_a_mao():
    """Tubo de 100 × 4,75: 0,5 kN·m entre as paredes, a 95,25 mm, são 5,25 kN; com 20 kN de compressão, 15,25 numa e 4,75 na outra, sem puxar. Alma de 6,1 e mesa de
    11,1 mm com a tampa de 9,5: 6,1 + 2·20,6 = 47,3 mm de parede, 47,3·4,75·250/1,1 = 51,06 kN, e 15250/47,3 = 322 N/mm no filete. Puxando 4 kN: 5,25 + 2 = 7,25 kN."""
    tubo, viga, a36 = SimpleNamespace(h=0.100, tw=0.00475), replace(secao('U 10" × 22,77'), tw=0.0061, tf=0.0111), aco("ASTM A36")
    r = {x.titulo: x for x in pt.no_canto(20.0, 0.5, tubo, viga, 0.156, a36, a36, 9.5, 5.0, 485.0)}
    assert set(r) == {"Alma da viga sobre o pilarete", "Parede do pilarete embaixo da alma", "Solda do pilarete embaixo da alma"}
    assert r["Alma da viga sobre o pilarete"].sd == pytest.approx(15.25, abs=0.01) and r["Parede do pilarete embaixo da alma"].rd == pytest.approx(51.06, abs=0.05)
    assert r["Solda do pilarete embaixo da alma"].sd == pytest.approx(322.4, abs=0.5)
    assert {x.titulo: x.sd for x in pt.no_canto(-4.0, 0.5, tubo, viga, 0.156, a36, a36, 9.5, 5.0, 485.0)}["Viga puxada pelo pilarete"] == pytest.approx(7.25, abs=0.01)


def test_degrau_que_sai_da_viga_a_mao():
    """A ligação começa 50 mm atrás da borda: 3,75 kN em 200 mm de filete, com braço de 150: 18,75 + 6·3750·150/200² = 18,75 + 84,4 = 103,1 N/mm."""
    v = {"degrau": cj.DE_CHAPA, "t_lateral": 6.35, "espessura": 4.75}
    assert le.do_degrau(v, 3.75, 0.0, 200.0, 4.75, None, 0.0, (6.1, 400.0), aco("ASTM A36"), 50.0)[0].sd == pytest.approx(103.1, abs=0.1)
    p, e = _mezanino()
    _escada(e)
    pior = max((y for x in _verificar(p, e).perfis if x.nome == "EL1 lance 2-DG2" for y in x.verificacoes if y.nome == "Parafuso do degrau"), key=lambda y: y.aproveitamento)
    assert pior.combinacao.startswith("Degrau da partida")


# ---------------------------------------------------------------------------------------------------- tela
def test_dois_cliques_na_planta(qtbot):
    """O primeiro clique é o pé e o segundo dá só o rumo, na ordem em que foram marcados; a altura vem do painel."""
    from PySide6.QtCore import QPoint, Qt

    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.show()
    p, e = _mezanino()
    janela.definir_projeto(p)
    w = janela.abrir_macro_metalica(cj.ESCADA_LU)
    qtbot.waitExposed(w)
    w.abrir_vista(next(v for v in w.vistas if v.nome == "Fundação"))
    w.painel.campos["altura"].definir_valor(3.4)
    w.quadro.grab()
    for ponto in ((2.4, -0.5), (2.4, -3.5)):
        q = w.quadro.na_tela(ponto)
        qtbot.mouseClick(w.quadro, Qt.MouseButton.LeftButton, pos=QPoint(round(q.x()), round(q.y())))
    c = e.conjuntos_metalicos[0]
    assert c.pontos[0][1] > c.pontos[1][1] and c.parametros["subida"] == cj.PELA_ALTURA and w.macro.nome == "EL1"
    assert w.painel.titulo.text() == "EL1: escada em L ou U" and not w.painel.botao_soltar.isVisible()
    assert sum(s.H for s in _resolvida(e, c).lances) == pytest.approx(3.4)
