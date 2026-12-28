"""MET.29i: viga em perfil U na alma do pilar ou em outra viga, com chapa simples nas costas (D-3521).

Oráculos à mão. U 8" × 17,10, tabela do padrão americano, em mm: d 203,2, bf 57,4, tw 5,59 e xg 14,5 das costas. W 310 × 38,7: tw 5,8. HP 250 × 62,0: bf 256, tw 10,5.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_ligacoes_do_projeto_met29 import A572, HP, W, chapa, do_projeto, galpao, importar, leitura, macro
from test_ligacoes_do_projeto_met29d import aprovada, do_no, parafusos

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from estructo.modelo import ligacoes_projeto as lgp

U8 = 'U 8" × 17,10'
BF, TW, XG = 57.4, 5.59, 14.5


def _p(apoio=lt.VIGA, vz=-15.0, viga=U8, **campos) -> lt.Parametros:
    p = lt.sugerir(lt.CHAPA_SIMPLES, gd.barra("Viga", viga, "ASTM A36"), gd.barra("Pilar", HP if apoio == lt.ALMA else W, A572), apoio=apoio)
    return replace(p, casos={"A": (0.0, 0.0, vz, 0.0, 0.0, 0.0)}, **campos)


def _ys(peca) -> tuple[float, float]:
    y = np.concatenate(peca.poligonos)[:, 1] * 1000
    return y.min(), y.max()


# --- a conta --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("apoio", (lt.MESA, lt.ALMA, lt.VIGA))
def test_a_chapa_fica_nas_costas_e_a_forca_no_centro_de_gravidade(apoio):
    p = _p(apoio)
    g, costas = lt.montar(p), -BF / 2                                   # o eixo lançado no meio da largura
    assert _ys(g.peca("Viga alma")) == pytest.approx((costas + TW / 2,) * 2, abs=0.05)
    assert _ys(g.peca("Chapa simples")) == pytest.approx((costas - p.t_chapa / 2,) * 2, abs=0.05)
    assert _ys(g.peca("Viga mesa superior")) == pytest.approx((costas + TW / 2, BF / 2), abs=0.05)
    livre = g.extremos[-1]
    assert 1000 * livre.origem[1] == pytest.approx(costas + XG, abs=0.05) == 1000 * livre.aplicacao[1]
    assert not livre.guia and {q.pecas for q in g.parafusos} == {("Chapa simples", "Viga alma")}
    for q in g.parafusos:
        lm.pontas_do_parafuso(g, q)


@pytest.fixture(scope="module")
def livre() -> lm.Resultado:
    return lm.calcular(lt.montar(_p()))


def test_equilibrio_com_a_excentricidade(livre):
    """15 kN no centro de gravidade: a viga de apoio, no eixo de coordenadas, reage 15 kN para cima e com Mx = 15·(28,7 − 14,5)/1000 = 0,213 kN·m."""
    r = livre.casos[0].reacoes.reshape(-1, 6)
    assert livre.casos[0].fator == 1.0 and r[:, :3].sum(axis=0) == pytest.approx([0.0, 0.0, 15.0], abs=0.01)
    momento = (np.cross(livre.nos, r[:, :3]) + r[:, 3:]).sum(axis=0)
    assert momento == pytest.approx([-15 * (BF / 2 - XG) / 1000, -15 * 0.0029, 0.0], abs=0.005)              # aplicada na face da alma do apoio, a 5,8/2 mm


def test_sem_travamento_a_torcao_manda(livre):
    """O mesmo cortante passa com folga na viga I e na U travada; na U livre, a torção de 15 × 17,6 mm deforma a chapa muito mais."""
    travada = lm.calcular(lt.montar(_p(travada=True)))
    maior = lambda r: max(float(np.max(c.von_mises)) for c in r.casos)  # noqa: E731
    assert livre.ok and travada.ok and maior(livre) > 1.3 * maior(travada)


def test_travada_nao_esconde_forca_lateral():
    p = _p(travada=True)
    lt.montar(replace(p, casos={"A": (0.0, 0.5, -15.0, 0.3, 0.0, 0.0)}))                 # 3 % e uma torção, que é o que o travamento segura
    for v in ((0.0, 1.0, -15.0, 0.0, 0.0, 0.0), (0.0, 0.0, -15.0, 0.0, 0.0, 0.3)):       # 7 %; 0,3/0,2032 = 1,5 kN, 10 %
        with pytest.raises(lm.LigacaoInvalida, match="Travada"):
            lt.montar(replace(p, casos={"A": v}))
        lt.montar(replace(p, travada=False, casos={"A": v}))


@pytest.mark.parametrize("tipo", (lt.CANTONEIRAS, lt.EMENDA_TOPO, lt.EMENDA_TALAS))
def test_os_outros_tipos_recusam_a_viga_u(tipo):
    with pytest.raises(lm.LigacaoInvalida, match="perfil U"):
        lt.montar(replace(_p(lt.MESA), tipo=tipo))


def test_guardar_e_ler():
    p = _p(travada=True)
    d = gd.guardar(p)
    assert gd.ler(d).travada and gd.guardar(gd.ler(d)) == d


def test_a_combinacao_que_a_torcao_do_portico_alivia_nao_esconde_a_outra():
    """No plano da chapa, a e = 14,5 + 6,25 mm: G dá Mx = −18·0,02075 = −0,37 kN·m; G+Q, −20·0,02075 + 0,35 = −0,07. G tem o cortante menor e a torção maior."""
    d = lp.Demanda(["G", "G+Q"], np.array([[0, 0, -18.0, 0, 0, 0], [0, 0, -20.0, 0.35, 0, 0]]))
    rd = lp.resistencias(U8, 250.0)
    assert 1000 * lp.desvio(U8) == pytest.approx(XG + 6.25, abs=0.05) and lp.desvio(W) == 0
    assert set(lp.casos_de_calculo({"N1": d}, rd, fora=lp.desvio(U8))) == {"G", "G+Q"}
    assert set(lp.casos_de_calculo({"N1": d}, rd)) == {"G+Q"}                                    # sem excentricidade, a maior cobre a menor
    menor = lp.Demanda(["G", "G+Q"], np.array([[0, 0, -18.0, 0, 0, 0], [0, 0, -20.0, 0, 0, 0]]))
    assert set(lp.casos_de_calculo({"N1": menor}, rd, fora=lp.desvio(U8))) == {"G+Q"}


def test_a_chapa_nas_costas_nao_sai_da_mesa_do_pilar():
    """U 12" × 37,00 (bf 78) na mesa de 100 mm da W 150 × 13,0: as costas a 39 e a chapa de 12,5 até 51,5 mm, para fora dos 50."""
    p = lt.sugerir(lt.CHAPA_SIMPLES, gd.barra("Viga", 'U 12" × 37,00', "ASTM A36"), gd.barra("Pilar", "W 150 × 13,0", A572), apoio=lt.MESA)
    with pytest.raises(lm.LigacaoInvalida, match="sai da mesa"):
        lt.montar(replace(p, t_chapa=12.5, casos={"A": (0.0, 0.0, -5.0, 0.0, 0.0, 0.0)}))


