"""MET.20z: a base cuja travessa a chapa de nó rasgou, ou cuja nervura ela tirou, não sai como verificada pela seção cheia (D-4500)."""
import sys
from pathlib import Path

import pytest

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_reforcos as rf
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import ligacoes_verificadas as lv
from estructo.aplicacoes import metalica_desenho as md
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import ligacoes_projeto as lgp

sys.path.insert(0, str(Path(__file__).parent))
from test_chapa_de_no_lancada_met20v import _Obra  # noqa: E402
from test_no_na_base_met20r import _bases, _leitura  # noqa: E402


def _dimensionada(nervuras, no_3d=True):
    """A base de P1 calculada com as nervuras inteiras e, com `no_3d`, posta no 3D, ainda sem a chapa de nó."""
    o = _Obra()
    o.e.barras_metalicas.remove(o.diagonal)                  # com ela, a prancha poria uma chapa de nó na conta
    x = lj.nova(lida := _leitura(o.p, o.e), _bases(lida, o.pilar.nome))
    p = gd.ler(x.entrada)
    if nervuras:
        rf.sugerir_na_base(p, nervuras)
    x.entrada = gd.guardar(p, x.entrada["limite"], x.entrada["vao"])
    x.entrada["casos"], x.origem = {"ELU 1": [-20.0, 1.0, 0.0, 0.0, 0.0, 0.0]}, lgp.DIGITADOS
    o.e.ligacoes_projeto = [lj.calcular(x)]
    if no_3d:
        o.fazer(il.importar(o.e, projeto=o.p).diferenca)
    o.e.barras_metalicas.append(o.diagonal)
    return o


def _situacao(o):
    return il.situacao(o.e, o.e.ligacoes_projeto[0], projeto=o.p)


@pytest.mark.parametrize("na_base", (True, False))
@pytest.mark.parametrize(("nervuras", "diz"), ((rf.TRAVESSAS, "rasga a travessa"), (rf.NA_ALMA, "tira uma nervura")))
def test_com_a_chapa_de_no_a_base_deixa_de_estar_verificada(nervuras, diz, na_base):
    """A chapa de nó que não se solda na placa não entra na entrada da base, e nada mais dizia que a conta não vale. Sem ela, a base volta a valer."""
    o = _dimensionada(nervuras)
    assert o.e.ligacoes_projeto[0].resultado["ok"] and _situacao(o).nome == il.NO_3D
    o.no(na_base=na_base)
    s = _situacao(o)
    assert s.nome == il.NAO_VERIFICADA and diz in s.motivo
    assert il.importar(o.e, projeto=o.p).fora == [("LG1", s.motivo)]
    y = lj.reler(_leitura(o.p, o.e), o.e.ligacoes_projeto[0], mudam_os_nos=True)
    assert il.situacao(o.e, y, projeto=o.p).nome == (il.A_DIMENSIONAR if na_base else il.NAO_VERIFICADA)            # solda na placa, ela entra na conta (MET.20zb)
    no = o.a(lm.NO)
    o.fazer(cm.apagar(o.e, [no.id, *no.criadas.values()]))
    assert _situacao(o).nome == il.NO_3D


@pytest.mark.parametrize(("nervuras", "sai"), ((rf.TRAVESSAS, True), (rf.NA_ALMA, True), (rf.NAS_MESAS, False)))
def test_a_base_que_ainda_nao_esta_no_3d(nervuras, sai):
    """A chapa de nó lançada antes da placa de base já diz o que vai acontecer com ela. A chapa está no plano da nervura da alma; as das mesas, noutro plano, ficam."""
    o = _dimensionada(nervuras, no_3d=False)
    o.no(na_base=False)
    assert (_situacao(o).nome == il.NAO_VERIFICADA) is sai
    assert bool(il.importar(o.e, projeto=o.p).fora) is sai


def test_as_travessas_escolhidas_depois_da_base_sem_elas_no_3d():
    o = _dimensionada("")
    o.no(na_base=False)
    x = o.e.ligacoes_projeto[0]
    p = gd.ler(x.entrada)
    rf.sugerir_na_base(p, rf.TRAVESSAS)
    x.entrada = {**gd.guardar(p, x.entrada["limite"], x.entrada["vao"]), "casos": x.entrada["casos"]}
    o.e.ligacoes_projeto = [lj.calcular(x)]
    assert o.e.ligacoes_projeto[0].resultado["ok"] and _situacao(o).nome == il.NAO_VERIFICADA


def test_sem_nervuras_nada_muda():
    o = _dimensionada("")
    o.no(na_base=False)
    assert il.nao_verificada(o.e, o.e.ligacoes_projeto[0]) == "" and _situacao(o).nome != il.NAO_VERIFICADA


def test_a_prancha_diz_o_motivo():
    o = _dimensionada(rf.TRAVESSAS)
    da_base = lambda: [v for v in md.montar(o.e, o.p.criterios).verificadas.values() if v.feitos or "chapa de nó" in v.falta]  # noqa: E731
    assert [v.feitos for v in da_base()] == [1]
    o.no(na_base=False)
    v, = da_base()
    assert not v.ok and v.no_quadro == lv.A_CONFERIR and v.no_titulo == ""
    todas = md.montar(o.e, o.p.criterios).verificadas
    diz = f"Com chapa de nó no lugar da nervura ou da travessa, sem cálculo: {v.detalhe}."
    assert not any(x.ok for x in todas.values()) and diz in lv.nota(todas) and diz in lv.aviso(todas)
    todas["Outro"] = lv.Verificacao("Outro", 1, 1, ("LG9",), 0.5)                      # com outra verificada, o motivo vai ao lado do nome
    assert f"{v.detalhe} (chapa de nó no lugar da nervura ou da travessa)" in lv.nota(todas)


def test_a_calculadora_nao_calcula_pela_secao_cheia(qtbot):
    pytest.importorskip("PySide6")
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.ligacoes_do_projeto import JanelaLigacoesDoProjeto
    o = _dimensionada(rf.TRAVESSAS)
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.definir_projeto(o.p)
    c = j.ligacoes.abrir(o.e.ligacoes_projeto[0].id).calc
    try:
        assert c.calcular() and c.resultado is not None
        dif = lm.lancar(o.e, lm.LigacaoMetalica("CN1", lm.NO, [o.pilar.id, o.diagonal.id], {"prender": lm.SOLDADA, "medidas": 5.0, "na_base": False}))
        assert j._executar_dominio(dif)  # noqa: SLF001
        j.ligacoes.mudou.emit()
        assert c.resultado is None and not c.calcular() and not c.ajustar() and c.resultado is None
        assert "Não verificada: a chapa de nó CN1 rasga a travessa" in c.erro.text() and "Não verificada: a chapa de nó CN1 rasga a travessa" in c.faixa.texto.text()
        w = JanelaLigacoesDoProjeto(j.ligacoes)
        linha = w.arvore.topLevelItem(0)
        assert linha.text(4) == "" and linha.text(5).startswith("Não verificada: a chapa de nó CN1 rasga a travessa") and "1 não verificada" in w.resumo.text()
        w.close()
        c.reforcos.como.setCurrentIndex(c.reforcos.como.findData(""))                  # sem as travessas não há o que rasgar
        assert c.calcular() and c.resultado is not None
    finally:
        j.ligacoes.fechar()
