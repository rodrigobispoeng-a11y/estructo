"""MET.13: janela da calculadora de ligação metálica. O cálculo é o do núcleo (oráculos em test_ligacao_mef.py e test_aco_ligacoes.py);
aqui se confere a ligação com a tela: botão, unidades, árvore, vista 3D, tabelas e memorial."""
from __future__ import annotations

import numpy as np
import pytest
import shapely

from estructo.aco import ligacao_mef as lm
from estructo.aco import ligacao_tipos as lt
from estructo.aco import secoes as se
from estructo_ui.janelas import calculadora_ligacao_metalica as cj
from estructo_ui.janelas import concordancia_3d as c3
from estructo_ui.janelas import vista_ligacao as vl

ACO = lm.Aco("aço", 345.0, 450.0)
VIGA, PILAR = lt.Barra("Viga", se.secao("W 310 × 38,7"), ACO), lt.Barra("Pilar", se.secao("W 250 × 73,0"), ACO)


@pytest.fixture
def calc(qtbot):
    from estructo_ui.janelas.calculadora_ligacao_metalica import (
        CalculadoraLigacaoMetalica,
    )
    c = CalculadoraLigacaoMetalica(calcular_ao_abrir=False)
    qtbot.addWidget(c)
    return c


def _tipo(calc, tipo: str) -> None:
    calc.tipo.setCurrentIndex(calc.tipo.findData(tipo))


