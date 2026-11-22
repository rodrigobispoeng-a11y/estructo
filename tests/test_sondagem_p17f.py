"""P.17f (Geotecnia › Sondagem e Perfil do solo): sondagem SPT como elemento da planta e o perfil do solo.

Oráculos à mão:
1. Furo SP-01 na boca 100,00: NSPT 1..5 m; camadas 0–2 «argila siltosa mole» e 2–6 «areia fina compacta»; NA a 1,50 m.
   Profundidade = máx(base 6,00; último z 5 + 1) = 6,00 m. Cotas no perfil: fronteiras 100,00, 98,00, 94,00; NA 98,50.
2. SP-02 a (10; 0) na boca 99,00 (informada): camadas 0–3 e 3–8 → fronteiras 99,00, 96,00, 91,00.
3. Perfil de SP-01 (0; 0) e SP-02 (10; 0) pela reta entre eles: distâncias 0 e 10; ligações (100→99), (98→96),
   (94→91); NA liga só se os dois têm NA (SP-02 seco: nenhuma ligação do NA).
4. Furo projetado: SP-03 em (5; 2) na linha (0; 0)–(10; 0) fica na distância 5 com afastamento 2.
"""
import pytest

from estructo import planta as pl
from estructo.desenho import esquema_plotagem as ep
from estructo.modelo import ERRO, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import sondagens as sg

from test_cargas_k4a import _caso


def _sp01(**k):
    d = dict(nome="SP-01", id="SP01", x=0.0, y=0.0, cota_boca=100.0,
             nspt=[(1.0, 3.0), (2.0, 4.0), (3.0, 12.0), (4.0, 18.0), (5.0, 25.0)],
             camadas=[sg.CamadaSolo(0.0, 2.0, "argila siltosa mole", "Argila siltosa"),
                      sg.CamadaSolo(2.0, 6.0, "areia fina compacta", "Areia")],
             nivel_agua=1.5)
    d.update(k)
    return sg.Sondagem(**d)


def _sp02():
    return sg.Sondagem(nome="SP-02", id="SP02", x=10.0, y=0.0, cota_boca=99.0, nspt=[(1.0, 5.0)],
                       camadas=[sg.CamadaSolo(0.0, 3.0, "silte", "Silte"), sg.CamadaSolo(3.0, 8.0, "areia", "Areia")],
                       seco=True)


def _com(*sondagens):
    proj, ed, tipo, _laje = _caso()
    tipo.sondagens.extend(sondagens)
    return proj, ed, tipo


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and "sondagens" in p.caminho]


def test_furo_valido_profundidade_e_formato_do_fundacalc():
    s = _sp01()
    assert sg.profundidade(s) == pytest.approx(6.0)
    d = sg.para_dicionario(s)
    assert d["layers"][1] == {"top": 2.0, "bottom": 6.0, "description": "areia fina compacta", "type": "Areia"}
    assert d["water_depth"] == 1.5 and d["dry"] is False
    proj, _ed, _t = _com(s)
    assert not _erros(proj)


@pytest.mark.parametrize("campos", [
    dict(camadas=[sg.CamadaSolo(0.0, 2.0), sg.CamadaSolo(2.5, 4.0)]),          # camadas não contíguas
    dict(nspt=[(2.0, 3.0), (1.0, 4.0)]),                                        # profundidades fora de ordem
    dict(camadas=[sg.CamadaSolo(0.0, 2.0, "", "Granito")]),                      # tipo desconhecido
    dict(seco=True),                                                            # seco com NA
    dict(x=float("nan")),
])
def test_validacao_recusa(campos):
    proj, _ed, _t = _com(_sp01(**campos))
    assert _erros(proj)


