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


@pytest.fixture(autouse=True)
def _tela_em_kn():
    """Os oráculos destes testes estão em kN: a tela no perfil SI (item 11 da revisão de otimização, 27/11/2026, a tela
    segue a unidade do projeto; o perfil TQS, em tf, tem teste próprio em test_otimizacao_item11_unidades.py)."""
    from estructo import unidades as un
    un.definir_apresentacao(un.PERFIS["SI"])
    yield
    un.definir_apresentacao()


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


def test_aba_de_comparacao_de_metodos():
    """Q.8b2: a aba mostra o que o domínio dá (`comparacao.quadro` e `armadura_inferior`), sem cálculo próprio. No
    exemplo as estacas não têm rigidez: R3 e R4 ficam com "—" e o motivo; R1 e R2 iguais ao quadro."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from dataclasses import replace

    from estructo.fundacoes.blocos import comparacao as cmp
    from estructo_ui.blocos.visualizador import _fmt, exemplo, linhas_quadro
    v = exemplo()
    app.processEvents()
    c = v.combinacao_atual()
    q = cmp.quadro(v.bloco, c.carregamento)
    assert v.quadro == q
    t = v.tab_cmp_reacoes
    assert t.rowCount() == len(v.bloco.estacas) + 2
    for k in range(len(v.bloco.estacas)):
        assert t.item(k, 1).text() == _fmt(q.colunas["R1"][k]) and t.item(k, 2).text() == _fmt(q.colunas["R2"][k])
        assert t.item(k, 3).text() == "—" and t.item(k, 5).text() == "—"
    assert [tuple(t.item(k, j).text() for j in range(7)) for k in range(t.rowCount())] == linhas_quadro(q)
    assert "R3:" in v.notas_cmp.text() and "rigidez" in v.notas_cmp.text()
    a = v.tab_cmp_as
    assert a.rowCount() == 5 and a.item(0, 0).text().startswith("B3") and a.item(1, 0).text() == "B2 — CEB-70"
    b3, b2, b1, fa, fb = v.armaduras
    assert a.item(2, 0).text() == "B1 — Blévot (IBRACON)"          # Q.5j1
    assert b1 == cmp.armadura_blevot(v.bloco, replace(c.carregamento, com_peso_proprio=False), v.reacoes_bt,
                                     v.criterios_atuais().d_linha(v.bloco), v.criterios_atuais().secao_pilar_b1)
    assert (a.item(3, 0).text(), a.item(4, 0).text()) == ("Fusco A", "Fusco B")      # Q.5j2
    assert (fa, fb) == cmp.armadura_fusco(v.bloco, replace(c.carregamento, com_peso_proprio=False), v.reacoes_bt,
                                          v.criterios_atuais().secao_pilar_b1, v.criterios_atuais().taxa_pilar_fusco,
                                          d_linha=v.criterios_atuais().d_linha(v.bloco))
    assert a.item(0, 1).text() == _fmt(b3.as_x, 2) and a.item(1, 2).text() == _fmt(b2.as_y, 2)
    assert b3.as_x > 0 and b2.as_x > 0
    assert v.abas.tabText(v.abas.indexOf(v.aba_cmp)) == "Comparação de métodos"


def test_linhas_do_quadro_com_convergencia():
    """Formatação: colunas R3 e R4 com malha h/8, extrapolada, convergência e diferença contra o R2."""
    from estructo.fundacoes.blocos import comparacao as cmp
    from estructo_ui.blocos.visualizador import linhas_quadro
    conv = cmp.Convergencia("R3", (0.5, 0.25, 0.125), ((1.0,), (1.0,), (101.0,)), (102.5,), 1.0, 0.012, False)
    q = cmp.Quadro("C", ("E1",), {"R1": None, "R2": (100.0,), "R3": (101.0,), "R4": None}, {"R1": "x", "R4": "y"},
                   {"R3": conv}, True, {"R3": 0.01})
    assert linhas_quadro(q) == [("E1", "—", "100,0", "101,0", "102,5", "—", "—"),
                                ("Convergência h/4 → h/8", "", "", "1,20 % (não convergiu)", "", "—", ""),
                                ("Diferença máx. contra o R2", "", "", "1,0 %", "", "—", "")]


def test_comparacao_de_armaduras_na_base_da_trelica():
    """Com peso próprio na combinação, o B2 da aba usa a mesma base do B3: só as cargas dos pilares e as reações do
    método escolhido (revisão do Q.8b2)."""
    pytest.importorskip("PySide6")
    from dataclasses import replace

    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.fundacoes.blocos import ceb70
    from estructo_ui.blocos.visualizador import exemplo
    v = exemplo()
    app.processEvents()
    c = v.combinacao_atual()
    assert c.carregamento.com_peso_proprio
    so_pilares = replace(c.carregamento, com_peso_proprio=False)
    crit = v.criterios_atuais()
    r = ceb70.calcular(v.bloco, so_pilares, reacoes=crit.reacoes()(v.bloco, so_pilares), d_linha=crit.d_linha(v.bloco))
    _b3, b2, *_outros = v.armaduras
    assert b2.as_x == pytest.approx(r.as_x) and b2.as_y == pytest.approx(r.as_y)
    com_pp = ceb70.calcular(v.bloco, c.carregamento, d_linha=crit.d_linha(v.bloco))
    assert abs(com_pp.as_x - r.as_x) > 1e-3          # o teste distingue as duas bases


def test_cor_do_aproveitamento():
    """Q.8b3: escala contínua verde (0) → âmbar (1,0), vermelho acima de 1,0, neutro sem admissível."""
    assert vb.cor_aproveitamento(0.0) == pytest.approx(vb.APROV_BAIXO)
    assert vb.cor_aproveitamento(1.0) == pytest.approx(vb.APROV_LIMITE)
    meio = tuple((a + b) / 2 for a, b in zip(vb.APROV_BAIXO, vb.APROV_LIMITE))
    assert vb.cor_aproveitamento(0.5) == pytest.approx(meio)
    assert vb.cor_aproveitamento(1.0001) == vb.APROV_EXCEDE and vb.cor_aproveitamento(None) == vb.APROV_SEM
    assert vb.cor_aproveitamento(-0.2) == pytest.approx(vb.APROV_BAIXO)


def test_planta_pinta_o_aproveitamento_da_envoltoria():
    """Q.8b3: a planta recebe o R/adm e a combinação crítica da envoltória de cada estaca (sem cálculo na tela) e pinta
    pela escala; desligada a camada, volta ao neutro e o rótulo perde a taxa."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo_ui.blocos.planta_bloco import _cor
    from estructo_ui.blocos.visualizador import exemplo
    v = exemplo()
    app.processEvents()
    p = v.planta
    for e in v.envoltoria.estacas:
        assert p.aproveitamento[e.id] == (e.taxa, e.comb_critica)
        assert e.taxa is not None
        assert p.cor_estaca(e.id) == _cor(vb.cor_aproveitamento(e.taxa), 170)
        assert f"R/adm env. {e.taxa:.2f}".replace(".", ",") in p.texto_estaca(e.id) and e.comb_critica in p.texto_estaca(e.id)
    p.grab()                                            # pinta sem erro, com a legenda
    v.camadas["aproveitamento"].setChecked(False)
    e1 = v.envoltoria.estacas[0].id
    assert "R/adm" not in p.texto_estaca(e1) and p.cor_estaca(e1).alpha() == 120


