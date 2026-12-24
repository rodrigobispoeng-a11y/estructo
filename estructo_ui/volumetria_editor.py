"""Editor da definição de um objeto paramétrico de volumetria (N.4c3, PLANEJAMENTO 15.4).

Nome, categoria e descrição; a tabela dos parâmetros (nome, valor, mínimo, máximo, descrição e, se o valor se escolhe
numa lista, o nome dela) e a das partes, uma
linha por parte, com os campos em texto:
- Dimensões: `chave = expressão`, separadas por `|` (ex.: `largura = L | profundidade = B | altura = e`).
- Perfil (revolução, ou seção livre da varredura) e caminho (varredura): pontos `x; y` separados por `|`.
- Posição: `dx; dy; dz`. Replicar e replicar 2: `n; passo x; passo y; passo z`.
O `;` separa coordenadas só fora dos parênteses, então `max(a; b)` continua uma expressão (vírgula decimal, como no
N.4a). A definição só sai do editor se monta com os valores padrão (`problemas_definicao`, a mesma conta da inserção).
"""
from __future__ import annotations

from PySide6.QtWidgets import (QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QVBoxLayout)

from estructo.geometria import volumetria as gv
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm
from estructo.modelo.volumetria import MATERIAIS_APARENCIA

COLUNAS_PARAMETRO = ("Nome", "Valor", "Mínimo", "Máximo", "Descrição", "Lista")
COLUNAS_PARTE = ("Nome", "Forma", "Seção", "Dimensões", "Perfil (u;v ou r;z)", "Caminho", "Posição", "Ângulo (°)",
                 "Replicar", "Replicar 2", "Material", "Opacidade")


# --- texto ↔ campos ------------------------------------------------------------------------------------------------
def dividir(texto: str, separador: str) -> list[str]:
    """Divide pelo separador só fora dos parênteses; tira os espaços e as partes vazias."""
    partes, atual, nivel = [], [], 0
    for c in str(texto):
        nivel += (c == "(") - (c == ")")
        if c == separador and nivel == 0:
            partes.append("".join(atual))
            atual = []
        else:
            atual.append(c)
    partes.append("".join(atual))
    return [p.strip() for p in partes if p.strip()]


def _tupla(texto: str, n: int, campo: str) -> tuple[str, ...]:
    valores = dividir(texto, ";")
    if len(valores) != n:
        raise ValueError(f"{campo}: escreva {n} valores separados por ;")
    return tuple(valores)


def _pares(texto: str, campo: str) -> list[tuple[str, str]]:
    return [_tupla(p, 2, campo) for p in dividir(texto, "|")]


def _dimensoes(texto: str) -> dict[str, str]:
    saida = {}
    for item in dividir(texto, "|"):
        if "=" not in item:
            raise ValueError("dimensões: escreva chave = expressão, separadas por |")
        chave, expr = (s.strip() for s in item.split("=", 1))
        if not chave or not expr:
            raise ValueError("dimensões: chave e expressão preenchidas")
        saida[chave] = expr
    return saida


def texto_da_parte(parte: pm.ParteParametrica) -> list[str]:
    """As células da linha da parte, na ordem de `COLUNAS_PARTE`."""
    pares = lambda ps: " | ".join(f"{a}; {b}" for a, b in ps)   # noqa: E731
    return [parte.nome, parte.forma, parte.secao, " | ".join(f"{k} = {v}" for k, v in parte.dimensoes.items()),
            pares(parte.perfil), pares(parte.caminho), "; ".join(parte.posicao), parte.angulo_graus,
            "; ".join(parte.replicar), "; ".join(parte.replicar2), parte.material, _num(parte.opacidade)]


