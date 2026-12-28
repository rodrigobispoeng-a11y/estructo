"""IU.TM1 (25/12/2026, pedido do Eng. Rodrigo: «crie ferramentas iguais aos do tekla para modelagem e edição de
propriedades»): seleção de tipos diferentes no painel Propriedades, conjuntos de propriedades por nome, copiar de uma peça
para outras e desmarcar uma alteração. Teste de tela e de domínio, sem cálculo."""
import pytest
from PySide6.QtCore import QPoint, QSettings, Qt

from estructo import conjuntos_propriedades as cp
from estructo.modelo import Edificio, Obra, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.barras_metalicas import BarraMetalica
from estructo.propriedades import ESCOLHA, NUMERO, VALOR_MISTO, DescricaoObjeto, Propriedade, descricao_comum
from estructo_ui.janela_principal import JanelaPrincipal
from estructo_ui.janelas import elementos as jel
from estructo_ui.janelas.conjunto_propriedades import JanelaSalvarConjunto


def _num(chave, rotulo, **k):
    return Propriedade(chave, rotulo, "Seção", NUMERO, grandeza="dimensao_secao", **k)


# --- domínio ---------------------------------------------------------------------------------------------------------
def test_so_e_comum_o_que_tem_o_mesmo_sentido():
    """`altura` é a h1 da sapata e a altura do furo: mesmo nome no modelo, sentidos diferentes, não se editam juntas."""
    comum = descricao_comum([jel.DESCRICAO_SAPATA, jel.DESCRICAO_FURO_VIGA])
    assert comum.propriedades == ()
    viga_laje = {p.chave for p in descricao_comum([jel.DESCRICAO_VIGA, jel.DESCRICAO_LAJE]).propriedades}
    assert viga_laje == {"nivel_auxiliar"}


def test_limites_mais_apertados_e_opcoes_que_servem_a_todos():
    a = DescricaoObjeto("Pilar", "pilar", (
        _num("b", "Dimensão b", minimo=0.0, minimo_inclusivo=False), _num("cobrimento", "Cobrimento", obrigatorio=False),
        Propriedade("ambiente", "Exposição", "Seção", ESCOLHA, opcoes=(("Normal", "N"), ("Solo", "S"), ("Mar", "M"))),
        Propriedade("detalhar", "Detalhar", "Seção", ESCOLHA, opcoes=(("Sim", True), ("Não", False)))))
    b = DescricaoObjeto("Viga", "viga", (
        _num("b", "Largura", minimo=0.12, maximo=2.0), _num("cobrimento", "Cobrimento", obrigatorio=False),
        Propriedade("ambiente", "Exposição", "Seção", ESCOLHA, opcoes=(("Normal", "N"), ("Solo", "S"))),
        Propriedade("detalhar", "Detalhar", "Seção", ESCOLHA, opcoes=(("Sim", "Sim"), ("Não", "Não")))))
    comum = {p.chave: p for p in descricao_comum([a, b]).propriedades}
    assert set(comum) == {"b", "cobrimento", "ambiente"}          # «Detalhar» guarda dados diferentes em cada tipo
    assert (comum["b"].minimo, comum["b"].minimo_inclusivo, comum["b"].maximo) == (0.12, True, 2.0)
    assert comum["b"].rotulo == "Largura b"
    assert [d for _r, d in comum["ambiente"].opcoes] == ["N", "S"]


def test_conjuntos_ida_e_volta_e_arquivo_invalido():
    lista = cp.com([], cp.Conjunto("Baldrame", "Viga", {"b": 0.2, "engaste_inicio": True, "cobrimento": None}))
    lista = cp.com(lista, cp.Conjunto("baldrame", "Viga", {"b": 0.3}))          # mesmo nome: substitui
    lista = cp.com(lista, cp.Conjunto("Baldrame", "Pilar", {"b": 0.4}))
    assert cp.ler_texto(cp.para_texto(lista)) == lista and len(lista) == 2
    for ruim in ("", "[]", '{"formato": "outro", "versao": 1, "conjuntos": []}',
                 '{"formato": "%s", "versao": 1, "conjuntos": [{"nome": "A", "tipo": "Viga", "valores": {"b": [1]}}]}'
                 % cp.FORMATO):
        with pytest.raises(cp.ConjuntosInvalidos):
            cp.ler_texto(ruim)


def test_o_que_e_da_peca_ou_do_projeto_nao_se_guarda():
    pilar = {p.chave for p in jel.descricao_pilar(Edificio(nome="E")).propriedades if cp.guardavel(p)}
    assert not pilar & {"nome", "escopo", "nasce_pavimento_id", "morre_pavimento_id", "plantas"}
    assert {"b", "h", "cobrimento", "fck"} <= pilar


