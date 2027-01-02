"""Painel das macros da estrutura metálica na vista de trabalho (MET.20d): os parâmetros da que vai ser criada ou da escolhida no desenho.

Como no Advance Steel, a macro nasce com os valores do painel e se muda por ele depois. O painel não toca no modelo: avisa a janela.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox, QVBoxLayout,
                               QWidget)

from estructo.aplicacoes import catalogo_ligacoes as ct
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import conjuntos_metalicos as cj
from estructo_ui.barra_opcoes import ligar_familia
from estructo_ui.entrada import CampoEscolha, CampoNumerico

DESENHOS = {cj.TESOURA: "macro_tesoura", cj.TERCAS: "macro_tercas", cj.COBERTURA: "macro_contraventamento_cobertura",
            cj.VERTICAL: "macro_contraventamento", cj.PILAR: "macro_pilar_trelicado",
            cj.CORRENTES: "macro_correntes", cj.FECHAMENTO: "macro_fechamento", cj.MAOS: "macro_mao_francesa",
            cj.ABERTURA: "macro_abertura", cj.ABRIR: "macro_abertura_cobertura", cj.VAZAR: "macro_abertura_piso", cj.COBRIR: "macro_telhas", cj.REVESTIR: "macro_telhas_parede", cj.AREA: "macro_painel_area",
            cj.CALHAR: "macro_calha", cj.RUFAR: "macro_cumeeira",
            cj.ESCADA: "macro_escada", cj.ESCADA_LU: "macro_escada_lu", cj.ESCADA_CENTRAL: "macro_escada_central", cj.GUARDA_CORPO: "macro_guarda_corpo", cj.MARINHEIRO: "macro_escada_marinheiro",
            cj.HELICOIDAL: "macro_escada_helicoidal", cj.PISO: "macro_piso"}
CURTOS = {cj.COBERTURA: "Contrav. cobertura", cj.VERTICAL: "Contrav. vertical", cj.CORRENTES: "Correntes", cj.ABERTURA: "Abertura",
          cj.ESCADA_LU: "Escada L ou U", cj.ESCADA_CENTRAL: "Longarina central", cj.COBRIR: "Telhas", cj.REVESTIR: "Painéis", cj.AREA: "Steel deck"}
DE_ABERTURA = (cj.ABERTURA, cj.ABRIR, cj.VAZAR)             # AS.9z3: um comando só; a macro sai do que está embaixo do vão
DO_VAO = ("Marque o vão em cima do que ele abre: na vista de pé, a parede; na planta, a cobertura, a laje de painéis ou o piso metálico. Retangular: dois cantos opostos. "
          "Poligonal, nas paredes e no piso metálico: os vértices, e Enter fecha.")
NO_TITULO = {cj.ABERTURA: "Abertura na parede"}
COMO = {cj.TESOURA: "Marque os dois apoios da tesoura.",
        cj.PILAR: "Marque a base e o topo do pilar.",
        cj.VERTICAL: "Marque dois cantos opostos do painel, entre os pilares.",
        cj.TERCAS: "Clique nos banzos superiores ou nas vigas de cobertura de um pórtico. Os paralelos entram sozinhos.",
        cj.COBERTURA: "Clique nos banzos superiores ou nas vigas de cobertura de um pórtico. Os paralelos entram sozinhos.",
        cj.CORRENTES: "Clique numa terça. As outras da mesma macro entram sozinhas.",
        cj.FECHAMENTO: "Retangular: marque dois cantos opostos. Poligonal: marque os vértices e feche com Enter. Num plano de trabalho fora do eixo dos "
                       "pilares, a longarina encosta nesse plano.",
        cj.ABERTURA: DO_VAO,
        cj.ABRIR: DO_VAO,
        cj.COBRIR: "Clique numa terça. As outras da mesma macro entram sozinhas.",
        cj.REVESTIR: "Clique numa longarina do fechamento. A parede inteira entra, com o oitão e as aberturas.",
        cj.CALHAR: "Clique numa água da telha ou nas duas que se encontram. A calha vai no ponto mais baixo: no beiral ou entre as duas.",
        cj.RUFAR: "Clique numa água da telha ou nas duas que se encontram. A peça vai no ponto mais alto: rufo na borda livre, cumeeira no encontro.",
        cj.AREA: "Marque dois cantos opostos da área: na planta do pavimento para o piso, ou numa vista de pé.",
        cj.VAZAR: DO_VAO,
        cj.ESCADA: "Marque o pé e o topo, numa vista de lado ou na planta. No topo, a face de cima da viga em que a escada chega.",
        cj.ESCADA_LU: "Marque o pé e depois o rumo do primeiro lance: na planta, com a altura no painel; numa vista de lado, o segundo ponto na cota de "
                      "cima. A escada desliza até 1,5 m para encostar na viga em que chega. Com três lances, ela vira duas vezes.",
        cj.ESCADA_CENTRAL: "Marque o pé e o topo, numa vista de lado ou na planta. No topo, a face de cima da viga em que a escada chega, de frente para ela.",
        cj.GUARDA_CORPO: "Clique num piso metálico, para cercar as bordas livres e as aberturas dele, ou nas vigas e longarinas. A longarina traz as outras "
                         "do mesmo lado da escada.",
        cj.PISO: "Na planta, marque dois cantos opostos, nos eixos das vigas em que o piso se apoia.",
        cj.MARINHEIRO: "Numa vista de lado, marque o pé e o topo na face da parede ou do perfil. Na planta, a face e depois o lado de quem sobe.",
        cj.HELICOIDAL: "Na planta, marque o centro do poste e depois onde ela começa. Numa vista de lado, o pé e o topo do poste.",
        cj.MAOS: "Clique nos banzos superiores ou nas vigas de cobertura de um pórtico. Os paralelos entram sozinhos."}
ESCOLHA = {cj.CORRENTES: "Escolha terças.", cj.COBRIR: "Escolha terças.", cj.REVESTIR: "Escolha longarinas do fechamento.",
          cj.CALHAR: "Clique dentro de uma água coberta por telha.", cj.RUFAR: "Clique dentro de uma água coberta por telha.",
          cj.GUARDA_CORPO: "Escolha um piso metálico, vigas ou longarinas de escada."}
SEM_SOLTAR = (cj.ESCADA, cj.ESCADA_LU, cj.ESCADA_CENTRAL, cj.GUARDA_CORPO, cj.MARINHEIRO, cj.HELICOIDAL, cj.PISO)          # os cortes, as chapas e as cargas delas vivem na macro

DO_DESENHO = {cj.TESOURA: frozenset({"contorno", "inclinacao", "flecha", "altura", "inferior", "trelicado", "painel", "apoio", "beiral"}),      # MET.44b: no croqui, quem diz é ele
              cj.PILAR: frozenset({"largura", "linha", "trelicado", "painel"})}

_COM_MODELO = {m.tipo for m in ct.MODELOS if m.tipo}


class _CampoPerfil(QWidget):
    mudou = Signal()

    def __init__(self, valor: str, curvo: bool = False) -> None:
        super().__init__()
        linha = QHBoxLayout(self)
        linha.setContentsMargins(0, 0, 0, 0)
        familia = ba.familia_de(valor)
        self.campos = {"familia": CampoEscolha([(f, f) for f in (ba.QUE_CURVAM if curvo else ba.familias(familia, de_barra=True)) if f not in ba.COM_MEDIDAS], familia),
                       "perfil": CampoEscolha([(n, n) for n in ba.da_familia(familia, valor)], valor)}
        ligar_familia(self.campos)
        self.campos["familia"].setMinimumWidth(84)
        self.campos["familia"].setToolTip("Série")
        self.campos["perfil"].setMinimumWidth(120)
        linha.addWidget(self.campos["familia"], 2)
        linha.addWidget(self.campos["perfil"], 3)
        self.campos["perfil"].escolhaAlterada.connect(lambda _v: self.mudou.emit())

    def valor(self) -> str:
        return self.campos["perfil"].valor()

    def definir(self, valor: str) -> None:
        familia = ba.familia_de(valor)
        self.campos["familia"].definir_valor(familia)
        self.campos["perfil"].trocar_opcoes([(n, n) for n in ba.da_familia(familia, valor)], valor)


class PainelMacro(QFrame):
    mudou = Signal()                 # um parâmetro mudou: refazer a prévia
    aplicar = Signal()
    soltar = Signal()
    apagar = Signal()
    fechar = Signal()
    abrir_abertura = Signal()        # AS.6: marcar uma abertura no piso
    tirar_abertura = Signal()
    formaDaParede = Signal()         # AS.9z2: retângulo ou poligonal
    marcar_parede = Signal()
    listar = Signal()
    verificar_laje = Signal()
    abrir_croqui = Signal()          # MET.44b: desenhar a treliça barra a barra
    largar_croqui = Signal()
    guardarPadrao = Signal()         # MET.38c e, nas escadas, AS.11b
    fonte, COMO = cj, COMO           # o módulo dos tipos e parâmetros; o painel das ligações troca os dois (MET.28)
    AO_MUDAR = "Mude os valores e aplique. Barra desta macro mudada à mão volta a seguir a macro."

    def __init__(self, pai=None) -> None:
        super().__init__(pai)
        self.setMinimumWidth(340)
        self.tipo = ""
        self.guardados = {t: self.fonte.padroes(t) for t in self.fonte.TIPOS}         # os últimos usados de cada macro, para a próxima
        self.campos: dict[str, QWidget] = {}
        self._rotulos: dict[str, QLabel] = {}
        self._calado = False
        coluna = QVBoxLayout(self)
        coluna.setContentsMargins(10, 8, 10, 8)
        topo = QHBoxLayout()
        self.titulo = QLabel(wordWrap=True)
        self.titulo.setStyleSheet("font-weight: 600; font-size: 14px")
        fechar = QPushButton("Fechar", flat=True, toolTip="Volta a selecionar (Esc)")
        fechar.clicked.connect(self.fechar)
        topo.addWidget(self.titulo, 1)
        topo.addWidget(fechar)
        self.como = QLabel(wordWrap=True)
        self.rolagem = QScrollArea(widgetResizable=True)
        self.rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
        self.rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.resumo = QLabel(wordWrap=True)
        botoes = QHBoxLayout()
        self.botao_aplicar = QPushButton("Criar", default=True)
        self.botao_soltar = QPushButton("Soltar barras", toolTip="As barras ficam e deixam de seguir os parâmetros da macro")
        self.botao_apagar = QPushButton("Apagar", toolTip="Apaga a macro com todas as barras dela")
        for botao, sinal in ((self.botao_aplicar, self.aplicar), (self.botao_soltar, self.soltar), (self.botao_apagar, self.apagar)):
            botao.clicked.connect(sinal)
            botoes.addWidget(botao)
        coluna.addLayout(topo)
        coluna.addWidget(self.como)
        self.coluna = coluna
        coluna.addWidget(self.rolagem, 1)
        das_aberturas = QHBoxLayout()                      # AS.6
        self.forma_abertura = QComboBox(toolTip="Forma da próxima abertura")
        self.forma_abertura.addItems((cj.RETANGULAR, cj.POLIGONAL, cj.CIRCULAR))
        das_aberturas.addWidget(self.forma_abertura)
        self.botao_abertura = QPushButton("Marcar abertura", toolTip="Marque a abertura na planta. As peças se recortam e a borda ganha o rodapé.")
        self.botao_sem_abertura = QPushButton("Tirar a última", toolTip="Fecha a última abertura marcada")
        for botao, sinal in ((self.botao_abertura, self.abrir_abertura), (self.botao_sem_abertura, self.tirar_abertura)):
            botao.clicked.connect(sinal)
            das_aberturas.addWidget(botao)
        coluna.addLayout(das_aberturas)
        do_croqui = QHBoxLayout()                          # MET.44b
        self.pelo_croqui = False
        self.botao_croqui = QPushButton("Treliça por croqui…", toolTip="Desenha e ajusta a treliça barra a barra: layers, espaços iguais, alturas, pontos que se "
                                        "arrastam, medidas e cotas.")
        self.botao_sem_croqui = QPushButton("Voltar aos valores", toolTip="Larga o croqui: a geometria volta a ser a dos valores do painel.")
        for botao, sinal in ((self.botao_croqui, self.abrir_croqui), (self.botao_sem_croqui, self.largar_croqui)):
            botao.clicked.connect(sinal)
            do_croqui.addWidget(botao)
        coluna.addLayout(do_croqui)
        da_parede = QHBoxLayout()                          # AS.9z2
        self._formas: dict[bool, str] = {}                  # a última da parede (True) e a do vão
        self.forma_parede = QComboBox(toolTip="Como se marca a parede ou o vão na vista")
        self.forma_parede.addItems((cj.RETANGULAR, cj.POLIGONAL))
        self.forma_parede.currentTextChanged.connect(self._ao_trocar_forma)
        self.botao_parede = QPushButton("Marcar de novo", toolTip="Marque outra vez a parede na vista. Os valores do painel ficam.")
        self.botao_parede.clicked.connect(self.marcar_parede)
        da_parede.addWidget(self.forma_parede, 1)
        da_parede.addWidget(self.botao_parede, 1)
        coluna.addLayout(da_parede)
        coluna.addWidget(self.resumo)
        self.botao_lista = QPushButton("Lista de chapas…", toolTip="Quantidade, medidas e massa das chapas de todo o edifício")
        self.botao_lista.clicked.connect(self.listar)
        self.botao_padrao = QPushButton("Salvar como padrão…", toolTip="Guarda estes valores com nome e código seus, na categoria deles na biblioteca.")
        self.botao_padrao.clicked.connect(self.guardarPadrao)
        botoes.addWidget(self.botao_padrao)
        coluna.addLayout(botoes)
        coluna.addWidget(self.botao_lista)
        self.botao_laje = QPushButton("Verificar a laje…", toolTip="Fôrma na concretagem, laje mista em serviço e catálogo do fabricante")
        self.botao_laje.clicked.connect(self.verificar_laje)
        coluna.addWidget(self.botao_laje)

    # --- montagem -------------------------------------------------------------------------------------------------
    def abrir(self, tipo: str, conjunto=None) -> None:
        """Os parâmetros da macro que vai ser criada ou, com `conjunto`, os dela."""
        self._calado = True
        self.pelo_croqui = conjunto is not None and bool(getattr(conjunto, "croqui", None))
        if tipo != self.tipo:
            self._montar(tipo)
        self._escrever({**self.fonte.padroes(tipo), **conjunto.parametros} if conjunto is not None else self.guardados[tipo])
        self._calado = False
        self.titulo.setText(f"{conjunto.nome}: {tipo[0].lower()}{tipo[1:]}" if conjunto is not None else NO_TITULO.get(tipo, tipo))
        chapas = tipo in cj.SEM_BARRAS
        self.como.setText(self.COMO[tipo] if conjunto is None else "Mude os valores e aplique. As chapas seguem as barras em que se apoiam." if chapas
                          else "Mude os valores e aplique. Apagada, volta o que a macro da telha tiver." if tipo in cj.DE_AGUA
                          else self.AO_MUDAR)
        if self.pelo_croqui:
            self.como.setText("A geometria é a do croqui. Aqui se mudam os perfis, os apoios e a repetição." if tipo == cj.TESOURA else
                              "A geometria é a do croqui da face da largura. Aqui se mudam os banzos, a profundidade, a base, os perfis e a repetição.")
        self.botao_croqui.setText("Pilar por croqui…" if tipo == cj.PILAR else "Treliça por croqui…")
        self.botao_croqui.setVisible(conjunto is not None and tipo in DO_DESENHO)
        self.botao_sem_croqui.setVisible(self.pelo_croqui)
        self.botao_lista.setVisible(chapas)
        self.botao_laje.setVisible(tipo == cj.AREA and conjunto is not None)
        self.botao_aplicar.setText("Aplicar" if conjunto is not None else "Criar")
        self.botao_soltar.setVisible(conjunto is not None and tipo not in (cj.ABERTURA, cj.ABRIR, cj.VAZAR, *cj.DE_AGUA, *SEM_SOLTAR) and not chapas)        # sem a macro a parede, as terças e a laje se fechariam
        self.botao_apagar.setVisible(conjunto is not None)
        self.botao_padrao.setVisible(tipo in _COM_MODELO)
        do_piso = conjunto is not None and tipo == cj.PISO
        self.forma_abertura.setVisible(do_piso)
        self.botao_abertura.setVisible(do_piso)
        self.botao_sem_abertura.setVisible(do_piso and len(conjunto.pontos) > 4)
        self.forma_parede.setVisible(tipo == cj.FECHAMENTO or tipo in DE_ABERTURA and conjunto is None)
        if conjunto is None:
            self.escolher_forma(self._formas.get(tipo == cj.FECHAMENTO, cj.RETANGULAR))
        self.botao_parede.setVisible(tipo == cj.FECHAMENTO and conjunto is not None)
        if tipo == cj.FECHAMENTO and conjunto is not None:
            self.escolher_forma(cj.POLIGONAL if len(conjunto.pontos) > 4 else cj.RETANGULAR)
        self._mostrar_os_que_valem()

    def _ao_trocar_forma(self, forma: str) -> None:
        self._formas[self.tipo == cj.FECHAMENTO] = forma
        self._mostrar_os_que_valem()
        self.formaDaParede.emit()

    def escolher_forma(self, forma: str) -> None:
        """A da parede mostrada, sem avisar como escolhida aqui."""
        self.forma_parede.blockSignals(True)
        self.forma_parede.setCurrentText(forma)
        self.forma_parede.blockSignals(False)

    def mostrar_modelo(self, modelo) -> None:
        """MET.38: o nome, os cliques na ordem e os valores da figura."""
        self.titulo.setText(modelo.titulo)
        self.como.setText(ct.ordem(modelo))
        self.levar({**self.valores(), **ct.da_figura(modelo)})

    def levar(self, valores: dict) -> None:
        """MET.36: os valores mudados fora do painel, sem avisar como digitados aqui."""
        self._calado = True
        self._escrever(valores)
        self._calado = False
        self._mostrar_os_que_valem()

    def _montar(self, tipo: str) -> None:
        self.tipo, self.campos, self._rotulos, self._grupos = tipo, {}, {}, {}
        corpo = QWidget()
        grade = QGridLayout(corpo)
        grade.setContentsMargins(0, 4, 6, 4)
        grade.setColumnStretch(1, 1)
        grupo, linha = "", 0
        for p in self.fonte.PARAMETROS[tipo]:
            if p.grupo != grupo:
                grupo = p.grupo
                titulo = QLabel(grupo)
                titulo.setStyleSheet("font-weight: 600; margin-top: 6px")
                grade.addWidget(titulo, linha, 0, 1, 2)
                self._grupos[titulo] = []
                linha += 1
            self._grupos[titulo].append(p.chave)
            campo = self._campo(p)
            campo.setToolTip(p.ajuda)
            rotulo = QLabel(p.rotulo, toolTip=p.ajuda)
            grade.addWidget(rotulo, linha, 0)
            grade.addWidget(campo, linha, 1)
            self.campos[p.chave], self._rotulos[p.chave] = campo, rotulo
            linha += 1
        grade.setRowStretch(linha, 1)
        self.rolagem.setWidget(corpo)

    def _largura(self) -> None:
        """A dos campos inteiros: a lista só rola na vertical."""
        corpo = self.rolagem.widget()
        if corpo is not None:
            corpo.ensurePolished()
            corpo.layout().activate()
            self.rolagem.setMinimumWidth(corpo.minimumSizeHint().width() + self.rolagem.verticalScrollBar().sizeHint().width() + 4)
            self.setMinimumWidth(max(self.minimumWidth(), self.rolagem.minimumWidth() + 20))       # não encolhe ao trocar de macro

    def showEvent(self, ev) -> None:  # noqa: N802
        super().showEvent(ev)
        self._largura()

    def _campo(self, p) -> QWidget:
        if p.perfil:
            campo = _CampoPerfil(p.padrao, getattr(p, "curvo", False))
            campo.mudou.connect(self._ao_mudar)
        elif p.opcoes:
            campo = CampoEscolha([(o, o) for o in p.opcoes], p.padrao)
            campo.escolhaAlterada.connect(lambda _v: self._ao_mudar())
        elif isinstance(p.padrao, bool):
            campo = QCheckBox(checked=p.padrao)
            campo.toggled.connect(lambda _v: self._ao_mudar())
        elif p.inteiro:
            campo = QSpinBox(minimum=int(p.minimo), maximum=int(p.maximo), value=p.padrao)
            campo.valueChanged.connect(lambda _v: self._ao_mudar())
        elif p.grandeza:
            campo = CampoNumerico(p.grandeza, p.padrao, minimo=p.minimo, maximo=p.maximo, casas=p.casas, obrigatorio=not p.automatico,
                                  **({"unidade": p.unidade} if p.unidade else {}))
            if p.automatico:
                campo.editor.setPlaceholderText("automático")
            campo.valorAlterado.connect(lambda _v: self._ao_mudar())
        else:
            campo = QLineEdit(p.padrao)
            campo.textChanged.connect(lambda _v: self._ao_mudar())
        return campo

    # --- valores --------------------------------------------------------------------------------------------------
    def valores(self) -> dict:
        saida = {}
        for chave, c in self.campos.items():
            saida[chave] = (c.isChecked() if isinstance(c, QCheckBox) else c.value() if isinstance(c, QSpinBox) else c.text().strip()
                            if isinstance(c, QLineEdit) else c.valor())
        return saida

    def valido(self) -> bool:
        valem = self.fonte.valendo(self.tipo, self.valores()) - (DO_DESENHO[self.tipo] if self.pelo_croqui else set())
        return all(c.valido() for k, c in self.campos.items() if k in valem and isinstance(c, CampoNumerico))

    def _escrever(self, valores: dict) -> None:
        for chave, c in self.campos.items():
            v = valores[chave]
            if isinstance(c, _CampoPerfil):
                c.definir(v)
            elif isinstance(c, QCheckBox):
                c.setChecked(v)
            elif isinstance(c, QSpinBox):
                c.setValue(int(v))
            elif isinstance(c, QLineEdit):
                c.setText(str(v))
            else:
                if isinstance(c, CampoEscolha):
                    c.trocar_opcoes([(o, o) for o in self.fonte.opcoes(self.tipo, chave, valores)], v)
                c.definir_valor(v)

    def _ao_mudar(self) -> None:
        if not self._calado:
            self._mostrar_os_que_valem()
            self.mudou.emit()

    def _mostrar_os_que_valem(self) -> None:
        """Esconde o que não conta e troca as listas que dependem de outro campo."""
        v = self.valores()
        for p in self.fonte.PARAMETROS[self.tipo]:
            lista = self.fonte.opcoes(self.tipo, p.chave, v)
            campo = self.campos[p.chave]
            if p.opcoes and lista != p.opcoes or p.opcoes and campo.count() != len(lista):
                self._calado, antes = True, self._calado
                campo.trocar_opcoes([(o, o) for o in lista], v[p.chave] if v[p.chave] in lista else lista[0])
                self._calado = antes
                v[p.chave] = campo.valor()                   # a lista seguinte pode depender desta
        valem = self.fonte.valendo(self.tipo, self.valores())
        if self.tipo == cj.FECHAMENTO and self.forma_parede.currentText() == cj.POLIGONAL:
            valem -= {"oitao"}                               # o alto é o do contorno
        if self.pelo_croqui:
            valem -= DO_DESENHO[self.tipo]
        for chave, campo in self.campos.items():
            campo.setVisible(chave in valem)
            self._rotulos[chave].setVisible(chave in valem)
        for titulo, chaves in self._grupos.items():
            titulo.setVisible(not valem.isdisjoint(chaves))
        if self.isVisible():
            self._largura()