# --- no projeto -----------------------------------------------------------------------------------------------------------
def com_u(perfil: str = U8, y0: float = 0.0, y1: float = 5.0, girado: bool = False):
    """Uma viga U entre as duas vigas W do 1º pavimento."""
    g = galpao(girado)
    g.e.pavimentos[1].vigas.append(el.Viga(nome="V3", pontos=[(3.0, y0), (3.0, y1)], perfil=perfil))
    return g


def _da_u(g):
    v = g.e.pavimentos[1].vigas[2].id
    return [x for x in lp.lugares(g.e) if x.pecas[0] == v]


def test_as_duas_pontas_tem_o_mesmo_detalhe():
    g = com_u()
    dois = _da_u(g)
    assert [x.no for x in dois] == [lgp.VIGA] * 2 and dois[0].iguais == dois[1].iguais
    costas = [np.array(x.pontas[0].Y) * -1 for x in dois]
    assert costas[0] == pytest.approx(costas[1]) and abs(costas[0][0]) == pytest.approx(1.0)              # do mesmo lado do edifício
    assert sorted(round(float(np.linalg.det([p.X, p.Y, p.Z]))) for x in dois for p in x.pontas) == [-1, 1]
    lida = leitura(g)
    [nova] = [x for x in lj.sugerir_grupos(lida)[0] if tuple(x.lugares[0].pecas) in {q.pecas for q in dois}]
    assert len(nova.lugares) == 2 and nova.entrada["tipo"] == lt.CHAPA_SIMPLES and not nova.entrada["travada"]