# --- tela ------------------------------------------------------------------------------------------------------------
@pytest.fixture
def janela(qtbot, tmp_path):
    e = Edificio(nome="Ed")
    base, pav = Pavimento(nome="Fundação", cota=0.0), Pavimento(nome="Tipo", cota=3.0)
    e.pavimentos = [base, pav]
    for k in range(2):
        p = el.Pilar(nome=f"P{k + 1}", x=5.0 * k, y=0.0, nasce_pavimento_id=base.id, morre_pavimento_id=pav.id)
        el.sincronizar_lances(e, p)
        p.lances[0].b, p.lances[0].h = 0.2, 0.4 + 0.1 * k
        e.pilares.append(p)
    pav.vigas = [el.Viga(nome="V1", b=0.2, h=0.6, pontos=[(0.0, 0.0), (5.0, 0.0)])]
    pav.lajes = [el.Laje(nome="L1", espessura=0.12, contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)])]
    e.barras_metalicas = [BarraMetalica(nome="B1", perfil="W 200 × 15,0", inicio=(0.0, 0.0, 0.0), fim=(5.0, 0.0, 3.0))]
    j = JanelaPrincipal(QSettings(str(tmp_path / "c.ini"), QSettings.Format.IniFormat))
    qtbot.addWidget(j)
    j.definir_projeto(Projeto(obra=Obra(nome="Obra"), edificios=[e]))
    j.pavimento_atual = pav.id
    return j


def _partes(j):
    e = j.projeto.edificios[0]
    return e, e.pavimentos[1]


def _selecionar(j, *objetos):
    j._selecionar_do_3d(frozenset(o.id for o in objetos))


def _digitar(campo, texto):
    campo.editor.setText(texto)
    campo.editor.textEdited.emit(texto)


def test_pilares_e_viga_juntos_mostram_o_comum_e_aplicam_num_ctrl_z(janela):
    e, pav = _partes(janela)
    _selecionar(janela, *e.pilares, pav.vigas[0])
    i = janela.inspector
    assert i.titulo.text() == "3 elementos" and [d.tipo for d, _o in i.partes] == ["Pilar", "Viga"]
    assert "nome" not in i.campos and {"b", "h", "cobrimento", "ambiente"} <= set(i.campos)
    assert i.campos["b"].valor() == 0.2 and i.campos["h"].valor() is VALOR_MISTO
    _digitar(i.campos["b"], "25")
    assert i.alteracoes() == {"b": pytest.approx(0.25)}
    antes = janela.pilha_desfazer.index()
    i.barra.botao_aplicar.click()
    assert [p.lances[0].b for p in e.pilares] == [0.25, 0.25] and pav.vigas[0].b == 0.25
    assert [p.lances[0].h for p in e.pilares] == [0.4, 0.5] and pav.vigas[0].h == 0.6      # o não alterado fica
    assert janela.pilha_desfazer.index() == antes + 1
    janela.pilha_desfazer.undo()
    assert [p.lances[0].b for p in e.pilares] == [0.2, 0.2] and pav.vigas[0].b == 0.2


def test_lista_de_tipos_filtra_a_selecao_e_volta(janela):
    e, pav = _partes(janela)
    _selecionar(janela, *e.pilares, pav.vigas[0], pav.lajes[0])
    i = janela.inspector
    assert not i.botao_tipos.isHidden() and i.botao_tipos.text() == "3 tipos"
    assert [a.text() for a in i.botao_tipos.menu().actions()][:3] == ["Pilar (2)", "Viga (1)", "Laje (1)"]
    i.tiposEscolhidos.emit(["Pilar", "Viga"])
    assert janela._selecao_3d == {*(p.id for p in e.pilares), pav.vigas[0].id}
    assert i.botao_tipos.text() == "2 de 3 tipos" and "h" in i.campos
    i.tiposEscolhidos.emit(["Pilar"])
    assert i.descricao.tipo == "Pilar" and i.botao_tipos.text() == "1 de 3 tipos"
    i.tiposEscolhidos.emit(["Pilar", "Viga", "Laje"])
    assert i.botao_tipos.text() == "3 tipos"
    _selecionar(janela, pav.vigas[0])                          # outra seleção: a lista sai
    i.tiposEscolhidos.emit(["Pilar"])
    _selecionar(janela, e.pilares[0])
    assert i.botao_tipos.isHidden()


def test_recusa_num_tipo_desfaz_os_outros(janela, monkeypatch):
    e, pav = _partes(janela)
    barra = e.barras_metalicas[0]
    _selecionar(janela, e.pilares[0], barra)
    assert "angulo" in janela.inspector.campos
    from estructo.modelo.comandos import ComandoRecusado

    def recusar(*_a, **_k):
        raise ComandoRecusado("recusa de teste")
    monkeypatch.setattr(jel.AtributosBarraMetalica, "comando", staticmethod(recusar))
    _digitar(janela.inspector.campos["angulo"], "30")
    janela.inspector.barra.botao_aplicar.click()
    assert e.pilares[0].angulo == 0.0 and barra.angulo == 0.0
    assert "recusa de teste" in janela.statusBar().currentMessage()
    assert not janela.pilha_desfazer.canRedo()


