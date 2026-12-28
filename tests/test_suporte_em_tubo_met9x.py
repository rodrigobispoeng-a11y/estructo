"""MET.9x: a terça de tubo entre duas chapas (D-4072). Oráculos: contas à mão nas docstrings e, para as duas chapas na mesma mesa, o colapso da peça com a
casca elastoplástica do `mef`."""
import math
from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import conferencia_modelo as cf
from estructo.aco import fabricacao as fb
from estructo.aco import mesa_do_suporte as ms
from estructo.aco import suporte_terca as st
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.aplicacoes import importar_suportes as sp
from estructo.criterios.catalogo.metalicas import NERVURA_CENTRAL_SEMPRE
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from tests.test_mesa_do_suporte_met9o import U75, W15, W26, _colapso
from tests.test_momento_no_plano_da_chapa_met9r import TUBO, TUBO_LARGO
from tests.test_suporte_da_terca_met9m import _cumeeira, _de, _no_meio, _por, _resultado, _tercas, _viga
from tests.test_suporte_no_edificio_met9l import _nas_vigas
from tests.test_terca_continua_edificio_met9g import _criterio

A36, TQ, U = aco("ASTM A36"), "TQ 100 × 3,00", "Ue 200 × 75 × 25 × 2,65"
PONTA = st.Ponta((secao(TQ),), 0.0127, "ASTM A307", 2, 0.045, aco=A36)
CHAPA = st.Suporte(A36, 0.0063, 0.10, 0.11)
L = pytest.mark.lento


def _modelo(perfil=TQ, vaos=2):
    p, e = _nas_vigas(vaos)
    for b in _tercas(e):
        b.perfil = perfil
    return p, e


def _um(p=0.0, t=0.0, a=0.0, s=CHAPA, ponta=PONTA, **k):
    return st.verificar(s, (ponta,), [[p]], [[t]], [[a]], ["C1"], **k)


def _passos(v):
    return {q.simbolo: q.valor for q in v.passos}


# --- a conta --------------------------------------------------------------------------------------------------------------
def test_cada_chapa_leva_metade():
    """p = 6 e t = 2 kN. Fora do plano, em cada chapa: 1 kN a 10 + 100 = 110 mm e 3 kN a (6,3 + 3)/2 = 4,65 mm: 0,11 + 0,01395 = 0,12395 kN·m (B1 de 3 kN
    com K·L = 2,1·37,5 mm fica em 1,005). Cada parafuso, por plano: corte 3/2 = 1,5 kN; tração 1·(1/2 + 50/45) = 1,6111 kN."""
    v = _um(p=6.0, t=2.0)
    q = _passos(v[st.CHAPA])
    assert q["Força perpendicular à viga"] == pytest.approx(3.0) and q["Força ao longo da viga"] == pytest.approx(1.0)
    ne = math.pi ** 2 * 200e3 * 100 * 6.3 ** 3 / 12 / (2.1 * 37.5) ** 2 / 1000
    assert q["M fora do plano"] == pytest.approx(0.12395 / (1 - 3.0 / ne), rel=1e-4)
    q = _passos(v[st.PARAFUSOS])
    assert q["Corte em cada parafuso"] == pytest.approx(1.5) and q["Tração no parafuso"] == pytest.approx(1.6111, rel=1e-4)
    assert v[st.FUROS_DA_TERCA].solicitante == v[st.FUROS].solicitante == pytest.approx(1.5)


def test_a_viga_recebe_as_duas():
    """A alma da W 200 × 26,6 leva os 6 kN; a mesa, 0,11 kN·m de cada chapa no seu pedaço, com 100 + 6,3 mm entre elas."""
    viga, face = secao("W 200 × 26,6"), ms.do_perfil("W 200 × 26,6", 0.0, 345.0)
    v = _um(p=6.0, viga=viga, aco_da_viga=aco("ASTM A572 Gr. 50"))
    assert v[st.ALMA].solicitante == pytest.approx(6.0)
    mrd = ms.resistencias(face, 0.10, 0.0163)[0]
    assert _um(t=2.0, faces=(face,))[st.FACE].aproveitamento == pytest.approx(0.11 / mrd, rel=1e-6)


