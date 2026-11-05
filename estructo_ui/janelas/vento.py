"""Editor de vento do edifício (C.12.2), janela própria aberta pela aba Cargas da janela Dados do edifício.

Composição (Conceito A, painel "Ação de vento" e tabela de casos): à esquerda, os dados gerais da
NBR 6123 (V0, S1, categoria e classe para S2, grupo de S3, cota do terreno), cada um com a origem
do valor; à direita, a tabela de direções de incidência (nome, ângulo, Ca, largura e origens) e os
resultados somente leitura: por pavimento (cota N.O, z, S2, Vk, q) e forças de arrasto por direção.
C.12.3b: a direita virou abas; a segunda é o mapa de isopletas (`vento_mapa.PainelMapaIsopletas`), onde
o clique sugere V0 pelo arquivo do escritório e "Usar este V0" preenche V0 e a origem (confirmação do
usuário; grava só com o OK).

Nenhum cálculo aqui: S1, S2, S3, Vk, q e forças vêm de `estructo.cargas.vento`; descrições, tabelas e
classe pela maior dimensão, de `estructo.normas.vento_6123`; validação e cota do terreno padrão, de
`estructo.modelo`. A tela converte unidades na borda (ângulo ° ↔ rad, pressão kPa ↔ unidade de
apresentação, força kN ↔ unidade de apresentação, ADR-0001).

A janela edita uma cópia: `vento()` devolve o `Vento` montado e quem abriu (Dados do edifício) inclui
no próprio OK, num único passo de desfazer (`AplicarDadosEdificio`). Resultados só aparecem quando
os dados estão válidos; senão a janela lista as pendências. A faixa sobre os resultados diz até onde
vai a validação do cálculo (DUVIDAS D-10 e D-11).
"""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton, QScrollArea, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget,
    QVBoxLayout, QWidget,
)

from estructo import unidades as u
from estructo.cargas.vento import fatores, forcas_arrasto, vento_por_pavimento
from estructo.modelo import AVISO, ERRO, DirecaoVento, Edificio, Projeto, Vento, cota_terreno_vento, novo_id, validar
from estructo.normas.vento_6123 import (
    CASO_S1_USUARIO, CASOS_S1, CATEGORIAS, CLASSES, DESCRICAO_CASO_S1, DESCRICAO_CATEGORIA, DESCRICAO_CLASSE,
    DESCRICAO_GRUPO_S3, GRUPOS_S3, S1_NORMATIVO, S3_POR_GRUPO, VentoInvalido, classe_por_dimensao, origem,
)
from estructo_ui.entrada import BarraAplicarCancelar, CampoNumerico, Coluna, TabelaEditavel
from estructo_ui.janela_principal_util import faixa_aviso
from estructo_ui.janelas.vento_mapa import PainelMapaIsopletas
from estructo_ui.preferencias import Preferencias
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import icone

FAIXA_VALIDACAO = ("Cálculo pela NBR 6123:1988 validado só contra os oráculos manuais dos testes; edição 2023 e "
                   "tabelas a conferir (DUVIDAS D-10); q no topo da faixa de influência (hipótese conservadora, "
                   "D-11).")
SEM_RESULTADOS = "Resultados não calculados: corrija as pendências acima."
NAO_INFORMADO = "(não informado)"
NOTA_ANGULO = ("Ângulo: sentido para onde o vento sopra, medido do eixo X global no sentido anti-horário "
               "(convenção a confirmar contra o TQS, DUVIDAS D-11). Largura: fachada perpendicular ao vento.")
NOTA_FORCAS = ("Faixa de influência de cada nível: do meio do andar de baixo ao meio do andar de cima, recortada no "
               "terreno; Ae = largura × altura da faixa; Fa = Ca · q · Ae. Platibanda, ático e reservatório acima "
               "do último nível não entram (DUVIDAS D-11).")
COLUNAS_DIRECOES = [
    Coluna("nome", "Direção", obrigatorio=True),
    Coluna("angulo", "Ângulo", grandeza="angulo", casas=1, obrigatorio=True),
    Coluna("ca", "Ca", grandeza="adimensional", casas=2, minimo=0.0),
    Coluna("origem_ca", "Origem de Ca"),
    Coluna("largura", "Largura", grandeza="comprimento", casas=2, minimo=0.0),
    Coluna("origem_largura", "Origem da largura"),
]
# sugestão de nome e ângulo (°) para cada direção nova, na ordem
DIRECOES_SUGERIDAS = (("X+", 0.0), ("Y+", 90.0), ("X−", 180.0), ("Y−", 270.0))
# Velocidade (C.12.2): o ADR-0001 não tem grandeza de velocidade e a tabela global de grandezas do
# domínio não é alterada aqui (mudar o ADR-0001 é decisão do Eng. Rodrigo). A NBR 6123 e o domínio
# usam m/s; a conversão de apresentação fica local a esta tela. 1 km/h = 1000 m / 3600 s = 1/3,6 m/s.
UNIDADE_VELOCIDADE = "m/s"
FATORES_VELOCIDADE = {"m/s": 1.0, "km/h": 1.0 / 3.6}   # unidade → quanto vale em m/s (interna)


