"""VI.10e7: a rampa pela tela: a janela, os cliques nas duas plantas, a prévia, o U, o painel e a repetição do comando.

Fora do edifício do exemplo (x de 60 a 65 m): pé em x = 60,00 na Fundação (−1,00) e patamar LP no nível auxiliar 9 do Térreo,
desnível 0,40, com a borda em x = 63,00: a rampa sobe 0,60 m em 3,00 m = 20 %."""
import pytest

pytest.importorskip("PySide6")

from estructo.modelo import NivelAuxiliar                                   # noqa: E402
from estructo.modelo import elementos as el                                  # noqa: E402
from estructo.modelo.niveis import NivelVinculado as N                       # noqa: E402
from estructo_ui.janelas import elementos as jel                             # noqa: E402
from estructo_ui.janelas.lancamento_rampa import DadosRampa, DialogoRampa    # noqa: E402
from tests.test_lancamento import janela_planta                              # noqa: E402,F401


def _preparar(ed):
    pavs = sorted(ed.pavimentos, key=lambda p: p.cota)
    ter = next(p for p in pavs if p.nome == "Térreo")
    ter.niveis_auxiliares.append(NivelAuxiliar(9, 0.40, "Patamar"))
    ter.lajes.append(el.Laje("LP", id="LP", contorno=[(63.0, 0.0), (65.0, 0.0), (65.0, 1.5), (63.0, 1.5)], espessura=0.12,
                             nivel_auxiliar=9))
    return pavs[pavs.index(ter) - 1], ter


def _rampa(ter):
    return next(x for x in ter.lajes if x.rampa)


def test_retangular_em_tres_cliques(janela_planta):
    janela, planta, ed, _tipo = janela_planta
    fund, ter = _preparar(ed)
    assert janela.comecar_rampa(DadosRampa(N(fund.id), N(ter.id, 0.0, 9), "Retangular", 0.15, 1.0, 3.0))
    assert planta.pavimento_ativo == fund.id and planta.comando == "rampa"
    planta.ponto_escolhido((60.0, 0.0))
    assert planta.pavimento_ativo == fund.id
    planta.ponto_escolhido((60.0, 1.5))
    assert planta.pavimento_ativo == ter.id and planta.comando == "rampa"               # sozinha à planta do topo
    assert planta.pontos_em_andamento() == [(60.0, 0.0), (60.0, 1.5)]
    assert planta.forma_da_rampa(planta.pontos_em_andamento(), (62.0, 9.0)) == [(60, 0), (60, 1.5), (62, 1.5), (62, 0)]
    planta.ponto_escolhido((62.95, 0.6))
    r = _rampa(ter)
    assert r.contorno == [(60, 0), (60, 1.5), (63, 1.5), (63, 0)] and r.rampa == pytest.approx([1.0, 1.0, 0.4, 0.4])
    assert r.espessura == 0.15 and [(c.natureza, c.valor) for c in r.cargas] == [("Permanente", 1.0), ("Variável", 3.0)]
    assert r.rampa_apoiada == [True, False] and r.nivel_fim == N(None, 0.0, 9)
    assert planta.comando != "rampa" and planta.fluxo_escada is None
    assert "20,0 % em 3,00 m" in janela.statusBar().currentMessage() and "ligado a LP" in janela.statusBar().currentMessage()
    janela.pilha_desfazer.undo()
    assert not any(x.rampa for x in ter.lajes)


def test_poligonal_com_u_e_enter(janela_planta):
    janela, planta, ed, _tipo = janela_planta
    fund, ter = _preparar(ed)
    janela.comecar_rampa(DadosRampa(N(fund.id), N(ter.id, 0.0, 9), "Poligonal"))
    for q in ((60.0, 0.0), (60.0, 1.5)):
        planta.ponto_escolhido(q)
    planta.desfazer_ponto()
    assert planta.pavimento_ativo == fund.id and planta.pontos_em_andamento() == [(60.0, 0.0)]      # volta à planta do pé
    planta.ponto_escolhido((60.0, 1.5))
    planta.ponto_escolhido((62.0, 1.5))
    planta.botao_direito(None)
    assert not any(x.rampa for x in ter.lajes)                                          # três vértices ainda não fecham
    for q in ((63.0, 1.0), (63.0, 0.0)):
        planta.ponto_escolhido(q)
    planta.botao_direito(None)
    assert _rampa(ter).rampa == pytest.approx([1.0, 1.0, 0.6, 0.4, 0.4])               # canto cortado a 2/3: 1,00 − 0,40