def parte_do_texto(celulas: list[str]) -> pm.ParteParametrica:
    """Inverso de `texto_da_parte`. ValueError com o campo."""
    (nome, forma, secao, dims, perfil, caminho, posicao, angulo, rep, rep2, material, opacidade) = celulas
    try:
        opac = pm.avaliar(opacidade or "1", {})
    except ValueError as erro:
        raise ValueError(f"opacidade: {erro}") from erro
    if not 0.0 <= opac <= 1.0:
        raise ValueError("opacidade: de 0 a 1")
    if forma not in pm.FORMAS:
        raise ValueError(f"forma: uma de {', '.join(pm.FORMAS)}")
    if material not in MATERIAIS_APARENCIA:
        raise ValueError(f"material: um de {', '.join(MATERIAIS_APARENCIA)}")
    return pm.ParteParametrica(
        nome=nome.strip(), forma=forma, secao=secao.strip() or "Retangular", dimensoes=_dimensoes(dims),
        perfil=_pares(perfil, "perfil"), caminho=_pares(caminho, "caminho"),
        posicao=_tupla(posicao or "0; 0; 0", 3, "posição"), angulo_graus=angulo.strip() or "0",
        replicar=_tupla(rep or "1; 0; 0; 0", 4, "replicar"), replicar2=_tupla(rep2 or "1; 0; 0; 0", 4, "replicar 2"),
        material=material, opacidade=opac)


def _num(v: float) -> str:
    """O número com vírgula decimal e sem perder casas (repr volta ao mesmo float), para editar sem arredondar."""
    texto = repr(float(v))
    return (texto[:-2] if texto.endswith(".0") else texto).replace(".", ",")


def _numero_ou_vazio(texto: str, campo: str) -> float | None:
    texto = texto.strip()
    if not texto:
        return None
    try:
        return pm.avaliar(texto, {})
    except ValueError as erro:
        raise ValueError(f"{campo}: {erro}") from erro