def test_botao_abre_na_modelagem_sem_calcular(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.registro.executar("calculadora.ligacao_metalica")
    c = j._calculadora_ligacao_metalica
    qtbot.addWidget(c)
    assert c.resultado is None and c.modos.currentIndex() == 0


@pytest.mark.parametrize("tipo", list(lt.TIPOS))
def test_medidas_sugeridas_cabem_e_a_arvore_segue_o_tipo(calc, tipo):
    _tipo(calc, tipo)
    assert calc.atualizar_previa(), calc.erro.text()
    assert (cj.PILAR in calc._itens) == (tipo not in (lt.EMENDA_TOPO, lt.EMENDA_TALAS, lt.CUMEEIRA))
    assert (cj.PARAFUSOS in calc._itens) == (tipo not in (lt.SOLDADA, lt.BASE))
    assert (cj.CHUMBADORES in calc._itens) == (cj.BLOCO in calc._itens) == (tipo == lt.BASE)
    assert (cj.SOLDAS in calc._itens) == (tipo not in (lt.EMENDA_TALAS, lt.CANTONEIRAS))


def test_esforcos_chegam_ao_calculo_em_kn(calc):
    calc.casos.item(0, 3).setText("-7,5")
    calc.casos.item(0, 5).setText("4")
    n, _, vz, _, my, _ = calc.dados().casos["ELU 1"]
    assert (n, vz, my) == pytest.approx((0.0, -7.5 * 9.80665, 4 * 9.80665)) and calc.u_f == "tf"


def test_esforco_que_nao_e_numero_e_medida_que_nao_cabe_dizem_o_motivo(calc):
    calc.casos.item(0, 3).setText("abc")
    assert not calc.calcular() and "abc" in calc.erro.text() and calc.estado.estado == "falha"
    calc.casos.item(0, 3).setText("-5")
    calc.gabarito.setValue(400)
    assert not calc.atualizar_previa() and calc.erro.text() and not calc.erro.isHidden()


def test_calculo_preenche_as_tabelas_e_o_clique_na_peca_acha_a_linha(calc, tmp_path):
    _tipo(calc, lt.CHAPA_SIMPLES)
    calc.elemento.setValue(calc.elemento.maximum())
    assert calc.calcular(), calc.erro.text()
    r = calc.resultado
    assert calc.modos.currentIndex() == 1 and calc.parafusos.rowCount() == len(r.ligacao.parafusos)
    assert calc.soldas.rowCount() == len(r.ligacao.soldas)
    calc.escolher(vl.PARAFUSOS, "P2")
    linha = calc.parafusos.currentRow()
    assert calc.abas.currentWidget() is calc.parafusos and calc.parafusos.item(linha, 0).text() == "P2"
    pdf = tmp_path / "ligacao.pdf"
    calc.exportador.exportar_pdf(str(pdf))
    assert pdf.read_bytes()[:4] == b"%PDF" and pdf.stat().st_size > 50_000                 # com a figura 3D
    calc.casos.item(0, 3).setText("-1")                                                     # entrada nova: o resultado não vale mais
    assert calc.estado.estado == "desatualizado"
    calc.atualizar_previa()
    assert calc.resultado is None and calc.parafusos.rowCount() == 0


def test_calculo_que_falha_tira_o_resultado_antigo_do_3d(calc):
    _tipo(calc, lt.CHAPA_SIMPLES)
    calc.elemento.setValue(calc.elemento.maximum())
    assert calc.calcular()
    calc.ver(cj.VON_MISES)
    assert not calc.barra_resultados.isHidden()
    calc.casos.item(0, 3).setText("abc")
    assert not calc.calcular()
    assert calc.resultado is None and calc.barra_resultados.isHidden() and calc.soldas.rowCount() == 0


def test_dois_casos_carga_que_nao_cabe_e_aviso_da_parcela(calc):
    _tipo(calc, lt.CHAPA_SIMPLES)
    calc.elemento.setValue(calc.elemento.maximum())
    calc.acrescentar_caso()
    calc.casos.item(1, 3).setText("-200")
    assert calc.calcular()
    r = calc.resultado
    assert [c.fator for c in r.casos][0] == 1 and r.casos[1].fator < 1 and not r.ok and calc.caso.count() == 2
    assert "não atende" in calc.estado.texto.text() and "dessa parcela" in calc.nota.text() and calc.resumo.item(0, 3).text() == "✕"


def test_hipotese_das_soldas_aparece_na_verificacao_e_no_memorial(calc):
    _tipo(calc, lt.SOLDADA)
    calc.elemento.setValue(calc.elemento.maximum())
    assert calc.calcular()
    calc.abas.setCurrentWidget(calc.soldas)
    assert "D-3053" in calc.nota.text() and not calc.nota.isHidden()
    assert calc._lados_do_memorial()[1].isAncestorOf(calc.nota)


def test_cantoneiras_levam_as_colunas_da_viga_e_do_pilar(calc):
    _tipo(calc, lt.CANTONEIRAS)
    calc.colunas.setText("50")
    calc.gabarito.setValue(120)
    p = calc.dados()
    assert {x for x, _ in p.furos.posicoes} == {50} and {y for y, _ in p.furos_mesa.posicoes} == {-60, 60}
    rotulo = lambda w: calc.secoes[cj.PARAFUSOS].layout_conteudo.itemAt(0).layout().labelForField(w).text()  # noqa: E731
    assert rotulo(calc.gabarito) == "Entre colunas no pilar"
    _tipo(calc, lt.TOPO)
    assert rotulo(calc.gabarito) == "Entre colunas"


def test_aperto_por_atrito_e_rasgamento_chegam_as_tabelas(calc):
    _tipo(calc, lt.CHAPA_SIMPLES)
    calc.elemento.setValue(calc.elemento.maximum())
    calc.aperto.setCurrentIndex(1)
    assert calc.dados().furos.atrito == 0.30 and calc.calcular()
    assert any(v.conferencia.titulo == "Deslizamento em serviço" for v in calc.resultado.verificacoes)
    resumo = [calc.resumo.item(i, 0).text() for i in range(calc.resumo.rowCount())]
    assert "Rasgamento das chapas" in resumo
    linha = next(i for i in range(calc.chapas.rowCount()) if calc.chapas.item(i, 0).text() == "Chapa simples")
    assert calc.chapas.item(linha, 5).text().endswith("%")
    calc._lados_do_memorial()
    assert "sem o momento" in calc.nota.text() and "70 %" in calc.nota.text()                    # hipóteses da D-3054, também no memorial
    calc._contas_que_governam()
    assert any("Rasgamento em bloco" in calc.conta.item(i, 0).text() for i in range(calc.conta.rowCount()))
    calc.classe.setCurrentText("8.8")
    assert not calc.calcular() and "protensão" in calc.erro.text()


def test_placa_de_base_vai_da_tela_as_tabelas_e_ao_3d(calc):
    _tipo(calc, lt.BASE)
    calc.elemento.setValue(calc.elemento.maximum())
    p = calc.dados()
    assert len(p.furos.posicoes) == 4 and p.casos["ELU 1"][0] == pytest.approx(-300, rel=0.01)
    calc.fck.setValue(30)
    calc.chumbador_y.setText("-80; 80")
    p = calc.dados()
    assert p.fck == 30 and {y for _, y in p.furos.posicoes} == {-80, 80}
    assert calc.calcular(), calc.erro.text()
    assert calc.chumbadores.rowCount() == 4 and calc.concreto.rowCount() >= 2
    resumo = [calc.resumo.item(i, 0).text() for i in range(calc.resumo.rowCount())]
    assert "Chumbadores" in resumo and "Concreto e cortante" in resumo and "Parafusos" not in resumo
    assert "D-3056" in calc.nota.text() and "NBR 6118" in calc.nota.text()                       # o que não se confere, também no memorial
    assert not calc.botoes_vista[cj.PRESSAO].isHidden() and calc.ver_forcas.text() == "Forças nos chumbadores"
    calc.ver(cj.PRESSAO)
    grupos = {c.grupo for c in calc.vista.lista}
    assert vl.PERFIS not in grupos and {vl.CONCRETO, vl.CHUMBADORES} <= grupos
    _tipo(calc, lt.TOPO)
    assert calc.botoes_vista[cj.PRESSAO].isHidden() and calc.qual != cj.PRESSAO and len(calc.dados().furos.posicoes) > 4


def test_campos_da_placa_de_cisalhamento_so_aparecem_com_ela(calc):
    _tipo(calc, lt.BASE)
    assert calc.chave_altura.isHidden()
    calc.cortante.setCurrentIndex(calc.cortante.findData(cj.bp.CHAVE))
    assert not calc.chave_altura.isHidden() and calc.atualizar_previa(), calc.erro.text()
    assert vl.CHAVE in {c.grupo for c in calc.vista.lista}
    calc.embutimento.setValue(calc.embutimento.minimum())
    calc.atualizar_previa()
    calc.placa_x.setValue(calc.placa_x.minimum())
    assert not calc.atualizar_previa() and calc.erro.text()


def test_trelica_tem_uma_forca_por_barra(calc):
    _tipo(calc, lt.TRELICA)
    assert calc.casos.columnCount() == 3 and cj.VIGA not in calc._itens and cj.BARRAS in calc._itens
    calc.acrescentar_barra()
    assert calc.casos.columnCount() == 4 and calc.casos.horizontalHeaderItem(3).text().startswith("N D3")
    calc.barras.item(2, 0).setText("Montante")
    calc.barras.item(2, 2).setText("0,5")
    calc.casos.item(0, 3).setText("-2")
    p = calc.dados()
    assert calc.casos.horizontalHeaderItem(3).text().startswith("N Montante")
    assert [d.angulo for d in p.diagonais] == [45, -45, 0.5] and p.casos["ELU 1"][2] == pytest.approx(-2 * 9.80665)
    calc.barras.setCurrentCell(0, 0)
    calc.tirar_barra()
    assert [d.barra.nome for d in calc.dados().diagonais] == ["D2", "Montante"] and calc.dados().casos["ELU 1"][1] == pytest.approx(-2 * 9.80665)
    calc.barras.item(0, 3).setText("dois")
    assert not calc.atualizar_previa() and "número inteiro" in calc.erro.text()
    _tipo(calc, lt.TOPO)
    assert calc.casos.columnCount() == 7 and calc.dados().casos["ELU 1"][4] == pytest.approx(60, rel=0.01)


def test_trelica_calcula_e_o_clique_acha_a_barra(calc):
    _tipo(calc, lt.TRELICA)
    calc.elemento.setValue(calc.elemento.maximum())
    diametro = calc.diametro.currentData()
    calc.barras.cellWidget(0, 1).setCurrentText('L 2" × 1/4"')
    assert calc.diametro.currentData() < diametro                                                 # perfil menor, parafuso menor
    assert calc.atualizar_previa(), calc.erro.text()
    calc.escolher(vl.PERFIS, "D1 aba livre, esq.")
    assert calc.item == cj.BARRAS
    assert calc.calcular(), calc.erro.text()
    assert {calc.parafusos.item(i, 0).text() for i in range(4)} == {"D1-1", "D1-2", "D2-1", "D2-2"} and "D-3057" in calc.nota.text()


def test_banzo_parafusado_troca_os_perfis_e_os_campos(calc):
    _tipo(calc, lt.TRELICA)
    calc.elemento.setValue(calc.elemento.maximum())
    calc.pilar.setCurrentText("W 200 × 46,1")
    calc.banzo.setCurrentIndex(calc.banzo.findData("L"))
    p, visivel = calc.dados(), lambda s, w: calc.secoes[s].layout_conteudo.itemAt(0).layout().isRowVisible(w)
    assert (p.pilar.nome, p.pilar.secao.forma, p.gabarito_banzo, p.n_banzo) == ("Banzo", "L", 40.0, 3) and calc.pilar.findText("W 250 × 73,0") < 0
    assert cj.SOLDAS not in calc._itens and not visivel(cj.CHAPA, calc.altura_chapa) and visivel(cj.PARAFUSOS, calc.n_banzo)
    assert calc.atualizar_previa(), calc.erro.text()
    calc.escolher(vl.PERFIS, "Banzo aba livre, esq.")
    assert calc.item == cj.PILAR
    calc.casos.item(0, 1).setText("3")
    assert calc.calcular(), calc.erro.text()
    assert "Força mínima: D1 com 3,00 tf abaixo dos 4,59 tf (45 kN)" in calc.nota.text() and "D2 com" not in calc.nota.text() and "D-3233" in calc.nota.text()
    assert not calc.abas.isTabVisible(calc.abas.indexOf(calc.soldas))
    calc.banzo.setCurrentIndex(calc.banzo.findData("U"))
    assert calc.dados().pilar.secao.forma == "U" and calc.atualizar_previa(), calc.erro.text()
    _tipo(calc, lt.TOPO)
    assert calc.pilar.currentText() == "W 200 × 46,1" and calc.dados().pilar.nome == "Pilar" and calc.atualizar_previa(), calc.erro.text()
    assert calc.abas.isTabVisible(calc.abas.indexOf(calc.soldas)) and not visivel(cj.PARAFUSOS, calc.n_banzo) and not visivel(cj.PILAR, calc.banzo)


def test_furos_repetidos_dizem_a_causa(calc):
    calc.alturas.setText("30; 30")
    assert not calc.atualizar_previa() and "furos" in calc.erro.text()


def test_corpos_tem_todas_as_pecas_na_largura_e_na_espessura():
    p = lt.sugerir(lt.SOLDADA, VIGA, PILAR)
    p.casos = {"A": (0, 0, -60, 0, 0, 0)}
    g = lt.montar(p)
    _, _, malha, peca = lm.malhar(g)
    chapas = [c for c in vl.corpos(g, malha.nos, malha.quads, peca) if c.grupo in (vl.PERFIS, vl.CHAPAS)]
    assert {c.nome for c in chapas} == {q.nome for q in g.pecas}
    mesa = next(c for c in chapas if c.nome == "Viga mesa superior")
    lados = np.ptp(mesa.p, axis=0)
    assert lados[1:] == pytest.approx((VIGA.secao.b, VIGA.secao.tf), rel=1e-6)


def test_cores_do_uso_nas_faixas():
    assert len({vl.cor_do_uso(v) for v in (0.3, 0.8, 0.97, 1.2)}) == 4
    assert vl.cor_do_uso(0.59) == vl.cor_do_uso(0.0) and vl.cor_do_uso(0.61) == vl.cor_do_uso(0.94)


def test_chumbadores_em_j_parabolt_e_quimico(calc):
    anc = cj.anc
    _tipo(calc, lt.BASE)
    calc.elemento.setValue(calc.elemento.maximum())
    assert calc.aco_chumbador.currentText() == "ASTM A36" and calc.fissurado.isHidden() and calc.dados().ancoragem is None
    trocar = lambda t: calc.tipo_chumbador.setCurrentIndex(calc.tipo_chumbador.findData(t))  # noqa: E731
    trocar(anc.QUIMICO)
    a = calc.dados().ancoragem
    assert a.aco.nome == "ASTM A193 B7" and a.tau == (4.5, 1.4) and not calc.tau_cr.isHidden() and calc.nrk_p.isHidden()
    calc.fendilhamento.setChecked(False)
    assert calc.calcular(), calc.erro.text()
    calc._lados_do_memorial()
    assert "D-3058" in calc.nota.text() and "resina" in calc.nota.text() and "0,3 mm" in calc.nota.text() and "D-3056" not in calc.nota.text()
    assert calc.concreto.item(0, 0).text() == "Ancoragem" and calc.chumbadores.rowCount() == 4
    pior = max((v.conferencia for v in calc._por_elemento[vl.CONCRETO, anc.ELEMENTO]), key=lambda c: c.aproveitamento)
    assert calc.concreto.item(0, 6).text().lower() == f"✕ {pior.titulo}".lower()                 # a falha que governa, não a primeira
    calc.escolher(vl.CONCRETO, anc.ELEMENTO)
    calc.fissurado.setChecked(False)
    assert calc.fendilhamento.isHidden()
    trocar(anc.PARABOLT)
    calc.d_chumbador.setCurrentIndex(calc.d_chumbador.findData(10.0))
    p = calc.dados()
    assert (p.embutimento, p.ancoragem.nrk_p) == (60, 18) and calc.tau_cr.isHidden() and calc.aco_chumbador.isHidden()
    calc.fissurado.setChecked(True)
    assert calc.dados().ancoragem.nrk_p == 9.5
    trocar(anc.GANCHO)
    assert calc.dados().ancoragem.gama_inst == 1 and calc.atualizar_previa(), calc.erro.text()
    j = next(c for c in calc.vista.lista if c.grupo == vl.CHUMBADORES)
    fundo = -(calc.argamassa.value() + calc.embutimento.value()) / 1000
    assert j.p[:, 2].min() == pytest.approx(fundo, abs=0.002)                               # o fundo do gancho está no embutimento
    trocar(anc.NBR8800)
    assert calc.dados().ancoragem is None and calc.d_chumbador.currentData() in cj.bp.TABELA_18 and calc.atualizar_previa()


def test_rigidez_e_flambagem_vao_as_abas_ao_3d_e_ao_memorial(calc):
    calc.enrijecedores.setValue(0)
    calc.vao.setValue(8)
    calc.elemento.setValue(50)
    assert calc.calcular()
    c = calc.resultado.casos[0]
    q = c.rigidez[0]
    assert q.vao == 8 and calc.rigidez.item(0, 7).text() == q.classe == "Semirrígida" and calc.rigidez.item(0, 0).text() == "Viga, alma"
    assert calc.diagrama.rigidez is q and calc.diagrama.pontos()[-1][1] == pytest.approx(cj.un.de_interna(60, "momento", calc.u_m), abs=0.005)      # a tela arredonda a 0,01
    calc.abas.setCurrentWidget(calc.pagina_rigidez)
    assert "D-3230" in calc.nota.text() and "D-3053" not in calc.nota.text() and calc.conta.isHidden()
    assert calc.diagrama.grab().width() > 0
    resumo = {calc.resumo.item(i, 0).text(): calc.resumo.item(i, 1).text() for i in range(calc.resumo.rowCount())}
    assert resumo["Rigidez da ligação (viga, alma)"] == "Semirrígida" and resumo["Flambagem das chapas"].startswith(cj.un.formatar_numero(c.flambagem[0].fator, 1))
    calc.flambagem.selectRow(2)
    assert calc.qual == cj.FLAMBAGEM and calc.modo.currentIndex() == 2 and not calc.modo.isHidden() and not calc.deformada.isEnabled()
    calc.ver(cj.USO)
    assert calc.modo.isHidden() and calc.deformada.isEnabled()
    calc._lados_do_memorial()
    assert "D-3230" in calc.nota.text() and "D-3053" in calc.nota.text() and not calc.conta.isHidden()


def test_chapa_que_flamba_cedo_reprova_na_tela(calc, monkeypatch):
    calc.elemento.setValue(50)
    monkeypatch.setattr(lm, "FATOR_MINIMO", 1e4)
    assert calc.calcular() and not calc.resultado.ok
    linha = next(i for i in range(calc.resumo.rowCount()) if calc.resumo.item(i, 0).text() == "Flambagem das chapas")
    assert calc.resumo.item(linha, 3).text() == "✕" and "flamba" in calc.flambagem.item(0, 4).text()


def test_rigidez_nao_medida_e_flambagem_sem_fator_nao_passam_por_aprovadas(calc, monkeypatch):
    from estructo.mef import flambagem as fb
    _tipo(calc, lt.CHAPA_SIMPLES)
    calc.casos.item(0, 5).setText(cj.un.formatar_numero(cj.un.de_interna(2, "momento", calc.u_m), 2))
    calc.elemento.setValue(50)
    monkeypatch.setattr(fb, "fatores", lambda *a: [])
    monkeypatch.setattr(lm.rl, "GIRO_CONTRARIO", -1e6)                      # faz o giro passar por contrário
    assert calc.calcular()
    assert [calc.rigidez.item(0, j).text() for j in (3, 4, 7)] == ["—", "—", "Não medida"] and calc.diagrama.rigidez is None
    linhas = {calc.resumo.item(i, 0).text(): calc.resumo.item(i, 3).text() for i in range(calc.resumo.rowCount())}
    assert linhas["Flambagem das chapas"] == "não calculada" and "Flambagem não calculada em ELU 1" in calc.nota.text()
    assert "só com momento" in calc.nota.text()


def test_fator_entre_3_e_15_avisa(calc, monkeypatch):
    calc.elemento.setValue(50)
    monkeypatch.setattr(lm, "FATOR_FOLGADO", 1e4)
    assert calc.calcular()
    assert "com aviso" in calc.flambagem.item(0, 4).text() and "D-3231" in calc.nota.text()


def test_animacao_vai_de_zero_a_carga_que_a_ligacao_leva(calc, tmp_path):
    from PIL import Image
    calc.elemento.setValue(50)
    calc.animar_bt.setChecked(True)
    assert not calc.animar_bt.isChecked()                                   # sem resultado não há o que animar
    assert calc.calcular()
    c = calc.resultado.casos[0]
    calc.animar_bt.setChecked(True)
    assert calc._relogio.isActive() and calc.qual == cj.VON_MISES and calc.deformada.currentData() == cj.AMPLIADA
    calc._no_instante(0.0)
    parado = np.concatenate([x.p for x in calc.vista.lista])
    calc._no_instante(cj.SUBIDA / 2)
    meio = np.concatenate([x.p for x in calc.vista.lista])
    assert calc.carga.value() == 500 and calc.texto_carga.text() == "Carga: 50 %"
    calc._no_instante(cj.SUBIDA + cj.PARADA / 2)
    fim = np.concatenate([x.p for x in calc.vista.lista])
    assert calc.carga.value() == 1000 and 0 < np.abs(meio - parado).max() < np.abs(fim - parado).max()
    calc.modos.setCurrentIndex(0)
    assert not calc._relogio.isActive() and not calc.animar_bt.isChecked()
    calc.modos.setCurrentIndex(1)
    assert np.abs(c.na_carga(0.5).u).max() < np.abs(c.u).max()
    im = Image.open(calc.salvar_animacao(str(tmp_path / "a")))
    assert im.n_frames > 20 and im.width == cj.LARGURA_GIF and calc.carga.value() == 1000
    calc.ver(cj.FLAMBAGEM)
    calc._no_instante(cj.OSCILACAO / 4)
    cima = np.concatenate([x.p for x in calc.vista.lista])
    calc._no_instante(3 * cj.OSCILACAO / 4)
    baixo = np.concatenate([x.p for x in calc.vista.lista])
    assert (cima + baixo) / 2 == pytest.approx(parado, abs=2e-3) and np.abs(cima - baixo).max() > 0.02


def test_trelica_nao_tem_vao_nem_rigidez(calc):
    _tipo(calc, lt.TRELICA)
    assert not calc.abas.isTabVisible(calc.abas.indexOf(calc.pagina_rigidez)) and calc.vao.isHidden()


# --- MET.29c: ajustar até passar ------------------------------------------------------------------------------------------
def _preparar(calc, tipo, caso, **campos):
    calc.tipo.setCurrentIndex(calc.tipo.findData(tipo))
    calc.escrever_casos({"ELU 1": caso})
    calc.elemento.setValue(80.0)
    for nome, v in campos.items():
        getattr(calc, nome).setValue(v)
    assert calc.atualizar_previa()


def test_ajustar_ate_passar_escreve_o_detalhe_e_mostra_o_que_mudou(calc):
    _preparar(calc, lt.SOLDADA, (0.0, 0.0, -60.0, 0.0, 150.0, 0.0))
    antes, feitos = calc.dados(), []
    calc.calculada.connect(feitos.append)
    calc.ajustar_bt.click()
    assert calc.resultado is not None and calc.resultado.ok and feitos == [calc.resultado] and not calc._espera.isActive()
    assert calc.dados().solda_mesa > antes.solda_mesa and calc.dados().solda_alma == antes.solda_alma
    # o resultado é o do que está nos campos
    assert {s.garganta for s in calc.ligacao().soldas} == {s.garganta for s in calc.resultado.ligacao.soldas}
    i = calc.abas.indexOf(calc.mudancas)
    assert calc.abas.isTabVisible(i) and calc.abas.currentIndex() == i
    assert [calc.mudancas.item(0, k).text() for k in range(2)] == ["Perna da solda das mesas", "7 mm"]
    # editar outra vez tira o resultado e a aba dele
    calc.t_chapa.setValue(calc.t_chapa.value() + 3)
    calc.atualizar_previa()
    assert calc.resultado is None and not calc.abas.isTabVisible(i)


@pytest.mark.parametrize("tipo", ["nbr8800", "gancho", "parabolt", "quimico"])
def test_os_campos_guardam_o_chumbador_ajustado(calc, tipo):
    """Diâmetro, embutimento, placa, bloco e cortante voltam dos campos iguais aos do ajuste."""
    from dataclasses import replace

    from estructo.aco import ancoragem as anc
    from estructo.aco import base_pilar as bp
    from estructo.aco import ligacao_guardada as gd
    from estructo.aplicacoes import ajustar_ligacao as aj
    calc.tipo.setCurrentIndex(calc.tipo.findData(lt.BASE))
    calc.tipo_chumbador.setCurrentIndex(calc.tipo_chumbador.findData(tipo))
    a = aj._Ajustador(calc.dados())
    assert a._chumbador("teste")
    p = replace(a.p, cortante=bp.ARRUELAS)
    if tipo == anc.PARABOLT:                                  # mais fundo que o do catálogo
        p = replace(p, embutimento=p.embutimento + 20, ancoragem=replace(p.ancoragem, hef=p.embutimento + 20))
    calc._escrever_ajuste(p)
    assert gd.guardar(calc.dados()) == gd.guardar(p)


def test_ajuste_sem_solucao_nao_mexe_no_detalhe(calc, monkeypatch):
    from estructo.aplicacoes import ajustar_ligacao as aj
    _preparar(calc, lt.SOLDADA, (0.0, 0.0, -60.0, 0.0, 60.0, 0.0))
    antes = calc.dados()
    monkeypatch.setattr(aj, "ajustar", lambda p, *a: aj.Ajuste(p, None, False, [], "a alma da viga não resiste"))
    assert not calc.ajustar() and calc.dados() == antes
    assert "A alma da viga não resiste." in calc.erro.text() and not calc.erro.isHidden() and ".." not in calc.erro.text()


def test_detalhe_em_dxf_so_do_resultado_em_dia(calc, tmp_path, monkeypatch):
    """MET.13b: sem Calcular, ou com uma entrada mudada depois, o botão recusa; com o resultado, grava a ligação calculada."""
    import ezdxf
    recados = []
    monkeypatch.setattr(calc.exportador, "_aviso", recados.append)
    assert not calc.exportador.botao_dxf.isHidden()
    assert calc.exportador.exportar_dxf(str(tmp_path / "a.dxf")) is None and len(recados) == 1
    _tipo(calc, lt.CHAPA_SIMPLES)
    calc.nome.setText("LM-07")
    assert calc.calcular(), calc.erro.text()
    (arquivo,) = calc.exportador.exportar_dxf(str(tmp_path / "a.dxf"))
    escrito = [e.dxf.text for e in ezdxf.readfile(arquivo).modelspace().query("TEXT")]
    assert "LM-07" in escrito and any("W 310x38,7" in t for t in escrito) and any(t.startswith("Chapa simples CH") for t in escrito)
    calc.nome.setText("LM-08")
    calc.t_chapa.setValue(calc.t_chapa.value() + 3)
    assert calc.exportador.exportar_dxf(str(tmp_path / "b.dxf")) is None and len(recados) == 2 and not (tmp_path / "b.dxf").exists()


def _apoio(calc, apoio: str) -> None:
    calc.apoio.setCurrentIndex(calc.apoio.findData(apoio))


def test_apoio_muda_o_perfil_a_arvore_e_o_recorte(calc):
    _tipo(calc, lt.CHAPA_SIMPLES)
    assert [calc.apoio.itemData(i) for i in range(calc.apoio.count())] == [lt.MESA, lt.ALMA, lt.VIGA]
    pilar = calc.pilar.currentText()
    _apoio(calc, lt.VIGA)
    assert calc.pilar.currentText() == cj.PERFIL_DE_APOIO and cj.RECORTE in calc._itens and cj.ENRIJECEDORES not in calc._itens
    p = calc.dados()
    assert (p.apoio, p.pilar.nome, p.recorte_cima, p.recorte_comprimento) == (lt.VIGA, "Viga de apoio", 25.0, 100.0)
    assert calc.atualizar_previa(), calc.erro.text()
    calc.desnivel.setValue(60)
    assert calc.dados().desnivel == 60 and calc.dados().recorte_cima == 0
    _tipo(calc, lt.TOPO)                                                                    # este não se faz na alma de outra viga: volta ao pilar
    assert calc.apoio.findData(lt.VIGA) < 0 and calc.pilar.currentText() == pilar and cj.RECORTE not in calc._itens
    p = calc.dados()
    assert (p.apoio, p.desnivel, p.recorte_cima, p.recorte_comprimento, p.dentro, p.chapa_z) == (lt.MESA, 0.0, 0.0, 0.0, False, 0.0)


def test_viga_que_entra_entre_as_mesas_encurta_a_chapa(calc):
    _tipo(calc, lt.CHAPA_SIMPLES)
    assert not calc.dentro.isVisibleTo(calc)
    _apoio(calc, lt.ALMA)
    comprida = calc.dados().largura_chapa
    calc.dentro.setChecked(True)
    p = calc.dados()
    assert p.dentro and p.largura_chapa < comprida - 100 and calc.atualizar_previa()


def test_barra_de_uma_peca_ou_de_u(calc):
    _tipo(calc, lt.TRELICA)
    calc.barras.cellWidget(0, 4).setCurrentText("1 U")
    d = calc.dados().diagonais[0]
    assert (d.pecas, d.barra.secao.nome, calc.barras.item(0, 1).text()) == (1, cj.PERFIL_DA_BARRA["U"], cj.PERFIL_DA_BARRA["U"])
    while calc.barras.rowCount() > 1:
        calc.barras.setCurrentCell(calc.barras.rowCount() - 1, 0)
        calc.tirar_barra()
    calc.acrescentar_barra()                                                                # a nova copia a última
    assert calc.barras.item(1, 4).text() == "1 U"
    calc.barras.item(1, 2).setText("-45")
    calc.sugerir()
    assert calc.atualizar_previa(), calc.erro.text()
    assert calc.calcular(), calc.erro.text()
    calc.abas.setCurrentWidget(calc.parafusos)
    calc._lados_do_memorial()
    assert "D-3235" in calc.nota.text()


def test_vigas_dos_dois_lados_vao_e_voltam_nos_campos(calc):
    """MET.14g: a outra começa igual à primeira; cada lado guarda perfil, medidas e esforços, e a conta recebe os dois, seja qual for o lado nos campos."""
    _tipo(calc, lt.TOPO)
    assert not calc.lado.isVisibleTo(calc)
    calc.dois_lados.setChecked(True)
    p = calc.dados()
    assert p.outra.viga == p.viga and p.outra.casos == p.casos and cj.OUTRA_VIGA in calc._itens
    calc.trocar_lado(True)
    calc.viga.setCurrentText("W 250 × 32,7")
    calc.casos.item(0, 5).setText("-3")
    de_la = calc.dados()
    assert de_la.viga.secao.nome != "W 250 × 32,7" and de_la.outra.viga.secao.nome == "W 250 × 32,7"
    assert de_la.outra.casos["ELU 1"][4] == pytest.approx(-3 * 9.80665) and de_la.casos == p.casos
    assert calc.atualizar_previa(), calc.erro.text()
    calc.trocar_lado(False)
    assert calc.dados() == de_la and calc.viga.currentText() == p.viga.secao.nome
    calc.dois_lados.setChecked(False)
    assert calc.dados().outra is None and cj.OUTRA_VIGA not in calc._itens


def test_trocar_so_o_lado_nos_campos_guarda_o_resultado(calc):
    _tipo(calc, lt.CHAPA_SIMPLES)
    calc.dois_lados.setChecked(True)
    calc.elemento.setValue(60)
    assert calc.calcular(), calc.erro.text()
    r, estado = calc.resultado, calc.estado.estado
    for outro in (True, False):
        calc.trocar_lado(outro)
        assert not calc._espera.isActive() and calc.resultado is r and calc.estado.estado == estado
    calc.t_chapa.setValue(calc.t_chapa.value() + 3)         # agora mudou
    calc.trocar_lado(True)
    assert calc._espera.isActive() and calc.estado.estado != estado


def test_campo_que_nao_se_le_segura_a_troca_de_lado(calc):
    _tipo(calc, lt.TOPO)
    calc.dois_lados.setChecked(True)
    calc.casos.item(0, 3).setText("abc")
    calc.trocar_lado(True)
    assert not calc._no_outro and calc.lado.currentData() is False and "abc" in calc.erro.text()


def test_tipo_sem_outro_lado_tira_a_outra_viga(calc):
    _tipo(calc, lt.TOPO)
    calc.dois_lados.setChecked(True)
    _tipo(calc, lt.BASE)
    assert calc.dados().outra is None and not calc.dois_lados.isVisibleTo(calc) and not calc.dois_lados.isChecked()


def test_memorial_e_verificacao_dizem_as_duas_vigas(calc):
    _tipo(calc, lt.CANTONEIRAS)
    _apoio(calc, lt.VIGA)
    calc.dois_lados.setChecked(True)
    calc.trocar_lado(True)
    calc.viga.setCurrentText("W 250 × 32,7")
    assert calc.calcular(), calc.erro.text()
    calc._lados_do_memorial()
    assert calc.nota_outra.text().startswith("Viga deste lado: ") and "Vz = " in calc.nota_outra.text()
    assert {b.barra for b in calc.resultado.ligacao.extremos if not b.preso} == {"Viga", f"Viga{lt.OUTRO}"}


def test_filas_do_apoio_diferentes_das_da_viga(calc):
    """Com uma viga mais baixa do outro lado, a aba do apoio pode ter menos filas do que a da viga."""
    _tipo(calc, lt.CANTONEIRAS)
    calc.alturas.setText("90; 30; -30; -90")
    calc.alturas_apoio.setText("90; 30; -30")
    p = calc.dados()
    assert sorted({z for _, z in p.furos.posicoes}) == [-90, -30, 30, 90] and sorted({z for _, z in p.furos_mesa.posicoes}) == [-30, 30, 90]
    calc.alturas_apoio.clear()
    assert len(calc.dados().furos_mesa.posicoes) == 8


def test_desligar_a_outra_viga_com_campo_que_nao_se_le_nao_perde_nada(calc):
    _tipo(calc, lt.TOPO)
    calc.t_chapa.setValue(31.5)
    calc.dois_lados.setChecked(True)
    calc.trocar_lado(True)
    calc.viga.setCurrentText("W 250 × 32,7")
    vz = calc.casos.item(0, 3).text()
    calc.casos.item(0, 3).setText("abc")
    calc.dois_lados.setChecked(False)
    assert calc.dois_lados.isChecked() and calc._no_outro and calc.lado.currentData() is True and "abc" in calc.erro.text()
    calc.casos.item(0, 3).setText(vz)
    calc.dois_lados.setChecked(False)
    p = calc.dados()
    assert p.outra is None and p.viga.secao.nome == "W 310 × 38,7" and p.t_chapa == 31.5


def test_trocar_o_perfil_de_um_lado_guarda_o_que_se_digitou_no_outro(calc):
    _tipo(calc, lt.TOPO)
    calc.dois_lados.setChecked(True)
    calc.trocar_lado(True)
    calc.t_chapa.setValue(31.5)
    calc.vao.setValue(3)
    calc.aperto.setCurrentIndex(1)
    de_la = calc.dados().outra
    calc.trocar_lado(False)
    calc.viga.setCurrentText("W 310 × 52,0")
    p = calc.dados()
    assert p.viga.secao.nome == "W 310 × 52,0" and p.outra == de_la and (p.vao, p.outra.vao, p.outra.t_chapa) == (5, 3, 31.5) and p.outra.furos.atrito > 0
    calc.sugerir_bt.click()                                 # o botão refaz as medidas dos dois lados; o aperto e o vão ficam
    q = calc.dados().outra
    assert q.t_chapa != 31.5 and q.vao == 3 and q.furos.atrito == de_la.furos.atrito


def test_cancelar_o_ajuste_guarda_o_resultado_que_estava_na_tela(calc, monkeypatch):
    from estructo_ui.janelas import calculadora_ligacao_metalica as tela
    from estructo_ui.janelas import em_segundo_plano
    assert calc.calcular()
    antes, r = calc.dados(), calc.resultado

    def cancelado(*a, **k):
        raise tela._Cancelado
    monkeypatch.setattr(em_segundo_plano, "executar", cancelado)
    assert not calc.ajustar() and calc.dados() == antes and calc.resultado is r


def _entra(g, corpos) -> dict[tuple[str, str], float]:
    """mm que uma peça entra na outra, por pontos de dentro de cada elemento com a espessura: a conta não usa nada do desenho além dos corpos."""
    u = np.array([0.02, 0.25, 0.5, 0.75, 0.98])
    a, b = (x.ravel() for x in np.meshgrid(u, u))
    peso = np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b], 1)
    d, r = [], {}
    for c in (c for c in corpos if c.grupo in (vl.PERFIS, vl.CHAPAS)):
        p, n = g.peca(c.nome), len(np.unique(c.no))                       # depois dos nós dela vêm os das curvas do perfil (MET.33)
        q = c.faces[(c.faces < n).all(axis=1)]
        plano = np.linalg.svd(p.normal[None])[2][1:]
        regiao = shapely.union_all(shapely.polygons(c.p[q] @ plano.T)).buffer(-3e-4)
        dentro = np.concatenate([np.einsum("wk,qkd->qwd", peso, (1 - s) * c.p[q] + s * c.p[q + n]).reshape(-1, 3) for s in (0.03, 0.5, 0.97)])
        d.append((p, regiao, plano, c.p[q[0, 0]] - p.normal * p.t / 2, dentro))
    for p, *_, pontos in d:
        for o, regiao, plano, x0, _ in d:
            fundo = o.t / 2 - np.abs((pontos - x0) @ o.normal)
            m = fundo > 3e-4
            if o is not p and m.any():
                m[m] = shapely.contains_xy(regiao, *(pontos[m] @ plano.T).T)
                if m.any():
                    r[p.nome, o.nome] = round(1000 * fundo[m].max(), 1)
    return r


