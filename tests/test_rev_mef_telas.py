"""REV (26/12/2026), calculadora de elementos finitos: o que as tabelas mostram e devolvem é o que o modelo tem."""
from __future__ import annotations

import pytest

from estructo.mef import exemplos as ex
from estructo.mef import modelo as mo
from estructo_ui.ferramenta_isolada import ATUALIZADO
from estructo_ui.mef import janela as jn
from estructo_ui.mef import paineis as pn


@pytest.fixture
def j(qapp):
    w = jn.CalculadoraMEF()
    yield w
    w._salvo = b""
    w.close()
    w.deleteLater()


def test_ok_sem_mudar_nada_nas_propriedades_nao_mexe_no_modelo(j):
    """γ = 25 kN/m³ aparece como 2,54929 tf/m³; relido da tela virava 24,99999 e o cálculo ficava desatualizado."""
    j.abrir_modelo(ex.EXEMPLOS[0][1]())
    j.modelo.materiais[0].e = 33130.0463                      # sete algarismos: a tela mostra seis
    assert j.calcular()
    antes = (list(j.modelo.materiais), list(j.modelo.secoes), list(j.modelo.espessuras))
    d = pn.DialogoPropriedades(j.modelo, j)
    d._confirmar()
    j.aplicar_propriedades(*d.saida, d.trocas())
    d.deleteLater()
    assert (j.modelo.materiais, j.modelo.secoes, j.modelo.espessuras) == antes
    assert j.estado.estado == ATUALIZADO


@pytest.mark.parametrize("pagina, tabela, coluna", [("pg_cargas", "casos", 3), ("pg_combinacoes", "tabela", 2)])
def test_desfazer_com_o_foco_na_tabela_volta_o_valor_nela(j, pagina, tabela, coluna):
    """Ctrl+Z logo depois de digitar um ψ ou um fator: o modelo voltava e a tabela seguia com o valor novo."""
    j.gerar_combinacoes()
    t = getattr(getattr(j, pagina), tabela)
    t.hasFocus = lambda: True
    antes = t.item(0, coluna).text()
    t.item(0, coluna).setText("0,123")
    assert t.item(0, coluna).text() == "0,123"
    j.desfazer()
    assert t.item(0, coluna).text() == antes


def test_remover_um_caso_nao_troca_o_caso_atual(j):
    """Com o 2.º caso escolhido, tirar o 1.º passava o 3.º a caso atual: a carga seguinte ia para o caso errado."""
    p = j.pg_cargas
    j.modelo.casos = [mo.Caso("A"), mo.Caso("B", mo.VARIAVEL), mo.Caso("C", mo.VARIAVEL)]
    j._modelo_mudou()
    p.caso.setCurrentText("B")
    p.casos.setCurrentCell(0, 0)
    p.casos.remover_atual()
    assert [c.nome for c in j.modelo.casos] == ["B", "C"] and p.caso.currentText() == "B"
    p.casos.item(0, 0).setText("B2")                            # renomeado, continua o escolhido
    assert p.caso.currentText() == "B2"


def test_coordenada_relativa_sem_ponto_anterior_fica_no_plano_de_trabalho(j):
    """«@1; 2» como primeiro ponto, na planta em Z = 3, criava o ponto em Z = 0."""
    j.mudar_tipo(mo.ESPACIAL)
    pg = j.pg_modelagem
    pg.plano.setCurrentIndex(pg.plano.findData(2))
    pg.cota.setValue(3.0)
    j.usar("ponto")
    assert j.digitar_coordenada("@1; 2") and j.modelo.pontos[-1].xyz == (1.0, 2.0, 3.0)
    # a barra começada na vista 3D continua nela
    j.usar("barra")
    j.vista_livre.digitar((0.0, 0.0, 3.0))
    assert j.digitar_coordenada("@4; 0") and len(j.modelo.barras) == 1
    b = j.modelo.barras[0]
    assert (j.modelo.ponto(b.i).xyz, j.modelo.ponto(b.j).xyz) == ((0.0, 0.0, 3.0), (4.0, 0.0, 3.0))


# --- o que a tela, o PDF e o arquivo escondiam -------------------------------------------------------------------------
def test_tabelas_cortadas_dizem_quantas_linhas_ha(j, monkeypatch, tmp_path):
    """A tela mostrava as primeiras 2.000 linhas, e o PDF da carga última as primeiras 400, sem dizer que havia mais."""
    import re

    from estructo.mef import exemplos_csfm as xc
    from estructo_ui import exportar_calculadora as ec
    from estructo_ui.mef import memorial
    j.abrir_modelo(ex.EXEMPLOS[0][1]())
    assert j.calcular()
    n = max(len(linhas) for _t, _c, linhas in j._tabelas_a_vista()[1])
    monkeypatch.setattr(jn, "LINHAS_TABELA", n - 1)
    j._encher_tabelas()
    abas = [j.abas_tabelas.tabText(k) for k in range(j.abas_tabelas.count())]
    assert sum(a.endswith(f"({n - 1} de {n})") for a in abas) == sum(
        len(linhas) == n for _t, _c, linhas in j._tabelas_a_vista()[1])
    paginas = []
    monkeypatch.setattr(ec, "gravar_pdf", lambda pags, *_a: paginas.extend(pags) or "x.pdf")
    monkeypatch.setattr(memorial, "LINHAS_PDF", 2)
    j.abrir_modelo(xc.consolo_duplo("S1"))
    j.faixa.setCurrentIndex(jn.ULTIMA)
    assert j.calcular() and j.exportar_pdf(str(tmp_path / "x.pdf"))
    passos = len(j.armado.fatores)
    assert passos > 2 and re.search(rf"Passos de carga</h3>.*Mostradas 2 de {passos} linhas", paginas[-1][1], re.S)


def test_salvar_que_falha_nao_muda_o_nome_do_modelo(j, monkeypatch, tmp_path):
    j.abrir_modelo(ex.EXEMPLOS[0][1]())
    nome, avisos = j.modelo.nome, []
    monkeypatch.setattr(jn.QMessageBox, "warning", lambda *a: avisos.append(a[-1]))
    assert not j.salvar(str(tmp_path / "nao existe" / "outro.emef"))
    assert j.modelo.nome == nome and avisos and not j.mudou_desde_salvo()
    assert j.salvar(str(tmp_path / "outro.emef")) and j.modelo.nome == "outro"


def test_escala_manual_invertida_avisa(j):
    j.abrir_modelo(ex.EXEMPLOS[0][1]())
    assert j.calcular()
    pg = j.pg_resultados
    pg.auto.setChecked(False)
    pg.minimo.setValue(5.0)                                    # o máximo ainda é 1
    assert "maior que o mínimo" in j.cursor_lb.text()
    j.cursor_lb.clear()
    pg.maximo.setValue(8.0)
    assert j.cursor_lb.text() == "" and j.opcoes()["faixa"] == (5.0, 8.0)


def test_mudar_o_numero_de_modos_marca_o_resultado(j):
    from estructo_ui.ferramenta_isolada import DESATUALIZADO
    j.abrir_modelo(ex.EXEMPLOS[0][1]())
    j.faixa.setCurrentIndex(jn.VIBRACAO)
    j.pg_vibracao.quantos.setValue(2)
    assert j.calcular() and j.estado_modos.estado == ATUALIZADO
    j.pg_vibracao.quantos.setValue(3)
    assert j.estado_modos.estado == DESATUALIZADO
    assert j.calcular() and j.estado_modos.estado == ATUALIZADO
