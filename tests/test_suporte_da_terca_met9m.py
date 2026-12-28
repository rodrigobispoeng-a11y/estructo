"""MET.9m: o suporte da terça como peça do modelo (D-3325).

As medidas esperadas são contas à mão, em mm, com as seções do catálogo: viga W 200 × 26,6 (d 207, bf 133) e terça Ue 200 × 75 × 25 × 2,65. A terça sobe
207/2 + 10 + 200/2 = 213,5 da linha da viga; na chapa, os furos ficam a 10 + 100 ± 40 da mesa, e o alto dela, a 2 × 12,7 do último, de 5 em 5."""
import copy
import math

import numpy as np
import pytest

from estructo.aco import fabricacao as fb
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from tests.test_nos_e_barras_met20g import _b, _vazio
from tests.test_suporte_no_edificio_met9l import RAMPA, VAO, _nas_vigas
from tests.test_terca_continua_edificio_met9g import UE, _criterio

SOBE = 0.2135
ALTURA = np.array([-math.sin(RAMPA), 0.0, math.cos(RAMPA)])         # da terça, perpendicular à água


def _tercas(e):
    return [b for b in e.barras_metalicas if b.funcao == "Terça"]


def _viga(e, k):
    return next(b for b in e.barras_metalicas if b.nome == f"VC{k}")


def _por(p, e, *pecas, **valores):
    novas = gl.candidatas(e, lgm.SUPORTE, [b.id for b in (pecas or _tercas(e))], valores)
    h = cm.Historico(p)
    h.executar(lgm.lancar(e, novas))
    return h, list(e.ligacoes_metalicas)