def velocidade_para_interna(valor: float, unidade: str = UNIDADE_VELOCIDADE) -> float:
    return valor * FATORES_VELOCIDADE[unidade]


def velocidade_de_interna(valor: float, unidade: str = UNIDADE_VELOCIDADE) -> float:
    return valor / FATORES_VELOCIDADE[unidade]


CASAS_PRESSAO = {"tf/m²": 4, "kgf/cm²": 5}   # demais unidades de pressão: 3 casas
CASAS_FORCA = {"tf": 3, "kN": 2, "kgf": 0, "N": 0}


def _fmt(valor: float, casas: int) -> str:
    return u.formatar_numero(valor, casas)


def unidade_pressao() -> str:
    return u.unidade_de_apresentacao("pressao")


def unidade_forca() -> str:
    return u.unidade_de_apresentacao("forca")


def apresentar_pressao(q_kpa: float) -> str:
    """q do domínio (kPa, ADR-0001) na unidade de apresentação (conversão de borda)."""
    un = unidade_pressao()
    return _fmt(u.de_interna(q_kpa, "pressao", un), CASAS_PRESSAO.get(un, 3))


def apresentar_forca(f_kn: float) -> str:
    un = unidade_forca()
    return _fmt(u.de_interna(f_kn, "forca", un), CASAS_FORCA.get(un, 2))


def apresentar_comprimento(x_m: float, casas: int = 3) -> str:
    return _fmt(u.de_interna(x_m, "comprimento", u.unidade_de_apresentacao("comprimento")), casas)


def apresentar_velocidade(v: float) -> str:
    return _fmt(velocidade_de_interna(v), 2)


def avisos_de_origem(vento: Vento) -> list[str]:
    """Origens que faltam e que a validação do domínio ainda não aponta (categoria, classe, grupo,
    cota do terreno informada e largura de cada direção). Só confere se o texto existe."""
    origens = vento.origens if isinstance(vento.origens, dict) else {}
    falta = []
    for campo, rotulo, informado in (("categoria", "categoria de rugosidade", vento.categoria in CATEGORIAS),
                                     ("classe", "classe", vento.classe in CLASSES),
                                     ("grupo_s3", "grupo de S3", vento.grupo_s3 in GRUPOS_S3),
                                     ("cota_terreno", "cota do terreno", vento.cota_terreno is not None)):
        if informado and not str(origens.get(campo, "")).strip():
            falta.append(f"Informe a origem da {rotulo}." if campo != "grupo_s3" else "Informe a origem do grupo de S3.")
    for k, d in enumerate(vento.direcoes):
        orig = d.origens if isinstance(d.origens, dict) else {}
        if d.largura > 0 and not str(orig.get("largura", "")).strip():
            falta.append(f"{d.nome or f'direção {k + 1}'}: informe a origem da largura.")
    return falta


def resumo_vento(vento: Vento | None) -> str:
    """Uma linha para a aba Cargas: o que está informado (sem resultado de cálculo)."""
    if vento is None:
        return "Vento não informado."
    partes = [f"V0 {_fmt(vento.v0, 1)} m/s" if vento.v0 > 0 else "V0 não informada",
              f"S1: {vento.caso_s1}",
              f"categoria {vento.categoria}" if vento.categoria else "categoria não informada",
              f"classe {vento.classe}" if vento.classe else "classe não informada",
              f"grupo {vento.grupo_s3}" if vento.grupo_s3 else "grupo não informado"]
    n = len(vento.direcoes)
    partes.append(f"{n} direç{'ão' if n == 1 else 'ões'}")
    return ", ".join(partes) + "."


def _preferencias_de(pai: QWidget | None) -> Preferencias:
    """Preferências da janela principal (D.1), procuradas na cadeia de pais; sem janela principal
    (testes, captura), as do usuário pelo mesmo `QSettings` da janela principal."""
    w = pai
    while w is not None:
        p = getattr(w, "preferencias", None)
        if isinstance(p, Preferencias):
            return p
        w = w.parent()
    from estructo_ui import janela_principal   # import tardio: a janela principal importa esta
    return Preferencias(janela_principal.configuracoes_do_usuario())


