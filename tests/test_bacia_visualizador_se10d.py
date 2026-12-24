"""SE.10d: a bacia de recalques do edifício no visualizador de esforços. O oráculo é a conta direta da SE.10 (`bacia.calcular` sem `preparar`),
conferida à mão em `test_bacia_edificio_se10`."""
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.analitico.solver.nucleo import Mecanismo
from estructo.analitico.solver.snapshot import Bloqueado
from estructo.fundacoes.blocos import cargas as cb
from estructo.fundacoes.interacao import bacia as ba
from estructo.fundacoes.interacao import modelo_conjunto as mc
from estructo.modelo.elementos import EstacaRadier, VigaAlavanca
from estructo_ui.janelas import bacia_visualizador as bv
from tests.test_bacia_edificio_se10 import APERTADOS, PP, com_sapatas, recalque
from tests.test_modelo_conjunto_se7 import resolver
from tests.test_radier_vizinhas_se10c import edificio as edificio_radier

CARGAS = [300.0, 600.0, 200.0]


def _pares(b):
    return [(d.distorcao.a, d.distorcao.b, d.combinacao, d.modelo) for d in b.distorcoes]


def _mapa_igual(b, a):
    """Nas linhas do mapa `a`, que o mapa `b` tem, mais as do retângulo das fundações."""
    i, j = (np.abs(novas[:, None] - velhas).argmin(axis=0) for novas, velhas in ((b.xs, a.xs), (b.ys, a.ys)))
    assert b.xs[i] == pytest.approx(a.xs) and b.ys[j] == pytest.approx(a.ys)
    assert b.w[np.ix_(j, i)] == pytest.approx(a.w, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize("bloco", (True, False))
def test_preparado_igual_a_conta_direta(bloco):
    """Cada combinação de serviço, a envoltória e cada modelo de molas: os mesmos recalques, pares e mapa da conta feita uma a uma."""
    _ed, _p, direto = com_sapatas(CARGAS, bloco=bloco)
    _ed, _p, pronto = com_sapatas(CARGAS, bloco=bloco)
    ba.preparar(pronto)
    servico = [c.nome for c in ba.de_servico(pronto)]
    assert "CAR1" in servico and all(c.finalidade != cb.ELU for c in ba.de_servico(pronto))
    for combinacao in (None, *servico):
        for molas in (None, *pronto.modelos):
            a, b = ba.calcular(direto, combinacao, molas), ba.calcular(pronto, combinacao, molas)
            assert [p.ponto.w for p in b.pilares] == pytest.approx([p.ponto.w for p in a.pilares], rel=1e-12)
            assert [(p.combinacao, p.modelo) for p in b.pilares] == [(p.combinacao, p.modelo) for p in a.pilares]
            assert len(b.distorcoes) == len(a.distorcoes) == 2
            assert [d.distorcao.dw for d in b.distorcoes] == pytest.approx([d.distorcao.dw for d in a.distorcoes], rel=1e-9)
            _mapa_igual(b, a)


def test_folga_apara_o_mapa_sem_mudar_os_recalques():
    """Nos pontos que o mapa largo tem, o recalque é o da conta direta naquele ponto; as bordas caem na folga pedida."""
    _ed, _p, m = com_sapatas(CARGAS, bloco=False)
    ba.preparar(m)
    perto, largo = ba.calcular(m, "CAR1", None, 0.0), ba.calcular(m, "CAR1", None, 30.0)
    assert (perto.xs[0], perto.xs[-1], perto.ys[0], perto.ys[-1]) == pytest.approx((-1.0, 9.0, -1.0, 1.0))
    assert (largo.xs[0], largo.xs[-1], largo.ys[0], largo.ys[-1]) == pytest.approx((-31.0, 39.0, -31.0, 31.0))
    assert recalque(perto) == recalque(largo)
    r = ba._recalques(m, "CAR1", None)
    direto = ba._no_terreno(m, r, largo.xs, largo.ys)[3].max(axis=0).reshape(largo.w.shape)
    assert largo.w == pytest.approx(direto, rel=1e-9, abs=1e-12)
    # entre as linhas largas a interpolação erra pouco: com 6 m, menos de 2 % do maior recalque
    meio = ba.calcular(m, "CAR1", None, 6.0)
    direto = ba._no_terreno(m, r, meio.xs, meio.ys)[3].max(axis=0).reshape(meio.w.shape)
    assert np.abs(meio.w - direto).max() < 0.02 * direto.max()


@pytest.mark.parametrize("modelo, opcoes", (("VI", {}), ("IV", {}), ("VI", {"estacas": True}), ("VI", {"sem_sapatas": True})))
def test_preparado_com_radier(modelo, opcoes):
    """Com o radier o recalque salta no contorno dele: ponto a ponto, o mapa preparado é o da conta direta, também rente às fundações."""
    projeto, ed = edificio_radier(modelo)
    fund = ed.pavimentos[0]
    if "estacas" in opcoes:
        projeto, ed = edificio_radier(modelo, estacas=[EstacaRadier(f"E{x}", x=x, y=3.4, diametro=0.4, comprimento=8.0) for x in (3.3, 6.6)])
    if "sem_sapatas" in opcoes:
        fund.sapatas.clear()
    m = mc.calcular(projeto, ed)
    direto = ba.calcular(m, "CAR1")
    m._guardados.clear()
    ba.preparar(m)
    b = ba.calcular(m, "CAR1")
    assert recalque(b) == pytest.approx(recalque(direto), rel=1e-9)
    _mapa_igual(b, direto)
    rente = ba.calcular(m, "CAR1", None, 0.0)
    conta = ba._no_terreno(m, ba._recalques(m, "CAR1", None), rente.xs, rente.ys)[3].max(axis=0).reshape(rente.w.shape)
    assert rente.w == pytest.approx(conta, rel=1e-9, abs=1e-12) and rente.w.min() >= 0.0


def test_viga_alavanca_na_carga_das_bases():
    """Bastos (2019), 1.10, à mão: N1 = 500 kN, ℓ = 5 m, e = 0,5 m: ΔN = 500·5/4,5 − 500 = 55,56 kN na divisa; no equilíbrio, −ΔN/2 = −27,78 kN."""
    ed, projeto, _m = com_sapatas([500.0, 600.0], bloco=False, dist=5.0)
    fund = ed.pavimentos[0]
    s1, s2 = fund.sapatas
    s1.origem = (0.5, 0.0)
    fund.vigas_alavanca.append(VigaAlavanca("VA1", sapata_divisa=s1.id, equilibrio=s2.id))
    m = mc.calcular(projeto, ed, resolver({"PP": [(0.0, 500.0), (0.0, 600.0)], "Variável": [(0.0, 0.0)] * 2}))
    assert [a.cargas["CAR1"][0] for a in m.rasas.apoios] == pytest.approx([500.0 + 55.5556 + PP, 600.0 - 27.7778 + PP], abs=1e-3)


def _visualizador(monkeypatch, qtbot, cargas=CARGAS, **opcoes):
    from estructo_ui.janelas.visualizador_esforcos import VisualizadorEsforcos
    ed, projeto, m = com_sapatas(cargas, **opcoes)
    vezes = []
    monkeypatch.setattr(mc, "calcular", lambda *_a, **_k: vezes.append(1) or m)
    j = VisualizadorEsforcos(projeto, ed, "", "My", em_segundo_plano=False)
    qtbot.addWidget(j)
    j.vezes = vezes
    return j, m


@pytest.fixture(autouse=True)
def _sem_modelo_guardado():
    mc._ULTIMO.clear()
    yield
    mc._ULTIMO.clear()


def _celulas(j, coluna):
    return [j.tabela.item(i, coluna).text() for i in range(j.tabela.rowCount())]


def test_botao_mostra_a_bacia_da_interacao(monkeypatch, qtbot):
    j, m = _visualizador(monkeypatch, qtbot)
    assert j.acao_recalques.isEnabled()
    j.acao_recalques.setChecked(True)
    for k in ("bacia", "isolinhas", "fundacoes", "distorcoes", "valores", "legenda"):
        assert j._atores.get(k), k
    esperado = ba.calcular(m)
    assert recalque(j.recalques.bacia) == recalque(esperado) and _pares(j.recalques.bacia) == _pares(esperado)
    assert j.tabela.rowCount() == 3 + 2 and sorted(_celulas(j, 0)[:3]) == ["P1", "P2", "P3"]
    assert "Recalques • Envoltória característica" in j.titulo_dados.text() and "TQS" not in j.titulo_dados.text()
    dados = [j.combinacao_bacia.itemData(i) for i in range(j.combinacao_bacia.count())]
    assert dados == [None, *(c.nome for c in ba.de_servico(m))] and not any(d and d.startswith("ELU") for d in dados)
    assert j.combinacao_solo.isHidden() and not j.opcoes_bacia.isHidden()
    for k in ("laje", "viga", "pilar"):                                  # não riscam o mapa
        assert not any(a.GetVisibility() for a in j.vista._atores_analiticos.get(k, []))


def test_troca_de_combinacao_folga_e_valores(monkeypatch, qtbot):
    j, m = _visualizador(monkeypatch, qtbot)
    j.acao_recalques.setChecked(True)
    nome = ba.de_servico(m)[-1].nome
    j.combinacao_bacia.setCurrentIndex(j.combinacao_bacia.findData(nome))
    assert j.recalques.bacia.combinacao == nome and nome in j.titulo_dados.text()
    assert recalque(j.recalques.bacia) == recalque(ba.calcular(m, nome))
    assert set(_celulas(j, 6)) == {nome}
    antes = _celulas(j, 2)
    j.folga_recalques.setValue(0)
    assert j.recalques.bacia.xs[0] == pytest.approx(min(x for c in ba.contornos(m) for x, _y in c)) and _celulas(j, 2) == antes
    poucos = len(j._atores["valores"])
    j.modo_valores = "todos"
    j._desenhar_diagramas()
    assert len(j._atores["valores"]) == 3 + 2 >= poucos
    j.modo_valores = "nenhum"
    j._desenhar_diagramas()
    assert not j._atores["valores"]


def test_religar_nao_calcula_de_novo_e_o_solo_desliga(monkeypatch, qtbot):
    j, _m = _visualizador(monkeypatch, qtbot)
    j.acao_recalques.setChecked(True)
    j.acao_recalques.setChecked(False)
    assert "bacia" not in j._atores and j.opcoes_bacia.isHidden()
    j.acao_recalques.setChecked(True)
    assert len(j.vezes) == 1 and j._atores["bacia"]
    j.acao_tensoes_solo.setChecked(True)                                 # um desliga o outro
    assert not j.acao_recalques.isChecked()


def test_clique_no_pilar_acende_o_nome_e_a_linha(monkeypatch, qtbot):
    j, _m = _visualizador(monkeypatch, qtbot)
    j.acao_recalques.setChecked(True)
    p2 = next(p for p in j.edificio.pilares if p.nome == "P2")
    rotulos = j._atores["valores"]
    j.escolher(p2.id)
    assert j._atores["valores"] is rotulos                               # só a cor muda
    [aceso] = [r for r in rotulos if r.GetTextProperty().GetColor() == pytest.approx(bv.COR_SELECAO)]
    assert aceso.GetInput().startswith("P2")
    assert j.tabela.item(j.tabela.selectedIndexes()[0].row(), 0).text() == "P2"


def test_o_que_nao_atende_sai_em_vermelho(monkeypatch, qtbot):
    j, _m = _visualizador(monkeypatch, qtbot, [900.0, 300.0], bloco=False, criterios=APERTADOS)
    j.acao_recalques.setChecked(True)
    assert [(a.ok, a.pares, a.GetProperty().GetColor()) for a in j._atores["distorcoes"]] == [(False, 1, pytest.approx(bv.COR_FALHA))]
    assert "1 par não atende" in j.titulo_dados.text() and "1/2.000 e 2 mm" in j.titulo_dados.text()
    assert j.tabela.item(j.tabela.rowCount() - 1, 0).foreground().color().name() == "#d32f2f"
    par = next(r for r in j._atores["valores"] if not getattr(r, "donos", ()))
    assert "mm" in par.GetInput() and "1/" in par.GetInput()             # as duas falham, as duas aparecem


def test_nomes_e_camadas_nao_trazem_as_barras_de_volta(monkeypatch, qtbot):
    j, _m = _visualizador(monkeypatch, qtbot)
    j.acao_recalques.setChecked(True)
    for muda in (j._nomes_mudaram, j._camadas_mudaram):
        muda()
        barras = [a for k in ("laje", "viga", "pilar") for a in j.vista._atores_analiticos.get(k, [])]
        assert barras and not any(a.GetVisibility() for a in barras)
    j.acao_recalques.setChecked(False)
    assert any(a.GetVisibility() for a in j.vista._atores_analiticos["pilar"])


@pytest.mark.parametrize("erro", (ValueError, Mecanismo, Bloqueado))
def test_sem_resultado_diz_por_que(monkeypatch, qtbot, erro):
    j, _m = _visualizador(monkeypatch, qtbot)

    def falha(*_a, **_k):
        texto = "o edifício não tem sondagem."
        raise erro([SimpleNamespace(codigo="S-1", mensagem=texto)] if erro is Bloqueado else texto)
    monkeypatch.setattr(mc, "calcular", falha)
    j.acao_recalques.setChecked(True)
    assert "Recalques não calculados: " in j.titulo_dados.text() and "o edifício não tem sondagem." in j.titulo_dados.text() and "bacia" not in j._atores
    assert not j.acao_recalques.isChecked()


def test_folga_padrao():
    """A maior entre 5 m e metade da maior dimensão da planta."""
    def modelo(bx, by):
        lugar = SimpleNamespace(contorno=((0.0, 0.0), (bx, 0.0), (bx, by), (0.0, by)))
        return SimpleNamespace(elementos=(), rasas=SimpleNamespace(apoios=[lugar], radiers=[]))
    assert bv.margem_padrao(modelo(6.0, 4.0)) == 5 and bv.margem_padrao(modelo(30.0, 24.0)) == 15


def test_usa_o_que_o_global_ou_a_janela_da_interacao_ja_calculou(monkeypatch, qtbot):
    from estructo_ui.principal.processamento import ProcessamentoMixin
    j, m = _visualizador(monkeypatch, qtbot)
    principal = SimpleNamespace(projeto=j.projeto)
    ProcessamentoMixin._marcar_recalques(principal, j.edificio, m)
    j.acao_recalques.setChecked(True)
    assert not j.vezes and j.recalques.modelo is m
    j.acao_recalques.setChecked(False)
    j.edificio.pavimentos[0].sondagens[0].nspt[0] = (1.0, 40.0)          # o projeto mudou: calcula
    j.acao_recalques.setChecked(True)
    assert len(j.vezes) == 1


def test_portico_da_fundacao_tem_sempre_a_mesma_chave():
    """Antes o critério de passagem ganhava um id novo a cada vez, e o pórtico guardado não servia nunca."""
    from estructo.execucao_global import chave_do_portico
    ed, projeto, _m = com_sapatas(CARGAS)
    projeto.criterios = [c for c in projeto.criterios if c.chave != mc.BASE_DO_PORTICO]
    a, b = (chave_do_portico(mc.com_fundacao_discretizada(projeto, ed), ed) for _ in range(2))
    assert a is not None and a == b != chave_do_portico(projeto, ed)
    ed, projeto, _m = com_sapatas(CARGAS, bloco=False)
    assert mc.com_fundacao_discretizada(projeto, ed) is projeto          # sem blocos é o pórtico do global


def test_cancelar(monkeypatch, qtbot):
    """O cálculo para no ponto de parada seguinte, o botão desliga e nada fica guardado."""
    from estructo_ui.janelas import em_segundo_plano
    j, _m = _visualizador(monkeypatch, qtbot)
    monkeypatch.setattr(mc, "calcular", lambda *_a, checar, **_k: checar())
    j._segundo_plano, pedidos = True, []

    def executar(funcao, *_a, **opcoes):
        pedidos.append(opcoes)
        return funcao(SimpleNamespace(cancelar=lambda: True))
    monkeypatch.setattr(em_segundo_plano, "executar", executar)
    j.acao_recalques.setChecked(True)
    assert pedidos == [{"com_aviso": True, "cancelavel": True}]
    assert not j.acao_recalques.isChecked() and "bacia" not in j._atores and not mc._ULTIMO


def test_cancelar_encerra_os_processos(monkeypatch):
    from concurrent.futures import Future

    from estructo import execucao_global as eg
    from estructo import processos_trabalho as pt
    encerrados, voltas = [], []
    monkeypatch.setattr(eg, "_portico_com_grelhas_em_paralelo", lambda *_a, **_k: Future())      # nunca termina
    monkeypatch.setattr(pt, "encerrar_processos", lambda ex: encerrados.append(ex))

    def checar():
        voltas.append(1)
        if len(voltas) == 2:
            raise eg.Cancelado
    with pytest.raises(eg.Cancelado):
        eg._portico_em_processos(None, None, 1, checar)
    assert len(encerrados) == 1 and len(voltas) == 2