def test_chapas_perto_demais_somam_na_mesma_mesa():
    """Tubo de 30 na mesa de 8,4 mm: 30 + 6,3 = 36,3 mm entre as chapas, menos que 16,3 + 42: um pedaço só da mesa leva as duas."""
    face = ms.do_perfil("W 200 × 26,6", 0.0, 345.0)
    estreito = replace(PONTA, perfis=(replace(secao("TQ 100 × 3,00"), b=0.030),))
    assert not ms.separadas(face, 0.10, 0.0163, 0.0363) and ms.separadas(face, 0.10, 0.0163, 0.0584)
    assert _um(t=2.0, faces=(face,), ponta=estreito)[st.FACE].aproveitamento == pytest.approx(0.22 / ms.resistencias(face, 0.10, 0.0163)[0], rel=1e-6)


def test_o_momento_no_plano_volta_inteiro_para_a_terca():
    """a = 1 kN a 10 + 50 mm: 0,06 kN·m das duas chapas juntas, sobre o Mrd de 6 kN·m. Cada plano de corte: 0,5/2 de `a` e 0,03/0,045 do binário."""
    v = _um(a=1.0, ponta=replace(PONTA, reserva=(0.5, 6.0, 5.0)), faces=(U75,), mesa=0.10)
    assert v[st.NA_TERCA].aproveitamento == pytest.approx(0.5 + 0.06 / 6.0)
    assert v[st.FUROS].solicitante == pytest.approx(0.25 + 0.03 / 0.045)


def test_parte_plana_do_tubo():
    """TQ 80 × 2,00: 80 − 4·2 = 72 mm; dois parafusos pedem 40 + 14,2 + 25,4."""
    assert st.alma_plana(secao("TQ 80 × 2,00")) == pytest.approx(0.072)
    with pytest.raises(NaoPrevisto, match="não cabem na alma"):
        _um(t=1.0, ponta=replace(PONTA, perfis=(secao("TQ 80 × 2,00"),), entre=0.040))


def test_o_que_a_conta_recusa():
    with pytest.raises(NaoPrevisto, match="sem nervura"):
        _um(t=1.0, s=replace(CHAPA, largura=0.15, nervura=st.Nervura(0.0063, 0.06, 0.11)), ponta=replace(PONTA, entre_colunas=0.07))
    duas = replace(PONTA, x=-0.045), replace(PONTA, x=0.045, perfis=(secao("TR 100 × 50 × 3,00"),))
    with pytest.raises(NaoPrevisto, match="mesma largura"):
        st.verificar(replace(CHAPA, largura=0.13), duas, [[0.0, 0.0]], [[1.0, 1.0]], [[0.0, 0.0]], ["C1"])


@pytest.mark.parametrize(("apoio", "h", "larg", "entre", "m", "n", "p"), [
    (W26, 0.199, 0.130, 0.042, 1.0, 0.0, 0.0), (W15, 0.195, 0.100, 0.0375, 0.0, 0.0, 1.0), (U75, 0.197, 0.075, 0.050, 0.0, 0.0, 1.0),
    pytest.param(W15, 0.195, 0.100, 0.0375, 1.0, 0.0, 0.0, marks=L), pytest.param(W26, 0.199, 0.130, 0.042, 0.0, 1.0, 0.0, marks=L),
    pytest.param(U75, 0.197, 0.075, 0.050, 1.0, 0.0, 0.0, marks=L), pytest.param(TUBO, 0.097, 0.100, 0.050, 1.0, 0.0, 0.0, marks=L),
    pytest.param(TUBO, 0.097, 0.100, 0.050, 0.5, 0.0, 0.5, marks=L), pytest.param(TUBO_LARGO, 0.147, 0.100, 0.047, 1.0, 0.0, 0.0, marks=L)])
def test_duas_chapas_separadas_ficam_abaixo_do_colapso(apoio, h, larg, entre, m, n, p):
    """As duas com a resistência inteira cada uma, na menor distância que `separadas` aceita."""
    assert ms.separadas(apoio, larg, 0.0, entre)
    mrd, nrd = (1.1 * v for v in ms.resistencias(apoio, larg, 0.0))
    no_plano = 1.1 * ms.no_plano(apoio, larg, 0.0, float("inf"), entre / 2)
    assert 1.0 < _colapso(apoio, h, larg, (), 0.0, m * mrd, n * nrd, no_plano=p * no_plano, outra=entre) < 3.5


