"""MET.13e: cargas em 3D na ligação metálica. O oráculo do sentido é a própria carga da análise: as forças nos nós do corte da barra."""
from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import Qt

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


# --- MET.13f: a reação das barras presas -------------------------------------------------------------------------------
@pytest.mark.parametrize("tipo", (lt.EMENDA_TOPO, lt.TOPO))
def test_a_reacao_equilibra_as_cargas_dadas(tipo):
    """À mão: a força e o momento das reações, em volta da origem, são os das cargas dadas em `aplicacao`, com o sinal trocado."""
    p = lt.sugerir(tipo, VIGA, PILAR)
    p.casos = {"ELU 1": (4.0, 1.0, -6.0, 0.2, 6.0, -0.8)}
    g = lt.montar(p)
    g.flambagem = 0
    r = lm.calcular(g, rigidez=False)
    c = r.casos[0]

    def total(e: np.ndarray, x: lm.Extremo, ponto: np.ndarray) -> np.ndarray:
        F, M = np.asarray(x.eixos).T @ e[:3], np.asarray(x.eixos).T @ e[3:]
        return np.concatenate([F, M + np.cross(ponto, F)])
    x = next(x for x in g.extremos if not x.preso)
    dada = total(np.array(p.casos["ELU 1"]), x, np.asarray(x.aplicacao, float))
    presas = [q for q in g.extremos if q.preso]
    assert len(presas) == (2 if tipo == lt.TOPO else 1) and c.fator == 1.0
    for fator in (1.0, 0.35):
        nas_presas = [lm.reacao(g, r.nos, r.quads, r.peca_do_elemento, q, c.na_carga(fator).reacoes) for q in presas]
        assert sum(total(e, q, q.origem) for e, q in zip(nas_presas, presas)) == pytest.approx(-fator * dada, abs=0.01)
    if tipo == lt.EMENDA_TOPO:                              # uma só: em cada seção, o esforço de um lado é o do outro (N de tração dos dois lados)
        assert nas_presas[0][0] == pytest.approx(0.35 * 4.0, abs=0.01)
    lista = cg.cargas(g, r.nos, "ELU 1", 1.0, reacoes=[(q, lm.reacao(g, r.nos, r.quads, r.peca_do_elemento, q, c.reacoes)) for q in presas])
    desenhadas = [d for d in lista if d.tipo == cg.REACAO]
    assert desenhadas and all(d.barra == presas[0].barra and any(np.allclose(d.corte, q.origem) for q in presas) for d in desenhadas)
    assert min(abs(d.valor) for d in desenhadas if d.esforco[0] == "M") > cg.DESPREZIVEL * max(abs(d.valor) for d in lista if d.esforco[0] == "M")


