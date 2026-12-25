"""SE.3f2: a janela das vigas de rigidez, o comando na planta, os esforços na janela da interação, a planta, o 3D e o relatório."""
import numpy as np
import pytest

pytest.importorskip("PySide6")

from estructo import planta as pl
from estructo import unidades as un
from estructo.analitico import molas_sapatas as msa
from estructo.desenho import relatorio_interacao as ri
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.geometria import solidos
from estructo.modelo.elementos import VigaRigidez
from estructo_ui.janelas.vigas_rigidez import JanelaVigasRigidez
from tests.test_lancamento import _pav, janela_planta  # noqa: F401
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_sapata_portico_se3f import FORCAS, modelo
from tests.test_sapata_telas_se3f import janela, linha

FLEXIVEL, VR = ((msa.CRITERIO, msa.FLEXIVEL),), VigaRigidez("VR1", "x", 0.10, 0.20, 0.80)


def test_janela_do_lancamento(qtbot):
    ed, _p = modelo(3.0, 2.0, altura=0.40)
    fund = ed.pavimentos[0]
    j = JanelaVigasRigidez(ed, fund, fund.sapatas[0])
    qtbot.addWidget(j)
    j.nos_pilares()
    assert [(v.nome, v.direcao, v.posicao, v.b, v.h) for v in j.vigas()] == [("VR1", "x", 0.0, 0.20, 0.80), ("VR2", "y", 0.0, 0.20, 0.80)]
    campos = j.linhas[0][2]
    assert campos["posicao"].valor() == pytest.approx(1.0)                      # da borda
    campos["posicao"].definir_valor(0.60)
    j.adicionar()
    assert [(v.nome, v.direcao, v.posicao) for v in j.vigas()] == [("VR1", "x", -0.40), ("VR2", "y", 0.0), ("VR3", "x", 0.0)]
    assert len(j.previa.vigas) == 3
    campos = j.linhas[2][2]
    campos["h"].definir_valor(0.40)
    j.accept()
    assert j.result() == 0 and "maior que a da sapata" in j.erro.text()
    j.tabela.selectRow(2)
    j.excluir()
    j.accept()
    assert j.result() == 1 and not fund.sapatas[0].vigas_rigidez               # quem altera é o comando


def test_comando_na_planta(janela_planta, monkeypatch):  # noqa: F811
    from estructo.modelo.elementos import Sapata
    janela_, planta, ed, _tipo = janela_planta
    fund = _pav(ed, "Fundação")
    janela_.barra_topo.pavimento.setCurrentIndex(janela_.barra_topo.pavimento.findData(fund.id))
    fund.sapatas.append(Sapata("S1", origem=(20.0, 20.0), altura=0.4, altura_borda=0.4, contorno=[(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)]))
    janela_._selecionar_do_3d(frozenset({fund.sapatas[0].id}))
    monkeypatch.setattr(janela_.comandos_modelador, "pedir_vigas_de_rigidez", lambda e, pav, s: [VR])
    janela_.registro.executar("fundacoes.vigas_rigidez")
    assert fund.sapatas[0].vigas_rigidez == [VR]
    janela_.pilha_desfazer.undo()
    assert not fund.sapatas[0].vigas_rigidez


def test_planta_e_3d():
    ed, _p = modelo(3.0, 2.0, altura=0.40, vigas_rigidez=[VR])
    fund = ed.pavimentos[0]
    [figura] = [f for f in pl.figuras_da_planta(ed, fund.id) if f.titulo == "S1"]
    assert {(round(a[1], 3), round(b[1], 3)) for a, b in figura.arestas if abs(a[0] - b[0]) > 1.0} == {(0.0, 0.0), (0.2, 0.2)}
    [s] = solidos.solidos_da_sapata(ed, fund.sapatas[0], fund.id)
    zs = [v[2] for v in s.vertices]
    assert max(zs) - min(zs) == pytest.approx(0.80)


def test_janela_da_interacao(qtbot):
    _ed, _p, j = janela(qtbot, lx=3.0, ly=2.0, altura=0.30, criterios=FLEXIVEL, vigas_rigidez=[VR])
    j.processar()
    [v] = j.modelo.sapatas_no_solo[0].vigas
    aba = j.abas.indexOf(j.aba_vigas)
    assert j.abas.isTabVisible(aba)
    textos = linha(j.tabela_vigas, 0)
    assert textos[:2] == ["VR1", "20 × 80"] and textos[2] == un.formatar_numero(un.em_apresentacao(v.inferior.valor, "momento"), 2) and textos[-1] == v.situacao
    assert j.figura_viga.viga is v
    j.abas.setCurrentIndex(aba)
    j.resize(1200, 900)
    assert not j.grab().isNull() and j.mapa.vigas[0].nome == "VR1"


def test_sem_vigas_nao_ha_aba(qtbot):
    _ed, _p, j = janela(qtbot)
    j.processar()
    assert not j.abas.isTabVisible(j.abas.indexOf(j.aba_vigas))


def test_relatorio(tmp_path):
    from pypdf import PdfReader
    ed, projeto = modelo(3.0, 2.0, altura=0.30, criterios=FLEXIVEL, profundidade=0.6, vigas_rigidez=[VR, VigaRigidez("VR2", "y", 0.0, 0.20, 0.70)])
    m = mc.calcular(projeto, ed, resolver(FORCAS), sapatas=True)
    ri.gerar_pdf(projeto, ed, m, tmp_path / "r.pdf", "24/12/2026")
    texto = " ".join("\n".join(p.extract_text() for p in PdfReader(tmp_path / "r.pdf").pages).split())
    v = m.sapatas_no_solo[0].vigas[1]
    assert "Vigas de rigidez, envoltória de ELU" in texto and "20 × 70" in texto and ri._n(v.inferior.armadura, 2) in texto and np.isfinite(v.asw)