def test_perfil_cotas_e_ligacoes():
    p = sg.perfil([_sp02(), _sp01()], cota_planta=0.0, linha=((0.0, 0.0), (10.0, 0.0)))
    c1, c2 = p["colunas"]
    assert (c1.nome, c1.distancia, c2.nome, c2.distancia) == ("SP-01", 0.0, "SP-02", 10.0)
    assert [x[:2] for x in c1.camadas] == [(100.0, 98.0), (98.0, 94.0)] and c1.cota_na == pytest.approx(98.5)
    assert p["ligacoes"] == [((0, 100.0), (1, 99.0)), ((0, 98.0), (1, 96.0)), ((0, 94.0), (1, 91.0))]
    assert p["ligacoes_na"] == []
    s3 = _sp01(nome="SP-03", id="SP03", x=5.0, y=2.0)
    p = sg.perfil([_sp01(), s3, _sp02()], 0.0, ((0.0, 0.0), (10.0, 0.0)))
    meio = p["colunas"][1]
    assert (meio.distancia, meio.afastamento) == (pytest.approx(5.0), pytest.approx(2.0))
    with pytest.raises(ValueError):
        sg.perfil([_sp01()], 0.0)


def test_cota_da_boca_vazia_e_a_da_planta():
    s = _sp01(cota_boca=None)
    assert sg.cota_da_boca(s, 3.2) == 3.2


def test_arquivo_comandos_e_planta(tmp_path):
    from estructo.modelo import arquivo
    proj, ed, tipo = _com(_sp01())
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "s.estr"))
    (s2,) = next(p for p in lido.edificios[0].pavimentos if p.id == tipo.id).sondagens
    assert s2.camadas[1] == sg.CamadaSolo(2.0, 6.0, "areia fina compacta", "Areia") and s2.nspt[0] == (1.0, 3.0)
    d = cmd.mover(ed, ["SP01"], 2.0, 1.0) if hasattr(cmd, "mover") else None
    if d is not None:
        assert (d.alterados[0].depois.x, d.alterados[0].depois.y) == (2.0, 1.0)
    (f,) = [f for f in pl.figuras_da_planta(ed, tipo.id) if f.tipo == "Sondagem"]
    assert (f.titulo, f.dimensao) == ("SP-01", "6,00 m") and len(f.arestas) == 2
    assert set(ep.PARTES["Sondagem"]) == {"contorno", "preenchimento", "titulo", "dimensao"}


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo)


def test_lancar_preencher_e_perfil(janela_planta):
    """Dois cliques lançam SP-01 e SP-02; «Dados do furo…» aplica o boletim (uma ação no Ctrl+Z); o perfil abre com
    as duas sondagens selecionadas."""
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    assert janela.iniciar_sondagem() and planta.comando == "sondagem"
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_escolhido((40.0, 40.0))
    assert [s.nome for s in tipo.sondagens] == ["SP-01", "SP-02"]
    assert planta.concluir_e_selecionar() and planta.comando != "sondagem"
    s1, s2 = tipo.sondagens
    janela._ao_clicar_no_3d(s1.id, False)
    assert janela.inspector.descricao.tipo == jel.DESCRICAO_SONDAGEM.tipo
    objeto = janela.inspector.objetos[0]
    assert objeto.get("resumo") == "Sem dados"
    vistos = []

    def executar(dialogo):
        vistos.append(type(dialogo).__name__)
        if type(dialogo).__name__ == "JanelaDadosSondagem":
            dialogo.adicionar_leitura(1.0, 4.0)
            dialogo.adicionar_camada(sg.CamadaSolo(0.0, 3.0, "argila", "Argila"))
            dialogo.na.setText("1,2")
        return True
    janela.executar_janela_esquema = executar
    janela.editar_dados_sondagem(objeto)
    assert (s1.nspt, s1.nivel_agua) == ([(1.0, 4.0)], 1.2) and s1.camadas[0].tipo == "Argila"
    janela.pilha_desfazer.undo()
    assert s1.camadas == [] and s1.nivel_agua is None
    janela.pilha_desfazer.redo()
    s2.camadas = [sg.CamadaSolo(0.0, 4.0, "areia", "Areia")]
    planta.selecao = frozenset({s1.id, s2.id})
    assert janela.abrir_perfil_solo()
    perfil = janela.janela_perfil_solo
    assert sum(1 for i in perfil.cena.items() if i.data(0) == "camada") == 2
    assert sum(1 for i in perfil.cena.items() if i.data(0) == "ligacao") == 2
    assert vistos[-1] == "JanelaPerfilSolo"