def test_botao_do_csfm_no_quadro_de_armaduras():
    """Q.5h3: o botão «Calcular CSFM 2D» fica desligado fora de 2 estacas; com 2 estacas acrescenta a linha do CSFM
    (a do domínio, `comparacao.armadura_csfm`, com o λu do B1 e do B3) e não duplica ao clicar de novo."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from dataclasses import replace

    from estructo.fundacoes.blocos import cargas as cg
    from estructo.fundacoes.blocos import comparacao as cmp
    from estructo.fundacoes.blocos.contrato import Bloco, Esforcos, Estaca, PilarNoBloco, retangulo
    from estructo_ui.blocos.visualizador import VisualizadorBloco, exemplo
    assert not exemplo().botao_csfm.isEnabled()
    b = Bloco("B2", ((-1.0, -0.35), (1.0, -0.35), (1.0, 0.35), (-1.0, 0.35)), 0.8,
              (Estaca("E1", -0.6, 0.0, 0.4), Estaca("E2", 0.6, 0.0, 0.4)),
              (PilarNoBloco("P1", 0, 0, retangulo(0.3, 0.3)),), fck=25.0)
    combs, _ = cg.gerar([cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=500.0)})], finalidades=(cg.ELU,))
    v = VisualizadorBloco(b, combs)
    app.processEvents()
    assert v.botao_csfm.isEnabled()
    n = v.tab_cmp_as.rowCount()
    v.botao_csfm.click()
    v.botao_csfm.click()
    assert v.tab_cmp_as.rowCount() == n + 1
    linha = v.armaduras[-1]
    so_pilares = replace(v.combinacao_atual().carregamento, com_peso_proprio=False)
    refs = tuple(a for a in v.armaduras[:-1] if a.metodo.startswith(("B1", "B3")))
    assert linha == cmp.armadura_csfm(v.bloco, so_pilares, v.reacoes_bt, v.criterios_atuais().d_linha(v.bloco),
                                      referencias=refs)
    assert v.tab_cmp_as.item(n, 0).text() == cmp.NOME_CSFM and linha.as_x > 0
    assert sum("λu" in t for t in linha.notas) == 2


def test_botao_do_csfm_3d_roda_em_segundo_plano(monkeypatch):
    """Q.5h5: «Calcular CSFM 3D» liga com estacas verticais (2 ou mais), roda `comparacao.armadura_csfm_3d` fora da
    linha da interface (`em_segundo_plano.executar` com aviso) e acrescenta uma linha sem duplicar. A carga última
    3D é trocada por uma função conhecida (o 3D leva minutos; os oráculos dele estão em test_blocos_csfm_3d.py)."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from estructo.fundacoes.blocos import cargas as cg
    from estructo.fundacoes.blocos import comparacao as cmp
    from estructo.fundacoes.blocos import csfm_bloco as cb
    from estructo.fundacoes.blocos.contrato import Bloco, Esforcos, Estaca, PilarNoBloco, retangulo
    from estructo_ui.blocos.visualizador import VisualizadorBloco
    from estructo_ui.janelas import em_segundo_plano as sp

    class _Pu:
        def __init__(self, v):
            self.Pu = v
    monkeypatch.setattr(cb, "carga_ultima_3d", lambda b, ax, ay, dl, h, **kw: _Pu(150.0 * 1e4 * ax))
    usados = []
    original = sp.executar

    def espia(funcao, texto, pai=None, titulo="Calculando", com_aviso=False):
        usados.append((titulo, com_aviso))
        return original(funcao, texto, pai, titulo, com_aviso)
    monkeypatch.setattr(sp, "executar", espia)
    b = Bloco("B2", ((-1.0, -0.35), (1.0, -0.35), (1.0, 0.35), (-1.0, 0.35)), 0.8,
              (Estaca("E1", -0.6, 0.0, 0.4), Estaca("E2", 0.6, 0.0, 0.4)),
              (PilarNoBloco("P1", 0, 0, retangulo(0.3, 0.3)),), fck=25.0)
    combs, _ = cg.gerar([cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=500.0)})], finalidades=(cg.ELU,))
    v = VisualizadorBloco(b, combs)
    app.processEvents()
    assert v.botao_csfm_3d.isEnabled()
    n = v.tab_cmp_as.rowCount()
    v.botao_csfm_3d.click()
    v.botao_csfm_3d.click()
    assert usados == [("CSFM 3D do bloco", True)] * 2
    assert v.tab_cmp_as.rowCount() == n + 1
    linha = v.armaduras[-1]
    assert v.tab_cmp_as.item(n, 0).text() == cmp.NOME_CSFM_3D
    nd = 1.4 * 500.0                                    # ELU com γg 1,4 (o B2 só tem o pilar e o peso fica fora)
    assert linha.as_x == pytest.approx(nd / 150.0, rel=0.05) and linha.as_y is None
