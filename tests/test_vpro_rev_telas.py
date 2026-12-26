"""Revisão das telas (26/12/2026): calculadora protendida, com o editor do detalhe, os cabos, as etapas e os diagramas de tensão.

Oráculos: o detalhe aberto é o que uma janela aberta de novo mostra; as curvas são as dos casos que o próprio cálculo guarda (`tensoes_caso`)."""
from __future__ import annotations

import numpy as np
import pytest

from estructo.protensao import vpro
from estructo_ui.janelas import calculadora_vpro as cv


def _viga(**k):
    v = vpro.viga_avulsa("V1", 1000.0, 30.0, 30.0, 30.0, 50.0, 25.0, 140.0, 60.0)
    for nome, valor in k.items():
        setattr(v, nome, valor)
    return v


@pytest.fixture
def jan(qtbot):
    j = cv.JanelaCalculadoraVPro(_viga())
    qtbot.addWidget(j)
    return j


def _dois_cabos(v):
    a = v.cabos[0]
    return [vpro.copiar_cabo(a, "C1"), vpro.copiar_cabo(a, "C2")]


def _aceitar(monkeypatch, classe, preparar):
    """O diálogo aberto pela calculadora com as mudanças de `preparar` e Ok."""
    def executar(self):
        preparar(self)
        return 1
    monkeypatch.setattr(classe, "exec", executar)


def _textos(doc):
    return sorted(o.texto.texto for o in doc.objetos if getattr(o, "texto", None) is not None)


def test_cabo_mudado_na_calculadora_refaz_o_detalhe_aberto(jan, monkeypatch, qtbot):
    ed = jan.detalhar_passiva()

    def mudar(d):
        d.cabos = _dois_cabos(jan.viga)
        d.cabos[0].n += 1
    _aceitar(monkeypatch, cv.DialogoCabos, mudar)
    jan.editar_cabos()
    assert [ed.seletor_cabo.itemText(i) for i in range(ed.seletor_cabo.count())] == ["C1", "C2"]
    exportado = _textos(jan.documentos_do_detalhe()[0])
    ed.close()
    assert exportado == _textos(jan.documentos_do_detalhe()[0])


def test_restaurar_o_cabo_nao_apaga_o_criado_na_calculadora(jan, monkeypatch):
    ed = jan.detalhar_passiva()
    _aceitar(monkeypatch, cv.DialogoCabos, lambda d: setattr(d, "cabos", _dois_cabos(jan.viga)))
    jan.editar_cabos()
    ed.pedir_protensao({"tipo": "restaurar_cabo"})
    ed.aplicar_no_modelo()
    assert [c.nome for c in jan.viga.cabos] == ["C1", "C2"]
    ed.close()


def test_desfazer_volta_o_cabo_da_lista(jan):
    jan.aplicar_cabos(_dois_cabos(jan.viga))
    ed = jan.detalhar_passiva()
    ed.pedir_protensao({"tipo": "secoes_eixos"})
    ed.aplicar_no_modelo()                                      # no C1
    ed.seletor_cabo.setCurrentIndex(1)
    ed._trocar_cabo("C2")
    assert ed.desfazer_acao()
    assert ed.ativo == ed.seletor_cabo.currentText() == "C1"
    ed.close()


def test_ponto_invalido_volta_ao_valor_do_cabo(qtbot):
    d = cv.DialogoCabos(_viga())
    qtbot.addWidget(d)
    antes, texto = list(d._cabo.elevacao), d.tab_elev.item(1, 2).text()
    for invalido in ("999", "abc", ""):
        d.tab_elev.item(1, 2).setText(invalido)
        assert d.tab_elev.item(1, 2).text() == texto and d._cabo.elevacao == antes


def test_editar_um_ponto_nao_arredonda_os_outros(qtbot):
    v = _viga()
    pts = v.cabos[0].elevacao
    v.cabos[0].elevacao[2] = vpro.Ponto(pts[2].x, pts[2].z + 0.0437, pts[2].theta)
    d = cv.DialogoCabos(v)
    qtbot.addWidget(d)
    outro = d._cabo.elevacao[2]
    d.tab_elev.item(1, 2).setText(f"{pts[1].z + 1.0:.1f}")
    assert d._cabo.elevacao[1].z == pytest.approx(pts[1].z + 1.0, abs=0.06)
    assert d._cabo.elevacao[2] == outro


def test_cabo_novo_entra_na_primeira_etapa(jan):
    """O cálculo põe na 1ª etapa o cabo que nenhuma etapa lista: a janela das etapas mostra o mesmo."""
    jan.viga.etapas = [vpro.Etapa(100.0, 70.0, ("C1",)), vpro.Etapa(100.0, 100.0, ())]
    jan.aplicar_cabos(_dois_cabos(jan.viga))
    assert jan.viga.etapas[0].cabos == ("C1", "C2") and jan.viga.etapas[1].cabos == ()


def test_etapa_sem_cabo_e_recusada(jan, monkeypatch, qtbot):
    """Sem cabo na 1ª etapa o cálculo a entende como «todos os cabos», e não como a tabela mostra."""
    from PySide6.QtCore import Qt
    avisos = []
    monkeypatch.setattr(cv.QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    d = cv.DialogoEtapas(jan.viga)
    qtbot.addWidget(d)
    d._linha(vpro.Etapa(100.0, 100.0, ("C1",)))
    d.tab.item(0, 3).setCheckState(Qt.CheckState.Unchecked)
    d.accept()
    assert avisos and d.result() == 0
    d.tab.item(0, 3).setCheckState(Qt.CheckState.Checked)
    d.accept()
    assert d.result() == 1


def test_diagrama_de_tensao_nao_segue_o_caso_dos_esforcos(jan):
    """A lista «Caso» só vale nos Esforços (fica apagada nos outros itens): CQPERM, CFREQ e CRARA não são os casos das tensões."""
    jan.arvore.setCurrentItem(jan.itens["Esforços"])
    jan.r_els.setChecked(True)
    jan.caso_elu.setCurrentIndex(1)
    for item, res in (("ELS-D", "ELS-D"), ("ELS-F", "ELS-F"), ("ELU-ATO", "ELS-ATO")):
        jan.arvore.setCurrentItem(jan.itens[item])
        for g, fibra in zip(jan.area._graficos(), (0, 1)):
            assert np.allclose(g[1][0][1], jan.res.tensoes_caso[res][0][fibra])


def test_variavel_negativa_e_etapas_tem_curva_propria(qtbot):
    """No apoio da viga contínua a variável é negativa: a curva «Q negativo» é a verificada ali."""
    v = _viga()
    v.mq = v.mq - 0.5 * float(np.max(v.mq))                      # positivo no vão, negativo junto dos apoios
    v.etapas = [vpro.Etapa(50.0, 70.0, ("C1",)), vpro.Etapa(100.0, 100.0, ())]
    j = cv.JanelaCalculadoraVPro(v)
    qtbot.addWidget(j)
    for item, res, nomes in (("ELS-D", "ELS-D", ["Q pos.", "Q neg."]), ("ELU-ATO", "ELS-ATO", ["Etapa 1", "Etapa 2"])):
        j.arvore.setCurrentItem(j.itens[item])
        for g, fibra in zip(j.area._graficos(), (0, 1)):
            assert [s[0] for s in g[1]] == nomes
            for k, s in enumerate(g[1]):
                assert np.allclose(s[1], j.res.tensoes_caso[res][k][fibra])
        j.area.grab()