def test_ler_laudo_poe_o_furo_nas_tabelas(qtbot, tmp_path, monkeypatch):
    """«Ler laudo em PDF…»: o primeiro furo do leitor do FundaCalc vai às tabelas, com o nome da sondagem do modelo."""
    from estructo.fundacoes.sapatas.sapatacalc import sondagem as leitor
    from estructo_ui.janelas.sondagem import JanelaDadosSondagem
    lido = leitor.Sondagem("SP 7", leituras=[leitor.Leitura(1.0, 2.0), leitor.Leitura(2.0, 6.0)],
                           camadas=[leitor.CamadaLida(0.0, 2.5, "ARGILA ARENOSA", "Argila arenosa")], nivel_agua=2.0)
    monkeypatch.setattr(leitor, "ler_laudo", lambda dados: [lido])
    pdf = tmp_path / "laudo.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    j = JanelaDadosSondagem(sg.Sondagem(nome="SP-01"))
    qtbot.addWidget(j)
    assert j.ler_laudo(str(pdf))
    c = j.campos()
    assert c["nspt"] == [(1.0, 2.0), (2.0, 6.0)] and c["nivel_agua"] == 2.0
    assert c["camadas"] == [sg.CamadaSolo(0.0, 2.5, "ARGILA ARENOSA", "Argila arenosa")]
    assert "furo SP 7" in c["fonte"] and j.barra.botao_aplicar.isEnabled() and j.alterado()


def test_grafico_do_furo_interativo(qtbot):
    """Entrada gráfica (pedido de 22/11/2026 9h40): o gráfico mostra fuste, camadas, curva e NA de SP-01; arrastar o
    ponto de z = 3 até x de N = 10 muda a tabela; clicar na faixa da curva a 5,5 m cria a leitura z = 6 (arredonda ao
    metro); arrastar a fronteira 1 (2,00 m) para 2,47 m dá 2,45 (passo 0,05) nas duas camadas; o NA vai a 3,00 m.
    Cotas: boca 100,00 → linha do metro 6 com 94,00."""
    from estructo_ui.janelas.sondagem import JanelaDadosSondagem
    from PySide6.QtCore import QPointF
    j = JanelaDadosSondagem(_sp01())
    qtbot.addWidget(j)
    g = j.grafico
    marcas = [i.data(0) for i in g.cena.items()]
    assert marcas.count("camada") == 2 and marcas.count("ponto_nspt") == 5 and marcas.count("fuste") == 6
    assert "na" in marcas and "contorno_fuste" in marcas
    cotas = {i.text() for i in g.cena.items() if i.data(0) == "cota"}
    assert {"+100,00", "+94,00"} <= cotas
    total = next(i.text() for i in g.cena.items() if i.data(0) == "profundidade_total")
    assert total == "L = 6,00 m"
    # escala da curva: maior N = 25 → 0 a 30
    assert g._n_max == 30
    p = QPointF(g.x_de_n(12.0), g.y_de(3.0))
    assert g.alvo_em(p) == ("ponto", 3.0)
    g.pressionar(p)
    g.mover(QPointF(g.x_de_n(10.0), g.y_de(3.0)))
    g.soltar()
    assert (3.0, 10.0) in j.campos()["nspt"]
    g.pressionar(QPointF(g.x_de_n(8.0), g.y_de(5.6)))
    g.soltar()
    assert j.campos()["nspt"][-1] == (6.0, 8.0)
    y = g.y_de(2.0)
    assert g.alvo_em(QPointF(180.0, y)) == ("fronteira", 1)
    g.pressionar(QPointF(180.0, y))
    g.mover(QPointF(180.0, g.y_de(2.47)))
    g.soltar()
    c = j.campos()["camadas"]
    assert (c[0].base, c[1].topo) == (pytest.approx(2.45), pytest.approx(2.45))
    g.pressionar(QPointF(180.0, g.y_de(1.5)))
    g.mover(QPointF(180.0, g.y_de(3.0)))
    g.soltar()
    assert j.campos()["nivel_agua"] == pytest.approx(3.0)
    g.pressionar(QPointF(g.x_de_n(10.0), g.y_de(3.0)), direito=True)
    assert all(z != 3.0 for z, _n in j.campos()["nspt"])
    assert j.alterado() and j.barra.botao_aplicar.isEnabled()
