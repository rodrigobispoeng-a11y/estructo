"""BP.2g: vigas nas duas mesas do pilar de mesas diferentes, na mesma conta. Oráculos: a ligação vista de um lado e do outro é a mesma peça girada 180°, o
equilíbrio do nó e as medidas do perfil."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.modelo import ligacoes_projeto as lgp
from test_i_mono_e_t_bp2c import MONO, biblioteca  # noqa: F401
from test_ligacoes_do_projeto_met29 import galpao, importar, leitura
from test_ligacoes_do_projeto_met29d import com_opostas

pytestmark = pytest.mark.usefixtures("biblioteca")
ACO = "ASTM A572 Gr. 50"
W31, W25 = "W 310 × 38,7", "W 250 × 17,9"
DAQUI, DE_LA = (0.0, 0.0, -30.0, 0.0, 20.0, 0.0), (0.0, 0.0, -20.0, 0.0, 12.0, 0.0)
COM_TIPOS = pytest.mark.parametrize("tipo", [lt.TOPO, lt.SOLDADA, lt.CHAPA_SIMPLES, lt.CANTONEIRAS])


def duas(tipo=lt.TOPO, baixo=False, a=W31, b=W25, enrijecedores=None):
    p = lt.sugerir(tipo, gd.barra("Viga", a, ACO), gd.barra("Pilar", MONO, ACO), mesa_de_baixo=baixo)
    p.casos = {"A": DAQUI}
    p = lt.sugerir_outra(p, gd.barra("Viga", b, ACO))
    p.outra.casos = {"A": DE_LA}
    return p


def trocada(p):
    """A mesma ligação, com a segunda viga em primeiro lugar."""
    a, b = replace(p, outra=None), lt.da_outra(p)
    return replace(b, outra=replace(a, mesa_de_baixo=False))


def largura(g, nome):
    return np.ptp(np.vstack(g.peca(nome).poligonos)[:, 1])


# --- na calculadora ----------------------------------------------------------------------------------------------------------
@COM_TIPOS
@pytest.mark.parametrize("baixo", [False, True])
def test_cada_viga_na_mesa_dela(tipo, baixo):
    """Mesa ligada de 250 ou 150 mm. As duas vigas encostam a 250 mm do meio do pilar, e os furos cabem na mesa de cada uma, com a borda de 1,25 d."""
    p = duas(tipo, baixo)
    g = lt.montar(p)
    assert (largura(g, "Pilar mesa ligada"), largura(g, "Pilar mesa de trás")) == pytest.approx((0.150, 0.250) if baixo else (0.250, 0.150))
    for q in g.parafusos:
        mesa = next((x for x in q.pecas if x.startswith("Pilar mesa")), None)
        if mesa:
            assert mesa == ("Pilar mesa de trás" if lt.OUTRO in q.pecas[0] else "Pilar mesa ligada")
            assert abs(q.centro[1]) + 1.25 * q.d / 1000 <= largura(g, mesa) / 2 + 1e-9
    assert not p.outra.mesa_de_baixo and lt.da_outra(p).mesa_de_baixo is not baixo
    lm.malhar(g)


@COM_TIPOS
def test_vista_do_outro_lado_e_a_mesma_peca(tipo):
    p = duas(tipo)
    a, b = lt.montar(p), lt.montar(trocada(p))
    dz, gira = lt.altura_da_outra(p), np.diag([-1.0, -1.0, 1.0])
    pontos = lambda g, leva: sorted(tuple(np.round(leva(q.centro), 6) + 0.0) for q in g.parafusos)  # noqa: E731
    assert np.array(pontos(a, lambda x: x)) == pytest.approx(np.array(pontos(b, lambda x: x @ gira + [0, 0, dz])))
    assert sorted(round(q.t, 6) for q in a.pecas) == sorted(round(q.t, 6) for q in b.pecas)


def test_o_calculo_e_o_mesmo_dos_dois_lados():
    p = duas(a=W25, b=W25)
    a, b = (lm.calcular(lt.montar(q)).casos[0] for q in (p, trocada(p)))
    assert a.fator == pytest.approx(b.fator, rel=0.02)
    assert sorted(x.tracao for x in a.parafusos.values()) == pytest.approx(sorted(x.tracao for x in b.parafusos.values()), rel=0.02, abs=0.2)


def test_a_outra_vai_e_volta_do_arquivo():
    p = duas(baixo=True)
    d = gd.guardar(p)
    assert d["mesa_de_baixo"] and "mesa_de_baixo" not in d["outra"]
    q = gd.ler(d)
    assert q.mesa_de_baixo and not lt.da_outra(q).mesa_de_baixo and gd.guardar(q) == d


def test_o_ajuste_mantem_cada_viga_na_mesa_dela():
    p = duas(baixo=True)
    q = aj._Ajustador(p).inteira()  # noqa: SLF001
    assert gd.guardar(q) == gd.guardar(p)


# --- no projeto --------------------------------------------------------------------------------------------------------------
def com_mono(g):
    for p in g.e.pilares:
        for lance in p.lances:
            lance.perfil = MONO
    return g


def test_duas_vigas_em_mesas_opostas_entram_juntas():
    g = com_mono(com_opostas(True, W25))
    achados = [x for x in lp.lugares(g.e) if x.no == lgp.MESA]
    pares = [par for par in lp.opostas(achados, lp.MESMO_PAINEL) if par[0][0].pecas != par[1][0].pecas]
    assert pares and all(not a[0].mesa_de_baixo and b[0].mesa_de_baixo for a, b in pares)
    novas, _ = lj.sugerir_grupos(leitura(g))
    juntas = [x for x in novas if x.dois_detalhes and x.no == lgp.MESA]
    assert {tuple(q.pecas) for x in juntas for q in x.lugares} >= {q.pecas for par in pares for q, _k in par}
    por = {x.pecas: x for x in achados}
    for x in juntas:
        de_baixo = x.entrada.get("mesa_de_baixo", False)
        assert all(por[tuple(q.pecas)].mesa_de_baixo is (de_baixo != bool(q.lado)) for q in x.lugares)
        gd.montar(x.entrada)


def test_vigas_iguais_em_mesas_opostas_tem_detalhes_separados():
    """O detalhe da mesa de 250 mm não cabe sempre na de 150: cada viga tem o seu, mesmo com perfis e níveis iguais."""
    g = com_mono(com_opostas(True, W31))
    novas, _ = lj.sugerir_grupos(leitura(g))
    x = next(x for x in novas if x.dois_detalhes)
    p = gd.ler(x.entrada)
    assert p.viga.secao == p.outra.viga.secao
    lt.montar(p)


def test_a_viga_que_passa_pelo_pilar_tem_um_detalhe_so_que_cabe_na_mesa_estreita():
    g = com_mono(galpao())
    duplas = [x for x in lp.lugares(g.e) if x.baixos]
    assert duplas and all(x.calculavel and set(x.baixos) == {False, True} for x in duplas)
    lido = leitura(g)
    novas, _ = lj.sugerir_grupos(lido)
    usados = {q.pecas for q in duplas}
    delas = [x for x in novas if {tuple(q.pecas) for q in x.lugares} & usados]
    for x in delas:
        assert {tuple(q.pecas) for q in x.lugares} <= usados and not x.dois_detalhes and "outra" in x.entrada
        p = gd.ler(x.entrada)
        assert not p.mesa_de_baixo and lt.da_outra(p).mesa_de_baixo
        assert max(abs(y) for y, _ in p.furos.posicoes) + 1.25 * p.furos.d <= 75.0 + 1e-6
        lt.montar(p)
    # os esforços da primeira viga são os da ponta na mesa de cima
    x = delas[0]
    um = next(q for q in duplas if list(q.pecas) == list(x.lugares[0].pecas))
    (a, i), (b, j) = lp.opostas([um])[0]
    assert a is b and not um.baixos[i] and um.baixos[j]


def test_vao_ao_3d_e_o_pilar_virado_desatualiza():
    g = com_mono(com_opostas(True, W25))
    lido = leitura(g)
    novas, _ = lj.sugerir_grupos(lido)
    x = next(x for x in novas if x.dois_detalhes)
    por = {q.pecas: q for q in lido.lugares}
    assert [il.mudou_no_lugar(x, por[tuple(q.pecas)]) for q in x.lugares] == [""] * len(x.lugares)
    pilar = next(p for p in g.e.pilares if p.id in x.lugares[0].pecas)
    pilar.angulo += np.pi
    agora = {q.pecas: q for q in lp.lugares(g.e)}
    dele = [q for q in x.lugares if pilar.id in q.pecas]
    assert all("outra mesa" in il.mudou_no_lugar(x, agora[tuple(q.pecas)]) for q in dele)


def test_a_viga_que_fica_sozinha_guarda_a_mesa_dela():
    p = duas(baixo=False)
    e = lj._um_lado(gd.guardar(p), 1)  # noqa: SLF001
    assert e["mesa_de_baixo"] and e["viga"]["perfil"] == W25
    lt.montar(gd.ler(e))


# --- na tela -----------------------------------------------------------------------------------------------------------------
def test_calculadora_troca_de_lado_com_a_mesa(qapp, qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
    j = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    j.pilar.setCurrentText(MONO)
    j.dois_lados.setChecked(True)
    assert j.dados().outra is not None and not j.dados().mesa_de_baixo
    antes = gd.guardar(j.dados())
    j.trocar_lado(True)
    assert j.mesa_de_baixo.isChecked() and gd.guardar(j.dados()) == antes
    j.trocar_lado(False)
    assert not j.mesa_de_baixo.isChecked() and gd.guardar(j.dados()) == antes
    j.mesa_de_baixo.setChecked(True)                 # esta vai para a de baixo e a outra, para a de cima
    p = j.dados()
    assert p.mesa_de_baixo and not lt.da_outra(p).mesa_de_baixo
    lt.montar(p)


def test_joelho_nas_duas_mesas_na_tela(qapp, qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica, _escolher
    j = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(j)
    _escolher(j.tipo, lt.JOELHO)
    j.pilar.setCurrentText(MONO)
    j.dois_lados.setChecked(True)
    antes = gd.guardar(j.dados())
    lt.montar(j.dados())
    j.trocar_lado(True)
    assert j.mesa_de_baixo.isChecked() and gd.guardar(j.dados()) == antes
