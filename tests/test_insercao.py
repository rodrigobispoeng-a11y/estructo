"""J.2g (MOD-17): janela de inserção, seção do lançamento no catálogo, botões F2/F4 na barra e prévia fantasma no 3D."""
from __future__ import annotations

import math

import pytest
from PySide6.QtWidgets import QToolButton

from estructo.geometria.previa import PREFIXO, solidos_da_previa
from estructo.modelo import Secao
from estructo.modelo.catalogo_secoes import nome_da_secao, secao_do_lancamento, secao_igual
from tests.apoios_de_teste import pilares_em
from tests.test_lancamento import janela_planta  # noqa: F401  (fixture)
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def test_secao_do_lancamento_sem_duplicar():
    """Catálogo com "V 20x60" (0,20 × 0,60). Lançar 20 × 60 (com resto de ponto flutuante abaixo de 0,1 mm)
    reaproveita a seção; 20 × 50 cria "P01 20x50" (resposta à D-38: tipo, número de dois dígitos e dimensões); com
    "P01" e "P03" no catálogo, a próxima é a "P04"."""
    catalogo = [Secao("V 20x60", "retangular", {"b": 0.2, "h": 0.6}), Secao("T", "T", {"b": 0.2, "h": 0.6})]
    s, nova = secao_do_lancamento(catalogo, 0.2 + 3e-17, 0.6 - 5e-5, "P")
    assert s is catalogo[0] and not nova
    s, nova = secao_do_lancamento(catalogo, 0.20, 0.50, "P")
    assert nova and s.nome == "P01 20x50" and s.forma == "retangular" and s.parametros == {"b": 0.2, "h": 0.5}
    catalogo += [Secao("P01 20x50", "T", {"b": 0.2, "h": 0.5, "bf": 0.6, "hf": 0.1}), Secao("P03 30x30", "T", {})]
    s, nova = secao_do_lancamento(catalogo, 0.20, 0.50, "P")
    assert nova and s.nome == "P04 20x50"
    assert secao_igual(catalogo, 0.2, 0.6) is catalogo[0]          # a forma T de mesmas medidas não conta
    assert nome_da_secao("V", 0.145, 0.4, 3) == "V03 14.5x40"


def test_previa_3d_da_viga_e_do_pilar():
    """Exemplo: Tipo na cota 3,00, 6 ocorrências de 2,88 m. Viga 15 × 50, DFS 0, eixo (0;0)–(2;0): um prisma por
    ocorrência; à mão, a 1ª de 2,50 a 3,00 e a 6ª de 17,40 − 0,50 = 16,90 a 17,40; base y de −0,075 a 0,075.
    Pilar 20 × 40 no centro (1;1): nasce na Fundação (−1,00) e morre na Cobertura (topo 20,28 + 2,00 = 22,28), um
    prisma por ocorrência das plantas Fundação, Térreo, Tipo (6) e Cobertura = 9; base x 0,90–1,10, y 0,80–1,20."""
    ed = edificio_exemplo()
    tipo = _pav(ed, "Tipo")
    n = len(ed.pilares), sum(len(p.vigas) for p in ed.pavimentos)
    vigas = solidos_da_previa(ed, tipo.id, "Viga", [(0.0, 0.0), (2.0, 0.0)],
                              {"b": 0.15, "h": 0.50, "dfs": 0.0, "alinhamento": "Eixo"})
    assert len(vigas) == 6 and all(p.id.startswith(PREFIXO) and p.tipo == "Viga" for p in vigas)
    assert (vigas[0].z0, vigas[0].z1) == pytest.approx((2.50, 3.00))
    assert (vigas[-1].z0, vigas[-1].z1) == pytest.approx((16.90, 17.40))
    assert sorted({round(y, 6) for _, y in vigas[0].contorno}) == [-0.075, 0.075]
    pilar = solidos_da_previa(ed, tipo.id, "Pilar", [(1.0, 1.0)], {"b": 0.20, "h": 0.40, "angulo": 0.0,
                                                                   "insercao": "Centro"})
    assert len(pilar) == 9
    assert min(p.z0 for p in pilar) == pytest.approx(-1.0) and max(p.z1 for p in pilar) == pytest.approx(22.28)
    xs, ys = [x for x, _ in pilar[0].contorno], [y for _, y in pilar[0].contorno]
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((0.9, 1.1, 0.8, 1.2))
    assert solidos_da_previa(ed, tipo.id, "Viga", [(0.0, 0.0)], {"b": 0.15, "h": 0.5}) == []    # um ponto só
    assert (len(ed.pilares), sum(len(p.vigas) for p in ed.pavimentos)) == n                  # o modelo não muda