# --- no 3D ----------------------------------------------------------------------------------------------------------------
def test_uma_chapa_de_cada_lado_do_tubo():
    """W 200 × 26,6 (207) e TQ 100: o tubo sobe 103,5 + 10 + 50 = 163,5 mm. As chapas vão de 103,5 a 103,5 + 110 (10 + 50 + 22,5 + 25,4 = 107,9, de 5 em 5),
    com o meio a 50 + 3,15 do eixo do tubo. O parafuso aperta 100 + 2·6,3 = 112,6 mm."""
    p, e = _modelo()
    _h, macros = _por(p, e)
    assert [x.problema for x in macros] == [""] * 3
    for x in macros:
        a, b = _de(e, x, "CH"), _de(e, x, "CH-2")
        for c in (a, b):
            assert [min(y for _x, y in c.contorno), max(y for _x, y in c.contorno)] == pytest.approx([0.1035, 0.2135], abs=1e-4)
        assert math.dist(a.origem, b.origem) == pytest.approx(0.1063, abs=1e-4)
        eixo = np.array(pa.prismas(e, {x.pecas[1]})[0].origem)
        n = (np.array(a.origem) - b.origem) / 0.1063
        assert [float((np.array(c.origem) - eixo) @ n) for c in (a, b)] == pytest.approx([0.05315, -0.05315], abs=1e-4)
        for chave in (k for k in x.criadas if k.startswith("PF")):
            g = _de(e, x, chave)
            assert g.atravessa
            for q in pa.pegas(e, g):
                assert q.espessura == pytest.approx(0.1126, abs=1e-4) and set(q.ids) == {a.id, b.id, q.trechos[1][0]} and len(q.trechos) == 4
    assert not [c for c in cf.conferir(e) if {x.id for x in e.chapas_metalicas}.intersection(c.pecas)]
    assert ps.validar_todos(e, "") == [] and lgm.validar_ligacoes(e.ligacoes_metalicas) == []


def test_sem_atravessar_o_parafuso_prende_uma_parede():
    p, e = _modelo()
    _por(p, e)
    g = e.parafusos_metalicos[0]
    assert all(q.espessura == pytest.approx(0.0093, abs=1e-4) for q in pa.pegas(e, replace(g, atravessa=False)))


def test_o_parafuso_que_atravessa_volta_do_arquivo():
    from dataclasses import asdict
    g = ps.ParafusosMetalicos(lugares=[(0.0, 0.0, 0.0)], atravessa=True)
    dados = asdict(g)
    assert ps.construir_parafusos(dados, lambda tipo, d, _nome: tipo(**d)).atravessa
    dados.pop("atravessa")                                      # o arquivo de antes
    assert not ps.construir_parafusos(dados, lambda tipo, d, _nome: tipo(**d)).atravessa


def test_fabricacao():
    """Cada tubo com 6035 mm e um furo de 14 mm por parafuso em cada parede; 8 parafusos de 5 1/2"; duas chapas por suporte."""
    p, e = _modelo()
    _por(p, e)
    F = fb.fabricacao(e)
    m, = (m for m in F.barras if getattr(m.peca, "perfil", "") == TQ)
    assert m.quantidade == 2 and m.peca.comprimento == pytest.approx(6035.0, abs=0.1)
    esperados = sorted((s, v, u) for s in (40, 5995) for v in (-22, 22) for u in (-48, 48))
    assert sorted((round(q.s), int(q.v), int(q.u)) for q in m.peca.furos) == esperados
    assert dict(F.parafusos) == {('1/2"', '5 1/2"', "ASTM A307"): 8}
    assert sorted((x.largura, x.altura, len(x.furos), F.quantas[x]) for x in F.chapas) == [(110.0, 100.0, 2, 4), (130.0, 110.0, 4, 2)]


