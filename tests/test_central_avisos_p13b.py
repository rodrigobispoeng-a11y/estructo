"""P.13b (regra do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá): painel da Central de avisos e erros.

Casos montados à mão:
- Central com 3 avisos: C-09 (consistência, erro grave, P1), VIG-01 (vigas, erro, P1, ponto (2; 3)) e ESC-01 (escadas,
  aviso, P2, ponto (5; 1)). Os marcadores da Central são só os de fora da consistência, com lugar: VIG-01 ("erro") e
  ESC-01 ("aviso"); filtrados pelas plantas {P1}, só o VIG-01. Um aviso sem planta (do edifício) não vira marcador.
- Na janela: escada de 2,28 m com 8 espelhos de 0,175 e piso 0,28 → 6 pisos de 0,28 e o de ajuste 2,28 − 1,68 =
  0,60 m, fora da faixa 0,28–0,32: ESC-01 (aviso) no meio da linha, (31,14; 40).
"""
import pytest

from estructo import avisos as av
from estructo.modelo import elementos as el

from tests.test_lancamento import janela_planta  # noqa: F401


def _central():
    c = av.Central()
    c.registrar(av.CONSISTENCIA, [av.Aviso("C-09", av.ERRO_GRAVE, "E1 sem apoio.", "E1", av.CONSISTENCIA, "P1", (0, 0))])
    c.registrar(av.VIGAS, [av.Aviso("VIG-01", av.ERRO, "V1 não dimensionada.", "V1", av.VIGAS, "P1", (2.0, 3.0)),
                           av.Aviso("VIG-06", av.AVISO, "Edifício: aviso geral.", None, av.VIGAS)])
    c.registrar(av.ESCADAS, [av.Aviso("ESC-01", av.AVISO, "E2 fora do conforto.", "E2", av.ESCADAS, "P2", (5.0, 1.0))])
    return c


def test_marcadores_da_central():
    ms = av.marcadores_da_central(_central())
    assert [(m.codigo, m.severidade, m.pavimento_id, m.ponto, m.ids) for m in ms] == [
        ("VIG-01", "erro", "P1", (2.0, 3.0), ("V1",)), ("ESC-01", "aviso", "P2", (5.0, 1.0), ("E2",))]
    assert [m.codigo for m in av.marcadores_da_central(_central(), {"P1"})] == ["VIG-01"]


def test_painel_lista_filtra_e_resume(qtbot):
    from estructo_ui.central_avisos import PainelCentral
    p = PainelCentral()
    qtbot.addWidget(p)
    p.mostrar(_central(), {"P1": "Tipo", "P2": "Cobertura"})
    assert p.lista.topLevelItemCount() == 4
    assert [p.lista.topLevelItem(i).text(1) for i in range(4)] == ["C-09", "VIG-01", "ESC-01", "VIG-06"]
    assert p.resumo.text() == "1 erro(s) grave(s) · 1 erro(s) · 2 aviso(s)"
    assert p.lista.topLevelItem(1).text(4) == "Tipo"
    p.filtro_gravidade.setCurrentIndex(p.filtro_gravidade.findData(av.AVISO))
    assert [a.codigo for a in p.visiveis()] == ["ESC-01", "VIG-06"]
    p.filtro_origem.setCurrentIndex(p.filtro_origem.findData(av.VIGAS))
    assert [a.codigo for a in p.visiveis()] == ["VIG-06"]
    p.filtro_gravidade.setCurrentIndex(0)
    p.filtro_planta.setCurrentIndex(p.filtro_planta.findData("P1"))
    assert [a.codigo for a in p.visiveis()] == ["VIG-01"]
    p.mostrar(_central(), {"P1": "Tipo", "P2": "Cobertura"})     # reprocessar mantém os filtros
    assert [a.codigo for a in p.visiveis()] == ["VIG-01"]
    with qtbot.waitSignal(p.irPara) as sinal:
        p._ativar(p.lista.topLevelItem(0))
    assert sinal.args == ["P1", "V1"]


def test_central_na_janela(janela_planta):
    janela, planta, ed, tipo = janela_planta
    from estructo.modelo import comandos as cmd
    e1 = el.Escada("E1", pontos=[(30.0, 40.0), (32.28, 40.0)], espelho=0.175, piso=0.28, desnivel_inicio=1.40)
    assert janela._executar_dominio(cmd.criar(ed, e1, tipo.id))
    assert janela.atualizar_central()
    assert not janela.painel_central.isHidden()
    painel = janela.central_avisos
    esc01 = [a for a in painel.visiveis() if a.codigo == "ESC-01"]
    assert len(esc01) == 1 and "piso de ajuste (último) 60,0 cm" in esc01[0].mensagem
    assert esc01[0].ponto == pytest.approx((31.14, 40.0))
    # o marcador do ESC-01 aparece na planta do tipo
    assert any(m.codigo == "ESC-01" and m.ids == (e1.id,) for m in planta.marcadores_consistencia)
    # dois cliques na linha: a planta fica no pavimento e a escada selecionada
    linha = next(painel.lista.topLevelItem(i) for i in range(painel.lista.topLevelItemCount())
                 if painel.lista.topLevelItem(i).text(1) == "ESC-01")
    painel._ativar(linha)
    assert janela.pavimento_atual == tipo.id
    assert janela._selecao_3d == frozenset({e1.id})
    # pelo ribbon
    janela.painel_central.hide()
    janela.registro.executar("modelagem.central")
    assert not janela.painel_central.isHidden()
