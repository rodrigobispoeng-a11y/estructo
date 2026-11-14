"""Q.8a: cena e tela do visualizador do bloco. A tela não calcula: o teste confere que ela mostra o que o domínio dá
(reações do Nokkentved à mão no bloco de 4 estacas, R = N/4 ± M/3, e as barras da treliça com as forças dela)."""
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos import vista as vb
from estructo.fundacoes.blocos.contrato import Bloco, Carregamento, Esforcos, Estaca, PilarNoBloco, retangulo
from estructo.fundacoes.blocos.reacoes import nokkentved


def bloco():
    a = 0.75
    est = tuple(Estaca(f"E{i}", x, y, 0.4, adm_compressao=900.0)
                for i, (x, y) in enumerate(((-a, -a), (a, -a), (a, a), (-a, a)), 1))
    return Bloco("B", ((-1.25, -1.25), (1.25, -1.25), (1.25, 1.25), (-1.25, 1.25)), 1.0, est,
                 (PilarNoBloco("P1", 0, 0, retangulo(0.4, 0.4)),), embutimento=0.05)


def test_cena_do_bloco():
    """N = 1200, My = 90 sem peso próprio: R = 300 ± 90/3 = 300 ± 30 (E2 e E3 do lado +x com 330)."""
    b = bloco()
    c = Carregamento("C", {"P1": Esforcos(N=1200, My=90)}, com_peso_proprio=False)
    reac = nokkentved(b, c)
    tr = bt.calcular(b, c)
    cena = vb.montar(b, c, tr, reac, "C")
    assert [p.tipo for p in cena.prismas] == ["bloco", "pilar"]
    assert len(cena.cilindros) == 4 and len(cena.barras) == len(tr.barras)
    assert cena.fmax == pytest.approx(max(abs(r.forca) for r in tr.barras))
    reacoes = {s.rotulo.split(":")[0]: s.v[2] for s in cena.setas if s.tipo == "reacao"}
    assert reacoes == pytest.approx({"E1": 270, "E2": 330, "E3": 330, "E4": 270})
    (carga,) = [s for s in cena.setas if s.tipo == "carga"]
    assert carga.v == (0.0, 0.0, -1200)
    assert vb.cor_forca(-10, 100) == vb.COMPRESSAO and vb.cor_forca(10, 100) == vb.TRACAO
    assert vb.cor_forca(0.01, 100) == vb.NEUTRO and vb.espessura(50, 100) == 0.5
    linhas = vb.resumo_barras(tr)
    assert linhas[0][0] == "Biela" and all(l[3] == 0 for l in linhas if l[0] == "Biela")
    tir = [l for l in linhas if l[0] == "Tirante"]       # As = T/fyd só na tração (22.3.3); comprimido: 0
    assert tir and all(l[3] == pytest.approx(max(l[2], 0) / (500 / 1.15 * 1000) * 1e4) for l in tir)


def test_tela_mostra_o_dominio():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.blocos.visualizador import VisualizadorBloco
    b = bloco()
    casos = [cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1200)}),
             cg.CasoCarga("V", cg.VENTO, {"P1": Esforcos(My=90)})]
    combs, _ = cg.gerar(casos, finalidades=(cg.ELU, cg.CARACTERISTICA), com_peso_proprio=False)
    v = VisualizadorBloco(b, combs)
    v.metodo.setCurrentIndex(1)                               # R1 Nokkentved
    k = next(i for i, c in enumerate(combs) if c.nome == "CAR2")   # G + V: 300 ± 30
    v.combinacao.setCurrentIndex(k)
    app.processEvents()
    col = {v.tab_reacoes.item(i, 0).text(): v.tab_reacoes.item(i, 1).text() for i in range(4)}
    assert col == {"E1": "270,0", "E2": "330,0", "E3": "330,0", "E4": "270,0"}
    assert v.tab_barras.rowCount() > 0 and v.planta.reacoes["E2"] == pytest.approx(330)
    assert "serviço" in v.lista_avisos.item(0).text()        # bielas com combinação característica: aviso
    img = v.vista3d.imagem(200, 150)
    assert img.width() == 200 and img.height() == 150


def test_reacao_com_peso_proprio():
    """Com peso próprio: 2,5·2,5·1,0·25 = 156,25 kN no centro, 39,06 em cada estaca (γ = 1 na característica)."""
    b = bloco()
    c = Carregamento("C", {"P1": Esforcos(N=1200)}, com_peso_proprio=True)
    cena = vb.montar(b, c, None, nokkentved(b, c))
    r = {s.rotulo.split(":")[0]: (s.v[2], s.rotulo) for s in cena.setas if s.tipo == "reacao"}
    assert r["E1"][0] == pytest.approx(300 + 156.25 / 4) and r["E1"][1].endswith("(c/ PP)")


def test_tela_mostra_nos_e_ancoragem():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.blocos.visualizador import exemplo
    v = exemplo()
    app.processEvents()
    assert v.verificacao is not None
    n = sum(1 for x in v.verificacao.nos if x.sigma is not None) + len(v.verificacao.ancoragens)
    assert v.tab_nos.rowCount() == n and n > 0
    assert {v.tab_nos.item(k, 5).text() for k in range(n)} <= {"OK", "NÃO ATENDE"}


@pytest.mark.parametrize("rotulo", ["R3 — grelha sobre molas", "R4 — placa sobre molas"])
def test_r3_sem_rigidez_das_estacas_mostra_o_motivo(rotulo):
    """R3 (Q.3c) exige a rigidez axial das estacas (D-207). Sem ela, a tela não cai e não fica com as reações do método
    anterior: limpa a vista e mostra o motivo; com o critério já em R3, o visualizador abre do mesmo jeito."""
    pytest.importorskip("PySide6")
    from dataclasses import replace

    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.fundacoes.blocos.criterios import parametros
    from estructo_ui.blocos.visualizador import METODOS, VisualizadorBloco
    b = bloco()
    casos = [cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1200)})]
    combs, _ = cg.gerar(casos, finalidades=(cg.ELU,), com_peso_proprio=False)
    v = VisualizadorBloco(b, combs)
    assert v.envoltoria is not None
    v.metodo.setCurrentIndex(next(k for k, (r, _) in enumerate(METODOS) if r == rotulo))
    app.processEvents()
    assert v.envoltoria is None and v.tab_reacoes.rowCount() == 0
    assert "rigidez axial" in v.lista_avisos.item(0).text()
    v2 = VisualizadorBloco(b, combs, criterios=replace(parametros(), metodo_reacoes="Grelha sobre molas (R3)",
                                                         estacas_sem_tracao=True))
    assert METODOS[v2.metodo.currentIndex()][0] == "R3 — estacas só à compressão" and v2.envoltoria is None