# --- MET.13f: mudar a carga no 3D ----------------------------------------------------------------------------------------
def _no_meio(calc, esforco: str, barra: str = "") -> tuple[float, float]:
    """Um pixel no meio da seta ou do arco."""
    c = next(c for c in calc.vista.cargas if c.esforco == esforco and c.tipo != cg.REACAO and c.barra.startswith(barra))
    centros = c.p.reshape(-1, cg.LADOS, 3).mean(axis=1)
    return tuple(calc.vista.na_janela(centros[1:-2].mean(axis=0) if esforco[0] != "M" else centros[len(centros) // 3])[0])


def _clicar(calc, x: float, y: float) -> None:
    calc.vista.mover(x, y)
    calc.vista.apertar("e", x, y)
    calc.vista.soltar(x, y)


def _digitar(qtbot, calc, texto: str, tecla=Qt.Key.Key_Return) -> None:
    linha = calc.editor_de_cargas.campo.linha
    linha.setText(texto)
    qtbot.keyClick(linha, tecla)


def test_clicar_na_seta_e_digitar_muda_a_tabela_e_o_3d(calc, qtbot):
    calc.vista.imagem()
    campo = calc.editor_de_cargas.campo
    _clicar(calc, *_no_meio(calc, "Vz"))
    assert not campo.isHidden() and (campo.nome.text(), campo.linha.text(), campo.unidade.text()) == ("Vz", "-6,12", "tf")
    assert calc.vista.sob.esforco == "Vz"
    _digitar(qtbot, calc, "-8,5")
    assert campo.isHidden() and calc.casos.item(0, 3).text() == "-8,5" and "Vz = -8,50 tf" in _rotulos(calc)
    assert not calc.casos_de_exemplo
    _clicar(calc, *_no_meio(calc, "My"))                    # o campo tem o valor na ligação, e não o do corte
    assert campo.linha.text() == "6,12" and campo.unidade.text() == "tf·m"
    _digitar(qtbot, calc, "9", Qt.Key.Key_Escape)
    assert campo.isHidden() and calc.casos.item(0, 5).text() == "6,12"


def test_clicar_no_valor_tambem_abre_e_longe_escolhe_a_peca(calc):
    v = calc.vista
    v.imagem()
    nome = f"cargas {cg.CORTANTES} t"
    x, y = v.na_janela(v._atores[nome].GetMapper().GetInput().GetPoint(0))[0]
    assert v.carga_em(x + 20, y + 5).esforco == "Vz" and v.carga_em(5, 5) is None
    pecas = []
    v.pecaClicada.connect(lambda *p: pecas.append(p))
    _clicar(calc, 5, 5)
    assert pecas == [("", "")] and calc.editor_de_cargas.campo.isHidden()


def test_tab_passa_ao_esforco_sem_seta_e_o_que_nao_e_numero_fica_aberto(calc, qtbot):
    calc.vista.imagem()
    campo = calc.editor_de_cargas.campo
    _clicar(calc, *_no_meio(calc, "Vz"))
    campo.linha.focusNextPrevChild(True)
    assert calc.vista.sob is None                            # o destaque segue o esforço do campo, e o torsor não tem seta
    assert campo.nome.text() == "Mx" and campo.linha.text() in ("0", "0,00") and calc.casos.item(0, 3).text() == "-6,12"
    _digitar(qtbot, calc, "1,2x")
    assert not campo.isHidden() and campo.errado and "não é um número" in calc.erro.text() and calc.casos.item(0, 4).text() != "1,2x"
    _digitar(qtbot, calc, "1,2")
    assert campo.isHidden() and "Mx = 1,20 tf·m" in _rotulos(calc) and not calc.erro.text()
    _clicar(calc, *_no_meio(calc, "Mx"))
    _digitar(qtbot, calc, "")                               # vazio é zero: a seta some
    assert calc.casos.item(0, 4).text() == "0" and not any(t.startswith("Mx") for t in _rotulos(calc))


def test_muda_o_caso_a_vista_e_a_viga_do_outro_lado_sem_trocar_os_campos(calc, qtbot):
    calc.dois_lados.setChecked(True)
    calc.acrescentar_caso()
    calc.casos.item(1, 3).setText("-5")
    calc._casos_la[1] = (0.0, 0.0, -9.80665, 0.0, 0.0, 0.0)
    calc.casos.setCurrentCell(1, 1)
    calc.atualizar_previa()
    calc.vista.enquadrar()
    calc.vista.imagem()
    outra = next(c.barra for c in calc.vista.cargas if c.barra.endswith(lt.OUTRO))
    _clicar(calc, *_no_meio(calc, "Vz", outra))
    assert calc.editor_de_cargas.campo.linha.text() == "-1,00" and calc.editor_de_cargas.campo.nome.text() == f"Vz {outra}"
    _digitar(qtbot, calc, "-3")
    assert calc._casos_la[1][2] == pytest.approx(-3 * 9.80665) and calc.casos.item(1, 3).text() == "-5" and not calc._no_outro
    assert calc.casos.currentRow() == 1 and {round(c.valor / 9.80665, 2) for c in calc.vista.cargas if c.esforco == "Vz"} == {-3.0, -5.0}


def test_na_trelica_cada_seta_muda_a_coluna_da_barra(calc, qtbot):
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.TRELICA))
    calc.atualizar_previa()
    calc.vista.enquadrar()
    calc.vista.imagem()
    _clicar(calc, *_no_meio(calc, "N", "D2"))
    campo = calc.editor_de_cargas.campo
    assert campo.nome.text() == "N D2"
    campo.linha.setText("-7")
    campo.linha.focusNextPrevChild(True)
    assert campo.nome.text() == "N D1" and calc.casos.item(0, 2).text() == "-7" and _rotulos(calc) == ["N D1 = 6,12 tf", "N D2 = -7,00 tf"]


def test_no_canto_da_trelica_a_seta_da_barra_nao_muda_o_banzo(calc, qtbot):
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.CANTO))
    calc.atualizar_previa()
    calc.vista.enquadrar()
    calc.vista.imagem()
    antes = [calc.casos.item(0, j).text() for j in range(1, 7)]
    c = next(c for c in calc.vista.cargas if c.barra == "D1")
    calc.editor_de_cargas.abrir(c, *_no_meio(calc, "N", "D1"))
    assert calc.editor_de_cargas.campo.nome.text() == "N D1"
    _digitar(qtbot, calc, "7")
    assert calc.casos.item(0, 7).text() == "7" and [calc.casos.item(0, j).text() for j in range(1, 7)] == antes