def test_recusada_deixa_corrigir(janela_planta):
    janela, planta, ed, _tipo = janela_planta
    fund, ter = _preparar(ed)
    janela.comecar_rampa(DadosRampa(N(fund.id), N(ter.id, 0.0, 9)))
    for q in ((60.0, 0.0), (60.0, 1.5), (64.0, 0.6)):
        planta.ponto_escolhido(q)
    assert "entra na LP" in janela.statusBar().currentMessage() and planta.comando == "rampa"
    planta.ponto_escolhido((63.0, 0.6))
    assert _rampa(ter).contorno[2][0] == 63.0


def test_dialogo(janela_planta, qtbot):
    janela, _planta, ed, _tipo = janela_planta
    fund, ter = _preparar(ed)
    d = DialogoRampa(ed, ter.id)
    qtbot.addWidget(d)
    assert d.dados() == DadosRampa(None, N(ter.id), "Retangular", 0.12, 0.0, 0.0)
    assert "dois cantos do pé" in d.nota.text()
    d.campo_inicio.definir_valor(f"{ter.id}#9")                                         # o pé no patamar e o topo no térreo
    d._aplicar()
    assert d.result() == d.DialogCode.Accepted
    d = DialogoRampa(ed, fund.id)
    qtbot.addWidget(d)
    d.campo_inicio.definir_valor(ter.id)
    d._aplicar()
    assert "abaixo" in d.erro.text() and "escada" not in d.erro.text() and d.result() != d.DialogCode.Accepted
    assert janela.iniciar_rampa() and janela._ultimo_comando == "lajes.rampa"
    janela._dialogo_rampa.reject()


def test_painel_edita_a_rampa(janela_planta):
    janela, planta, ed, _tipo = janela_planta
    fund, ter = _preparar(ed)
    janela.comecar_rampa(DadosRampa(N(fund.id), N(ter.id, 0.0, 9)))
    for q in ((60.0, 0.0), (60.0, 1.5), (63.0, 0.6)):
        planta.ponto_escolhido(q)
    r = _rampa(ter)
    a = jel.AtributosRampa(r, ter, ed)
    assert a.get("inclinacao") == "20,0 %" and a.get("comprimento") == "3,00 m" and a.get("apoio_pe") is True
    assert a.get("nivel_fim_pavimento") == f"{ter.id}#9" and "desnivel_fim" in a.bloqueados()
    janela._aplicar_pelo_dominio([a], {"nivel_fim_pavimento": jel.SEM_VINCULO})
    a = jel.AtributosRampa(_rampa(ter), ter, ed)
    assert a.get("desnivel_fim") == pytest.approx(0.4) and "desnivel_fim" not in a.bloqueados()
    janela._aplicar_pelo_dominio([a], {"desnivel_fim": 0.1, "espessura": 0.15, "apoio_topo": True})
    r = _rampa(ter)
    assert r.rampa == pytest.approx([1.0, 1.0, 0.1, 0.1]) and r.espessura == 0.15 and r.rampa_apoiada == [True, True]
    janela._aplicar_pelo_dominio([jel.AtributosRampa(r, ter, ed)], {"desnivel_fim": 1.2})             # topo abaixo do pé
    assert _rampa(ter).rampa == r.rampa and "abaixo do topo" in janela.statusBar().currentMessage()


def test_dados_do_edificio_nao_mexem_no_original(janela_planta, qtbot):
    """A janela Dados do edifício monta uma cópia só para ler: a rampa do modelo não muda antes do OK."""
    from estructo_ui.janelas.edificio import SubstituirEdificio
    import copy
    janela, planta, ed, _tipo = janela_planta
    fund, ter = _preparar(ed)
    janela.comecar_rampa(DadosRampa(N(fund.id), N(ter.id, 0.0, 9)))
    for q in ((60.0, 0.0), (60.0, 1.5), (63.0, 0.6)):
        planta.ponto_escolhido(q)
    novo = copy.deepcopy(ed)
    next(p for p in novo.pavimentos if p.id == fund.id).cota -= 0.5
    comando = SubstituirEdificio(janela.projeto, ed, novo)
    comando.redo()
    ter = next(p for p in ed.pavimentos if p.id == ter.id)
    assert _rampa(ter).rampa == pytest.approx([1.5, 1.5, 0.4, 0.4])
    comando.undo()
    assert _rampa(ter).rampa == pytest.approx([1.0, 1.0, 0.4, 0.4])
