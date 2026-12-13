"""M7 (2º diagnóstico de desempenho): o inspector guarda o painel montado pela forma e a seleção seguinte só troca os
valores. Oráculo: um Inspector novo, que monta tudo do zero, com a mesma descrição e os mesmos objetos; o painel
reaproveitado tem de ficar igual a ele em tudo o que se vê e se usa (valor, original, alterado, válido, habilitado,
dica, texto, linhas e grupos visíveis, botão Aplicar), mesmo depois de o usuário mexer nos campos."""
from PySide6.QtWidgets import QLabel, QLineEdit

from estructo.propriedades import CALCULADO, ESCOLHA, NUMERO, TEXTO, DescricaoObjeto, Propriedade
from estructo_ui.entrada import CampoEscolha, CampoNumerico
from estructo_ui.inspector import PAINEIS_GUARDADOS, Inspector

PILAR = DescricaoObjeto("Pilar", "pilar", (
    Propriedade("nome", "Nome"),
    Propriedade("obs", "Observação", obrigatorio=False),
    Propriedade("forma", "Forma", "Seção", ESCOLHA, opcoes=(("Retangular", "Retangular"), ("Circular", "Circular"),
                                                            ("Poligonal", "Poligonal"), ("Em L", "Em L"))),
    Propriedade("b", "Largura (b)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=0),
    Propriedade("h", "Altura (h)", "Seção", NUMERO, grandeza="dimensao_secao", minimo=0.0, minimo_inclusivo=False,
                casas=0),
    Propriedade("area", "Área", "Seção", CALCULADO, calcular=lambda o: f"{o['b'] * o['h'] * 1e4:.0f} cm²"),
    Propriedade("apoio", "Apoio", "Vínculos", ESCOLHA, opcoes=(("Sim", True), ("Não", False))),
    Propriedade("lado", "Lado", "Vínculos", ESCOLHA, opcoes=(("Esq.", "e"), ("Dir.", "d"))),
    Propriedade("material", "Material", "Material", ESCOLHA,
                opcoes=tuple((f"C{n}", f"C{n}") for n in range(20, 55, 5))),
))
VIGA = DescricaoObjeto("Viga", "viga", (
    Propriedade("nome", "Nome"),
    Propriedade("b", "Largura (b)", "Seção", NUMERO, grandeza="dimensao_secao", casas=0),
))


class Objeto(dict):
    """Um elemento como os adaptadores da janela: dicionário e, se der, campos travados, fixos, bloqueados e ocultos."""

    def __init__(self, valores, travados=(), fixos=(), bloqueados=None, ocultos=None):
        super().__init__(valores)
        self._t, self._f, self._b, self._o = set(travados), set(fixos), dict(bloqueados or {}), ocultos

    def travados(self):
        return self._t

    def fixos_na_ocorrencia(self):
        return self._f

    def bloqueados(self):
        return self._b


class ObjetoComOcultos(Objeto):
    def ocultos_para(self, valores):
        return {"h"} if valores.get("forma") == "Circular" else set()


def pilar(nome="P1", b=0.2, h=0.4, forma="Retangular", **k):
    classe = ObjetoComOcultos if k.pop("com_ocultos", False) else Objeto
    return classe({"nome": nome, "obs": "", "forma": forma, "b": b, "h": h, "apoio": True, "lado": "e",
                   "material": "C30"}, **k)


def estado(ins: Inspector) -> dict:
    """Tudo o que o usuário vê ou que a janela lê do painel."""
    campos = {}
    for chave, campo in ins.campos.items():
        rotulo, caixa_rotulo, caixa, grupo = ins.linhas[chave]
        e = {"classe": type(campo).__name__, "habilitado": campo.isEnabled(), "dica": campo.toolTip(),
             "visivel": not caixa.isHidden() and not caixa_rotulo.isHidden(), "grupo": grupo,
             "rotulo": rotulo.text(), "rotulo_alterado": bool(rotulo.property("alterado"))}
        if isinstance(campo, CampoNumerico):
            e |= {"valor": repr(campo.valor()), "texto": campo.editor.text(), "vazio": campo.editor.placeholderText(),
                  "alterado": campo.alterado(), "valido": campo.valido(), "erro": not campo.mensagem.isHidden(),
                  "estado": campo.editor.property("estado") or "", "dica_editor": campo.editor.toolTip()}
        elif isinstance(campo, CampoEscolha):
            e |= {"valor": repr(campo.valor()), "texto": campo.currentText(), "alterado": campo.alterado(),
                  "itens": [campo.itemText(i) for i in range(campo.count())]}
        elif isinstance(campo, QLineEdit):
            e |= {"valor": repr(campo.valor()), "texto": campo.text(), "vazio": campo.placeholderText(),
                  "alterado": campo.alterado(), "valido": campo.valido(), "erro": not campo.mensagem.isHidden(),
                  "estado": campo.property("estado") or ""}
        else:
            assert isinstance(campo, QLabel)
            e |= {"texto": campo.text()}
        campos[chave] = e
    return {"campos": campos, "ordem": list(ins.linhas),
            "grupos": {n: (g.botao.isChecked(), g.isHidden(), g.corpo.isHidden()) for n, g in ins.grupos.items()},
            "titulo": ins.titulo.text(), "subtitulo": ins.subtitulo.text(), "busca": (ins.busca.isHidden(),
                                                                                    ins.busca.text()),
            "aplicar": ins.barra.botao_aplicar.isEnabled(), "motivo": ins.barra.motivo.text(),
            "barra": [c.objectName() for c in ins.barra.campos], "figura": dict(ins.figura.valores)
            if ins.figura is not None else None, "ocultos": sorted(ins.ocultos), "travados": sorted(ins.travados),
            "alteracoes": {k: repr(v) for k, v in ins.alteracoes().items()},
            "rolagem": ins.rolagem.verticalScrollBar().value(), "rola": ins.rolagem.verticalScrollBar().maximum() > 0}


def baixo(qtbot) -> Inspector:
    """Inspector baixo, na tela: o painel do pilar rola (a posição da rolagem também tem de voltar ao alto)."""
    ins = Inspector()
    qtbot.addWidget(ins)
    ins.resize(320, 260)
    ins.show()
    return ins


def igual_ao_novo(qtbot, ins, descricao, objetos, titulo):
    ins.mostrar(descricao, objetos, titulo)
    novo = baixo(qtbot)
    novo.mostrar(descricao, objetos, titulo)
    assert estado(ins) == estado(novo)


def mexer(ins):
    """O que o usuário faz no painel antes de escolher outro elemento: digita valor inválido, troca escolhas, fecha
    um grupo, busca, escreve no texto obrigatório até apagar."""
    ins.campos["b"].editor.setText("abc")
    ins.campos["b"].editor.textEdited.emit("abc")
    material = ins.campos["material"]
    material.setCurrentIndex(material.count() - 1)
    material.activated.emit(material.count() - 1)
    ins.campos["nome"].setText("")
    ins.campos["nome"].textEdited.emit("")
    ins.busca.setText("se")
    ins.grupos["Vínculos"].botao.setChecked(False)
    barra = ins.rolagem.verticalScrollBar()
    barra.setValue(barra.maximum())


def test_segunda_selecao_reaproveita_os_campos(qtbot):
    ins = Inspector()
    qtbot.addWidget(ins)
    ins.mostrar(PILAR, [pilar("P1")], "P1")
    campo_b = ins.campos["b"]
    ins.mostrar(PILAR, [pilar("P2", b=0.3)], "P2")
    assert ins.campos["b"] is campo_b                     # o mesmo widget, com o valor novo
    assert ins.campos["b"].valor() == 0.3
    ins.mostrar(VIGA, [Objeto({"nome": "V1", "b": 0.14})], "V1")
    ins.mostrar(PILAR, [pilar("P3")], "P3")
    assert ins.campos["b"] is campo_b                     # o painel do pilar ficou guardado enquanto a viga aparecia


def test_painel_reaproveitado_igual_ao_montado_do_zero(qtbot):
    ins = baixo(qtbot)
    sequencia = [
        ([pilar("P1")], "P1"),
        ([pilar("P2", b=0.25, travados={"h"})], "P2"),
        ([pilar("P3", h=0.6, fixos={"material"}, bloqueados={"lado": "Vem do nível vinculado"})], "P3"),
        ([pilar("P4", forma="Circular", com_ocultos=True)], "P4"),
        ([pilar("P5", com_ocultos=True)], "P5"),
        ([pilar("P6"), pilar("P7", b=0.3, forma="Circular")], "P6"),          # vários: «(vários)» e sem figura
        ([pilar("P8"), pilar("P9")], "P8"),
        ([pilar("P10", b=0.5)], "P10"),
    ]
    for objetos, titulo in sequencia:
        igual_ao_novo(qtbot, ins, PILAR, objetos, titulo)
        if len(objetos) == 1:
            mexer(ins)
    igual_ao_novo(qtbot, ins, VIGA, [Objeto({"nome": "V1", "b": 0.14})], "V1")
    igual_ao_novo(qtbot, ins, PILAR, [pilar("P11")], "P11")


def test_cancelar_volta_aos_valores_do_elemento(qtbot):
    ins = baixo(qtbot)
    ins.mostrar(PILAR, [pilar("P1")], "P1")
    mexer(ins)
    assert ins.alteracoes()
    ins.barra.cancelar.emit()
    assert not ins.alteracoes()
    novo = baixo(qtbot)
    novo.mostrar(PILAR, [pilar("P1")], "P1")
    assert estado(ins) == estado(novo)


def test_campos_alterados_aplicam_so_o_que_mudou_no_painel_reaproveitado(qtbot):
    ins = Inspector()
    qtbot.addWidget(ins)
    recebido = []
    ins.aplicado.connect(recebido.append)
    ins.mostrar(PILAR, [pilar("P1")], "P1")
    mexer(ins)
    ins.mostrar(PILAR, [pilar("P2", h=0.5)], "P2")
    ins.campos["h"].editor.setText("60")
    ins.campos["h"].editor.textEdited.emit("60")
    assert ins.barra.botao_aplicar.isEnabled()
    ins.barra.aplicar.emit()
    assert recebido == [{"h": 0.6}]


def test_limpar_e_painel_externo_nao_apagam_o_guardado(qtbot):
    from PySide6.QtWidgets import QWidget
    ins = Inspector()
    qtbot.addWidget(ins)
    ins.mostrar(PILAR, [pilar("P1")], "P1")
    campo_b = ins.campos["b"]
    ins.limpar()
    externo = QWidget()
    ins.mostrar_painel("Folha", externo)
    ins.mostrar(PILAR, [pilar("P2", b=0.35)], "P2")
    assert ins.campos["b"] is campo_b and campo_b.editor.text() == "35"
    assert ins.conteudo_da_rolagem() is campo_b.window() or ins.conteudo_da_rolagem().isAncestorOf(campo_b)


def test_guardados_sao_poucos(qtbot):
    ins = Inspector()
    qtbot.addWidget(ins)
    for n in range(PAINEIS_GUARDADOS + 4):
        descricao = DescricaoObjeto("Viga", "viga", (Propriedade("nome", "Nome"),
                                                     Propriedade(f"x{n}", f"X{n}", tipo=TEXTO)))
        ins.mostrar(descricao, [Objeto({"nome": "V", f"x{n}": "a"})], "V")
    assert len(ins._paineis) == PAINEIS_GUARDADOS


def test_opcao_true_e_1_nao_se_confundem(qtbot):
    """Sim/Não com True/False vira chave; com 1/0, seletor ou lista: a forma do painel leva o tipo do dado."""
    ins = Inspector()
    qtbot.addWidget(ins)
    com_bool = DescricaoObjeto("X", "viga", (Propriedade("a", "A", tipo=ESCOLHA, opcoes=(("Sim", True), ("Não", False))),))
    com_int = DescricaoObjeto("X", "viga", (Propriedade("a", "A", tipo=ESCOLHA, opcoes=(("Sim", 1), ("Não", 0))),))
    ins.mostrar(com_bool, [Objeto({"a": True})], "X")
    tipo_bool = type(ins.campos["a"])
    ins.mostrar(com_int, [Objeto({"a": 1})], "X")
    assert type(ins.campos["a"]) is not tipo_bool
