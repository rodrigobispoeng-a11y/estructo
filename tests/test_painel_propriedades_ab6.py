"""AB.6 (06/12/2026, thread «APARÊNCIA E BOTÕES»): painel Propriedades mais limpo, a pedido do Eng. Rodrigo
(«verifique também as janelas de propriedades de elemento e veja como podem ser otimizadas e melhoradas»).

Teste de tela, sem cálculo: Sim/Não vira chave, 2 ou 3 opções curtas viram seletor segmentado (os dois continuam
`CampoEscolha`), o rótulo é de uma linha, o que não se aplica à escolha da tela some na hora, busca de propriedade nos
painéis longos, rótulo do campo alterado marcado, e o bloco sem descrição não mostra o nome interno da classe."""
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt

from estructo.propriedades import (
    ESCOLHA,
    NUMERO,
    VALOR_MISTO,
    DescricaoObjeto,
    Propriedade,
)
from estructo_ui.entrada import CampoChave, CampoEscolha, CampoSegmentado
from estructo_ui.inspector import (
    BUSCA_A_PARTIR_DE,
    LARGURA_PROPRIEDADES,
    Inspector,
    RotuloElidido,
)
from estructo_ui.janelas import elementos as jel

SIM_NAO = (("Sim", True), ("Não", False))
FORMA = (("Retangular", "Retangular"), ("Em L", "Em L"))


class _Objeto(dict):
    """Adaptador mínimo: a forma «Em L» mostra a aba; as outras a escondem (como o pilar)."""

    @staticmethod
    def ocultos_para(valores):
        return set() if valores.get("forma") == "Em L" else {"aba"}


DESCRICAO = DescricaoObjeto("Pilar", "pilar", (
    Propriedade("nome", "Nome"),
    Propriedade("vento", "Recebe vento", "Modelo", ESCOLHA, opcoes=SIM_NAO),
    Propriedade("trabalho", "Trabalha como", "Modelo", ESCOLHA,
                opcoes=(("Viga", "viga"), ("Tirante", "tirante"), ("Escora", "escora"))),
    Propriedade("forma", "Forma", "Seção", ESCOLHA, opcoes=FORMA),
    Propriedade("aba", "Aba 1 (L: x; U: alma; T: mesa): comprimento", "Seção", NUMERO, grandeza="dimensao_secao",
                casas=1),
    *(Propriedade(f"extra{k}", f"Extra {k}", "Outros", NUMERO, grandeza="dimensao_secao", casas=1)
      for k in range(BUSCA_A_PARTIR_DE)),
))


def _objeto(**k):
    o = _Objeto(nome="P1", vento=False, trabalho="viga", forma="Retangular", aba=None,
                **{f"extra{i}": 0.1 for i in range(BUSCA_A_PARTIR_DE)})
    o.update(k)
    return o


@pytest.fixture
def inspector(qtbot):
    i = Inspector()
    qtbot.addWidget(i)
    i.resize(LARGURA_PROPRIEDADES, 800)
    i.show()
    return i


