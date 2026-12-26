"""MET.28f: chapa de topo na alma de outra viga, com as mesas recortadas, na calculadora, no ajuste, no detalhe e no «Importar ligações» (D-3670).

Medidas do catálogo, em mm: W 310 × 38,7 (d 310, bf 165, tw 5,8, tf 9,7), W 410 × 60,0 (d 407, bf 178, tw 7,7, tf 12,8) e W 200 × 15,0 (d 200, bf 100, tw 4,3, tf 5,2)."""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
from test_cantoneiras_na_alma_met28d import dimensionada_no
from test_ligacoes_do_projeto_met29 import do_projeto, importar, macro
from test_ligacoes_do_projeto_met29d import W20, com_viga_em_viga, na_entrada, na_v1

from estructo.aco import ligacao_guardada as lgu
from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aplicacoes import ajustar_ligacao as aj
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacao_metalica_desenho as dsn
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.modelo import ligacoes_projeto as lgp

A, W31, W41 = "ASTM A572 Gr. 50", "W 310 × 38,7", "W 410 × 60,0"


def _sugerida(viga: str = W31, apoio: str = W41, vz: float = -60.0, **mais) -> lt.Parametros:
    p = lt.sugerir(lt.TOPO, lgu.barra("Viga", viga, A), lgu.barra("Viga de apoio", apoio, A), apoio=lt.VIGA, **mais)
    p.casos = {"A": (0.0, 0.0, vz, 0.0, 0.0, 0.0)}
    return p


def _cordoes(g: lm.Ligacao) -> dict[str, tuple[float, float]]:
    return {s.nome: (round(1000 * float(s.a[2]), 1), round(1000 * float(s.b[2]), 1)) for s in g.soldas}


# --- as medidas ---------------------------------------------------------------------------------------------------------
def test_medidas_sugeridas_sao_as_do_recorte():
    """Topos no mesmo nível: 12,8 da mesa do apoio mais 10, de 5 em 5, tiram 25 mm em cima. A chapa acaba com a alma, 25 abaixo do topo, e passa 15 da mesa
    de baixo: 310 − 25 + 15 = 300 mm. Entre a alma do apoio e a ponta da mesa dele, (178 − 7,7)/2 = 85,2, mais 10: 100."""
    p = _sugerida()
    assert (p.recorte_cima, p.recorte_baixo, p.recorte_comprimento, p.sobra_sup, p.sobra_inf, p.enrijecedores) == (25.0, 0.0, 100.0, -25.0, 15.0, 0.0)
    g = lt.montar(p)
    c = g.peca("Chapa de topo").poligonos[0]
    assert (1000 * np.ptp(c[:, 2]), 1000 * np.ptp(c[:, 1])) == pytest.approx((300.0, 165.0), abs=0.01)
    # sem a mesa de cima não há cordão nela, e os da alma vão até a borda do recorte, a 155 − 25 = 130 do meio
    cordoes = _cordoes(g)
    assert not any("superior" in n for n in cordoes) and sum("inferior" in n for n in cordoes) == 3
    assert [z[1] for n, z in cordoes.items() if n.startswith("alma")] == [130.0, 130.0]
    lm.malhar(g)


def test_com_as_duas_mesas_recortadas_so_a_alma_se_solda():
    """W 310 em W 310: 9,7 + 10 → 20 mm em cima e embaixo; a alma e a chapa ficam com 270."""
    g = lt.montar(p := _sugerida(apoio=W31))
    assert (p.recorte_cima, p.recorte_baixo, p.sobra_sup, p.sobra_inf) == (20.0, 20.0, -20.0, -20.0)
    assert set(_cordoes(g).values()) == {(-135.0, 135.0)} and len(g.soldas) == 2


def test_a_chapa_mais_curta_que_a_alma_encurta_o_cordao():
    g = lt.montar(replace(_sugerida(), sobra_sup=-40.0))
    assert [z[1] for n, z in _cordoes(g).items() if n.startswith("alma")] == [115.0, 115.0]


@pytest.mark.parametrize("desnivel", (0.0, 60.0, -40.0))
@pytest.mark.parametrize("apoio", (W31, W41, "W 610 × 101,0"))
@pytest.mark.parametrize("viga", (W20, W31, "W 530 × 66,0"))
def test_o_sugerido_se_monta_e_cumpre_as_distancias(viga, apoio, desnivel):
    p = _sugerida(viga, apoio, desnivel=desnivel)
    g = lt.montar(p)
    assert all(v.conferencia.ok for v in lm._disposicao(g)) and len({z for _y, z in p.furos.posicoes}) >= 2