class JanelaVento(QDialog):
    """Editor de vento. `edificio` é a cópia de trabalho da janela Dados do edifício (pavimentos
    atuais, ainda não gravados); não é alterado. `vento()` devolve os dados editados."""

    def __init__(self, edificio: Edificio, pai: QWidget | None = None,
                 preferencias: Preferencias | None = None) -> None:
        super().__init__(pai)
        self.setObjectName("janelaVento")
        self.setWindowTitle(f"Vento (NBR 6123) — {edificio.nome}")
        self.edificio = copy.deepcopy(edificio)
        self.original = copy.deepcopy(edificio.vento) if edificio.vento is not None else Vento()
        self.resize(1340, 760)
        coluna = QVBoxLayout(self)
        self.divisor = QSplitter()
        esquerda = QScrollArea()
        esquerda.setWidgetResizable(True)
        esquerda.setFrameShape(QFrame.Shape.NoFrame)
        esquerda.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        esquerda.setWidget(self._dados_gerais())
        esquerda.setMinimumWidth(420)
        self.divisor.addWidget(esquerda)
        direita = QSplitter(Qt.Orientation.Vertical)
        direita.addWidget(self._grupo_direcoes())
        direita.addWidget(self._grupo_resultados())
        direita.setSizes([230, 470])
        # C.12.3b: abas à direita — direções e resultados (C.12.2) e o mapa de isopletas
        self.abas = QTabWidget()
        self.abas.setObjectName("abasVento")
        self.abas.addTab(direita, icone("cargas"), "Direções e resultados")
        self.painel_mapa = PainelMapaIsopletas(preferencias if preferencias is not None else _preferencias_de(pai))
        self.abas.addTab(self.painel_mapa, icone("planta"), "Mapa de isopletas")
        self.divisor.addWidget(self.abas)
        self.divisor.setStretchFactor(0, 0)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([460, 880])
        coluna.addWidget(self.divisor, 1)
        self.barra = BarraAplicarCancelar()
        self.barra.botao_aplicar.setText("OK")
        coluna.addWidget(self.barra)

        for campo in (self.origem_v0, self.origem_s1, self.origem_categoria, self.origem_classe,
                      self.origem_grupo, self.origem_terreno):
            campo.textEdited.connect(lambda *_: self._atualizar())
        for campo in (self.v0, self.s1, self.cota_terreno):
            campo.valorAlterado.connect(lambda *_: self._atualizar())
            campo.validadeAlterada.connect(lambda *_: self._atualizar())
        for combo in (self.categoria, self.classe, self.grupo):
            combo.currentIndexChanged.connect(lambda *_: self._atualizar())
        self.caso_s1.currentIndexChanged.connect(lambda *_: self._ao_mudar_caso_s1())
        self.informar_terreno.toggled.connect(lambda *_: self._atualizar())
        self.maior_dimensao.valorAlterado.connect(lambda *_: self._atualizar_sugestao_classe())
        self.maior_dimensao.validadeAlterada.connect(lambda *_: self._atualizar_sugestao_classe())
        self.botao_classe.clicked.connect(self.aplicar_classe_pela_dimensao)
        self.tabela.dadosAlterados.connect(self._atualizar)
        self.botao_adicionar.clicked.connect(self.adicionar_direcao)
        self.botao_remover.clicked.connect(self.remover_direcao)
        self.botao_mapa.clicked.connect(self.mostrar_mapa)
        self.painel_mapa.usarV0.connect(self.usar_v0_do_mapa)
        self.barra.aplicar.connect(self.accept)
        self.barra.cancelar.connect(self.reject)
        self._atualizar_sugestao_classe()
        self._ao_mudar_caso_s1()

    # --- montagem ------------------------------------------------------------------------
    @staticmethod
    def _secundario(texto: str = "", nome: str = "") -> QLabel:
        rotulo = QLabel(texto)
        rotulo.setWordWrap(True)
        rotulo.setStyleSheet(f"color:{CORES.texto_secundario};")
        if nome:
            rotulo.setObjectName(nome)
        return rotulo

    @staticmethod
    def _origem(texto: str, nome: str, exemplo: str) -> QLineEdit:
        campo = QLineEdit(texto)
        campo.setObjectName(nome)
        campo.setPlaceholderText(exemplo)
        return campo

    def _dados_gerais(self) -> QWidget:
        v = self.original
        orig = v.origens if isinstance(v.origens, dict) else {}
        conteudo = QWidget()
        coluna = QVBoxLayout(conteudo)

        g_v0 = QGroupBox("Velocidade básica V0 (5.1, isopletas)")
        f = QFormLayout(g_v0)
        # unidade de apresentação = interna (m/s): campo sem fator de conversão, rótulo m/s
        self.v0 = CampoNumerico("adimensional", v.v0 if v.v0 > 0 else None, casas=1, obrigatorio=False)
        self.v0.rotulo_unidade.setText(UNIDADE_VELOCIDADE)
        self.v0.setObjectName("campoV0")
        f.addRow("V0", self.v0)
        self.origem_v0 = self._origem(orig.get("v0", ""), "origemV0", "ex.: isopleta da figura 1, local da obra")
        f.addRow("Origem", self.origem_v0)
        self.botao_mapa = QPushButton(icone("planta"), "Escolher no mapa…")
        self.botao_mapa.setObjectName("escolherV0NoMapa")
        self.botao_mapa.setToolTip("Abre a aba Mapa de isopletas: clique no local da obra e confirme o V0 sugerido")
        f.addRow("", self.botao_mapa)
        coluna.addWidget(g_v0)

        g_s1 = QGroupBox("Fator topográfico S1 (5.2)")
        f = QFormLayout(g_s1)
        self.caso_s1 = QComboBox()
        self.caso_s1.setObjectName("casoS1")
        for caso in CASOS_S1:
            self.caso_s1.addItem(caso, caso)
        if v.caso_s1 not in CASOS_S1:
            self.caso_s1.addItem(f"{v.caso_s1} (desconhecido)", v.caso_s1)
        self.caso_s1.setCurrentIndex(self.caso_s1.findData(v.caso_s1))
        f.addRow("Terreno", self.caso_s1)
        self.descricao_s1 = self._secundario(nome="descricaoS1")
        f.addRow(self.descricao_s1)
        # S1 do usuário (talude ou morro); nos outros casos o campo mostra o valor da norma, desabilitado
        self._s1_usuario = v.s1
        self.s1 = CampoNumerico("adimensional", v.s1, casas=2, obrigatorio=False)
        self.s1.setObjectName("campoS1")
        f.addRow("S1", self.s1)
        self.origem_s1 = self._origem(orig.get("s1", ""), "origemS1", "obrigatória: cálculo da 5.2 b ou estudo")
        f.addRow("Origem de S1", self.origem_s1)
        coluna.addWidget(g_s1)

        g_s2 = QGroupBox("Rugosidade e dimensões para S2 (5.3)")
        f = QFormLayout(g_s2)
        self.categoria = QComboBox()
        self.categoria.setObjectName("categoriaVento")
        self.categoria.addItem(NAO_INFORMADO, "")
        for c in CATEGORIAS:
            self.categoria.addItem(f"Categoria {c}", c)
        if v.categoria and v.categoria not in CATEGORIAS:
            self.categoria.addItem(f"{v.categoria} (desconhecida)", v.categoria)
        self.categoria.setCurrentIndex(max(self.categoria.findData(v.categoria), 0))
        f.addRow("Categoria (5.3.1)", self.categoria)
        self.descricao_categoria = self._secundario(nome="descricaoCategoria")
        f.addRow(self.descricao_categoria)
        self.origem_categoria = self._origem(orig.get("categoria", ""), "origemCategoria",
                                             "ex.: vizinhança urbana densa (visita, imagem aérea)")
        f.addRow("Origem", self.origem_categoria)
        self.classe = QComboBox()
        self.classe.setObjectName("classeVento")
        self.classe.addItem(NAO_INFORMADO, "")
        for c in CLASSES:
            self.classe.addItem(f"Classe {c}", c)
        if v.classe and v.classe not in CLASSES:
            self.classe.addItem(f"{v.classe} (desconhecida)", v.classe)
        self.classe.setCurrentIndex(max(self.classe.findData(v.classe), 0))
        f.addRow("Classe (5.3.2)", self.classe)
        self.descricao_classe = self._secundario(nome="descricaoClasse")
        f.addRow(self.descricao_classe)
        # ajuda: classe pela maior dimensão (o domínio decide; o usuário escolhe aplicar)
        self.maior_dimensao = CampoNumerico("comprimento", None, casas=2, obrigatorio=False, minimo=0.0,
                                            minimo_inclusivo=False)
        self.maior_dimensao.setObjectName("maiorDimensao")
        self.maior_dimensao.editor.setPlaceholderText("ajuda: maior dimensão da fachada")
        f.addRow("Maior dimensão", self.maior_dimensao)
        linha = QHBoxLayout()
        self.sugestao_classe = self._secundario(nome="sugestaoClasse")
        linha.addWidget(self.sugestao_classe, 1)
        self.botao_classe = QPushButton("Usar esta classe")
        self.botao_classe.setObjectName("botaoClassePorDimensao")
        self.botao_classe.setToolTip("Classe pela maior dimensão horizontal ou vertical da fachada (5.3.2)")
        linha.addWidget(self.botao_classe, 0, Qt.AlignmentFlag.AlignTop)
        f.addRow(linha)
        self.origem_classe = self._origem(orig.get("classe", ""), "origemClasse",
                                          "ex.: maior dimensão da fachada 34 m (5.3.2)")
        f.addRow("Origem", self.origem_classe)
        coluna.addWidget(g_s2)

        g_s3 = QGroupBox("Fator estatístico S3 (5.4, tabela 3)")
        f = QFormLayout(g_s3)
        self.grupo = QComboBox()
        self.grupo.setObjectName("grupoS3")
        self.grupo.addItem(NAO_INFORMADO, 0)
        for g in GRUPOS_S3:
            self.grupo.addItem(f"Grupo {g} — S3 = {_fmt(S3_POR_GRUPO[g], 2)}", g)
        if v.grupo_s3 and v.grupo_s3 not in GRUPOS_S3:
            self.grupo.addItem(f"{v.grupo_s3} (desconhecido)", v.grupo_s3)
        self.grupo.setCurrentIndex(max(self.grupo.findData(v.grupo_s3), 0))
        f.addRow("Grupo", self.grupo)
        self.descricao_grupo = self._secundario(nome="descricaoGrupo")
        f.addRow(self.descricao_grupo)
        self.origem_grupo = self._origem(orig.get("grupo_s3", ""), "origemGrupo", "ex.: edifício residencial")
        f.addRow("Origem", self.origem_grupo)
        coluna.addWidget(g_s3)

        g_t = QGroupBox("Terreno (altura z do vento)")
        f = QFormLayout(g_t)
        self.informar_terreno = QCheckBox("Informar a cota do terreno")
        self.informar_terreno.setObjectName("informarTerreno")
        self.informar_terreno.setChecked(v.cota_terreno is not None)
        f.addRow(self.informar_terreno)
        un = u.unidade_de_apresentacao("comprimento")
        self.cota_terreno = CampoNumerico("comprimento", v.cota_terreno, casas=3 if un == "m" else 1,
                                          obrigatorio=False)
        self.cota_terreno.setObjectName("cotaTerreno")
        f.addRow("Cota absoluta (N.O)", self.cota_terreno)
        self.origem_terreno = self._origem(orig.get("cota_terreno", ""), "origemTerreno",
                                           "ex.: levantamento topográfico")
        f.addRow("Origem", self.origem_terreno)
        self.terreno_padrao = self._secundario(nome="terrenoPadrao")
        f.addRow(self.terreno_padrao)
        coluna.addWidget(g_t)
        coluna.addStretch(1)
        return conteudo

    def _grupo_direcoes(self) -> QWidget:
        grupo = QGroupBox("Direções de incidência e coeficientes de arrasto")
        caixa = QVBoxLayout(grupo)
        linhas = []
        for d in self.original.direcoes:
            orig = d.origens if isinstance(d.origens, dict) else {}
            linhas.append({"nome": d.nome, "angulo": d.angulo, "ca": d.ca if d.ca > 0 else None,
                           "origem_ca": orig.get("ca", ""), "largura": d.largura if d.largura > 0 else None,
                           "origem_largura": orig.get("largura", ""), "id": d.id})
        self.tabela = TabelaEditavel(COLUNAS_DIRECOES, linhas)
        self.tabela.setObjectName("tabelaDirecoes")
        cab = self.tabela.horizontalHeader()
        for k, c in enumerate(COLUNAS_DIRECOES):
            if c.chave not in ("origem_ca", "origem_largura"):
                cab.setSectionResizeMode(k, QHeaderView.ResizeMode.ResizeToContents)
        caixa.addWidget(self.tabela, 1)
        linha = QHBoxLayout()
        self.botao_adicionar = QPushButton("Adicionar direção")
        self.botao_adicionar.setObjectName("adicionarDirecao")
        self.botao_remover = QPushButton("Remover direção")
        self.botao_remover.setObjectName("removerDirecao")
        linha.addWidget(self.botao_adicionar)
        linha.addWidget(self.botao_remover)
        linha.addWidget(self._secundario(NOTA_ANGULO), 1)
        caixa.addLayout(linha)
        return grupo

    def _grupo_resultados(self) -> QWidget:
        grupo = QGroupBox("Resultados (somente leitura)")
        caixa = QVBoxLayout(grupo)
        self.faixa_validacao = faixa_aviso(FAIXA_VALIDACAO, "ambar", "aviso")
        self.faixa_validacao.setObjectName("faixaValidacaoVento")
        self.faixa_validacao.findChildren(QLabel)[1].setWordWrap(True)
        caixa.addWidget(self.faixa_validacao)
        self.pendencias = QListWidget()
        self.pendencias.setObjectName("pendenciasVento")
        self.pendencias.setMaximumHeight(110)
        caixa.addWidget(self.pendencias)
        self.sem_resultados = faixa_aviso(SEM_RESULTADOS, "erro", "erro")
        self.sem_resultados.setObjectName("semResultadosVento")
        caixa.addWidget(self.sem_resultados)
        self.fatores = self._secundario(nome="fatoresVento")
        self.fatores.setTextFormat(Qt.TextFormat.PlainText)
        caixa.addWidget(self.fatores)
        self.abas_resultado = QTabWidget()
        self.abas_resultado.setObjectName("abasResultadoVento")
        self.tabela_pavimentos = self._tabela_leitura()
        self.tabela_pavimentos.setObjectName("tabelaVentoPavimentos")
        self.abas_resultado.addTab(self.tabela_pavimentos, icone("pavimentos"), "Por pavimento")
        pagina = QWidget()
        cp = QVBoxLayout(pagina)
        cp.setContentsMargins(0, 4, 0, 0)
        self.abas_direcoes = QTabWidget()
        self.abas_direcoes.setObjectName("abasForcasDirecao")
        cp.addWidget(self.abas_direcoes, 1)
        self.sem_direcoes = self._secundario("Nenhuma direção de incidência: forças de arrasto não calculadas.",
                                             "semDirecoes")
        cp.addWidget(self.sem_direcoes)
        cp.addWidget(self._secundario(NOTA_FORCAS))
        self.abas_resultado.addTab(pagina, icone("cargas"), "Forças por direção")
        caixa.addWidget(self.abas_resultado, 1)
        # sem resultados, o espaço livre fica embaixo (as faixas não esticam)
        self.espaco_sem_resultados = QWidget()
        caixa.addWidget(self.espaco_sem_resultados, 1)
        for faixa in (self.faixa_validacao, self.sem_resultados):
            faixa.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        return grupo

    @staticmethod
    def _tabela_leitura() -> QTableWidget:
        t = QTableWidget()
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        t.setAlternatingRowColors(True)
        t.verticalHeader().hide()
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        return t

    # --- leitura da tela ------------------------------------------------------------------
    def s1_do_usuario(self) -> bool:
        return self.caso_s1.currentData() == CASO_S1_USUARIO

    def campos_validos(self) -> bool:
        """Só os campos em uso: S1 só no caso talude ou morro, cota só se informada."""
        campos = [self.v0]
        if self.s1_do_usuario():
            campos.append(self.s1)
        if self.informar_terreno.isChecked():
            campos.append(self.cota_terreno)
        return all(c.valido() for c in campos) and self.tabela.valido()

    @staticmethod
    def _por_origem(origens: dict, chave: str, texto: str, original: dict) -> None:
        texto = texto.strip()
        if texto or chave in original:
            origens[chave] = texto
        else:
            origens.pop(chave, None)

    def vento(self) -> Vento:
        """O `Vento` como está na tela (unidades internas; cópia nova). Campos e origens que a tela
        não edita passam do original intactos."""
        v = copy.deepcopy(self.original)
        orig_original = self.original.origens if isinstance(self.original.origens, dict) else {}
        origens = dict(orig_original)
        valor = self.v0.valor()
        v.v0 = valor if isinstance(valor, float) else 0.0
        v.caso_s1 = self.caso_s1.currentData()
        if v.caso_s1 == CASO_S1_USUARIO:
            s1 = self.s1.valor() if self.s1.editor.text().strip() else None
            v.s1 = s1 if isinstance(s1, float) else 0.0
        # nos outros casos `s1` não entra no cálculo (5.2 a, c) e o valor gravado fica como estava
        v.categoria = self.categoria.currentData()
        v.classe = self.classe.currentData()
        v.grupo_s3 = self.grupo.currentData()
        cota = self.cota_terreno.valor()
        v.cota_terreno = (cota if isinstance(cota, float) else float("nan")) if self.informar_terreno.isChecked() else None
        for chave, campo in (("v0", self.origem_v0), ("s1", self.origem_s1), ("categoria", self.origem_categoria),
                             ("classe", self.origem_classe), ("grupo_s3", self.origem_grupo),
                             ("cota_terreno", self.origem_terreno)):
            self._por_origem(origens, chave, campo.text(), orig_original)
        v.origens = origens
        anteriores = {d.id: d for d in self.original.direcoes}
        direcoes = []
        for linha in self.tabela.modelo.linhas:
            antes = anteriores.get(linha.get("id"))
            orig_d = dict(antes.origens) if antes is not None and isinstance(antes.origens, dict) else {}
            base = dict(orig_d)
            self._por_origem(orig_d, "ca", str(linha.get("origem_ca") or ""), base)
            self._por_origem(orig_d, "largura", str(linha.get("origem_largura") or ""), base)
            d = copy.deepcopy(antes) if antes is not None else DirecaoVento()
            d.nome = str(linha.get("nome") or "").strip()
            ang, ca, larg = linha.get("angulo"), linha.get("ca"), linha.get("largura")
            d.angulo = ang if isinstance(ang, float) else float("nan")
            d.ca = ca if isinstance(ca, float) else 0.0
            d.largura = larg if isinstance(larg, float) else 0.0
            d.origens = orig_d
            if linha.get("id"):
                d.id = linha["id"]
            direcoes.append(d)
        v.direcoes = direcoes
        return v

    def edificio_com_vento(self) -> Edificio:
        e = copy.deepcopy(self.edificio)
        e.vento = self.vento()
        return e

    def alterado(self) -> bool:
        return self.vento() != self.original

    def problemas(self) -> list[tuple[str, str]]:
        """(severidade, mensagem) do vento: validação do domínio (caminhos `.vento`), erros dos pavimentos
        (sem eles não há z) e as origens que faltam."""
        e = self.edificio_com_vento()
        lista = []
        for p in validar(Projeto(edificios=[e])):
            if p.caminho.startswith("edificios[0].vento"):
                lista.append((p.severidade, p.mensagem))
            elif p.caminho.startswith("edificios[0].pavimentos") and p.severidade == ERRO:
                lista.append((ERRO, f"Pavimentos: {p.mensagem}"))
        if not self.campos_validos():
            lista.insert(0, (ERRO, "Há campo com valor inválido (veja a mensagem junto do campo ou da célula)."))
        lista.extend((AVISO, m) for m in avisos_de_origem(e.vento))
        return lista

    # --- ações ---------------------------------------------------------------------------
    def adicionar_direcao(self) -> None:
        nomes = {str(l.get("nome") or "") for l in self.tabela.modelo.linhas}
        livre = next(((n, a) for n, a in DIRECOES_SUGERIDAS if n not in nomes), None)
        if livre is None:
            k = len(nomes) + 1
            while f"Direção {k}" in nomes:
                k += 1
            livre = (f"Direção {k}", 0.0)
        self.tabela.modelo.adicionar_linha({"nome": livre[0], "angulo": u.para_interna(livre[1], "angulo", "°"),
                                            "ca": None, "origem_ca": "", "largura": None, "origem_largura": "",
                                            "id": novo_id()})
        self.tabela.selectRow(self.tabela.modelo.rowCount() - 1)

    def remover_direcao(self) -> None:
        r = self.tabela.currentIndex().row()
        if 0 <= r < self.tabela.modelo.rowCount():
            self.tabela.modelo.remover_linha(r)

    def _atualizar_sugestao_classe(self) -> None:
        d = self.maior_dimensao.valor()
        if isinstance(d, float) and self.maior_dimensao.valido() and d > 0:
            classe = classe_por_dimensao(d)
            self.sugestao_classe.setText(f"Classe pela maior dimensão ({apresentar_comprimento(d, 2)} "
                                         f"{u.unidade_de_apresentacao('comprimento')}): <b>classe {classe}</b> "
                                         "(5.3.2). A escolha é sua.")
            self.botao_classe.setEnabled(True)
        else:
            self.sugestao_classe.setText("Classe pela maior dimensão: informe a maior dimensão horizontal ou "
                                         "vertical da fachada (5.3.2: A até 20 m, B até 50 m, C acima).")
            self.botao_classe.setEnabled(False)

    def aplicar_classe_pela_dimensao(self) -> str | None:
        """Escolhe a classe pela maior dimensão (domínio, 5.3.2) e preenche a origem."""
        d = self.maior_dimensao.valor()
        if not (isinstance(d, float) and self.maior_dimensao.valido() and d > 0):
            return None
        classe = classe_por_dimensao(d)
        self.classe.setCurrentIndex(self.classe.findData(classe))
        self.origem_classe.setText(f"maior dimensão da fachada {apresentar_comprimento(d, 2)} "
                                   f"{u.unidade_de_apresentacao('comprimento')}; {origem('5.3.2')}")
        self.origem_classe.setCursorPosition(0)
        self._atualizar()
        return classe

    def mostrar_mapa(self) -> None:
        self.abas.setCurrentWidget(self.painel_mapa)

    def usar_v0_do_mapa(self, v0: float, texto_origem: str) -> None:
        """Confirmação do usuário no mapa (C.12.3b): preenche V0 (m/s, unidade da norma e do domínio)
        e a origem com o texto da consulta. Grava só com o OK."""
        self.v0.definir_valor(velocidade_para_interna(v0, UNIDADE_VELOCIDADE))
        self.origem_v0.setText(texto_origem)
        self.origem_v0.setCursorPosition(0)
        self._atualizar()

    # --- estado --------------------------------------------------------------------------
    def _ao_mudar_caso_s1(self) -> None:
        """Talude ou morro: campo S1 editável com o valor do usuário. Plano ou vale: o campo mostra o
        valor da norma (5.2 a, c), desabilitado; o valor do usuário fica guardado para a volta."""
        caso = self.caso_s1.currentData()
        usuario = caso == CASO_S1_USUARIO
        if self.s1.isEnabled() and getattr(self, "_s1_mostrando_usuario", False) and isinstance(self.s1.valor(), float):
            self._s1_usuario = self.s1.valor()
        self._s1_mostrando_usuario = usuario
        self.s1.definir_valor(self._s1_usuario if usuario else S1_NORMATIVO.get(caso))
        self.s1.setEnabled(usuario)
        self.origem_s1.setEnabled(usuario)
        self.descricao_s1.setText(DESCRICAO_CASO_S1.get(caso, "Caso desconhecido: escolha um da lista."))
        self.descricao_s1.updateGeometry()   # texto de 1 ou 2 linhas: o formulário recalcula a altura
        self._atualizar()

    def _atualizar(self) -> None:
        if not hasattr(self, "barra"):
            return
        cat, cls, grp = self.categoria.currentData(), self.classe.currentData(), self.grupo.currentData()
        self.descricao_categoria.setText(DESCRICAO_CATEGORIA.get(cat, "Escolha a categoria de rugosidade do terreno."))
        self.descricao_classe.setText(DESCRICAO_CLASSE.get(cls, "Escolha a classe (ou use a maior dimensão abaixo)."))
        self.descricao_grupo.setText(DESCRICAO_GRUPO_S3.get(grp, "Escolha o grupo da edificação."))
        informado = self.informar_terreno.isChecked()
        self.cota_terreno.setEnabled(informado)
        self.origem_terreno.setEnabled(informado)
        sem_cota = copy.deepcopy(self.edificio)
        sem_cota.vento = None
        cota_padrao, origem_padrao = cota_terreno_vento(sem_cota)
        padrao = (f"{apresentar_comprimento(cota_padrao)} {u.unidade_de_apresentacao('comprimento')} — {origem_padrao}"
                  if cota_padrao is not None else origem_padrao)
        self.terreno_padrao.setText(("Sem cota informada valeria: " if informado else "Em uso (padrão): ") + padrao)

        validos = self.campos_validos()
        self.barra.botao_aplicar.setEnabled(validos and self.alterado())
        if not validos:
            self.barra.motivo.setText("Corrija os campos inválidos")
        elif not self.alterado():
            self.barra.motivo.setText("Nada alterado")
        else:
            self.barra.motivo.setText("Grava com o OK da janela Dados do edifício (um passo de desfazer).")
        self._mostrar_resultados()

    def _mostrar_resultados(self) -> None:
        problemas = self.problemas()
        self.pendencias.clear()
        for severidade, mensagem in problemas:
            QListWidgetItem(icone("erro" if severidade == ERRO else "aviso"),
                            ("Erro: " if severidade == ERRO else "Aviso: ") + mensagem, self.pendencias)
        self.pendencias.setVisible(bool(problemas))
        erros = [m for s, m in problemas if s == ERRO]
        e = self.edificio_com_vento()
        pavimentos = forcas = f = None
        if not erros:
            try:
                f = fatores(e)
                pavimentos = vento_por_pavimento(e)
                forcas = forcas_arrasto(e)
            except VentoInvalido as erro:   # rede de segurança: a validação deveria ter apontado
                QListWidgetItem(icone("erro"), f"Erro: {erro}", self.pendencias)
                self.pendencias.show()
                pavimentos = None
        valido = pavimentos is not None
        self.sem_resultados.setVisible(not valido)
        self.abas_resultado.setVisible(valido)
        self.espaco_sem_resultados.setVisible(not valido)
        self.fatores.setVisible(valido)
        self.resultados_visiveis = valido
        if not valido:
            self.tabela_pavimentos.setRowCount(0)
            self.abas_direcoes.clear()
            return
        un_c = u.unidade_de_apresentacao("comprimento")
        self.fatores.setText(f"S1 = {_fmt(f.s1, 2)} — {f.origem_s1}\nS3 = {_fmt(f.s3, 2)} — {f.origem_s3}\n"
                             f"Terreno na cota {apresentar_comprimento(f.cota_terreno)} {un_c} — {f.origem_terreno}")
        self._preencher_pavimentos(pavimentos)
        self._preencher_forcas(forcas)

    @staticmethod
    def _item(texto: str, numero: bool = True) -> QTableWidgetItem:
        item = QTableWidgetItem(texto)
        if numero:
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return item

    def _preencher_pavimentos(self, pavimentos) -> None:
        un_c, un_p = u.unidade_de_apresentacao("comprimento"), unidade_pressao()
        t = self.tabela_pavimentos
        t.clear()
        t.setColumnCount(6)
        t.setHorizontalHeaderLabels(["Pavimento", f"Cota N.O ({un_c})", f"z ({un_c})", "S2",
                                     f"Vk ({UNIDADE_VELOCIDADE})", f"q ({un_p})"])
        linhas = list(reversed(pavimentos))   # de cima para baixo, como a aba Pavimentos
        t.setRowCount(len(linhas))
        for r, p in enumerate(linhas):
            t.setItem(r, 0, self._item(p.nome, numero=False))
            t.setItem(r, 1, self._item(apresentar_comprimento(p.cota)))
            t.setItem(r, 2, self._item(apresentar_comprimento(p.z)))
            if p.q is None:
                for k in (3, 4, 5):
                    item = self._item("— abaixo do terreno")
                    item.setIcon(icone("info"))
                    t.setItem(r, k, item)
            else:
                t.setItem(r, 3, self._item(_fmt(p.s2, 3)))
                t.setItem(r, 4, self._item(apresentar_velocidade(p.vk)))
                t.setItem(r, 5, self._item(apresentar_pressao(p.q)))

    def _preencher_forcas(self, forcas) -> None:
        self.abas_direcoes.clear()
        self.sem_direcoes.setVisible(not forcas)
        self.abas_direcoes.setVisible(bool(forcas))
        un_c, un_p, un_f = u.unidade_de_apresentacao("comprimento"), unidade_pressao(), unidade_forca()
        un_a = u.unidade_de_apresentacao("angulo")
        for fd in forcas:
            pagina = QWidget()
            caixa = QVBoxLayout(pagina)
            caixa.setContentsMargins(0, 4, 0, 0)
            cab = QLabel(f"Ângulo {_fmt(u.de_interna(fd.angulo, 'angulo', un_a), 1)}{un_a}   •   Ca {_fmt(fd.ca, 2)}"
                         f"   •   largura {apresentar_comprimento(fd.largura, 2)} {un_c}   •   "
                         f"<b>total {apresentar_forca(fd.total)} {un_f}</b>")
            cab.setObjectName("cabecalhoDirecao")
            caixa.addWidget(cab)
            t = self._tabela_leitura()
            t.setObjectName(f"tabelaForcas_{fd.nome}")
            t.setColumnCount(7)
            t.setHorizontalHeaderLabels(["Nível", f"Cota N.O ({un_c})", f"z ({un_c})", f"Faixa z ({un_c})",
                                         "Ae (m²)", f"q topo ({un_p})", f"Fa ({un_f})"])
            t.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            niveis = list(reversed(fd.niveis))
            t.setRowCount(len(niveis) + 1)
            for r, n in enumerate(niveis):
                t.setItem(r, 0, self._item(" + ".join(n.nomes), numero=False))
                t.setItem(r, 1, self._item(apresentar_comprimento(n.cota)))
                t.setItem(r, 2, self._item(apresentar_comprimento(n.z)))
                t.setItem(r, 3, self._item(f"{apresentar_comprimento(n.z_inferior, 2)} a "
                                           f"{apresentar_comprimento(n.z_superior, 2)}"))
                t.setItem(r, 4, self._item(_fmt(n.area, 2)))   # m², interna (sem grandeza de área de fachada)
                t.setItem(r, 5, self._item(apresentar_pressao(n.q)))
                t.setItem(r, 6, self._item(apresentar_forca(n.forca)))
            total = self._item("Total", numero=False)
            fonte = total.font()
            fonte.setBold(True)
            total.setFont(fonte)
            t.setItem(len(niveis), 0, total)
            soma = self._item(apresentar_forca(fd.total))
            soma.setFont(fonte)
            t.setItem(len(niveis), 6, soma)
            caixa.addWidget(t, 1)
            self.abas_direcoes.addTab(pagina, fd.nome)