def test_espelhar_a_viga_no_plano_dela_espelha_os_esforcos():
    """Nas duas pontas da viga biapoiada e simétrica, o cortante, a normal e o momento saem iguais."""
    g = com_u()
    a, b = (leitura(g).demanda(x) for x in _da_u(g))
    k = int(np.abs(a.valores[:, 2]).argmax())
    j = b.nomes.index(a.nomes[k])
    assert a.valores[k, 2] < -0.5 and b.valores[j, [0, 2, 4]] == pytest.approx(a.valores[k, [0, 2, 4]], abs=0.05)


def test_o_momento_troca_de_sentido_no_espelho():
    """Fz = −10 kN aplicada 0,1 m para +Y global. Com Y no mesmo sentido, Mx = −1,0 kN·m; no espelho, a força fica a −0,1 m e Mx = +1,0."""
    from types import SimpleNamespace
    F, M = np.array([0.0, 0.0, -10.0]), np.cross([0.0, 0.1, 0.0], [0.0, 0.0, -10.0])
    for y, mx in ((1.0, -1.0), (-1.0, 1.0)):
        quem = SimpleNamespace(v=SimpleNamespace(pecas=[SimpleNamespace(barras=[SimpleNamespace(id="B", no_i=0, no_j=1)])], _estacoes=[([SimpleNamespace(barra="B", x=0.0), SimpleNamespace(barra="B", x=2.0)],)],
                                                 _nomes_da=lambda k: ["C"]), xyz={0: np.zeros(3), 1: np.array([2.0, 0.0, 0.0])}, eixos={"B": np.eye(3)}, da_peca={"p": [0]}, _prontos={0: (np.array([[[*F, *M]] * 2]), ["C"])})
        _n, v, _r = lp.Esforcos._na_ponta(quem, lp.Ponta("p", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, y, 0.0), (0.0, 0.0, 1.0)))  # noqa: SLF001
        assert v[0] == pytest.approx([0.0, 0.0, -10.0, mx, 0.0, 0.0])


@pytest.mark.parametrize("onde", (lgp.VIGA, lgp.ALMA, lgp.MESA))
def test_no_3d_a_chapa_e_os_furos_ficam_onde_a_conta_os_pos(onde):
    if onde == lgp.VIGA:
        g = com_u()
    else:
        g = galpao(onde == lgp.MESA)
        for v in g.e.pavimentos[1].vigas[:1]:
            v.pontos, v.perfil = [v.pontos[0], v.pontos[1]], U8
    dela = g.e.pavimentos[1].vigas[2 if onde == lgp.VIGA else 0].id
    dois = [x for x in do_no(g, onde) if x.pecas[0] == dela]
    assert len(dois) == 2
    x = aprovada(g, lj.nova(leitura(g), dois))
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    na_conta = lt.montar(gd.ler(x.entrada))
    face = float(na_conta.peca("Chapa simples").poligonos[0][:, 0].min())
    por_pecas = {q.pecas: q for q in dois}
    furos = np.array(parafusos(g))
    for k, lugar in enumerate(x.lugares):
        p = por_pecas[tuple(lugar.pecas)].pontas[0]
        no_edificio = lambda q: np.array(p.o) + (q[0] - face) * np.array(p.X) + q[1] * np.array(p.Y) + q[2] * np.array(p.Z)  # noqa: E731, B023
        c = chapa(g, macro(g, x, k))
        cantos = sorted(tuple(np.round(no_edificio(q), 4)) for q in na_conta.peca("Chapa simples").poligonos[0])
        assert np.array(sorted(tuple(np.round(c.ponto(*q), 4)) for q in c.contorno)) == pytest.approx(np.array(cantos), abs=3e-4)
        for q in na_conta.parafusos:
            alvo, eixo = no_edificio(q.centro), np.array(p.Y)
            fora = furos - alvo
            assert np.linalg.norm(fora - np.outer(fora @ eixo, eixo), axis=1).min() < 3e-4