def test_a_macro_recusa_nervura_e_larguras_diferentes():
    p, e = _modelo()
    with pytest.raises(cm.ComandoRecusado, match="sem nervura"):
        _por(p, e, nervura=lgm.NERVURA_CENTRAL)
    _tercas(e)[0].perfil = "TR 100 × 50 × 3,00"
    meio = next(x for x in gl.candidatas(e, lgm.SUPORTE, [b.id for b in _tercas(e)], {}) if len(x.pecas) == 3)
    with pytest.raises(gl.LigacaoInvalida, match="mesma largura"):
        gl.gerar(e, meio)


def test_trocar_o_tubo_por_u_tira_a_segunda_chapa():
    p, e = _modelo(vaos=1)
    h, _m = _por(p, e)
    h.executar(lgm.ajustar_ligacoes(e, cm.alterar(e, _tercas(e)[0].id, perfil=U)))
    assert all("CH-2" not in x.criadas and not x.problema for x in e.ligacoes_metalicas) and len(e.chapas_metalicas) == 2
    assert not any(g.atravessa for g in e.parafusos_metalicos)
    h.desfazer()
    assert len(e.chapas_metalicas) == 4


# --- do cálculo ao 3D -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil", [TQ, "TR 150 × 50 × 3,00"])
def test_do_calculo_ao_modelo(perfil):
    p, e = _modelo(perfil)
    _criterio(p, "metalicas_suporte_nervura", NERVURA_CENTRAL_SEMPRE)               # no tubo não vale: são duas chapas
    r = _resultado(p, e)
    assert r.suportes and all(s.ok and s.perfil.startswith("Duas chapas") and s.detalhe.chapa.nervura is None for s in r.suportes)
    i = sp.importar(e, r)
    assert (i.lugares, i.fora) == (3, [])
    cm.Historico(p).executar(i.diferenca)
    chapa = _de(e, _no_meio(e, e.ligacoes_metalicas), "CH-2")
    ys = [y for _x, y in chapa.contorno]
    maior = max((s.detalhe.chapa for s in r.suportes), key=lambda c: c.largura)
    assert max(ys) - min(ys) == pytest.approx(maior.altura, abs=1e-4)
    assert sp.importar(e, _resultado(p, e)).diferenca is None


def test_chapa_alem_da_ponta_da_viga():
    """A viga acaba 40 mm depois do eixo da terça de 100: a chapa do lado de fora não tem onde se soldar."""
    p, e = _modelo()
    for b in e.barras_metalicas:
        if b.funcao == "Viga de cobertura":
            c, s = math.cos(math.atan(0.2)), math.sin(math.atan(0.2))
            b.fim = (3.0 + 0.040 * c, b.fim[1], 4.6 + 0.040 * s)
    x = next(x for x in gl.candidatas(e, lgm.SUPORTE, [b.id for b in _tercas(e)], {}) if x.pecas[0] == _viga(e, 1).id)
    assert any(gl.ALEM_DA_PONTA in a and "vire" not in a for a in gl.gerar(e, x).avisos)


@pytest.mark.parametrize(("perfil", "b", "t"), [("TQ 150 × 4,75", 150.0, 4.75), ("TQ 200 × 6,30", 200.0, 6.3), ("TQ 250 × 12,50", 250.0, 12.5)])
def test_tubo_largo_fura_as_duas_chapas(perfil, b, t):
    """A pega é b + 2·6,3, e cada chapa leva os seus furos, também com a outra a 250 mm."""
    p, e = _modelo(perfil)
    _por(p, e)
    for g in e.parafusos_metalicos:
        assert all(q.espessura == pytest.approx(b / 1000 + 0.0126, abs=1e-4) and len(q.trechos) == 4 for q in pa.pegas(e, g))
    fora = [pa.pegas(e, g) for g in e.parafusos_metalicos], [pa.furos_dos_parafusos(e, c) for c in e.chapas_metalicas]
    with pa.lendo(e):                                           # as buscas de todo o edifício de uma vez dão o mesmo
        assert ([pa.pegas(e, g) for g in e.parafusos_metalicos], [pa.furos_dos_parafusos(e, c) for c in e.chapas_metalicas]) == fora
    F = fb.fabricacao(e)
    assert sorted((len(x.furos), F.quantas[x]) for x in F.chapas) == [(2, 4), (4, 2)]
    ids = {x.id for x in (*e.chapas_metalicas, *e.parafusos_metalicos)}
    assert not [c for c in cf.conferir(e) if ids.intersection(c.pecas)]