def test_secao_digitada_entra_no_catalogo_uma_vez(janela_planta):  # noqa: F811
    """MOD-17: sem cadastrar antes, b × h digitados na barra; a seção entra no catálogo no primeiro lançamento e a
    segunda viga igual não duplica; fora do Ctrl+Z do modelo (MOD-21)."""
    janela, planta, ed, tipo = janela_planta
    pilares_em(ed, (30.0, 40.0), (30.0, 44.0))                   # apoio das vigas (C-04, 10/11/2026)
    janela.iniciar_comando("modelagem.viga")
    barra = janela.barra_opcoes
    # 22/11/2026: a barra começa na primeira seção de viga usada no edifício (a lista vem do modelo)
    assert barra.campos["secao"].valor() != ""
    barra.campos["b"].definir_valor(0.19)
    barra.campos["h"].definir_valor(0.55)
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_escolhido((34.0, 40.0))
    planta.concluir_viga()
    assert [(s.nome, s.parametros) for s in janela.projeto.secoes] == [("V01 19x55", {"b": 0.19, "h": 0.55})]
    assert barra.campos["secao"].valor() == janela.projeto.secoes[0].id       # a barra já mostra a seção nova
    assert barra.campos["secao"].findData(janela.projeto.secoes[0].id) >= 0   # e ela entra na lista (do modelo)
    planta.ponto_escolhido((30.0, 44.0))
    planta.ponto_escolhido((34.0, 44.0))
    planta.concluir_viga()
    nova = [v for v in tipo.vigas if v.pontos and tuple(v.pontos[0]) == (30.0, 44.0)][0]
    assert (nova.b, nova.h) == (0.19, 0.55) and len(janela.projeto.secoes) == 1
    janela.pilha_desfazer.undo()
    janela.pilha_desfazer.undo()
    assert len(janela.projeto.secoes) == 1                         # o catálogo fica (MOD-21)


def test_janela_de_insercao_e_botoes_f2_f4(janela_planta, monkeypatch):  # noqa: F811
    """A janela abre ao iniciar o comando com os valores lembrados; OK passa os valores para a barra; Cancelar
    encerra o comando. F2 e F4 também como botões na barra (MOD-18 a MOD-20)."""
    from estructo_ui.janelas.insercao import JanelaInsercao
    janela, planta, ed, tipo = janela_planta
    vistas = []

    def ok(self):
        vistas.append(self)
        self.campos["b"].definir_valor(0.25)
        self.campos["h"].definir_valor(0.45)
        self.campos["insercao"].definir_valor("Canto 2")
        return 1
    monkeypatch.setattr(JanelaInsercao, "exec", ok)
    monkeypatch.setattr(janela, "_secoes_da_barra", lambda _p: [])   # 22/11: edifício ainda sem seção de pilar
    janela.iniciar_comando("modelagem.pilar")
    assert vistas and vistas[0].windowTitle() == "Inserir pilar"
    barra = janela.barra_opcoes
    assert (barra.campos["b"].valor(), barra.campos["h"].valor()) == (0.25, 0.45)
    assert barra.campos["insercao"].valor() == "Canto 2"
    barra.findChild(QToolButton, "tecla_F2").click()                            # Canto 2 → Canto 3
    barra.findChild(QToolButton, "tecla_F4").click()                            # 0° → 90°
    assert barra.campos["insercao"].valor() == "Canto 3"
    assert barra.campos["angulo"].valor() == pytest.approx(math.pi / 2)
    barra.cancelar()
    monkeypatch.setattr(JanelaInsercao, "exec", lambda self: 0)
    janela.iniciar_comando("modelagem.pilar")                                   # 11/11 18h44: não pergunta de novo
    assert barra.ativo and len(vistas) == 1
    barra.cancelar()
    janela.registro.executar("pilares.dados")                                   # o Dados do pilar reabre a janela
    assert not barra.ativo and planta.comando != "pilar"                       # Cancelar encerra o comando
    monkeypatch.setattr(JanelaInsercao, "exec", lambda self: 1)
    janela.iniciar_comando("modelagem.pilar")                                   # lembra os valores do pilar
    assert (barra.campos["b"].valor(), barra.campos["h"].valor()) == (0.25, 0.45)


def test_previa_fantasma_na_vista_3d(qtbot):
    """Com o 3D ao lado, o cursor no comando Pilar põe a prévia translúcida no 3D (os mesmos prismas da função de
    domínio); Esc tira."""
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    ed = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    janela.selecionar_na_arvore(janela.nos["Edifícios"].child(0).data())
    janela.abrir_editor(janela.vista_principal.alvo)
    editor = janela.abas_centrais.currentWidget()
    planta = editor.plantas["Planta"]
    tipo = _pav(ed, "Tipo")
    janela.barra_topo.pavimento.setCurrentIndex(janela.barra_topo.pavimento.findData(tipo.id))
    vistas = janela._vistas_3d()
    assert vistas
    janela.iniciar_comando("modelagem.pilar")
    planta.ponto_cursor = (1.0, 1.0)
    planta._atualizar_marcador()
    prismas = vistas[0].renderer.lote_previa.prismas
    assert len(prismas) == 9 and all(i.startswith(PREFIXO) for i in prismas)
    assert vistas[0].renderer.lote_previa.solido.GetProperty().GetOpacity() < 1.0
    janela.barra_opcoes.cancelar()
    assert vistas[0].renderer.lote_previa.prismas == {}