@pytest.mark.parametrize("mudar, motivo", [({"sobra_sup": 0.0}, "parte reta da alma"), ({"recorte_cima": 0.0, "recorte_comprimento": 0.0}, "acaba antes da mesa de cima|bate na mesa"),
                                           ({"sobra_inf": -30.0}, "acaba antes da mesa de baixo"), ({"sobra_inf": 5.0}, "menor que a perna de 7 mm"),
                                           ({"recorte_cima": 200.0, "recorte_baixo": 25.0, "recorte_raio": 0.0, "sobra_inf": -150.0}, "40 mm da alma"), ({"sobra_inf": -30.0, "recorte_baixo": 30.0, "sobra_sup": -260.0}, "40 mm")])
def test_o_que_nao_fecha_diz_o_motivo(mudar, motivo):
    with pytest.raises(lm.LigacaoInvalida, match=motivo):
        lt.montar(replace(_sugerida(), **mudar))


def test_sem_lugar_para_a_solda_por_fora_a_mesa_sai():
    """W 200 no meio da alma da W 310, 20 mm abaixo do topo: entre a mesa dela e o raio do apoio sobram menos que os 5 mm da perna."""
    p = _sugerida(W20, W31, desnivel=20.0)
    assert p.recorte_cima > 0 and p.sobra_sup == -p.recorte_cima and p.sobra_inf >= 5
    with pytest.raises(lm.LigacaoInvalida, match="duas filas"):
        _sugerida(W20, W31, desnivel=200.0)


def test_no_pilar_a_chapa_continua_a_cobrir_as_mesas():
    p = lt.sugerir(lt.TOPO, lgu.barra("Viga", W31, A), lgu.barra("Pilar", "W 250 × 73,0", A))
    p.casos = {"A": (0.0, 0.0, -60.0, 0.0, 0.0, 0.0)}
    assert len(lt.montar(p).soldas) >= 8
    with pytest.raises(lm.LigacaoInvalida, match="acaba antes da mesa de cima"):
        lt.montar(replace(p, sobra_sup=-10.0))


# --- a resistência ------------------------------------------------------------------------------------------------------
def test_o_cortante_se_reparte_pelos_cordoes_e_parafusos():
    """60 kN na face da alma: o apoio devolve 60, sem momento em torno da linha da carga; os oito parafusos levam 60 ao todo."""
    r = lm.calcular(lt.montar(replace(_sugerida(), elemento=60.0)), rigidez=False)
    c = r.casos[0]
    assert c.fator == 1.0 and c.reacoes.reshape(-1, 6)[:, :3].sum(axis=0) == pytest.approx([0, 0, 60], abs=0.05)
    assert set(c.soldas) == set(_cordoes(r.ligacao)) and len(r.ligacao.parafusos) == 8


@pytest.mark.lento
def test_a_alma_recortada_cede_por_flexao_com_cortante():
    """As duas mesas recortadas em 20 mm, e o recorte comprido, até 180 mm da face: na seção de fim dele a alma, de 270 × 5,8, leva V e M = 180·V. Plastificada,
    com fy/1,10 = 313,6 MPa: Vp = 270 · 5,8 · 313,6/√3 = 283,6 kN e Mp = 270² · 5,8/4 · 313,6 = 33,15 kN·m. Na seção retangular, M/Mp = 1 − (V/Vp)⁴ (Drucker,
    J. Appl. Mech. 23, 1956): 0,00543·V + (V/283,6)⁴ = 1 → V = 163,7 kN. O cordão de perna 8 e os oito parafusos resistem a mais que isso."""
    p = replace(_sugerida(apoio=W31, vz=-250.0), recorte_comprimento=180.0, solda_alma=8 / math.sqrt(2), elemento=50.0)
    c = lm.calcular(lt.montar(p), rigidez=False).casos[0]
    assert "plástica" in c.parada and 250 * c.fator == pytest.approx(163.7, rel=0.03)


def test_o_ajuste_nao_poe_fila_nem_enrijecedor_onde_nao_cabem():
    p = _sugerida()
    a = aj._Ajustador(p)
    pecas, soldas = a._donos()
    assert pecas == {"Chapa de topo": (0, "t_chapa")} and {c for _k, c in soldas.values()} == {"solda_mesa", "solda_alma"}
    assert not a._fila_de_baixo([], lt.montar(p), "teste")
    v = next(v for v in lm._disposicao(lt.montar(p)))
    # por fora da mesa de baixo a perna fica nos 15 mm de sobra
    s = next(s for s in lt.montar(p).soldas if "por fora" in s.nome)
    a._perna("solda_mesa", 19.0, s, replace(lt.montar(p).peca(s.de), t=0.05), "teste")
    assert a.p.solda_mesa * math.sqrt(2) <= 15.05
    assert not a._enrijecer(v, "teste", "Viga de apoio alma")


