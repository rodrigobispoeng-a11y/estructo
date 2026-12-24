"""NLFG.2 (VI.12): resumo do pórtico não linear, combinações em processos de trabalho, a janela e o botão. O cálculo é o do
`nlfg`, testado em `test_nlfg_portico`; os números do resumo são conferidos com resultados escritos à mão."""
import math

import pytest
from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication, QPushButton

from estructo.analitico import nlfg
from estructo.analitico import nlfg_edificio as ne
from estructo.analitico import nlfg_resumo as nr
from estructo.unidades import KN_POR_TF
from estructo_ui.janelas import em_segundo_plano
from estructo_ui.janelas.portico_nao_linear import TODAS, JanelaPorticoNaoLinear
from test_nlfg_portico import predio  # noqa: F401 (fixture)


@pytest.fixture(scope="module")
def caso(predio):  # noqa: F811
    proj, ed, r = predio
    return proj, ed, r, ne.analisar(proj, ed, r.pilares.resultados, r.vigas, r.pilares.portico)


@pytest.fixture(scope="module")
def resumo(caso):
    return nr.montar(caso[1], caso[3])


def test_processos_dao_o_mesmo_resultado(caso):
    proj, ed, r, serial = caso
    passos = []
    paralelo = ne.analisar(proj, ed, r.pilares.resultados, r.vigas, r.pilares.portico,
                           lambda k, n: passos.append((k, n)), 2)
    assert [x.combinacoes for x in paralelo] == [x.combinacoes for x in serial]
    assert [x.avisos for x in paralelo] == [x.avisos for x in serial]
    total = sum(len(x.combinacoes) for x in serial)
    assert passos[-1] == (total, total)


@pytest.mark.parametrize("processos", [1, 2])
def test_cancelar_para(caso, processos):
    proj, ed, r, _s = caso
    with pytest.raises(nlfg.Cancelado):
        ne.analisar(proj, ed, r.pilares.resultados, r.vigas, r.pilares.portico, None, processos, lambda: True)


def test_resumo_a_mao(caso):
    """Aproveitamentos e rigidezes escritos à mão numa viga e num lance: a envoltória, a contagem e a situação."""
    _p, ed, _r, reais = caso
    r0 = reais[0]
    chaves = {t: next(k for k in r0.elementos.values() if k[0] == t) for t in (nlfg.VIGA, nlfg.PILAR)}
    elementos = {b: k for b, k in r0.elementos.items() if k in chaves.values()}
    vigas = [b for b, k in elementos.items() if k[0] == nlfg.VIGA]
    pilares = [b for b, k in elementos.items() if k[0] == nlfg.PILAR]
    ei = {b: (100.0, 200.0) for b in elementos}
    no = r0.snapshot.nos[-1]

    def comb(nome, viga1, pilar):
        rig = {b: (50.0, None) for b in vigas} | {b: (80.0, 120.0) for b in pilares}
        apr = {b: 0.5 for b in vigas} | {b: pilar for b in pilares}
        apr[vigas[0]] = viga1
        return nlfg.ResultadoCombinacao(nome, rig, {b: (10.0, 0, 0, 0, 3.0, 0, -10.0, 0, 0, 0, -4.0, 0) for b in elementos},
                                        {}, {no.id: (0.003, 0.004, -9.0, 0, 0, 0)}, apr)
    r = nlfg.ResultadoNLFG(r0.snapshot, {b: k[0] for b, k in elementos.items()}, ei,
                           [comb("A", 0.9, 0.7), comb("B", 1.2, 0.6)], [], elementos)
    m = nr.montar(ed, [r])
    a, b = m.combinacoes
    assert (a.situacao, b.situacao, b.rompidas) == (nr.PASSA, nr.NAO_PASSA, 1)
    assert a.deslocamento == pytest.approx(5.0) and a.cota == no.z        # √(3² + 4²) mm; o vertical não entra
    assert a.rigidez_pilares == pytest.approx((0.8 + 0.6) / 2) and a.rigidez_vigas == pytest.approx(0.5)
    v, p = m.elementos                                                     # o que não passa vem primeiro
    assert (v.tipo, v.aproveitamento, v.combinacao, v.rompidas, v.barras) == (nlfg.VIGA, 1.2, "B", 1, len(vigas))
    assert (p.aproveitamento, p.combinacao, p.situacao) == (0.7, "A", nr.PASSA)
    assert p.rigidez_minima == pytest.approx(0.6) and p.rigidez_media == pytest.approx(0.7)
    assert m.contagem() == {nr.PASSA: 1, nr.NAO_PASSA: 1, nr.SEM_VERIFICACAO: 0} and not m.ok
    [ruim] = [t for t in m.trechos(v) if t.aproveitamento > 1.0]
    assert (ruim.combinacao, ruim.normal, ruim.my) == ("B", 10.0, 4.0)
    assert all(t.aproveitamento <= 1.0 for t in m.trechos(v, "A"))
    alturas = m.trechos(p)
    assert alturas[0].inicio == 0.0 and all(x.fim == pytest.approx(y.inicio) for x, y in zip(alturas, alturas[1:]))
    # sem verificação numa combinação e instável: não se atesta
    del r.combinacoes[1].aproveitamento[pilares[0]]
    r.combinacoes.append(nlfg.ResultadoCombinacao("C", erro="NLFG-INSTAVEL: C: x"))
    m = nr.montar(ed, [r])
    assert m.combinacoes[2].situacao == nr.INSTAVEL
    linha = next(e for e in m.elementos if e.tipo == nlfg.PILAR)
    assert linha.situacao == nr.SEM_VERIFICACAO and linha.aproveitamento is None