# --- janela -------------------------------------------------------------------------------------------------------
class EditorDefinicao(QDialog):
    """`definicao` None = objeto novo. Ao aceitar, `resultado` é (definição, categoria)."""

    def __init__(self, definicao: pm.DefinicaoParametrica | None, categoria: str, categorias, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Editar objeto paramétrico")
        self.setObjectName("editorParametrico")
        self.resize(1100, 600)
        self.resultado: tuple[pm.DefinicaoParametrica, str] | None = None
        d = definicao or pm.DefinicaoParametrica(
            "Objeto novo", parametros=[pm.Parametro("L", 1.0, 0.1, 10.0, "comprimento")],
            partes=[pm.ParteParametrica("Bloco", "Caixa", dimensoes={"largura": "L", "profundidade": "L",
                                                                       "altura": "L"})])
        coluna = QVBoxLayout(self)
        form = QFormLayout()
        self.nome = QLineEdit(d.nome)
        self.nome.setObjectName("nomeDefinicao")
        self.categoria = QComboBox()
        self.categoria.setEditable(True)
        self.categoria.addItems(list(categorias))
        self.categoria.setCurrentText(categoria)
        self.descricao = QLineEdit(d.descricao)
        form.addRow("Nome", self.nome)
        form.addRow("Categoria", self.categoria)
        form.addRow("Descrição", self.descricao)
        coluna.addLayout(form)

        coluna.addWidget(QLabel("Parâmetros"))
        self.parametros = self._tabela(COLUNAS_PARAMETRO, "parametrosDefinicao")
        for p in d.parametros:
            self._linha(self.parametros, [p.nome, p.valor if p.lista else _num(p.valor), "" if p.minimo is None else _num(p.minimo),
                                          "" if p.maximo is None else _num(p.maximo), p.descricao, p.lista])
        coluna.addWidget(self.parametros, 1)
        coluna.addLayout(self._botoes_da_tabela(self.parametros, ["", "1", "", "", "", ""]))

        coluna.addWidget(QLabel("Partes (dimensões chave = expressão | …; pontos x; y | …)"))
        self.partes = self._tabela(COLUNAS_PARTE, "partesDefinicao")
        for parte in d.partes:
            self._linha(self.partes, texto_da_parte(parte))
        coluna.addWidget(self.partes, 2)
        coluna.addLayout(self._botoes_da_tabela(self.partes, texto_da_parte(pm.ParteParametrica(
            "Parte", "Caixa", dimensoes={"largura": "1", "profundidade": "1", "altura": "1"}))))

        self.estado = QLabel("")
        self.estado.setObjectName("estadoDefinicao")
        self.estado.setWordWrap(True)
        coluna.addWidget(self.estado)
        botoes = QHBoxLayout()
        botoes.addStretch(1)
        self.botao_ok = QPushButton("Gravar")
        self.botao_ok.setObjectName("gravarDefinicao")
        self.botao_ok.clicked.connect(self.aceitar)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        botoes.addWidget(self.botao_ok)
        botoes.addWidget(cancelar)
        coluna.addLayout(botoes)
        for t in (self.parametros, self.partes):
            t.itemChanged.connect(lambda _i: self.conferir())
        self.nome.textChanged.connect(lambda _t: self.conferir())
        self.conferir()

    def _tabela(self, colunas, nome: str) -> QTableWidget:
        t = QTableWidget(0, len(colunas))
        t.setObjectName(nome)
        t.setHorizontalHeaderLabels(list(colunas))
        t.verticalHeader().setVisible(False)
        t.horizontalHeader().setStretchLastSection(True)
        return t

    def _linha(self, tabela: QTableWidget, celulas) -> None:
        tabela.blockSignals(True)
        r = tabela.rowCount()
        tabela.insertRow(r)
        for c, texto in enumerate(celulas):
            tabela.setItem(r, c, QTableWidgetItem(str(texto)))
        tabela.blockSignals(False)

    def _botoes_da_tabela(self, tabela: QTableWidget, padrao) -> QHBoxLayout:
        linha = QHBoxLayout()
        mais = QPushButton("Adicionar")
        menos = QPushButton("Remover")
        mais.clicked.connect(lambda: (self._linha(tabela, padrao), self.conferir()))
        menos.clicked.connect(lambda: (self._remover(tabela), self.conferir()))
        linha.addWidget(mais)
        linha.addWidget(menos)
        linha.addStretch(1)
        return linha

    @staticmethod
    def _remover(tabela: QTableWidget) -> None:
        """Tira a linha escolhida (sem escolha, a última)."""
        if tabela.rowCount():
            r = tabela.currentRow()
            tabela.removeRow(r if r >= 0 else tabela.rowCount() - 1)

    @staticmethod
    def _celulas(tabela: QTableWidget, r: int) -> list[str]:
        return [(tabela.item(r, c).text() if tabela.item(r, c) else "") for c in range(tabela.columnCount())]

    def definicao(self) -> pm.DefinicaoParametrica:
        """A definição da tela. ValueError com a linha e o campo."""
        parametros = []
        for r in range(self.parametros.rowCount()):
            nome, valor, minimo, maximo, desc, lista = self._celulas(self.parametros, r)
            try:
                v = valor.strip() if lista.strip() else _numero_ou_vazio(valor, "valor")
                if v in (None, ""):
                    raise ValueError("valor: preencha")
                parametros.append(pm.Parametro(nome.strip(), v, _numero_ou_vazio(minimo, "mínimo"),
                                               _numero_ou_vazio(maximo, "máximo"), desc.strip(), lista.strip()))
            except ValueError as erro:
                raise ValueError(f"parâmetro {r + 1}: {erro}") from erro
        nomes = [p.nome for p in parametros]
        repetidos = sorted({n for n in nomes if nomes.count(n) > 1})
        if repetidos:
            raise ValueError(f"parâmetro repetido: {', '.join(repetidos)}")
        partes = []
        for r in range(self.partes.rowCount()):
            try:
                partes.append(parte_do_texto(self._celulas(self.partes, r)))
            except ValueError as erro:
                raise ValueError(f"parte {r + 1}: {erro}") from erro
        return pm.DefinicaoParametrica(self.nome.text().strip(), parametros, partes, self.descricao.text().strip())

    def conferir(self) -> bool:
        """Mostra se a definição monta (e o volume com os valores padrão); liga o Gravar só se monta."""
        try:
            d = self.definicao()
            problemas = bp.problemas_definicao(d)
            if not self.categoria.currentText().strip():
                problemas.append("escolha a categoria")
            if problemas:
                raise ValueError("; ".join(problemas))
            objetos = pm.instanciar(d)
            texto = f"Monta: {len(objetos)} sólidos, {sum(gv.volume(o) for o in objetos):.4f} m³".replace(".", ",")
            ok = True
        except (ValueError, TypeError) as erro:
            texto, ok = f"Não monta: {erro}", False
        self.estado.setText(texto)
        self.botao_ok.setEnabled(ok)
        return ok

    def aceitar(self) -> bool:
        if not self.conferir():
            return False
        self.resultado = (self.definicao(), self.categoria.currentText().strip())
        self.accept()
        return True


def editar(definicao, categoria: str, categorias, parent=None):
    """Abre o editor (gancho dos testes); devolve (definição, categoria) ou None."""
    editor = EditorDefinicao(definicao, categoria, categorias, parent)
    editor.exec()
    return editor.resultado
