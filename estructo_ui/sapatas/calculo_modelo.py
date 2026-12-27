"""P.6i3d5b: calcular uma sapata lançada no modelo (Fundações › Calcular sapata, com a sapata selecionada na planta).

Como o Q.8b1 dos blocos (`estructo_ui.blocos.calculo_modelo`): os esforços característicos no pé de cada pilar são
informados por caso (G, Q, vento 0°, vento 90°), nas unidades de apresentação do projeto, enquanto o processamento do
edifício não os entrega. "Calcular" gera as combinações (`blocos.cargas.gerar`, ELU e característica, com o peso
próprio), leva-as à sapata (`sapatas.cargas.combinacoes_dos_casos`) e chama `sapatas.calculo.calcular_sapata` com o
γ do concreto e do reaterro dos critérios. O resultado aparece em tabela só de leitura (`calculo.linhas_do_resultado`)
e os avisos SAP da Central (`sapatas.central`). A tela não calcula: monta a entrada e converte unidades na borda.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QHBoxLayout, QHeaderView, QLabel, QListWidget, QPushButton, QScrollArea, QSplitter, QTableWidget, QTableWidgetItem,
    QTabWidget, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo.fundacoes.sapatas import calculo as sk
from estructo.fundacoes.sapatas import cargas as sc
from estructo.fundacoes.sapatas import central as cs
from estructo_ui.blocos.calculo_modelo import CASOS, COLUNAS, TEXTO_SIMULAR
from estructo_ui.ferramenta_isolada import (
    ATUALIZADO, DESATUALIZADO, FALHA, SEM_RESULTADO, CabecalhoFerramenta, CartaoIndicador, FaixaEstado, FaixaInfo,
    SecaoRecolhivel, aplicar_estilo, botao_principal, cartao)
from estructo_ui.tema import CORES
from estructo_ui.textos_tela import nas_unidades_da_tela
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

CABECALHO = ("Grupo", "Combinação", "Verificação", "Valor", "Limite", "Situação")


def _texto(valor, grandeza: str, casas: int | None = None) -> str:
    if valor is None:
        return "—"
    if grandeza == "adimensional":
        return f"{100 * valor:.1f} %".replace(".", ",")
    if not grandeza:
        return un.formatar_numero(valor, 2)
    unidade = un.unidade_de_apresentacao(grandeza)
    casas = un.casas_de_apresentacao(grandeza, 2) if casas is None else casas
    return f"{un.formatar_numero(un.de_interna(valor, grandeza, unidade), casas)} {unidade}"


def _situacao(atende) -> str:
    return "não verificado" if atende is None else ("atende" if atende else "NÃO ATENDE")


def _texto_modelo(modelo) -> str:
    """Fatia «placa sobre molas»: o modelo de contato numa linha (kv em tf/m³ na tela)."""
    if modelo is None:
        return ""
    tipo, d = modelo
    if tipo == "placa":
        kv = d.get("kv")
        u = un.unidade_de_apresentacao("peso_especifico")          # kv (kN/m³) tem a dimensão do peso específico
        faixa = (f"kv de {un.formatar_grandeza(kv[0], 'peso_especifico', 0)} a "
                 f"{un.formatar_grandeza(kv[1], 'peso_especifico', 0)} {u}, " if kv else "")
        return (f"\nModelo de contato: placa sobre molas (sapata flexível, NBR 6118:2023, 22.6.1; {faixa}"
                f"recalque pela sondagem {d.get('furo', '')}, a mais próxima da base).")   # D-750
    if tipo == "rígida":
        return "\nModelo de contato: base rígida (sapata rígida, NBR 6118:2023, 22.6.1)."
    motivo = d.get("motivo")
    return "\nModelo de contato: base rígida" + (f" (sapata flexível sem molas: {motivo})." if motivo else ".")


class JanelaSapataDoModelo(QWidget):
    """Sapata do modelo + esforços por pilar e caso → cálculo e resumo. `esforcos`: {(id do pilar, caso): Esforcos em
    kN} para preencher a tabela (testes, e o processamento quando entregar). `gama_c` e `gama_reaterro` em kN/m³.
    `calculado(ResultadoSapata)` sai a cada cálculo (P.6i3d5c: a malha inferior vai para o editor da sapata)."""
    calculado = Signal(object)
    # sapatas especiais, fatia 1 (27/11/2026): «Centrar a base na resultante» da associada; sai com os campos do comando
    # `alterar` (`modelo.sapatas.campos_na_resultante`) e quem abriu a janela executa (desfazer) e chama `trocar_sapata`
    base_na_resultante = Signal(dict)

    def __init__(self, edificio, pavimento_id: str, sapata, gama_c: float = 25.0, gama_reaterro: float = 18.0,
                 esforcos: dict | None = None, parent: QWidget | None = None, coeficientes=None,
                 onde_editar: str = "no painel de propriedades da sapata", embutida: bool = False,
                 modelo_contato: str | None = None, flexao_tqs: tuple[bool, bool] = (False, False)) -> None:
        """`embutida`: a calculadora de sapata (P.12b1) põe a seção dos esforços na lateral dela e o painel de
        resultado à direita; aqui fica só o que não é deslocado (P.12d4, padrão visual das ferramentas isoladas)."""
        super().__init__(parent)
        self.setWindowTitle(f"Sapata {sapata.nome} — cálculo")
        self.resize(1400, 860)
        self.edificio, self.pavimento_id, self.sapata = edificio, pavimento_id, sapata
        self.gama_c, self.gama_reaterro = gama_c, gama_reaterro
        self.modelo_contato = modelo_contato          # critério `sapatas_modelo_contato` (None: o automático)
        self.flexao_tqs = flexao_tqs                  # D-2366: critérios da flexão como o TQS
        self.coef, self.psi_variavel = coeficientes if coeficientes is not None else (cg.Coeficientes(), None)
        self.resultado: sk.ResultadoSapata | None = None
        nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
        self.linhas = [(pid, nomes.get(pid, pid), caso) for pid in sapata.pilares for caso in CASOS]
        self.unidades = {g: un.unidade_de_apresentacao(g) for g in ("forca", "momento")}

        sigma = (f"σadm = {_texto(sapata.tensao_admissivel, 'pressao')}" if sapata.tensao_admissivel
                 else "σadm não informada")
        df = f"Df = {_texto(sapata.profundidade, 'comprimento')}" if sapata.profundidade else "Df não informado"
        self.resumo_sapata = QLabel(f"{sapata.nome} ({sapata.tipo}): h1 = {_texto(sapata.altura, 'dimensao_secao', 1)}, "
                                    f"h0 = {_texto(sapata.altura_borda, 'dimensao_secao', 1)}; {sigma}; {df}. σadm e Df "
                                    f"ficam {onde_editar}.")
        self.resumo_sapata.setWordWrap(True)
        self.tabela = QTableWidget(len(self.linhas), len(COLUNAS))
        self.tabela.setObjectName("tabelaEsforcosSapata")
        self.tabela.setVerticalHeaderLabels([f"{nome} · {caso[0]}" for _, nome, caso in self.linhas])
        self.tabela.setHorizontalHeaderLabels([c for c, _ in COLUNAS])
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabela.setMinimumHeight(28 * (len(self.linhas) + 1) + 8)
        for i, (pid, _, caso) in enumerate(self.linhas):
            e = (esforcos or {}).get((pid, caso[0]))
            for j, (campo, grandeza) in enumerate(COLUNAS):
                valor = un.de_interna(getattr(e, campo), grandeza, self.unidades[grandeza]) if e else 0.0
                texto = (f"{valor:.3f}".rstrip("0").rstrip(".") if valor else "0").replace(".", ",")
                item = QTableWidgetItem(texto)
                item.setData(Qt.ItemDataRole.UserRole, (texto, getattr(e, campo) if e else 0.0))   # valor exato (kN)
                self.tabela.setItem(i, j, item)
        self.tabela.itemChanged.connect(lambda *_: self.marcar_desatualizado())
        nota = QLabel("Convenção: N > 0 compressão; My > 0 comprime +x; Mx > 0 comprime −y. O peso próprio da "
                      f"sapata (γc = {un.formatar_numero(gama_c, 1)} kN/m³) e o reaterro (γ = "
                      f"{un.formatar_numero(gama_reaterro, 1)} kN/m³) entram no cálculo.")
        self.nota = nota
        self.painel_verificacao = None                # R.15: o resultado da sapata do modelo que abriu a calculadora
        self._processada = None
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        self.secao_esforcos = SecaoRecolhivel(
            f"Esforços característicos ({self.unidades['forca']}, {self.unidades['momento']})", simbolo="⤓")
        self.secao_esforcos.layout_conteudo.addWidget(self.tabela)
        self.secao_esforcos.layout_conteudo.addWidget(nota)
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setDefault(True)
        self.calcular_bt.clicked.connect(self.calcular)
        self.centrar_bt = QPushButton("Centrar a base na resultante")
        self.centrar_bt.setObjectName("centrarBaseSapata")
        self.centrar_bt.setToolTip("Associada: a base passa a ter o centro na resultante das cargas da combinação "
                                   "característica de maior N total (pressão uniforme no solo; Bowles, 9-3). Na "
                                   "associada de divisa, a base continua na divisa e o comprimento sai do cálculo; a "
                                   "largura fica a atual. Ctrl+Z desfaz.")
        self.centrar_bt.setVisible(sapata.tipo == "Associada")
        self.centrar_bt.clicked.connect(self.centrar_na_resultante)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")

        # resultado: a armadura calculada é o resultado principal (pedido do Eng. Rodrigo, 15/11)
        self.painel_resultado = QWidget()
        dir_ = QVBoxLayout(self.painel_resultado)
        dir_.setContentsMargins(0, 0, 0, 0)
        dir_.setSpacing(10)
        self.armadura_x = CartaoIndicador("Armadura inferior calculada · barras em x", "⫽")
        self.armadura_y = CartaoIndicador("Armadura inferior calculada · barras em y", "⫽")
        kpis = QHBoxLayout()
        kpis.setSpacing(10)
        for c in (self.armadura_x, self.armadura_y):
            c.definir("—")
            kpis.addWidget(c, 1)
        dir_.addLayout(kpis)
        self.armadura = QLabel("Informe os esforços e clique em Calcular.")
        self.armadura.setWordWrap(True)
        self.armadura.setObjectName("textoSecundario")
        dir_.addWidget(self.armadura)
        self.faixa_estado = FaixaEstado()
        self.faixa_estado.definir(SEM_RESULTADO, "Informe os esforços e clique em Calcular.")
        dir_.addWidget(self.faixa_estado)
        self.resumo = QTableWidget(0, len(CABECALHO))
        self.resumo.setObjectName("tabelaVerificacoesSapata")
        self.resumo.setHorizontalHeaderLabels(CABECALHO)
        self.resumo.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.resumo.verticalHeader().setVisible(False)
        self.resumo.setAlternatingRowColors(True)
        cab = self.resumo.horizontalHeader()
        cab.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        cab.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.avisos = QListWidget()
        self.abas = QTabWidget()
        self.abas.setObjectName("abasResultadoSapata")
        self.abas.addTab(self.resumo, "▦  Verificações")
        self.abas.addTab(self.avisos, "⚠  Avisos")
        dir_.addWidget(self.abas, 1)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        if not embutida:
            cab_ = self._cabecalho = CabecalhoFerramenta(f"Sapata {sapata.nome} — cálculo")
            cab_.adicionar_acao(self.centrar_bt)
            cab_.adicionar_acao(self.calcular_bt)
            raiz.addWidget(cab_)
            corpo = QWidget()
            cc = QVBoxLayout(corpo)
            cc.setContentsMargins(12, 10, 12, 10)
            cc.setSpacing(10)
            self.faixa_info = FaixaInfo("Sapata do modelo · esforços informados por caso, combinações geradas no cálculo")
            self._corpo = cc
            cc.addWidget(self.faixa_info)
            entrada = QWidget()
            col = QVBoxLayout(entrada)
            col.setContentsMargins(0, 0, 6, 0)
            col.setSpacing(10)
            col.addWidget(cartao(self.resumo_sapata, "Sapata"))
            col.addWidget(self.secao_esforcos)
            col.addWidget(self.erro)
            col.addStretch(1)
            rolagem = QScrollArea()
            rolagem.setWidget(entrada)
            rolagem.setWidgetResizable(True)
            rolagem.setFrameShape(QScrollArea.Shape.NoFrame)
            rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            divisor = self._divisor = QSplitter()
            divisor.addWidget(rolagem)
            divisor.addWidget(self.painel_resultado)
            divisor.setStretchFactor(1, 1)
            divisor.setSizes([520, 880])
            divisor.setHandleWidth(10)
            cc.addWidget(divisor, 1)
            raiz.addWidget(corpo, 1)
            aplicar_estilo(self)
        if esforcos:
            self.calcular()

    def mostrar_elemento(self, verificacao, processada, modelo_mudou: bool = False) -> None:
        """R.15: abre com o resultado do processamento do edifício (`SapataProcessada`): os esforços das combinações no alto
        e as verificações dele. Sem esforço digitado na tabela, Calcular repete o cálculo com essas combinações."""
        from estructo_ui.janelas.painel_verificacao import PainelVerificacao, por_painel
        self._processada = processada
        por_painel(self, self._corpo, PainelVerificacao(verificacao, TEXTO_SIMULAR, modelo_mudou), self.faixa_info,
                   self._divisor, self._cabecalho)
        self.resultado = processada.resultado
        self._mostrar(processada.resultado)
        if not processada.resultado.erro:
            self.faixa_estado.definir(DESATUALIZADO if modelo_mudou else ATUALIZADO,
                                      "Resultado do último processamento do edifício"
                                      + (", anterior às mudanças no modelo." if modelo_mudou else "."),
                                      nao_atende=verificacao.ok is False)

    def _combinacoes(self) -> tuple[list, list]:
        """(combinações da sapata, avisos): as geradas dos esforços por caso ou, com a tabela zerada numa sapata aberta pelo
        resultado dela, as do processamento do edifício."""
        casos = self.casos()
        if not casos:
            if self._processada is None:
                raise ValueError("informe os esforços de ao menos um caso de carga")
            return list(self._processada.combinacoes), []
        combs, avisos = cg.gerar(casos, self.coef, finalidades=(cg.ELU, cg.CARACTERISTICA))
        return sc.combinacoes_dos_casos(combs, casos), avisos

    def marcar_desatualizado(self) -> None:
        """Entrada mudou depois do cálculo: o resultado fica na tela, marcado como anterior (nunca como atual)."""
        if self.resultado is not None and self.faixa_estado.estado in (ATUALIZADO, FALHA):
            self.faixa_estado.definir(DESATUALIZADO, "As entradas mudaram depois deste cálculo: os valores são do "
                                                     "resultado anterior. Clique em Calcular.")

    def casos(self) -> list[cg.CasoCarga]:
        """Casos com os esforços da tabela em kN e kN·m (casos todos nulos ficam de fora); chave = id do pilar."""
        por_caso: dict[str, dict[str, Esforcos]] = {}
        for i, (pid, nome, caso) in enumerate(self.linhas):
            vals = {}
            for j, (campo, grandeza) in enumerate(COLUNAS):
                item = self.tabela.item(i, j)
                guardado = item.data(Qt.ItemDataRole.UserRole) if item else None
                if guardado and guardado[0] == item.text():
                    vals[campo] = float(guardado[1])
                    continue
                try:
                    v = un.ler_numero((item.text() if item else "") or "0")
                except ValueError as erro:
                    raise ValueError(f"{nome} · {caso[0]}, {campo}: número inválido") from erro
                vals[campo] = un.para_interna(v, grandeza, self.unidades[grandeza])
            if any(vals.values()):
                por_caso.setdefault(caso[0], {})[pid] = Esforcos(**vals)
        return [cg.CasoCarga(nome, tipo, por_caso[nome], direcao=direcao,
                             psi=self.psi_variavel if tipo == cg.VARIAVEL else None)
                for nome, tipo, direcao in CASOS if nome in por_caso]

    def calcular(self) -> bool:
        try:
            combs, avisos = self._combinacoes()
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            if self.resultado is not None:
                self.marcar_desatualizado()
            else:
                self.faixa_estado.definir(FALHA, f"Sem resultado: {str(erro).rstrip('.')}.")
            return False
        self.erro.setText("\n".join(f"⚠ {a}" for a in avisos))
        # revisão de 23/11/2026 (item 1 da fila de otimização): pelo motor do SapataCalc, o mesmo do processamento
        # global e do detalhe (antes a isolada caía no porte P.6i3d e podia mostrar outra armadura)
        r = sk.calcular_sapata(self.edificio, self.pavimento_id, self.sapata, combs,
                               self.gama_c, self.gama_reaterro, pelo_motor=True, modelo_contato=self.modelo_contato,
                               flexao_tqs=self.flexao_tqs)
        self.resultado = r
        self._mostrar(r)
        self.calculado.emit(r)
        return True

    def cargas_da_resultante(self) -> dict:
        """{id do pilar: N (kN)} da combinação característica de maior N total, gerada dos esforços da tabela."""
        combs = [c for c in self._combinacoes()[0] if c.finalidade == cg.CARACTERISTICA]
        if not combs:
            raise ValueError("sem combinação característica com esses esforços")
        maior = max(combs, key=lambda c: sum(e.N for e in c.esforcos.values()))
        return {pid: float(e.N) for pid, e in maior.esforcos.items()}

    def centrar_na_resultante(self) -> dict | None:
        """Os campos da base centrada na resultante (sai em `base_na_resultante`); None com o motivo na tela."""
        from estructo.modelo import sapatas as sp
        try:
            campos = sp.campos_na_resultante(self.edificio, self.pavimento_id, self.sapata, self.cargas_da_resultante())
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            return None
        self.erro.setText("")
        self.base_na_resultante.emit(campos)
        return campos

    def trocar_sapata(self, sapata) -> None:
        """A sapata alterada no modelo (o comando troca o objeto): recalcula com ela."""
        self.sapata = sapata
        self.calcular()

    def _mostrar(self, r: sk.ResultadoSapata) -> None:
        if r.erro:
            self.armadura.setText(f"Cálculo não disponível: {r.erro}")
            for c in (self.armadura_x, self.armadura_y):
                c.definir("—")
            self.faixa_estado.definir(FALHA, f"Sem resultado: {r.erro.rstrip('.')}. Nenhum valor anterior é mostrado.")
        else:
            for eixo, cart in (("x", self.armadura_x), ("y", self.armadura_y)):
                arr, comb = r.armadura.get(eixo, (None, ""))
                if arr is None:
                    cart.definir("sem arranjo", "", CORES.vermelho)
                else:
                    cart.definir(f"{arr.n} Ø {un.formatar_numero(arr.phi, 1)} c/ {un.formatar_numero(100 * arr.s, 1)} cm",
                                 f"combinação que governa: {comb}")
            reprovadas = sum(1 for ln in sk.linhas_do_resultado(r) if ln.atende is False)
            self.faixa_estado.definir(
                ATUALIZADO, "Resultado das entradas atuais" + (f"; {reprovadas} verificação(ões) não atende(m)."
                                                               if reprovadas else "."), nao_atende=bool(reprovadas))
            partes = []
            for eixo, rotulo in (("x", "barras em x"), ("y", "barras em y")):
                arr, comb = r.armadura.get(eixo, (None, ""))
                partes.append(f"{rotulo}: {arr.n} Ø {un.formatar_numero(arr.phi, 1)} c/ "
                              f"{un.formatar_numero(100 * arr.s, 1)} cm ({comb})" if arr is not None
                              else f"{rotulo}: sem arranjo")
            self.armadura.setText("Armadura inferior adotada (envoltória): " + "; ".join(partes) + "."
                                  + _texto_modelo(sk.modelo_de_contato(r)))
        linhas = sk.linhas_do_resultado(r)
        self.resumo.setRowCount(len(linhas))
        from estructo_ui import tema
        ruim = QColor(tema.tokens()["vermelho"])
        for i, ln in enumerate(linhas):
            valores = (ln.grupo, ln.combinacao, ln.item, _texto(ln.valor, ln.grandeza), _texto(ln.limite, ln.grandeza),
                       _situacao(ln.atende))
            for j, texto in enumerate(valores):
                item = QTableWidgetItem(texto)
                if ln.fonte:
                    item.setToolTip(ln.fonte)
                if j == 5 and ln.atende is False:
                    item.setForeground(ruim)
                self.resumo.setItem(i, j, item)
        self.avisos.clear()
        pav = next((p for p in self.edificio.pavimentos if p.id == self.pavimento_id), None)
        for a in cs.avisos_de_sapata(self.sapata.nome, self.sapata.id, self.pavimento_id, (0.0, 0.0), r):
            self.avisos.addItem(nas_unidades_da_tela(f"{a.codigo} ({a.gravidade}): {a.mensagem}"))
        n_avisos = self.avisos.count()
        if n_avisos == 0:
            self.avisos.addItem(f"Sem avisos para {self.sapata.nome}{f' ({pav.nome})' if pav else ''}.")
        self.abas.setTabText(1, f"⚠  Avisos ({n_avisos})")