def test_janela(qtbot, resumo):
    idas = []
    j = JanelaPorticoNaoLinear(resumo, "E", ir_para=lambda *a: idas.append(a))
    qtbot.addWidget(j)
    assert j.combinacoes.topLevelItemCount() == len(resumo.combinacoes) + 1
    assert j.combinacoes.currentItem().text(0) == TODAS
    assert j.elementos.topLevelItemCount() == len(resumo.elementos)
    item, e = j.elementos.topLevelItem(0), resumo.elementos[0]
    assert item.text(0) == e.nome and item.text(1) == e.local
    trechos = resumo.trechos(e)
    assert j.trechos.topLevelItemCount() == len(trechos) == e.barras
    assert j.trechos.headerItem().text(3) == "N (tf)"
    assert j.trechos.topLevelItem(0).text(4) == f"{trechos[0].my / KN_POR_TF:.2f}".replace(".", ",")
    j.unidades.setCurrentIndex(1)
    assert j.trechos.headerItem().text(4) == "My (kN·m)"
    assert j.trechos.topLevelItem(0).text(4) == f"{trechos[0].my:.2f}".replace(".", ",")
    j.filtro.setCurrentIndex(1)
    assert j.elementos.topLevelItemCount() == sum(x.tipo == nlfg.PILAR for x in resumo.elementos)
    j.combinacoes.setCurrentItem(j.combinacoes.topLevelItem(1))
    nome = resumo.combinacoes[0].nome
    assert nome in j.titulo_elementos.text()
    assert {j.trechos.topLevelItem(k).text(2) for k in range(j.trechos.topLevelItemCount())} == {nome}
    j.elementos.itemDoubleClicked.emit(j.elementos.currentItem(), 0)
    atual = j.elementos.currentItem().data(0, 256)
    assert idas == [(atual.planta_id, atual.elemento_id)]
    j.so_fora.setChecked(True)
    assert j.elementos.topLevelItemCount() == sum(
        x.tipo == nlfg.PILAR and x.situacao != nr.PASSA for x in resumo.por_combinacao[nome])


def test_botao_usa_o_ultimo_global(qtbot, tmp_path, monkeypatch, caso, resumo):
    from estructo import processamento as prc
    from estructo_ui.janela_principal import JanelaPrincipal
    proj, ed, r, _s = caso
    j = JanelaPrincipal(QSettings(str(tmp_path / "pref.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(proj)
    assert j.registro.implementado("analise.nlfg")
    pedidos = []

    def processar(grupos, _titulo, edificio):
        pedidos.append(grupos)
        j.processamentos_pilares[edificio.id], j.processamentos_vigas = r.pilares, dict(r.vigas)
        j.assinaturas_global = {edificio.id: prc.assinaturas_da_analise(edificio, proj.criterios)}
        return r
    monkeypatch.setattr(j, "processar_global", processar)
    # sem fonte de resultado nesta sessão: processa e calcula de verdade, com a janela de andamento
    monkeypatch.setattr("estructo.execucao_global.processos_disponiveis", lambda _n=0: 1)
    janela = j.abrir_portico_nao_linear()
    qtbot.addWidget(janela)
    assert len(pedidos) == 1 and janela.isVisible()
    assert janela.resumo_nlfg.elementos == resumo.elementos
    # com o global em dia não processa de novo; com o modelo mudado, processa
    monkeypatch.setattr("estructo.analitico.nlfg_edificio.analisar", lambda *_a: caso[3])
    qtbot.addWidget(j.abrir_portico_nao_linear())
    assert len(pedidos) == 1
    j.assinaturas_global = {}
    qtbot.addWidget(j.abrir_portico_nao_linear())
    assert len(pedidos) == 2


def test_cancelar_em_segundo_plano(qtbot):
    """O botão «Cancelar» aceita o clique com o resto da tela barrado; quem para é o cálculo."""
    import time

    class Parou(Exception):
        pass

    def calculo(aviso):
        aviso(1, 10, "indo")
        fim = time.monotonic() + 20.0
        while time.monotonic() < fim:
            if aviso.cancelar():
                raise Parou
            time.sleep(0.01)

    def clicar():
        for w in QApplication.topLevelWidgets():
            if w.objectName() == "andamentoSegundoPlano" and w.isVisible():
                from PySide6.QtCore import Qt
                from PySide6.QtTest import QTest
                QTest.mouseClick(w.findChild(QPushButton), Qt.MouseButton.LeftButton)
                return
        QTimer.singleShot(50, clicar)
    QTimer.singleShot(50, clicar)
    inicio = time.monotonic()
    with pytest.raises(Parou):
        em_segundo_plano.executar(calculo, "x", None, com_aviso=True, cancelavel=True)
    assert time.monotonic() - inicio < 10.0
    # sem cancelar, devolve o resultado e a janela some
    assert em_segundo_plano.executar(lambda aviso: aviso.cancelar(), "x", None, com_aviso=True, cancelavel=True) is False
    assert not [w for w in QApplication.topLevelWidgets() if w.objectName() == "andamentoSegundoPlano" and w.isVisible()]


def test_forca_normal_fora_da_curva(resumo):
    from estructo_ui.janelas.portico_nao_linear import _aprov
    assert _aprov(math.inf) == "> 1 (N)" and _aprov(None) == "—" and _aprov(0.834) == "0,83"