def test_sim_nao_vira_chave_e_o_clique_alterna(inspector, qtbot):
    inspector.mostrar(DESCRICAO, [_objeto()], "P1")
    chave = inspector.campos["vento"]
    assert isinstance(chave, CampoChave) and isinstance(chave, CampoEscolha)
    assert chave.valor() is False
    with qtbot.waitSignal(chave.escolhaAlterada):
        qtbot.mouseClick(chave, Qt.MouseButton.LeftButton, pos=QPoint(10, chave.height() // 2))
    assert chave.valor() is True and chave.alterado()
    assert inspector.alteracoes() == {"vento": True}
    assert inspector.linhas["vento"][0].property("alterado") is True     # rótulo âmbar até aplicar
    qtbot.keyClick(chave, Qt.Key.Key_Space)
    assert chave.valor() is False and not chave.alterado()
    assert inspector.linhas["vento"][0].property("alterado") is False


def test_chave_com_varios_valores_liga_no_clique(qtbot):
    c = CampoChave(SIM_NAO, VALOR_MISTO)
    qtbot.addWidget(c)
    assert c.valor() is VALOR_MISTO
    c._alternar()
    assert c.valor() is True and c.count() == 2           # o marcador «(vários)» saiu


def test_tres_opcoes_curtas_viram_seletor(inspector, qtbot):
    inspector.mostrar(DESCRICAO, [_objeto()], "P1")
    seg = inspector.campos["trabalho"]
    assert isinstance(seg, CampoSegmentado)
    seg.resize(240, 26)
    qtbot.mouseClick(seg, Qt.MouseButton.LeftButton, pos=QPoint(235, 13))     # o último segmento
    assert seg.valor() == "escora"
    qtbot.keyClick(seg, Qt.Key.Key_Left)
    assert seg.valor() == "tirante"
    longas = tuple((f"Opção bem comprida número {k}", k) for k in range(3))
    assert not CampoSegmentado.serve(longas, seg.fontMetrics())             # texto longo continua lista suspensa
    assert not CampoSegmentado.serve(tuple((str(k), k) for k in range(5)), seg.fontMetrics())


def test_rotulo_de_uma_linha_com_o_texto_inteiro_na_dica(inspector, qtbot):
    inspector.mostrar(DESCRICAO, [_objeto(forma="Em L")], "P1")
    rotulo = inspector.linhas["aba"][0]
    assert isinstance(rotulo, RotuloElidido) and not rotulo.wordWrap()
    rotulo.resize(60, 20)
    rotulo.repaint()
    assert rotulo.toolTip() == "Aba 1 (L: x; U: alma; T: mesa): comprimento"


def test_o_que_nao_se_aplica_some_na_hora(inspector):
    inspector.mostrar(DESCRICAO, [_objeto()], "P1")
    assert "aba" in inspector.ocultos and inspector.campos["aba"].isHidden()
    forma = inspector.campos["forma"]
    forma.setCurrentIndex(forma.findData("Em L"))
    forma.activated.emit(forma.currentIndex())
    assert "aba" not in inspector.ocultos and not inspector.campos["aba"].isHidden()


def test_busca_filtra_e_some_com_o_grupo_vazio(inspector):
    inspector.mostrar(DESCRICAO, [_objeto()], "P1")
    assert not inspector.busca.isHidden()
    inspector.busca.setText("vento")
    assert not inspector.campos["vento"].isHidden() and inspector.campos["trabalho"].isHidden()
    assert inspector.grupos["Outros"].isHidden() and not inspector.grupos["Modelo"].isHidden()
    inspector.busca.clear()
    assert not inspector.campos["trabalho"].isHidden() and not inspector.grupos["Outros"].isHidden()
    assert inspector.campos["aba"].isHidden()                              # continua fora: não se aplica


def test_painel_curto_sem_busca_e_subtitulo_do_tipo(inspector):
    curta = DescricaoObjeto("Laje", "laje", (Propriedade("nome", "Nome"),))
    inspector.mostrar(curta, [{"nome": "L1"}], "L1")
    assert inspector.busca.isHidden() and inspector.subtitulo.text() == "Laje"


def test_regras_do_pilar_e_da_escada():
    oc = jel.AtributosPilar.ocultos_para
    assert oc({"forma": "Retangular"}) == {"aba1_c", "aba1_e", "aba2_c", "aba2_e", "aba3_c", "aba3_e", "canto_abas"}
    assert oc({"forma": "Em L"}) == {"aba3_c", "aba3_e"}
    assert oc({"forma": "Em U"}) == {"canto_abas"}
    assert oc({"forma": VALOR_MISTO}) == set()
    esc = jel.AtributosEscada.ocultos_para
    assert set(jel.CAMPOS_VIGA_ESCADA) <= esc({"tipo": "Lisa"}) and "lado_viga" in esc({"tipo": "Lisa"})
    so_do_giro = {"giro", "degraus_lance1", "vao_central", "raio"}          # K.9d4: só nas que mudam de direção
    assert esc({"tipo": "Balanço"}) == so_do_giro
    assert esc({"tipo": "Espinha de peixe"}) == so_do_giro | set(jel.CAMPOS_SO_BALANCO)
    assert so_do_giro & esc({"tipo": "Em U"}) == {"raio"}
    assert so_do_giro & esc({"tipo": "Helicoidal"}) == {"degraus_lance1", "vao_central"}


EXEMPLO = Path(__file__).resolve().parent.parent / "exemplos" / "Edificio-exemplo-completo.estr"


@pytest.mark.skipif(not EXEMPLO.exists(), reason="edifício-exemplo ausente")
def test_bloco_sem_nome_interno_nem_tipos_diferentes(qtbot):
    from estructo.modelo import arquivo
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    j.show()
    j.definir_projeto(arquivo.abrir(str(EXEMPLO)))
    ed = j.projeto.edificios[0]
    pav, bloco = next((p, b) for p in ed.pavimentos for b in p.blocos)
    j.abrir_modelador(("pavimento", ed.id, pav.id))
    j._selecionar_do_3d(frozenset({bloco.id}))
    assert j.inspector.titulo.text() == bloco.nome
    assert "BlocoEstacas" not in j.inspector.titulo.text() + j.inspector.dica.text()
    assert "tipos diferentes" not in j.inspector.dica.text() and "dois cliques" in j.inspector.dica.text()
    assert j.inspector.subtitulo.text() == "Bloco sobre estacas"
    assert j.painel_propriedades.width() > 250                         # antes 250 px; janela de teste menor limita


def test_figura_viva_da_secao_acompanha_os_campos(inspector):
    """AB.6c: pilar e viga mostram a seção no alto do painel; a figura segue o campo antes do Aplicar."""
    from estructo_ui.janelas.croqui_calculadora import FiguraElemento
    viga = DescricaoObjeto("Viga", "viga", (
        Propriedade("b", "Largura", "Seção", NUMERO, grandeza="dimensao_secao", casas=1),
        Propriedade("h", "Altura", "Seção", NUMERO, grandeza="dimensao_secao", casas=1)))
    inspector.mostrar(viga, [{"b": 0.20, "h": 0.60}], "V1")
    assert isinstance(inspector.figura, FiguraElemento)
    assert inspector.figura.caixa().height() == pytest.approx(60)
    inspector.campos["h"].definir_valor(0.80)
    inspector.campos["h"].valorAlterado.emit(0.80)
    assert inspector.figura.caixa().height() == pytest.approx(80)
    inspector.mostrar(viga, [{"b": 0.20, "h": 0.60}, {"b": 0.15, "h": 0.40}], "2 vigas")
    assert inspector.figura is None                                     # vários elementos: sem figura
    inspector.mostrar(DESCRICAO, [_objeto()], "P1")                     # sem b e h na descrição: aviso, sem erro
    assert inspector.figura is not None and inspector.figura.caixa() is None