def test_terca_de_tubo_com_transpasse_sai_com_o_motivo():
    p, e = _nas_vigas(continua=True)
    h, _m = _por(p, e)
    h.executar(lgm.ajustar_ligacoes(e, cm.alterar(e, _tercas(e)[0].id, perfil=TQ)))
    assert all("transpasse" in x.problema for x in e.ligacoes_metalicas)


def test_na_cumeeira_a_conta_diz_que_nao_da():
    p, e = _cumeeira(0.3)
    _tercas(e)[0].perfil = TQ
    r = _resultado(p, e)
    assert r.suportes and all("cumeeira" in s.motivo for s in r.suportes)
    assert sp.importar(e, r).lugares == 0


def test_terca_de_prumo_na_viga_inclinada():
    """O pé de cada chapa acompanha a mesa: 0,2·106,3/cos = 21,3 mm entre os dois, e nenhum aviso de chapa fora da mesa."""
    p, e = _modelo(vaos=1)
    _tercas(e)[0].angulo = 0.0
    _h, macros = _por(p, e)
    for x in macros:
        pes = [min(y for _x, y in _de(e, x, k).contorno) for k in ("CH", "CH-2")]
        assert abs(pes[0] - pes[1]) == pytest.approx(0.2 * 0.1063, abs=2e-4)
        assert not [a for a in gl.gerar(e, x).avisos if "passa da mesa" in a]


@pytest.mark.parametrize("ordem", [(TQ, U), (U, TQ)])
def test_tubo_e_u_no_mesmo_suporte(ordem):
    _p, e = _modelo()
    for b, perfil in zip(_tercas(e), ordem, strict=True):
        b.perfil = perfil
    meio = next(x for x in gl.candidatas(e, lgm.SUPORTE, [b.id for b in _tercas(e)], {}) if len(x.pecas) == 3)
    with pytest.raises(gl.LigacaoInvalida, match="mesma largura"):
        gl.gerar(e, meio)


def test_quadrado_e_retangular_da_mesma_largura():
    p, e = _modelo("TQ 80 × 3,00")
    _tercas(e)[0].perfil = "TR 120 × 80 × 3,00"
    meio = next(x for x in gl.candidatas(e, lgm.SUPORTE, [b.id for b in _tercas(e)], {"quantidade": 1}) if len(x.pecas) == 3)
    assert {"CH", "CH-2"} <= set(gl.gerar(e, meio).chapas)


def test_longarina_de_tubo_nos_pilares_de_frente_e_de_lado():
    """No galpão da MET.9q: cada longarina TR 150 × 50 entre uma chapa em cima e outra embaixo, a 50 + a espessura uma da outra, também no pilar de lado."""
    from estructo.modelo import barras_metalicas as bm
    from tests.test_suporte_da_longarina_met9q import galpao
    p, e = galpao()
    for b in e.barras_metalicas:
        if b.funcao == bm.LONGARINA:
            b.perfil = "TR 150 × 50 × 3,00"
    r = _resultado(p, e)
    das = [s for s in r.suportes if "longarinas" in s.nome]
    assert any("de lado" in s.nome for s in das) and any("de lado" not in s.nome for s in das)
    assert all(s.ok and s.perfil.startswith("Duas chapas") for s in das)
    cm.Historico(p).executar(sp.importar(e, r).diferenca)
    macros = [x for x in e.ligacoes_metalicas if x.tipo == lgm.SUPORTE_DA_LONGARINA]
    assert len(macros) == sum(s.quantos for s in das)
    for x in macros:
        a, b = _de(e, x, "CH"), _de(e, x, "CH-2")
        d = np.array(a.origem) - b.origem
        assert abs(d[2]) == pytest.approx(0.050 + a.espessura / 1000, abs=1e-4) and np.linalg.norm(d[:2]) < 1e-4
