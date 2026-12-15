"""RR.10 (15/12/2026, OBRA-3): com o global feito e o modelo sem mudança, as janelas de consulta não resolvem de novo a
grelha nem o pórtico (pedido do Eng. Rodrigo, 15/12 04h02 UTC).

Oráculo de cada teste: o resultado de antes, calculado no próprio teste (`resolver_grelha` / `portico_resolvido`), é
o que a janela mostra; com o resultado do global à mão, a conta de antes não é chamada (trocada por uma que falha); sem
ele, a janela resolve como antes."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from estructo.vigas import processamento as vp

from test_fatia_laje_continuidade import caso_duas

pytestmark = pytest.mark.usefixtures("faixas_d444", "plastificado_antes_d2239")


@pytest.fixture(scope="module")
def grelha():
    proj, ed, ter = caso_duas(hv=0.60, peso_vigas=True, carga=2.0)
    return proj, ed, ter, vp.resolver_grelha(proj, ed, ter.id)


class _Principal(QWidget):
    """A janela principal com o resultado do último global (`_grelhas_do_global`, que confere as assinaturas)."""

    def __init__(self, projeto, grelhas):
        super().__init__()
        self.projeto, self._grelhas = projeto, grelhas
        self.pedidos = 0

    def _grelhas_do_global(self, edificio):
        self.pedidos += 1
        return dict(self._grelhas) if self._grelhas is not None else None


def _sem_resolver(monkeypatch):
    monkeypatch.setattr(vp, "resolver_grelha", lambda *a, **k: pytest.fail("resolveu a grelha de novo"))


def test_busca_pelos_pais_e_pelas_janelas_de_topo(qtbot, grelha):
    from estructo_ui import resultado_do_global as rg
    proj, ed, ter, proc = grelha
    principal = _Principal(proj, {ter.id: proc})
    qtbot.addWidget(principal)
    filho = QWidget(principal)
    assert rg.grelha_do_global(proj, ed, ter.id, filho) is proc
    assert rg.grelha_do_global(proj, ed, ter.id) is proc             # janela solta: pelas de topo do aplicativo
    assert rg.grelha_do_global(proj, ed, "outro") is None
    assert rg.grelha_do_global(object(), ed, ter.id, filho) is None  # outro projeto: nada
    principal._grelhas = None                                        # modelo mudou depois do global
    assert rg.grelha_do_global(proj, ed, ter.id, filho) is None


def test_visualizador_de_grelha_abre_com_a_do_global(qtbot, grelha, monkeypatch):
    from estructo_ui.janelas.visualizador_grelha import VisualizadorGrelha
    proj, ed, ter, proc = grelha
    principal = _Principal(proj, {ter.id: proc})
    qtbot.addWidget(principal)
    _sem_resolver(monkeypatch)
    v = VisualizadorGrelha(proj, ed, ter.id, parent=principal)
    assert v.proc is proc and principal.pedidos >= 1
    v.close()


def test_visualizador_de_grelha_sem_global_resolve_como_antes(qtbot, grelha, monkeypatch):
    from estructo_ui.janelas.visualizador_grelha import VisualizadorGrelha
    proj, ed, ter, proc = grelha
    principal = _Principal(proj, None)
    qtbot.addWidget(principal)
    chamadas = []
    original = vp.resolver_grelha
    monkeypatch.setattr(vp, "resolver_grelha", lambda *a, **k: chamadas.append(a) or original(*a, **k))
    v = VisualizadorGrelha(proj, ed, ter.id, parent=principal)
    assert len(chamadas) == 1
    assert v.proc.combinacoes == proc.combinacoes
    v.close()


def test_visualizador_de_esforcos_grelha_do_global(qtbot, grelha, monkeypatch):
    from estructo_ui.janelas.visualizador_esforcos import resolver_modelo
    proj, ed, ter, proc = grelha
    principal = _Principal(proj, {ter.id: proc})
    qtbot.addWidget(principal)
    _sem_resolver(monkeypatch)
    snap, res, combs, av = resolver_modelo(proj, ed, ter.id)
    assert snap is proc.snapshot and res is proc.resultados and combs == proc.combinacoes
    assert av == list(proc.avisos)


def test_faixas_das_lajes_com_a_do_global(qtbot, grelha, monkeypatch):
    from estructo_ui.janelas.faixas_lajes import JanelaFaixas
    proj, ed, ter, proc = grelha
    principal = _Principal(proj, {ter.id: proc})
    qtbot.addWidget(principal)
    _sem_resolver(monkeypatch)
    j = JanelaFaixas(proj, ed, ter.id, parent=principal)
    j.processamento()
    assert j._proc[ter.id] is proc
    j.close()


def test_protensao_copia_rasa_sem_mexer_no_global(qtbot, grelha):
    """A ação do editor de cabos usa uma cópia: as vigas que o cálculo das protendidas guarda não entram no global."""
    from estructo_ui.principal.tela_inicial import TelaInicialMixin as TelaInicial
    proj, ed, ter, proc = grelha
    principal = _Principal(proj, {ter.id: proc})
    qtbot.addWidget(principal)
    copia = TelaInicial._grelha_para_protensao(principal, ed, ter.id)
    assert copia is not proc and copia.snapshot is proc.snapshot and copia.vigas == proc.vigas
    copia.vigas["nova"] = object()
    assert "nova" not in proc.vigas
    principal._grelhas = None
    assert TelaInicial._grelha_para_protensao(principal, ed, ter.id) is None


def test_planta_de_cargas_usa_o_portico_completo_guardado(monkeypatch):
    """`portico_completo`: o guardado com os extras serve; o sem extras (visualizador) não; sem guardado resolve."""
    from estructo import execucao_global as eg
    from estructo.aplicacoes import pilares_do_modelo as pm
    eg.esquecer_porticos()
    monkeypatch.setattr(eg, "chave_do_portico", lambda p, e: "k")
    feitos = []

    def resolver(projeto, edificio, quem="pilares", extras=True, soltar_grelhas=False):
        r = pm.PorticoResolvido(("snap", {}, [], []))
        r.com_extras = extras
        feitos.append(extras)
        return r
    monkeypatch.setattr(pm, "portico_resolvido", resolver)
    leve = resolver(None, None, extras=False)
    eg.guardar_portico("k", leve)
    feitos.clear()
    completo = eg.portico_completo(None, None)                       # o leve não serve: resolve com os extras
    assert feitos == [True] and completo is not leve
    assert eg.portico_completo(None, None) is completo and feitos == [True]      # agora o guardado
    assert eg.portico_para_consulta(None, None) is completo          # e serve também ao visualizador
    eg.esquecer_porticos()


def test_portico_resolvido_marca_os_extras():
    from estructo.aplicacoes import pilares_do_modelo as pm
    from test_fatia_laje import caso
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    assert pm.portico_resolvido(proj, ed, "teste").com_extras is True
    assert pm.portico_resolvido(proj, ed, "teste", extras=False).com_extras is False