@pytest.mark.parametrize(("tipo", "apoio", "dois"), [(lt.TOPO, lt.MESA, True), (lt.CHAPA_SIMPLES, lt.VIGA, False), (lt.CANTONEIRAS, lt.VIGA, True),
                                                     (lt.CHAPA_SIMPLES, lt.ALMA, False), (lt.EMENDA_TALAS, lt.MESA, False), (lt.BASE, lt.MESA, False),
                                                     (lt.TRELICA, "L", False), (lt.TRELICA, "U", False)])
def test_nenhuma_peca_do_3d_entra_na_outra(tipo, apoio, dois):
    """Pedido do Eng. Rodrigo (25/12/2026): a alma parava no meio da mesa, e as duas abas da cantoneira ocupavam o mesmo canto."""
    if tipo == lt.TRELICA:
        s = se.secao('L 2.1/2" × 1/4"' if apoio == "L" else 'U 4" × 8,04')
        p = lt.sugerir(tipo, None, PILAR, diagonais=[lt.Diagonal(lt.Barra("Diagonal", s, VIGA.aco), 45, 3)])
    else:
        p = lt.sugerir(tipo, VIGA, lt.Barra("Viga de apoio", se.secao("W 410 × 60,0"), VIGA.aco) if apoio == lt.VIGA else PILAR, apoio=apoio)
    p.enrijecedores, p.casos = 10 if tipo == lt.TOPO else 0, {"A": (10.0,) if tipo == lt.TRELICA else (0, 0, -60, 0, 0, 0)}
    if dois:
        p = lt.sugerir_outra(p)
        p.outra.casos = dict(p.casos)
    g = lt.montar(p)
    _, _, malha, peca = lm.malhar(g)
    corpos = vl.corpos(g, malha.nos, malha.quads, peca)
    # no canto de um perfil só, aba com aba e alma com mesa vão até o plano médio uma da outra, por dentro do maciço que a curva fecha (MET.33)
    quinas = {frozenset(g.pecas[k].nome for k in e.chapas) for e, _ in c3.achar(g, malha.nos, malha.quads, peca) if e.quina}
    assert {k: v for k, v in _entra(g, corpos).items() if frozenset(k) not in quinas} == {}
    if tipo == lt.TOPO:                                     # a alma para na face da mesa, sem fresta
        alma, mesa = (next(c.p for c in corpos if c.nome == f"Viga {n}") for n in ("alma", "mesa superior"))
        assert alma[:, 2].max() == pytest.approx(VIGA.secao.h / 2 - VIGA.secao.tf) == pytest.approx(mesa[:, 2].min())
    if tipo == lt.CANTONEIRAS:                              # as duas abas juntas têm a largura inteira da cantoneira, com o canto fechado
        aba = np.concatenate([c.p for c in corpos if c.nome == "Aba na viga, esq."])
        assert aba[:, 0].min() == pytest.approx(se.secao("W 410 × 60,0").tw / 2)             # o canto é dela, até a face da alma do apoio
        do_apoio = np.concatenate([c.p for c in corpos if c.nome == "Aba na viga de apoio, esq."])
        assert np.ptp(do_apoio[:, 1]) == pytest.approx(p.largura_chapa / 1000)


def test_linhas_do_3d_nao_avancam(qtbot):
    """O avanço proporcional à inclinação punha a aresta de trás de uma chapa fina, e o fuste do parafuso, por cima da face da frente."""
    from vtkmodules.vtkCommonCore import reference
    v = vl.VistaLigacao()
    qtbot.addWidget(v)
    p = lt.sugerir(lt.SOLDADA, VIGA, PILAR)
    p.casos = {"A": (0, 0, -60, 0, 0, 0)}
    g = lt.montar(p)
    _, _, malha, peca = lm.malhar(g)
    v.mostrar(vl.corpos(g, malha.nos, malha.quads, peca), malha=True)
    for nome in ("contornos", "malha"):
        fator, unidades = reference(0.0), reference(0.0)
        v._atores[nome].GetMapper().GetCoincidentTopologyLineOffsetParameters(fator, unidades)
        assert float(fator) == float(unidades) == 0.0