def test_com_viga_do_outro_lado_cada_uma_fica_na_sua_com_o_aviso():
    g = com_u()
    g.e.pavimentos[1].vigas.append(el.Viga(nome="V4", pontos=[(3.0, -2.0), (3.0, 0.0)], perfil=U8))
    lida = leitura(g)
    novas = [x for x in lj.sugerir_grupos(lida)[0] if x.no == lgp.VIGA]
    assert novas and not any("outra" in x.entrada for x in novas)
    na_v1 = [x for x in novas if any(q.pecas[1] == g.e.pavimentos[1].vigas[0].id for q in x.lugares)]
    assert na_v1 and all(lj.falta_o_outro_lado(lida, x) for x in na_v1)


def test_o_ue_continua_fora_com_o_motivo():
    from estructo.modelo import perfis_metalicos as pf
    ue = next(n for n, p in pf.catalogo().items() if p.forma == "Ue" and p.h >= 150)
    assert all("I, H, U, T ou tubo" in x.motivo for x in _da_u(com_u(ue)))


def test_trocar_o_perfil_desatualiza():
    g = com_u()
    x = aprovada(g, lj.nova(leitura(g), _da_u(g)))
    cm.localizar(g.e, x.lugares[0].pecas[0])[3].perfil = 'U 6" × 12,20'
    assert il.situacao(g.e, x).nome == il.DESATUALIZADA


# --- a calculadora ----------------------------------------------------------------------------------------------------------
@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    return c


def test_o_travamento_e_so_da_chapa_simples_e_a_cantoneira_nao_tem_u(calc):
    tipo = lambda t: calc.tipo.setCurrentIndex(calc.tipo.findData(t))  # noqa: E731
    tipo(lt.CANTONEIRAS)
    assert calc.viga.findText(U8) < 0
    tipo(lt.CHAPA_SIMPLES)
    antes = calc.viga.currentText()
    assert calc.travada.isHidden() and antes == "W 310 × 38,7"
    calc.viga.setCurrentText(U8)
    assert not calc.travada.isHidden() and calc.dados().viga.secao.forma == "U" and not calc.dados().travada
    calc.travada.setChecked(True)
    assert calc.dados().travada and lt.montar(calc.dados()).extremos[-1].guia
    tipo(lt.CANTONEIRAS)
    assert calc.viga.findText(U8) < 0 and calc.viga.currentText() == antes and not calc.dados().travada and lt.montar(calc.dados())


def test_trocar_de_tipo_com_a_u_do_outro_lado(calc):
    """A U que não está nos campos também dá lugar ao perfil de partida, e não ao primeiro da lista."""
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.CHAPA_SIMPLES))
    calc.viga.setCurrentText(U8)
    calc.dois_lados.setChecked(True)
    calc.trocar_lado(True)
    calc.viga.setCurrentText("W 200 × 15,0")
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.CANTONEIRAS))
    calc.trocar_lado(False)
    assert calc.viga.currentText() == "W 310 × 38,7" and lt.montar(calc.dados())


def test_o_travamento_nao_passa_de_uma_u_para_outra(calc):
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.CHAPA_SIMPLES))
    calc.viga.setCurrentText(U8)
    calc.travada.setChecked(True)
    calc.viga.setCurrentText("W 310 × 38,7")
    calc.viga.setCurrentText('U 6" × 12,20')
    assert not calc.dados().travada


def test_abrir_a_guardada_e_calcular(calc):
    p = _p(travada=True, vz=-20.0)
    p.solda_mesa = p.solda_alma
    calc.abrir_dados(p, 5.0, 5.0)
    d = calc.dados()
    assert (d.viga.secao.nome, d.travada, d.apoio, d.furos.posicoes) == (U8, True, lt.VIGA, p.furos.posicoes)
    calc.calcular()
    assert calc.resultado.ok and "travada" in calc.nota.text()


def test_detalhe_em_dxf(livre):
    from estructo.aplicacoes import ligacao_metalica_desenho as de
    doc = de.documento(livre, "LG1", de.perfis_dos(_p()))
    textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]
    assert any("17,10" in t for t in textos), textos


def test_o_motivo_da_viga_u_que_nao_cabe_e_o_da_chapa_simples():
    assert "parte reta da alma" in lp.cabem(lgp.ALMA, lp.Medida("U 50 × 20 × 2,00"), lp.Medida("W 150 × 13,0"), 0.0)[1]