def test_depois_de_calcular_aparecem_as_reacoes_e_mudar_a_carga_pede_novo_calculo(calc, qtbot):
    assert calc.ver_reacoes.isHidden()
    calc.atualizar_previa()
    r = calc.ligacao()
    r.flambagem = 0
    calc._mostrar(lm.calcular(r, rigidez=False))
    calc.modos.setCurrentIndex(cj.VERIFICACAO)
    calc.redesenhar()
    reacoes = [c for c in calc.vista.cargas if c.tipo == cg.REACAO]
    assert reacoes and not calc.ver_reacoes.isHidden() and "Reação nas barras presas" in calc.vista._titulo_cargas.GetInput()
    calc.vista.ren.GetActiveCamera().Zoom(3)
    assert not calc.vista.cabem()
    calc.vista.caber()                                       # nenhuma fica fora da vista
    q = calc.vista.na_janela(np.concatenate([c.p for c in calc.vista.cargas]))
    assert (q >= 0).all() and (q <= calc.vista.janela.GetSize()).all()
    calc.ver_cargas.click()
    assert {c.tipo for c in calc.vista.cargas} == {cg.REACAO}
    calc.ver_cargas.click()
    calc.ver_reacoes.click()
    assert cg.REACAO not in {c.tipo for c in calc.vista.cargas} and calc.vista.cargas
    calc.ver_reacoes.click()
    calc.vista.imagem()
    centro = reacoes[0].p.reshape(-1, cg.LADOS, 3).mean(axis=1)[1:-2].mean(axis=0)
    achada = calc.vista.carga_em(*calc.vista.na_janela(centro)[0])
    assert achada is None or achada.tipo != cg.REACAO        # a reação não se digita
    _clicar(calc, *_no_meio(calc, "Vz"))
    _digitar(qtbot, calc, calc.editor_de_cargas.campo.linha.text())
    assert calc.resultado is not None                        # o mesmo valor não joga o cálculo fora
    _clicar(calc, *_no_meio(calc, "Vz"))
    _digitar(qtbot, calc, "-4")
    assert calc.resultado is None and "Vz = -4,00 tf" in _rotulos(calc) and calc.ver_reacoes.isHidden()


def test_esc_no_campo_nao_fecha_a_calculadora(calc, qtbot, monkeypatch):
    """O filtro da janela principal pergunta se quer sair quando há verificação em curso; com o campo aberto, o Esc é dele."""
    from PySide6.QtWidgets import QApplication

    from estructo_ui import teclas_globais as tg
    linha = calc.editor_de_cargas.campo.linha
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: linha))
    monkeypatch.setattr(tg, "pode_sair", lambda _j: pytest.fail("perguntou"))
    calc.em_verificacao = True
    calc.show()
    calc.vista.imagem()
    _clicar(calc, *_no_meio(calc, "Vz"))
    filtro = tg.FiltroEsc(None)
    QApplication.instance().installEventFilter(filtro)
    try:
        qtbot.keyClick(linha, Qt.Key.Key_Escape)
    finally:
        QApplication.instance().removeEventFilter(filtro)
    assert calc.isVisible() and calc.editor_de_cargas.campo.isHidden()


def test_seta_de_barra_que_ja_saiu_da_entrada_nao_muda_outra(calc, qtbot):
    calc.dois_lados.setChecked(True)
    calc.atualizar_previa()
    calc.vista.enquadrar()
    calc.vista.imagem()
    antiga = next(c for c in calc.vista.cargas if c.barra.endswith(lt.OUTRO))
    campo = calc.editor_de_cargas.campo
    calc.dois_lados.setChecked(False)                        # a prévia ainda espera
    calc.vista.cargaClicada.emit(antiga, 300.0, 300.0)
    assert campo.isHidden() and len({c.barra for c in calc.vista.cargas}) == 1
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.TRELICA))
    calc.atualizar_previa()
    d1 = next(c for c in calc.vista.cargas if c.barra == "D1")
    calc.barras.item(0, 0).setText("M1")
    calc.barras.item(1, 2).setText("abc")                    # e agora ela não se refaz
    for _ in range(2):
        calc.vista.cargaClicada.emit(d1, 300.0, 300.0)
        assert campo.isHidden() and "ângulo" in calc.erro.text()
    calc.barras.item(1, 2).setText("-45")
    calc.vista.cargaClicada.emit(d1, 300.0, 300.0)
    assert campo.isHidden() and {c.barra for c in calc.vista.cargas} == {"M1", "D2"}


def test_destaque_fica_na_carga_do_campo_e_o_valor_sem_arrumar_nao_se_clica(calc, qtbot):
    calc.vista.imagem()
    _clicar(calc, *_no_meio(calc, "Vz"))
    calc.vista.mover(5, 5)
    assert calc.vista.sob.esforco == "Vz"
    _digitar(qtbot, calc, "", Qt.Key.Key_Escape)
    calc.vista.mover(5, 5)
    assert calc.vista.sob is None
    calc.vista.mostrar_cargas(calc.vista.cargas[:1])         # antes do desenho seguinte, os lugares dos textos são os de antes
    assert all(not calc.vista._ficaram[f"cargas {c.tipo} t"] for c in calc.vista.cargas)
    calc.vista.carga_em(5, 5)
