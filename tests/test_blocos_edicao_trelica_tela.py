"""Q.8b4: tela de edição da treliça do bloco (aba «Edição da treliça» do visualizador) e o comando de domínio que tira
uma edição da lista. O equilíbrio da treliça editada tem oráculo próprio no Q.5e (`test_blocos_edicao_trelica`, tirantes
diagonais à mão); aqui se confere que a tela monta a mesma lista de operações, que ela vai ao modelo pelos comandos de
domínio (com desfazer) e que os nomes dos pilares na tela voltam ao id interno no modelo."""
from __future__ import annotations

import pytest

from estructo.fundacoes.blocos import edicao_trelica as et
from tests.test_blocos_edicao_trelica import DIAGONAIS


def _tirantes(v):
    m = v.resultado.modelo
    return {frozenset((m.nos[r.barra.i].id, m.nos[r.barra.j].id)) for r in v.resultado.barras
            if r.barra.tipo == "tirante" and r.barra.ativa}


@pytest.mark.parametrize("ref, esperado", [
    ("p-12", "P1"), ("p-12.3", "P1.3"), ("A.p-12.1", "A.P1.1"), ("S.E3", "S.E3"), ("E1.Mx", "E1.Mx"),
    ("p-123.2", "P10.2"),                       # o id mais longo ganha (p-12 × p-123)
    ("p-1", "p-1"),                             # sem dono no mapa, igual
])
def test_traduzir_ref(ref, esperado):
    mapa = {"p-12": "P1", "p-123": "P10"}
    assert et.traduzir_ref(ref, mapa) == esperado


def test_traduzir_ida_e_volta():
    mapa = {"p-12": "P1"}
    e = (et.EdicaoBarra("desligar", "p-12", "E1", "biela"), et.EdicaoBarra("acrescentar", "E1", "E3", "tirante"))
    ida = et.traduzir(e, mapa)
    assert ida[0].de == "P1" and ida[1] == e[1]
    assert et.traduzir(ida, {v: k for k, v in mapa.items()}) == e


def test_comando_remover_edicao_com_desfazer():
    from estructo.modelo import comandos as cm
    from estructo.modelo import comandos_modelador as cmd
    from tests.test_blocos_edicao_trelica import _caso_dominio
    proj, ed, _fund, b, _p = _caso_dominio()
    hist = cm.Historico(proj)
    ids = [e.id for e in b.estacas]
    for de, para in ((ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[3])):
        hist.executar(cmd.editar_trelica_bloco(ed, b.id, "desligar", de, para, "tirante"))
    hist.executar(cmd.remover_edicao_trelica(ed, b.id, 1))
    assert [(e["de"], e["para"]) for e in b.edicao_trelica] == [(ids[0], ids[1]), (ids[2], ids[3])]
    hist.desfazer()                                          # volta no mesmo lugar
    assert [(e["de"], e["para"]) for e in b.edicao_trelica] == [(ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[3])]
    with pytest.raises(cm.ComandoRecusado, match="não há a edição 4"):
        cmd.remover_edicao_trelica(ed, b.id, 3)


def _visualizador(qtbot):
    """Bloco de 4 estacas do Q.5e (`bloco_quatro`) com só a carga vertical centrada: com momento e força horizontal
    (o `exemplo()` da tela), só as diagonais não fecham com bielas comprimidas, e a tela diz isso nos avisos."""
    from estructo.fundacoes.blocos import cargas as cg
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo_ui.blocos.visualizador import VisualizadorBloco
    from tests.test_blocos_bielas import bloco_quatro
    combs, _ = cg.gerar([cg.CasoCarga("G", cg.PERMANENTE, {"P1": Esforcos(N=1400.0)})], finalidades=(cg.ELU,))
    v = VisualizadorBloco(bloco_quatro(), combs)
    qtbot.addWidget(v)
    return v


