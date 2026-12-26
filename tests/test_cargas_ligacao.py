"""MET.13e: cargas em 3D na ligação metálica. O oráculo do sentido é a própria carga da análise: as forças nos nós do corte da barra."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo_ui.janelas import calculadora_ligacao_metalica as cj
from estructo_ui.janelas import cargas_ligacao as cg

ACO = lm.Aco("aço", 345.0, 450.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)
SEIS = (40.0, 10.0, -60.0, 2.0, 60.0, -8.0)


def _ligacao(tipo: str, valores=SEIS):
    apoio, viga = (PILAR, None) if tipo == lt.BASE else (PILAR, VIGA)
    p = lt.sugerir(tipo, viga, apoio)
    p.casos = {"ELU 1": tuple(valores)}
    g = lt.montar(p)
    return g, *lm.malhar(g)


def _ponta(c: cg.Carga) -> np.ndarray:
    return c.p[-cg.LADOS:].mean(axis=0)


@pytest.mark.parametrize("tipo", (lt.TOPO, lt.BASE))
@pytest.mark.parametrize("k", range(6))
@pytest.mark.parametrize("sinal", (1.0, -1.0))
@pytest.mark.parametrize("parcela", (1.0, 0.2, 0.02))
def test_seta_e_arco_tem_o_sentido_da_forca_que_a_analise_aplica(tipo, k, sinal, parcela):
    e = np.zeros(6)
    e[k] = 10.0 * sinal
    g, _, areas, malha, _ = _ligacao(tipo, e)
    x = next(x for x in g.extremos if not x.preso)
    f = lm._cargas(g, malha, areas, x, e).reshape(-1, 6)[:, :3]
    c = next(c for c in cg.cargas(g, malha.nos, "ELU 1", parcela) if c.esforco == cg.ESFORCOS[k])
    centros = c.p.reshape(-1, cg.LADOS, 3).mean(axis=1)
    if k < 3:
        aplicada, desenhada = f.sum(axis=0), _ponta(c) - centros[0]
        assert np.all(np.diff(centros, axis=0) @ desenhada >= -1e-12)                        # o corpo não volta para trás do começo
    else:                                                   # o giro das forças em torno do centro da seção, e o do arco em torno do centro dele
        aplicada = np.cross(malha.nos - x.origem, f).sum(axis=0)
        meio = centros.mean(axis=0)
        desenhada = np.cross(centros[:-1] - meio, np.diff(centros, axis=0))
        assert np.all(desenhada @ aplicada >= -1e-12)                                        # cada trecho, e não só a soma
        desenhada = desenhada.sum(axis=0)
    unitario = lambda v: v / np.linalg.norm(v)  # noqa: E731
    assert unitario(desenhada) == pytest.approx(unitario(aplicada), abs=1e-6)
    assert c.esforco == cg.ESFORCOS[k] and c.valor == pytest.approx(10.0 * sinal * parcela)


def test_tudo_na_secao_de_corte_com_o_momento_levado_ate_la():
    """À mão: Vz = −60 kN e Vy = 10 kN dados a d metros antes do corte; My no corte = 60 − 60·d e Mz = −8 − 10·d. N, V e Mx não mudam."""
    g, _, _, malha, _ = _ligacao(lt.TOPO)
    x = next(x for x in g.extremos if not x.preso)
    d = x.origem[0] - x.aplicacao[0]
    c = {c.esforco: c for c in cg.cargas(g, malha.nos, "ELU 1")}
    assert d > 0.2 and x.origem[0] == pytest.approx(malha.nos[:, 0].max())
    assert [c[e].valor for e in cg.ESFORCOS] == pytest.approx([40, 10, -60, 2, 60 - 60 * d, -8 - 10 * d])
    assert [c[e].dado for e in cg.ESFORCOS] == pytest.approx(SEIS)
    for e in ("Vy", "Vz"):
        assert c[e].p[:cg.LADOS].mean(axis=0) == pytest.approx(x.origem, abs=1e-9)
    assert c["N"].p[:, 0].min() > malha.nos[:, 0].max()                                      # tração: toda fora da barra, saindo dela
    assert c["Mx"].p[:, 0].mean() == pytest.approx(x.origem[0], abs=1e-9)
    assert (c["My"].p[:, 1].max() + c["My"].p[:, 1].min()) / 2 == pytest.approx(x.origem[1], abs=1e-9)


def test_parcela_da_carga_encolhe_a_seta_e_o_valor_e_zero_nao_desenha():
    g, _, _, malha, _ = _ligacao(lt.TOPO, (-60, 0, 0, 0, 0, 0))
    (toda,), (parte,) = cg.cargas(g, malha.nos, "ELU 1"), cg.cargas(g, malha.nos, "ELU 1", 0.6)
    assert parte.valor == pytest.approx(-36.0)
    assert np.ptp(parte.p[:, 0]) == pytest.approx(0.6 * np.ptp(toda.p[:, 0]))
    assert cg.cargas(g, malha.nos, "ELU 1", 0.0) == [] and cg.cargas(g, malha.nos, "outro") == []


def test_a_carga_acompanha_a_deformada():
    g, _, _, malha, _ = _ligacao(lt.TOPO, (-60, 0, 0, 0, 0, 0))
    u = np.zeros((len(malha.nos), 6))
    u[:, 0] = 0.002
    (antes,), (depois,) = cg.cargas(g, malha.nos, "ELU 1"), cg.cargas(g, malha.nos, "ELU 1", 1.0, u, 10.0)
    assert depois.p - antes.p == pytest.approx(np.tile([0.02, 0, 0], (len(antes.p), 1)))


@pytest.fixture
def calc(qtbot):
    c = cj.CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    return c


def _rotulos(calc) -> list[str]:
    return sorted(t.strip() for n in calc.vista.TEXTOS_FIXOS if n in calc.vista._escritos and calc.vista._atores[n].GetVisibility()
                  for t in calc.vista._escritos[n][1])


def test_modelagem_mostra_o_caso_da_linha_escolhida_e_o_botao_esconde(calc):
    assert _rotulos(calc) == ["My = 3,94 tf·m (6,12 na ligação)", "Vz = -6,12 tf"]
    calc.acrescentar_caso()
    calc.casos.item(1, 1).setText("-3,5")
    assert calc.atualizar_previa()
    calc.casos.setCurrentCell(1, 1)
    assert _rotulos(calc) == ["N = -3,50 tf"] and calc.vista._titulo_cargas.GetInput() == "Cargas do caso ELU 2 na seção de corte"
    assert calc.ver_cargas.text() == "Ocultar cargas"
    calc.ver_cargas.click()
    assert not _rotulos(calc) and calc.vista.cargas == [] and not calc.vista._titulo_cargas.GetVisibility()
    assert calc.ver_cargas.text() == "Mostrar cargas"
    calc.ver_cargas.click()
    assert _rotulos(calc) == ["N = -3,50 tf"]


def test_tirar_um_caso_com_erro_na_tabela_nao_mostra_o_que_saiu(calc):
    for _ in range(2):
        calc.acrescentar_caso()
    calc.casos.item(1, 1).setText("5")
    calc.atualizar_previa()
    calc.casos.item(2, 1).setText("abc")
    calc.casos.setCurrentCell(0, 0)
    calc.tirar_caso()
    calc.casos.setCurrentCell(0, 0)
    assert not calc.atualizar_previa()
    assert calc.vista._titulo_cargas.GetInput() == "Cargas do caso ELU 2 na seção de corte" and _rotulos(calc) == ["N = 5,00 tf"]


def test_trocar_o_lado_mantem_o_caso_a_vista(calc):
    calc.dois_lados.setChecked(True)
    calc.acrescentar_caso()
    calc.casos.item(1, 1).setText("5")
    calc.casos.setCurrentCell(1, 1)
    calc.trocar_lado(True)
    calc.atualizar_previa()
    assert calc.casos.currentRow() == 1 and calc.vista._titulo_cargas.GetInput() == "Cargas do caso ELU 2 na seção de corte"


def test_vigas_dos_dois_lados_e_barras_da_trelica_tem_cada_uma_as_suas(calc):
    calc.dois_lados.setChecked(True)
    calc.atualizar_previa()
    assert len({c.barra for c in calc.vista.cargas}) == 2 and len(calc.vista.cargas) == 4
    calc.dois_lados.setChecked(False)
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.TRELICA))
    calc.atualizar_previa()
    assert _rotulos(calc) == ["N D1 = 6,12 tf", "N D2 = -6,12 tf"]


def test_nenhum_valor_some_e_nenhum_cobre_outro(calc):
    """Com todas as cargas no mesmo ponto da tela, os textos sobem ou descem até caber."""
    v = calc.vista
    lista = [cg.Carga("Viga", "Vz", -k, -k, cg.CORTANTES, c.p, c.faces, np.zeros(3), c.direcao, np.zeros(3)) for k, c in enumerate(calc.vista.cargas * 3, 1)]
    v.mostrar_cargas(lista, lambda c: f"Vz = {c.valor:.0f} tf")
    v.imagem()
    nome = f"cargas {cg.CORTANTES} t"
    pd = v._atores[nome].GetMapper().GetInput()
    y = np.sort([v.na_janela(pd.GetPoint(i))[0, 1] for i in range(pd.GetNumberOfPoints())])
    assert len(y) == len(lista) and np.diff(y).min() > 15


def test_valor_fica_para_fora_da_secao_e_cabe_na_janela(calc):
    v = calc.vista
    modelo = v.cargas[0]
    w = v.janela.GetSize()[0]
    lado = v._mover_na_tela(np.zeros(3), 60, 0), v._mover_na_tela(np.zeros(3), -60, 0), v._mover_na_tela(np.zeros(3), w - 20 - v.na_janela(np.zeros(3))[0, 0], 0)
    assert v.na_janela(lado[0])[0] - v.na_janela(np.zeros(3))[0] == pytest.approx([60, 0], abs=0.5)
    for ponto in lado:
        v.mostrar_cargas([cg.Carga("Viga", "Vz", 1, 1, cg.CORTANTES, modelo.p, modelo.faces, ponto, modelo.direcao, np.zeros(3))], lambda c: "Vz = -6,12 tf")
        v._arrumar_textos()
        x = v.na_janela(v._atores[f"cargas {cg.CORTANTES} t"].GetMapper().GetInput().GetPoint(0))[0, 0]
        largura = 7.2 * len(" Vz = -6,12 tf ")
        assert 0 <= x and x + largura <= w + 4
        assert ponto is not lado[1] or x + largura <= v.na_janela(np.zeros(3))[0, 0]