def test_janela_de_insercao_recusa_campo_vazio(janela_planta, monkeypatch):  # noqa: F811
    """Revisor m5: OK com b vazio não fecha a janela; o aviso diz o campo."""
    from estructo_ui.janelas.insercao import JanelaInsercao
    janela, planta, ed, tipo = janela_planta
    resultados = []

    def tentar(self):
        self.campos["b"].definir_valor(None)
        self.aceitar()
        resultados.append((self.result(), self.aviso.text()))
        self.campos["b"].definir_valor(0.2)
        self.aceitar()
        resultados.append((self.result(), ""))
        return self.result()
    monkeypatch.setattr(JanelaInsercao, "exec", tentar)
    monkeypatch.setattr(janela, "_secoes_da_barra", lambda _p: [])   # 22/11: edifício ainda sem seção de viga
    janela.iniciar_comando("modelagem.viga")
    assert resultados[0][0] == 0 and "b" in resultados[0][1].split(":")[1]
    assert resultados[1][0] == 1 and janela.barra_opcoes.ativo


def test_janela_so_abre_sem_secao_do_tipo(janela_planta, monkeypatch):  # noqa: F811
    """Resposta à D-38, com a lista vinda do modelo (22/11/2026): a janela abre quando o edifício ainda não tem
    elemento do tipo; depois da primeira viga, o comando Viga segue direto pela barra, já com a seção dela; o Pilar
    não abre (o exemplo tem pilares)."""
    from estructo_ui.janelas.insercao import JanelaInsercao
    janela, planta, ed, tipo = janela_planta
    for pav in ed.pavimentos:                                      # edifício sem nenhuma viga
        pav.vigas.clear()
    pilares_em(ed, (30.0, 40.0), (30.0, 44.0))                   # apoio das vigas (C-04, 10/11/2026)
    abertas = []
    monkeypatch.setattr(JanelaInsercao, "exec", lambda self: (abertas.append(self.barra.comando), 1)[1])
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_escolhido((34.0, 40.0))
    planta.concluir_viga()
    janela.barra_opcoes.cancelar()
    janela.iniciar_comando("modelagem.viga")
    assert abertas == ["modelagem.viga"] and janela.barra_opcoes.ativo
    assert janela.barra_opcoes.campos["secao"].valor() == janela.projeto.secoes[0].id
    assert janela.projeto.secoes[0].nome.startswith("V01 ")
    janela.barra_opcoes.cancelar()
    janela.iniciar_comando("modelagem.pilar")
    assert abertas == ["modelagem.viga"]


def test_botao_direito_ou_enter_repete_o_ultimo_comando(janela_planta, qtbot):  # noqa: F811
    """PLA-50 (Eng. Rodrigo, 09/11/2026): depois de um comando, o botão direito fora de seleção ou o Enter na planta
    repetem o último comando; durante o comando seguem confirmando (a viga conclui no botão direito)."""
    from PySide6.QtCore import Qt
    from tests.test_vista_planta import _pixel
    janela, planta, ed, tipo = janela_planta
    pilares_em(ed, (30.0, 40.0), (30.0, 44.0))                   # apoio das vigas (C-04, 10/11/2026)
    janela.iniciar_comando("modelagem.pilar")
    janela.barra_opcoes.cancelar()
    assert planta.comando is None and not janela.barra_opcoes.ativo
    planta.selecionar(frozenset())
    assert planta.botao_direito(_pixel(planta, 60.0, 60.0))          # longe do edifício, sem seleção
    assert janela.barra_opcoes.comando == "modelagem.pilar" and planta.comando == "pilar"
    janela.barra_opcoes.cancelar()
    qtbot.keyClick(planta.canvas, Qt.Key.Key_Return)
    assert janela.barra_opcoes.comando == "modelagem.pilar"
    janela.barra_opcoes.cancelar()
    janela.iniciar_comando("modelagem.viga")
    planta.ponto_escolhido((30.0, 40.0))
    planta.ponto_escolhido((34.0, 40.0))
    n = len(tipo.vigas)
    assert planta.botao_direito(_pixel(planta, 60.0, 60.0))          # no comando: conclui a viga, não repete
    # 11/11/2026: concluir pelo botão direito também volta ao Selecionar
    assert len(tipo.vigas) == n + 1 and planta.comando is None and not janela.barra_opcoes.ativo