def test_aba_monta_as_diagonais_e_volta_a_automatica(qtbot):
    """Os seis passos do oráculo do Q.5e (desligar os quatro tirantes de lado, acrescentar as duas diagonais) dados pela
    tela: a treliça fica só com as diagonais; remover a última edição tira uma diagonal; voltar à automática repõe os
    quatro lados."""
    v = _visualizador(qtbot)
    lados = {frozenset(p) for p in (("E1", "E2"), ("E2", "E3"), ("E3", "E4"), ("E4", "E1"))}
    assert lados <= _tirantes(v)
    for e in DIAGONAIS:
        v.ed_acao.setCurrentIndex(v.ed_acao.findData(e.acao))
        v.ed_tipo.setCurrentIndex(v.ed_tipo.findData(e.tipo))
        v.ed_de.setCurrentText(e.de)
        v.ed_para.setCurrentText(e.para)
        assert v.aplicar_edicao()
    assert v.bloco.edicao_trelica == DIAGONAIS
    assert v.ed_lista.count() == 6 and v.abas.tabText(v.abas.indexOf(v.aba_edicao)) == "Edição da treliça (6)"
    assert not (lados & _tirantes(v))
    assert {frozenset(("E1", "E3")), frozenset(("E2", "E4"))} <= _tirantes(v)
    assert v.resultado.residuo == pytest.approx(0, abs=1e-6)
    f = [r.forca for r in v.resultado.barras if r.barra.tipo == "tirante" and r.barra.ativa]
    assert len(f) == 2 and f[0] == pytest.approx(f[1], rel=1e-6) and f[0] > 0      # simetria das duas diagonais
    v.ed_lista.setCurrentRow(0)                 # tira «desligar E1–E2»: o tirante de lado volta, as diagonais ficam
    assert v.remover_edicao()
    assert len(v.bloco.edicao_trelica) == 5 and v.bloco.edicao_trelica == DIAGONAIS[1:]
    assert frozenset(("E1", "E2")) in _tirantes(v) and frozenset(("E2", "E4")) in _tirantes(v)
    assert v.remover_edicao()                   # sem escolha, a última: sem a diagonal E2–E4, vira mecanismo
    assert v.resultado is None and len(v.bloco.edicao_trelica) == 4
    avisos = [v.lista_avisos.item(i).text() for i in range(v.lista_avisos.count())]
    assert any(a.startswith("Bielas e tirantes:") for a in avisos)
    assert v.limpar_edicao()
    assert v.bloco.edicao_trelica == () and lados <= _tirantes(v)
    assert not v.ed_limpar.isEnabled()


def test_extremo_invalido_nao_muda_nada(qtbot):
    from estructo_ui.blocos.visualizador import exemplo
    v = exemplo()
    qtbot.addWidget(v)
    v.ed_de.setCurrentText("E99")
    v.ed_para.setCurrentText("E1")
    assert not v.aplicar_edicao()
    assert "E99" in v.ed_erro.text() and v.bloco.edicao_trelica == ()
    v.ed_acao.setCurrentIndex(v.ed_acao.findData("acrescentar"))      # acrescentar sem tipo
    v.ed_de.setCurrentText("E1")
    assert not v.aplicar_edicao() and "tipo" in v.ed_erro.text()


def test_barra_escolhida_preenche_e_desliga(qtbot):
    v = _visualizador(qtbot)
    assert not v.ed_desligar.isEnabled()
    k = next(i for i in range(v.tab_barras.rowCount()) if v.tab_barras.item(i, 0).text() == "Biela")
    v.tab_barras.selectRow(k)
    de, para, tipo = v._barra_destacada()
    assert (v.ed_de.currentText(), v.ed_para.currentText(), v.ed_tipo.currentData()) == (de, para, "biela")
    assert v.ed_desligar.isEnabled() and v.desligar_escolhida()
    assert v.bloco.edicao_trelica == (et.EdicaoBarra("desligar", de, para, "biela"),)
    m = v.resultado.modelo
    assert all(not r.barra.ativa for r in v.resultado.barras
               if r.barra.tipo == "biela" and {m.nos[r.barra.i].id, m.nos[r.barra.j].id} == {de, para})
    assert v.resultado.residuo == pytest.approx(0, abs=1e-6)