# --- vigas dos dois lados -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("outra, desnivel", ((W31, 0.0), ("W 250 × 32,7", 0.0), ("W 250 × 32,7", 40.0), (W20, 0.0)))
def test_vigas_dos_dois_lados_dividem_os_parafusos(outra, desnivel):
    p = _sugerida()
    q = lt.sugerir_outra(p, lgu.barra("Viga", outra, A), desnivel)
    g = lt.montar(q)
    lm.malhar(g)
    assert all(lm.pontas_do_parafuso(g, b) is not None for b in g.parafusos)
    comuns = [b for b in g.parafusos if len(b.pecas) == 3]
    assert len(comuns) >= 4 and all(b.pecas[0] == "Chapa de topo" and b.pecas[-1].endswith(lt.OUTRO) for b in comuns)


# --- o detalhe e o 3D ---------------------------------------------------------------------------------------------------
def test_o_detalhe_mostra_a_chapa_e_so_as_soldas_que_ha():
    p = _sugerida(apoio=W31)
    assert [x.na for x in dsn.cordoes(lt.montar(p))] == ["Chapa de topo"]


def test_importar_leva_o_recorte_e_a_chapa():
    """W 200 na V1 (W 310): 9,7 + 10 → 20 mm em cima; (165 − 5,8)/2 + 10 = 89,6 → 90 de comprimento."""
    g = com_viga_em_viga()
    lugar = na_v1(g)[0]
    assert lt.TOPO in lp.cabem(lgp.VIGA, lugar.medida(0), lugar.medida(1), 0.0)[0] and lp.tipo_de_partida(lugar, None) == lt.CHAPA_SIMPLES
    p = na_entrada(lgp.VIGA, lt.TOPO, W20, W31)
    x = dimensionada_no(g, lgp.VIGA, p, [lugar.pecas])
    assert not importar(g).fora and il.situacao(g.e, x := do_projeto(g, x.id)).nome == il.NO_3D
    m = macro(g, x)
    v = m.parametros
    assert (v["recorte_cima"], v["recorte_baixo"], v["recorte_comprimento"], v["sobra_cima"], v["sobra_baixo"]) == (20.0, 0.0, 90.0, -20.0, 15.0)
    assert not m.problema and len(m.recortes) == 1
    # os furos do 3D caem nas alturas da calculadora, do meio da W 200, que tem o topo no nível 4,00
    [grupo] = [q for q in g.e.parafusos_metalicos if q.id in m.criadas.values()]
    topo = max(q.pontos[0][2] if len(q.pontos[0]) > 2 else 4.0 for q in g.e.pavimentos[1].vigas)
    assert sorted({round(1000 * (q[2] - topo) + 100, 1) for q in grupo.lugares}) == sorted({z for _y, z in p.furos.posicoes})


def test_sem_mesas_a_perna_do_3d_e_a_da_alma():
    p = replace(_sugerida(apoio=W31), solda_mesa=8 / math.sqrt(2), solda_alma=5 / math.sqrt(2))
    assert il.parametros(p)["perna"] == 5.0 and il.parametros(replace(_sugerida(), solda_mesa=8 / math.sqrt(2)))["perna"] == 8.0


# --- a tela -------------------------------------------------------------------------------------------------------------
def test_na_tela_a_chapa_de_topo_aceita_a_viga_de_apoio(qtbot):
    from estructo_ui.janelas import calculadora_ligacao_metalica as cj
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    c.tipo.setCurrentIndex(c.tipo.findData(lt.TOPO))
    c.apoio.setCurrentIndex(c.apoio.findData(lt.VIGA))
    assert c.atualizar_previa(), c.erro.text()
    p = c.dados()
    assert (p.apoio, p.sobra_sup, p.recorte_cima) == (lt.VIGA, -25.0, 25.0) and set(p.casos["ELU 1"][3:]) == {0.0} and cj.RECORTE in c._itens and cj.ENRIJECEDORES not in c._itens
    c.desnivel.setValue(60)                                  # a viga passa a caber sob a mesa do apoio
    assert c.dados().recorte_cima == 0 and c.dados().sobra_sup >= 0 and c.atualizar_previa()
    c.desnivel.setValue(0)
    c.dois_lados.setChecked(True)
    c.trocar_lado(True)
    c.viga.setCurrentText("W 250 × 32,7")
    assert c.atualizar_previa(), c.erro.text()
    lida = lgu.ler(lgu.guardar(c.dados()))
    assert lida.sobra_sup == -25.0 and lida.outra.recorte_cima == 25.0