def test_barra_e_viga_de_aco_trocam_de_perfil_juntas(janela):
    e, pav = _partes(janela)
    v, b = pav.vigas[0], e.barras_metalicas[0]
    v.perfil = "W 150 × 13,0"
    el.sincronizar_perfil(v)
    _selecionar(janela, v, b)
    campo = janela.inspector.campos["perfil"]
    campo.definir_valor("W 200 × 15,0")
    janela.inspector.barra.atualizar()
    janela.inspector.barra.botao_aplicar.click()
    assert v.perfil == b.perfil == "W 200 × 15,0"


def test_salvar_carregar_e_apagar_conjunto(janela, qtbot):
    e, pav = _partes(janela)
    v = pav.vigas[0]
    v2 = el.Viga(nome="V2", b=0.12, h=0.3, pontos=[(0.0, 4.0), (5.0, 4.0)])
    pav.vigas.append(v2)
    janela.definir_projeto(janela.projeto)
    i = janela.inspector
    _selecionar(janela, v)
    dialogo = JanelaSalvarConjunto(i)
    qtbot.addWidget(dialogo)
    assert not dialogo.botao_salvar.isEnabled() and "nome" not in dialogo.itens
    dialogo.campo_nome.setEditText("Baldrame")
    dialogo.marcar({"b", "h"})
    assert dialogo.botao_salvar.isEnabled() and dialogo.valores() == {"b": 0.2, "h": 0.6}
    i.salvar_conjunto(dialogo.nome(), dialogo.valores())
    _selecionar(janela, v2)
    assert i.lista_conjuntos.count() == 1
    assert i.carregar_conjunto("Baldrame") == []
    assert i.alteracoes() == {"b": 0.2, "h": 0.6} and v2.b == 0.12                 # só preenche; nada mudou ainda
    i.barra.botao_aplicar.click()
    assert (v2.b, v2.h, v2.nome) == (0.2, 0.6, "V2")
    _selecionar(janela, e.pilares[0])                                          # o conjunto é do tipo dele
    assert i.lista_conjuntos.count() == 0
    outra = JanelaPrincipal(janela.configuracoes)                              # fica por usuário
    qtbot.addWidget(outra)
    assert [c.nome for c in outra.inspector.conjuntos] == ["Baldrame"]
    _selecionar(janela, v)
    i.apagar_conjunto("Baldrame")
    assert i.conjuntos == [] and v.b == 0.2


def test_copiar_de_uma_peca_e_colar_noutro_tipo(janela):
    e, pav = _partes(janela)
    v = pav.vigas[0]
    v.cobrimento, v.divisor_torcao = 0.045, 6.0
    _selecionar(janela, v)
    i = janela.inspector
    assert not i.botao_colar.isEnabled()
    i.copiar_propriedades()
    _selecionar(janela, *e.pilares)
    assert i.botao_colar.isEnabled()
    i.colar_propriedades()
    assert i.alteracoes() == {"h": 0.6, "cobrimento": 0.045}       # b já é igual; o divisor é só da viga
    i.desmarcar("h")
    i.barra.botao_aplicar.click()
    assert all(p.cobrimento == 0.045 for p in e.pilares) and [p.lances[0].h for p in e.pilares] == [0.4, 0.5]


def test_perfil_de_outra_serie_entra_na_lista_ao_carregar(janela):
    e, _pav = _partes(janela)
    b = e.barras_metalicas[0]
    from estructo.modelo import barras_de_aco as ba
    outra = next(f for f in ba.FAMILIAS if f != ba.familia_de(b.perfil))
    novo = ba.da_familia(outra)[0]
    _selecionar(janela, b)
    i = janela.inspector
    i.definir_conjuntos([cp.Conjunto("Outra série", "Barra metálica", {"perfil_familia": outra, "perfil": novo})])
    assert i.carregar_conjunto("Outra série") == []
    i.barra.botao_aplicar.click()
    assert b.perfil == novo


def test_valor_que_nao_serve_fica_de_fora_com_aviso(janela):
    _e, pav = _partes(janela)
    _selecionar(janela, pav.vigas[0])
    i = janela.inspector
    i.definir_conjuntos([cp.Conjunto("Ruim", "Viga", {"b": -1.0, "alinhamento": "não existe", "h": 0.5})])
    assert set(i.carregar_conjunto("Ruim")) == {"Largura", "Alinhada pela"}
    assert i.alteracoes() == {"h": 0.5}


def test_clique_na_caixa_desmarca_so_aquele_campo(janela, qtbot):
    e, _pav = _partes(janela)
    _selecionar(janela, *e.pilares)
    i = janela.inspector
    _digitar(i.campos["b"], "30")
    _digitar(i.campos["h"], "60")
    rotulo = i.linhas["h"][0]
    assert rotulo.property("alterado") is True
    qtbot.mouseClick(rotulo, Qt.MouseButton.LeftButton, pos=QPoint(5, rotulo.height() // 2))
    assert i.campos["h"].valor() is VALOR_MISTO and not rotulo.property("alterado")
    assert i.alteracoes() == {"b": pytest.approx(0.30)}