def test_treliça_que_nao_fecha_mostra_o_motivo(qtbot):
    """Só as diagonais com momento e força horizontal (o exemplo da tela) não fecham: a tela não cai, a edição fica na
    lista e o motivo vai aos avisos."""
    from dataclasses import replace
    from estructo_ui.blocos.visualizador import exemplo
    v = exemplo()
    qtbot.addWidget(v)
    v.bloco = replace(v.bloco, edicao_trelica=DIAGONAIS)
    v.atualizar()
    assert v.resultado is None and v.ed_lista.count() == 6
    avisos = [v.lista_avisos.item(i).text() for i in range(v.lista_avisos.count())]
    assert any(a.startswith("Bielas e tirantes:") and "editar a treliça" in a for a in avisos)


from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_edicao_vai_ao_modelo_com_o_id_do_pilar_e_desfaz(janela_planta):
    """Na janela do bloco do modelo, a edição passa pelo comando de domínio: o modelo guarda o id interno do pilar (a
    tela mostra P1), a lista da tela é a do modelo e o desfazer da janela principal tira a edição."""
    from estructo.fundacoes.blocos.contrato import Esforcos
    janela, _planta, ed, _tipo = janela_planta
    fund = next(p for p in ed.pavimentos if p.nome == "Fundação")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(fund.id))
    p1 = next(p for p in ed.pilares if p.nome == "P1")
    assert janela.lancar_bloco(lambda d: True)
    janela._selecionar_do_3d(frozenset({p1.id}))
    assert janela.concluir_bloco()
    (b,) = fund.blocos
    janela._selecionar_do_3d(frozenset({b.id}))
    j = janela.calcular_bloco_selecionado({(p1.id, "G"): Esforcos(N=1000.0)})
    v = j.visualizador
    assert v.persistir_edicao is not None
    est = b.estacas[0].id
    v.ed_acao.setCurrentIndex(v.ed_acao.findData("desligar"))
    v.ed_de.setCurrentText("P1")
    v.ed_para.setCurrentText(est)
    assert v.aplicar_edicao()
    assert b.edicao_trelica == [{"acao": "desligar", "de": p1.id, "para": est, "tipo": ""}]
    assert v.bloco.edicao_trelica == (et.EdicaoBarra("desligar", "P1", est),)
    assert j.contrato.edicao_trelica == v.bloco.edicao_trelica       # Calcular de novo mantém a edição
    janela.pilha_desfazer.undo()
    assert b.edicao_trelica == []
    j.close()


def test_rotulos_das_setas_do_3d_em_tf(qtbot):
    """Regra do Eng. Rodrigo: tf em todas as telas, kN só interno. N = 1,4 · 1400 = 1960 kN = 1960 / 9,80665 =
    199,87 tf (à mão), no rótulo da seta do pilar. A reação da estaca leva o peso próprio da ELU1 (1,4·PP, mesma unidade
    da planta): só se confere que vem em tf e é a da planta."""
    from estructo import unidades as un
    un.definir_apresentacao(un.PERFIS["TQS"])
    try:
        v = _visualizador(qtbot)
        textos = [s.rotulo for s in v.vista3d.cena.setas]
        assert "P1: N = 199,9 tf" in textos
        e1 = un.formatar_grandeza(v.planta.reacoes["E1"], "forca", com_unidade=True)
        assert any(t.startswith(f"E1: {e1}") and t.endswith("(c/ PP)") for t in textos)
        assert not any("kN" in t for t in textos)
    finally:
        un.definir_apresentacao()