def _de(e, x, chave):
    return next(o for c in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas") for o in getattr(e, c) if o.id == x.criadas[chave])


def _eixo(e, b):
    """Os trechos do perfil como ficam no 3D, no eixo dele."""
    return [(q.origem, q.origem + q.s1 * q.R[:, 0]) for q in pa.prismas(e, {b.id})]


def _no_meio(e, macros):
    return next(x for x in macros if x.pecas[0] == _viga(e, 2).id)


# --- que suportes nascem ----------------------------------------------------------------------------------------------
def test_um_por_cruzamento_e_as_duas_biapoiadas_no_mesmo():
    p, e = _nas_vigas()
    h, macros = _por(p, e)
    assert sorted((x.nome, len(x.pecas)) for x in macros) == [("ST1", 2), ("ST2", 3), ("ST3", 2)]
    assert [x.pecas[0] for x in macros] == [_viga(e, k).id for k in (1, 2, 3)]
    assert not gl.candidatas(e, lgm.SUPORTE, [b.id for b in _tercas(e)])                # quem já tem não ganha outro
    h.desfazer()
    assert not e.ligacoes_metalicas and not e.chapas_metalicas and not e.parafusos_metalicos
    assert len(gl.candidatas(e, lgm.SUPORTE, [_tercas(e)[0].id, _viga(e, 1).id])) == 1        # só na viga escolhida


# --- a chapa ----------------------------------------------------------------------------------------------------------
def test_chapa_da_ponta():
    p, e = _nas_vigas(1)
    _h, macros = _por(p, e, espessura=8.0)
    x = macros[0]
    c, g, s = _de(e, x, "CH"), _de(e, x, "PF"), _de(e, x, "S")
    xs, ys = zip(*c.contorno)
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((0.100, 0.180)) and c.espessura == 8.0
    assert min(ys) == pytest.approx(0.1035, abs=1e-4)                                   # o pé, na mesa de cima
    assert c.v == pytest.approx(ALTURA, abs=1e-6) and abs(c.u[1]) == pytest.approx(1.0)
    eixo = np.array([3.0, 0.0, 4.6])
    assert sorted((np.array(q) - eixo) @ ALTURA for q in g.lugares) == pytest.approx([SOBE - 0.040, SOBE + 0.040], abs=1e-4)
    assert [q[1] for q in g.lugares] == pytest.approx([0.0, 0.0], abs=1e-6)
    # encostada nas costas da alma, a 37,5 do meio do perfil, do lado de fora
    b = _tercas(e)[0]
    largura = np.array(bm.eixos_locais(b.inicio, b.fim, b.angulo)[1])
    assert abs((np.array(c.origem) - eixo) @ largura) == pytest.approx(0.0375 + 0.004, abs=1e-6)
    for q in pa.pegas(e, g):
        assert {i for i, *_t in q.trechos} == {b.id, c.id} and q.espessura == pytest.approx(0.00265 + 0.008, abs=1e-5)
    assert (g.diametro, g.classe) == ('1/2"', "ASTM A307")
    assert (s.principal, s.secundarias, s.perna, s.lados) == (_viga(e, 1).id, [c.id], 5.0, "Dois lados")


def test_a_chapa_encosta_na_viga_e_nao_entra_na_terca():
    p, e = _nas_vigas()
    _h, macros = _por(p, e)
    todos = pa.prismas(e)
    for x in macros:
        ch = [q for q in todos if q.id == x.criadas["CH"]]
        assert pa.folga([q for q in todos if q.id == x.pecas[0]], ch) < 1e-3
        for i in x.pecas[1:]:
            t = [q for q in todos if q.id == i]
            assert pa.folga(t, ch) < 1e-3
            assert not any(b - a > 1e-3 for q in t for a, b in q.trechos(np.array(ch[0].faces[2].mean(0)), ALTURA) if a <= 0 <= b)
        assert pa.folga([q for q in todos if q.id == x.pecas[0]], [q for q in todos if q.id == x.pecas[1]]) == pytest.approx(0.010, abs=5e-4)


def test_duas_biapoiadas():
    """Furos a 40 mm da ponta de cada terça, e as pontas a 5 mm do meio: com 45 + 2 × 12,7 de cada lado a chapa teria
    150 e passaria da mesa de 133, e com a borda mínima de 19 ela fica em 2 × 64 = 128, de 5 em 5 (D-3326)."""
    p, e = _nas_vigas()
    _h, macros = _por(p, e)
    x = _no_meio(e, macros)
    c = _de(e, x, "CH")
    xs = [q[0] for q in c.contorno]
    assert max(xs) - min(xs) == pytest.approx(0.130)
    ys = sorted({round(q[1] - VAO, 4) for chave in ("PF", "PF-2") for q in _de(e, x, chave).lugares})
    assert ys == [-0.045, 0.045]
    a, b = sorted(_tercas(e), key=lambda t: t.inicio[1])
    (a0, a1), = _eixo(e, a)
    (b0, b1), = _eixo(e, b)
    assert (a1[1], b0[1]) == pytest.approx((VAO - 0.005, VAO + 0.005))
    assert (a0[1], b1[1]) == pytest.approx((-0.040, 2 * VAO + 0.040))                    # e 40 mm além do suporte nas pontas da linha
    for ponto, y in ((a0, -0.040), (b1, 2 * VAO + 0.040)):
        assert ponto == pytest.approx(np.array([3.0, y, 4.6]) + SOBE * ALTURA, abs=1e-4)
    # o eixo do cálculo não muda
    assert (a.inicio, a.fim) == ((3.0, 0.0, 4.6), (3.0, VAO, 4.6))


def test_continua_com_transpasse():
    """No suporte do meio os dois perfis: a chapa nas costas do de fora, um parafuso por furo nas três peças e mais dois em cada ponta do transpasse."""
    p, e = _nas_vigas(continua=True)
    _h, macros = _por(p, e)
    x = _no_meio(e, macros)
    assert set(x.criadas) == {"CH", "PF", "PA", "PD", "S"}
    for q in pa.pegas(e, _de(e, x, "PF")):
        assert len(q.trechos) == 3 and q.espessura == pytest.approx(2 * 0.00265 + 0.0063, abs=1e-5)
    for chave, y in (("PA", VAO - 0.6 + 0.04), ("PD", VAO + 0.6 - 0.04)):
        g = _de(e, x, chave)
        assert [q[1] for q in g.lugares] == pytest.approx([y, y])
        for q in pa.pegas(e, g):
            assert len(q.trechos) == 2 and q.espessura == pytest.approx(2 * 0.00265, abs=1e-5)
    assert all("PA" not in m.criadas for m in macros if m is not x)


def test_as_medidas_sao_as_do_calculo():
    from estructo.aco import suportes_do_edificio as sd
    from tests.test_suporte_no_edificio_met9l import _nos
    p, e = _nas_vigas()
    _v, nos = _nos(p, e)
    _h, macros = _por(p, e)
    por_tercas = {frozenset(b.id for b in n.tercas): sd._chapa(n, 0.0063, 0.010) for n in nos}
    for x in macros:
        s, c = por_tercas[frozenset(x.pecas[1:])], _de(e, x, "CH")
        lados = [max(q) - min(q) for q in zip(*c.contorno)]
        assert lados == pytest.approx([s.largura, s.altura]) and _de(e, x, "S").perna == pytest.approx(1000 * s.perna)


# --- a terça que sobe -------------------------------------------------------------------------------------------------
def test_a_terca_sobe_reta_pela_viga_mais_alta():
    """W 310 × 38,7 (d 310) no meio: a terça inteira sobe 155 + 10 + 100, e nas outras a chapa cresce os (310 − 207)/2 = 51,5 de diferença."""
    p, e = _nas_vigas(continua=True)
    _viga(e, 2).perfil = "W 310 × 38,7"
    _h, macros = _por(p, e)
    b, = _tercas(e)
    for q in pa.prismas(e, {b.id}):
        assert (q.origem - np.array(b.inicio)) @ ALTURA == pytest.approx(0.265, abs=1e-4)
    altura = {x.pecas[0]: max(y for _x, y in _de(e, x, "CH").contorno) - min(y for _x, y in _de(e, x, "CH").contorno) for x in macros}
    assert altura[_viga(e, 2).id] == pytest.approx(0.180)
    assert altura[_viga(e, 1).id] == pytest.approx(0.230)                                 # 61,5 + 140 + 25,4 = 226,9
    avisos = {x.id: gl.gerar(e, x).avisos for x in macros}
    assert any("62 mm" in a or "61 mm" in a for a in avisos[macros[0].id])


def test_trocar_a_viga_de_um_suporte_refaz_os_outros_da_terca():
    p, e = _nas_vigas(continua=True)
    h, macros = _por(p, e)
    antes = copy.deepcopy(e)
    nova = copy.deepcopy(_viga(e, 2))
    nova.perfil = "W 310 × 38,7"
    h.executar(lgm.ajustar_ligacoes(e, cm.Diferenca("", e.id, alterados=(cm.Entrada(nova.id, "BarraMetalica", "", antes=_viga(e, 2), depois=nova),))))
    b, = _tercas(e)
    assert {round(float((q.origem - np.array(b.inicio)) @ ALTURA), 4) for q in pa.prismas(e, {b.id})} == {0.265}
    assert all(not x.problema for x in e.ligacoes_metalicas)
    # apagado o suporte do meio, a terça desce para o que os outros pedem
    fora = next(x for x in e.ligacoes_metalicas if x.pecas[0] == nova.id)
    ids = [fora.id, *fora.criadas.values()]
    h.executar(lgm.ajustar_ligacoes(e, cm.apagar(e, ids)))
    assert {round(float((q.origem - np.array(b.inicio)) @ ALTURA), 4) for q in pa.prismas(e, {b.id})} == {SOBE}
    h.desfazer()
    h.desfazer()
    assert e.ligacoes_metalicas == antes.ligacoes_metalicas and e.chapas_metalicas == antes.chapas_metalicas


def test_a_corrente_sobe_com_a_terca():
    p, e = _nas_vigas(1)
    _b(e, (4.5, 0.0, 4.9), (4.5, VAO, 4.9), perfil=_tercas(e)[0].perfil, funcao="Terça", articulada_inicio=True, articulada_fim=True, angulo=-RAMPA)
    c = _b(e, (3.0, VAO / 2, 4.6), (4.5, VAO / 2, 4.9), perfil='L 2" × 1/4"', funcao=bm.CORRENTE)
    _por(p, e)
    (a, b), = _eixo(e, c)
    assert a == pytest.approx(np.array(c.inicio) + SOBE * ALTURA, abs=1e-4) and b == pytest.approx(np.array(c.fim) + SOBE * ALTURA, abs=1e-4)


# --- o que não cabe ---------------------------------------------------------------------------------------------------
def test_recusas():
    p, e = _nas_vigas()
    t1, t2 = _tercas(e)
    pilar = next(b for b in e.barras_metalicas if b.funcao == bm.PILAR)

    def motivo(*pecas, **valores):
        with pytest.raises(lgm.LigacaoInvalida) as erro:
            gl.gerar(e, lgm.LigacaoMetalica("ST1", lgm.SUPORTE, [x.id for x in pecas], valores))
        return str(erro.value)
    assert "não se apoia" in motivo(_viga(e, 3), t1)
    assert "não é terça" in motivo(_viga(e, 1), pilar)
    assert "escolha a terça" in motivo(_viga(e, 1))
    assert "furo" in motivo(_viga(e, 1), t1, altura=100.0)
    t2.angulo += math.pi
    assert "mesmo lado" in motivo(_viga(e, 2), t1, t2)


# --- fabricação -------------------------------------------------------------------------------------------------------
def test_fabricacao_das_biapoiadas():
    """Cada terça sai com 6000 + 40 − 5 e dois furos a 40 mm de cada ponta; a chapa soldada entra no peso da viga (7850 kg/m³)."""
    p, e = _nas_vigas()
    antes = {i: m.peca.peso for m in fb.fabricacao(e).barras for i in m.elementos}
    _por(p, e)
    F = fb.fabricacao(e)
    m, = (m for m in F.barras if m.peca.perfil == _tercas(e)[0].perfil)
    c = m.peca
    assert m.quantidade == 2 and not c.eixo_a_eixo and c.comprimento == pytest.approx(6035.0, abs=0.1)
    assert sorted((round(q.s), round(q.v)) for q in c.furos) == [(40, -40), (40, 40), (5995, -40), (5995, 40)]
    pesos = {i: m.peca.peso for m in F.barras for i in m.elementos}
    for k, largura in ((1, 0.100), (2, 0.130), (3, 0.100)):
        i = _viga(e, k).id
        assert pesos[i] - antes[i] == pytest.approx(largura * 0.180 * 0.0063 * 7850, rel=0.03)
    assert sum(F.parafusos.values()) == 8 and {(d, a) for d, _c, a in F.parafusos} == {('1/2"', "ASTM A307")}
    assert sorted((x.largura, x.altura, len(x.furos), F.quantas[x]) for x in F.chapas) == [(180.0, 100.0, 2, 2), (180.0, 130.0, 4, 1)]


def test_fabricacao_da_continua():
    """Um furo por parafuso em cada um dos dois perfis: dois na ponta da linha, dois no suporte e dois em cada ponta do transpasse."""
    p, e = _nas_vigas(continua=True)
    _por(p, e)
    F = fb.fabricacao(e)
    pecas = [m for m in F.barras if m.peca.perfil == _tercas(e)[0].perfil]
    # os dois são a mesma peça, um de cabeça para baixo e lido da outra ponta (MET.22b)
    assert [m.quantidade for m in pecas] == [2]
    x = pecas[0].peca
    assert x.comprimento == pytest.approx(6640.0, abs=0.1) and not x.eixo_a_eixo
    # do lado de fora: 40; o suporte a 6040; as pontas do transpasse a 40 da ponta de cada perfil
    furos = sorted({(round(q.s), round(q.v)) for q in x.furos})
    assert furos in ([(s, v) for s in lado for v in (-40, 40)] for lado in ((40, 5480, 6040, 6600), (40, 600, 1160, 6600)))
    assert len(x.furos) == 8
    assert sum(F.parafusos.values()) == 2 * 3 + 4


def test_corrente_com_chapa_numa_ponta_e_terca_na_outra():
    """A chapa de nó leva a barra inteira para a face dela; a ponta presa na terça sobe ainda com a terça, e só ela."""
    from estructo.geometria.solidos_metalicos import trechos_da_barra
    b = bm.BarraMetalica("CO", inicio=(0, 0, 0), fim=(2.0, 0, 0), perfil='L 2" × 3/16"')
    [t] = trechos_da_barra(b, lgm.NoPerfil(desvios={0: (0.0, 0.03, 0.0)}, subidas={1: (0.0, 0.0, 0.1)}))
    assert (*t.a, *t.b) == pytest.approx((0, 0.03, 0, 2.0, 0.03, 0.1))
    [t] = trechos_da_barra(b, lgm.NoPerfil(subidas={1: (0.0, 0.0, 0.1)}))
    assert (*t.a, *t.b) == pytest.approx((0, 0, 0, 2.0, 0, 0.1))


def test_na_prancha_o_suporte_fica_em_cima_da_viga():
    p, e = _nas_vigas()
    _por(p, e)
    vigas = [m.peca for m in fb.fabricacao(e).barras if m.peca.funcao == "Viga de cobertura"]
    assert vigas
    for x in vigas:
        perfil, chapa = ([q[2] for f in parte.faces for q in f] for parte in x.geometria.peca.partes)
        assert min(chapa) == pytest.approx(max(perfil), abs=0.2)


def test_o_que_sai_e_valido():
    from estructo.aco.conjuntos_soldados import sem_contato
    from estructo.modelo import pecas_soldadas as ps
    p, e = _nas_vigas(3, continua=True)
    _por(p, e)
    assert sem_contato(e) == [] and ps.validar_todos(e, "") == [] and lgm.validar_ligacoes(e.ligacoes_metalicas) == []


# --- do cálculo ao 3D -------------------------------------------------------------------------------------------------
def _resultado(p, e):
    from tests.test_suporte_no_edificio_met9l import _verificador
    return _verificador(p, e).resultado()


def test_importar_do_calculo():
    from estructo.aplicacoes import importar_suportes as sp
    p, e = _nas_vigas(3, continua=True)
    h = cm.Historico(p)
    resultado = _resultado(p, e)
    assert all(s.ok for s in resultado.suportes)
    r = sp.importar(e, resultado)
    assert r.lugares == 4 and not r.fora and "4 suportes de terça" in r.diferenca.descricao
    h.executar(r.diferenca)
    por_apoio = {a: s for s in resultado.suportes for a, _t in s.detalhe.lugares}
    assert len(e.ligacoes_metalicas) == 4
    for x in e.ligacoes_metalicas:
        s, c, g = por_apoio[x.pecas[0]].detalhe, _de(e, x, "CH"), _de(e, x, "PF")
        assert [max(q) - min(q) for q in zip(*c.contorno)] == pytest.approx([s.chapa.largura, s.chapa.altura])
        assert c.espessura == pytest.approx(1000 * s.chapa.espessura) and len(g.lugares) == s.parafusos.no_suporte
    r = sp.importar(e, resultado)                                                         # de novo, nada muda
    assert r.diferenca is None and r.em_dia and not r.fora
    # a mudança do cálculo refaz as mesmas macros
    ids = {x.id for x in e.ligacoes_metalicas}
    _criterio(p, "metalicas_suporte_chapa", "16,00 mm")
    h.executar(sp.importar(e, _resultado(p, e)).diferenca)
    assert {x.id for x in e.ligacoes_metalicas} == ids and {c.espessura for c in e.chapas_metalicas} == {16.0}


def _cumeeira(rampa):
    p, e = _vazio()
    for y in (0.0, VAO):
        for x in (0.0, 6.0):
            _b(e, (x, y, 0.0), (x, y, 4.0), perfil="HP 250 × 62,0", funcao=bm.PILAR)
            _b(e, (x, y, 4.0), (3.0, y, 4.0 + 3 * rampa), perfil="W 200 × 26,6", funcao="Viga de cobertura")
    _b(e, (3.0, 0.0, 4.0 + 3 * rampa), (3.0, VAO, 4.0 + 3 * rampa), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True, carga_permanente=0.4)
    return p, e


def test_na_cumeeira_a_chapa_desce_pela_agua():
    """Com 30 %, o pé da chapa, a 37,5 + 16/2 do eixo, fica 0,3 × 45,5 = 13,65 mais baixo: o cálculo usa esse braço, e a macro, a viga que está embaixo."""
    from estructo.aplicacoes import importar_suportes as sp
    p, e = _cumeeira(0.3)
    _criterio(p, "metalicas_suporte_chapa", "16,00 mm")
    s, = (resultado := _resultado(p, e)).suportes
    assert s.detalhe.chapa.folga == pytest.approx(0.010 + 0.01365, abs=1e-5) and s.detalhe.chapa.altura == pytest.approx(0.190)
    r = sp.importar(e, resultado)
    assert r.lugares == 2 and not r.fora
    cm.Historico(p).executar(r.diferenca)
    t, = _tercas(e)
    for x in e.ligacoes_metalicas:
        c = _de(e, x, "CH")
        assert max(y for _x, y in c.contorno) - min(y for _x, y in c.contorno) == pytest.approx(0.190)
        viga = next(b for b in e.barras_metalicas if b.id == x.pecas[0])
        # a que sai da cumeeira para o lado em que a chapa está
        assert (viga.inicio[0] - 3.0) * (c.origem[0] - 3.0) > 0
    # na cumeeira a mesa apoia no meio: a terça sobe pelo topo da viga no eixo, 103,5 / cos
    q, = pa.prismas(e, {t.id})
    assert q.origem[2] - t.inicio[2] == pytest.approx(0.1035 * math.hypot(1.0, 0.3) + 0.110, abs=1e-4)


def test_terca_virada_continua_em_cima_da_viga():
    """Girar 180° só põe a alma do outro lado."""
    p, e = _nas_vigas(1)
    t, = _tercas(e)
    antes = [(s.perfil, s.aproveitamento) for s in _resultado(p, e).suportes]
    t.angulo += math.pi
    assert [(s.perfil, s.aproveitamento) for s in _resultado(p, e).suportes] == [(a, pytest.approx(b, rel=1e-6)) for a, b in antes]
    _por(p, e)
    q, = pa.prismas(e, {t.id})
    assert (q.origem - np.array([3.0, -0.040, 4.6])) == pytest.approx(SOBE * ALTURA, abs=1e-4)


def test_importar_deixa_de_fora_o_que_nao_e_o_calculado():
    from estructo.aplicacoes import importar_suportes as sp
    p, e = _nas_vigas(continua=True)
    _viga(e, 2).perfil = "W 310 × 38,7"
    r = sp.importar(e, _resultado(p, e))
    assert r.lugares == 1 and [n for n, _m in r.fora] == ["2 suportes"] and "mais baixa" in r.fora[0][1]
    p, e = _nas_vigas()
    _criterio(p, "metalicas_terca_parafuso", "M12")
    r = sp.importar(e, _resultado(p, e))
    assert r.diferenca is None and "polegadas" in r.fora[0][1]


def test_so_a_largura_sobre_a_mesa_resiste():
    """D-3326. A chapa de 130 sobre uma mesa de 100: a flexão na solda é a de uma chapa de 100, e o resto da conta não muda."""
    from estructo.aco import suporte_terca as st
    from estructo.aco.materiais import aco
    from estructo.aco.secoes import secao
    pontas = tuple(st.Ponta((secao(UE),), 0.0127, "ASTM A307", 2, 0.0, x, 0.04, aco("ASTM A36")) for x in (-0.045, 0.045))
    assert st.largura_automatica(pontas) == pytest.approx(0.150)
    assert st.largura_automatica(pontas, 0.133) == pytest.approx(0.130) == st.largura_automatica(pontas, 0.100)
    larga, viga = st.Suporte(aco("ASTM A36"), 0.0125, 0.130, 0.18), secao("W 150 × 13,0")
    assert viga.b == pytest.approx(0.100)

    def conta(s, v):
        return st.verificar(s, pontas, [[0.0, 0.0]], [[1.0, 1.0]], [[0.0, 0.0]], ["C"], None, v, aco("ASTM A36") if v else None)
    solta, na_viga = conta(larga, None), conta(larga, viga)
    assert na_viga[st.CHAPA].aproveitamento == pytest.approx(solta[st.CHAPA].aproveitamento * 1.3, rel=1e-6)
    assert na_viga[st.SOLDA].aproveitamento == pytest.approx(solta[st.SOLDA].aproveitamento * 1.3, rel=1e-6)
    assert na_viga[st.PARAFUSOS].aproveitamento == pytest.approx(solta[st.PARAFUSOS].aproveitamento)


def test_importar_no_galpao_de_tesouras():
    """A cumeeira de 10 % com chapa grossa entra com a altura dela; só fica de fora a terça do beiral com as costas para fora da ponta do banzo."""
    from estructo.modelo import conjuntos_metalicos as cj
    from estructo.aplicacoes import importar_suportes as sp
    from tests.test_macros_metalicas_met20d import _galpao, _por as _macro, _superiores, _tesoura
    p, e = _galpao()
    _criterio(p, "metalicas_suporte_chapa", "19,00 mm")
    _macro(e, cj.TERCAS, base=_superiores(_tesoura(e)), apoio=cj.BIAPOIADAS, perfil=UE, permanente=0.05, variavel=0.10)
    resultado = _resultado(p, e)
    assert all(s.ok or "além da ponta" in s.motivo for s in resultado.suportes)
    r = sp.importar(e, resultado)
    assert r.lugares > 0 and all("além da ponta" in m for _n, m in r.fora)
    cm.Historico(p).executar(r.diferenca)
    from estructo.aco.conjuntos_soldados import sem_contato
    assert sem_contato(e) == []
    alturas = {frozenset(t): s.detalhe.chapa.altura for s in resultado.suportes if s.detalhe for _a, t in s.detalhe.lugares}
    for x in e.ligacoes_metalicas:
        ys = [y for _x, y in _de(e, x, "CH").contorno]
        assert max(ys) - min(ys) <= alturas[frozenset(x.pecas[1:])] + 1e-6


# --- copiar e espelhar ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("copiar", [True, False])
def test_espelhar_leva_a_chapa_para_as_costas(janela, copiar):
    j, e = janela
    antes = len(_tercas(e))
    assert j.ligacoes.importar()
    ids = [b.id for b in e.barras_metalicas]
    j._executar_dominio(cm.espelhar(e, ids, (30.0, 0.0), (30.0, 1.0), apagar_originais=not copiar))
    assert len(_tercas(e)) == (2 * antes if copiar else antes)
    assert len(e.ligacoes_metalicas) == (6 if copiar else 3) and not any(x.problema for x in e.ligacoes_metalicas)
    for x in e.ligacoes_metalicas:
        for g in (o for o in e.parafusos_metalicos if o.id in x.criadas.values()):
            assert all(len(q.trechos) == 2 for q in pa.pegas(e, g))


# --- a tela -----------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot, tmp_path):
    from PySide6.QtCore import QSettings

    from estructo_ui.janela_principal import JanelaPrincipal
    p, _e = _nas_vigas()
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(p)
    return j, j.projeto.edificios[0]


def test_importar_pela_tela(janela):
    j, e = janela
    assert j.ligacoes.importar()
    assert [x.tipo for x in e.ligacoes_metalicas] == [lgm.SUPORTE] * 3
    assert "3 suportes de terça no 3D" in j.statusBar().currentMessage()
    assert not j.ligacoes.importar() and "já estão no 3D" in j.statusBar().currentMessage()


def test_macro_pelo_painel(janela):
    j, e = janela
    v = j.abrir_vista_de_trabalho()
    v.usar(lgm.SUPORTE)
    v._pecas_da_ligacao([_tercas(e)[0].id], False)
    assert v.painel_ligacao.campos["altura"].editor.placeholderText() == "auto: 180"
    v.aplicar_ligacao()
    assert len(e.ligacoes_metalicas) == 2
