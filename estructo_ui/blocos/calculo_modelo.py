"""Q.8b1: calcular um bloco lançado no modelo (Fundações › Calcular bloco, com o bloco selecionado na planta).

A geometria vem do modelo (`modelo.blocos.para_contrato`: contorno, estacas, altura, pilares com a seção, materiais);
os esforços característicos no topo do bloco são informados por pilar e por caso (G, Q, vento 0°, vento 90°), nas
unidades de apresentação do projeto (tf e tf·m por padrão), enquanto o processamento do edifício não os entrega
(Q.4d). "Calcular" gera as combinações (`blocos.cargas.gerar`) e abre o visualizador do Q.8a, que faz o cálculo com os
critérios efetivos do projeto. A tela não calcula: só monta a entrada e converte unidades na borda.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHeaderView, QLabel, QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.fundacoes.blocos import cargas as cg
from estructo.fundacoes.blocos import edicao_trelica as et
from estructo.fundacoes.blocos.contrato import Esforcos
from estructo_ui.blocos.visualizador import VisualizadorBloco
from estructo_ui.ferramenta_isolada import aplicar_estilo, botao_principal
from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao

CASOS = (("G", cg.PERMANENTE, None), ("Q", cg.VARIAVEL, None), ("Vento 0°", cg.VENTO, 0.0),
         ("Vento 90°", cg.VENTO, 90.0))
TEXTO_SIMULAR = ("Para simular outros esforços, informe-os por caso e calcule; com a tabela zerada, valem os do edifício. O "
                 "modelo não muda.")
COLUNAS = (("N", "forca"), ("Mx", "momento"), ("My", "momento"), ("Vx", "forca"), ("Vy", "forca"))


class JanelaBlocoDoModelo(QWidget):
    """Bloco do modelo + esforços por pilar e caso → visualizador. `esforcos`: {(id do pilar no modelo, caso): Esforcos
    em kN} para preencher a tabela (testes, e o Q.4d quando houver). No contrato, o pilar leva o nome (P1…) como id."""

    def __init__(self, edificio, pavimento_id: str, bloco, criterios=None, esforcos: dict | None = None,
                 parent: QWidget | None = None, coeficientes=None, executar_dominio=None) -> None:
        super().__init__(parent)
        from estructo.modelo.blocos import para_contrato
        self.setWindowTitle(f"Bloco {bloco.nome} — cálculo")
        self.resize(1500, 900)
        # γ e ψ das combinações: os dos critérios do projeto (`analitico.combinacoes.coeficientes_do_projeto`, D-215),
        # os mesmos do processamento; sem projeto, os padrões do gerador
        self.coef, self.psi_variavel = coeficientes if coeficientes is not None else (cg.Coeficientes(), None)
        nomes = {p.id: p.nome for p in pilares_da_fundacao(edificio)}
        # Q.4d (D-700): solo sobre o topo com o γ dos critérios do bloco (os mesmos do processamento)
        from estructo.fundacoes.blocos.criterios import parametros as _parametros
        gama_solo = (criterios if criterios is not None else _parametros(elemento=bloco.id)).gama_solo
        original = para_contrato(edificio, pavimento_id, bloco, gama_solo)
        contrato = original
        # no visualizador, o pilar aparece pelo nome (P1, P2…), não pelo id interno; os esforços vão pelo mesmo nome
        rotulos = [nomes.get(p.id, p.id) for p in contrato.pilares]
        if len(set(rotulos)) == len(rotulos):
            contrato = replace(contrato, pilares=tuple(replace(p, id=r) for p, r in zip(contrato.pilares, rotulos)))
        self._chave = dict(zip((p.id for p in original.pilares), (p.id for p in contrato.pilares)))
        # Q.8b4: a edição da treliça guarda o id interno do pilar; na tela ela usa o nome, como os nós
        contrato = replace(contrato, edicao_trelica=et.traduzir(contrato.edicao_trelica, self._chave))
        self.contrato = contrato
        self.edificio, self.bloco_id = edificio, bloco.id
        self.executar_dominio = executar_dominio
        self.criterios = criterios
        self.visualizador: VisualizadorBloco | None = None
        self.painel_verificacao = None                # R.15: o resultado do bloco do modelo que abriu a calculadora
        self._processado = None
        self.linhas = [(p.id, p.id, caso) for p in self.contrato.pilares for caso in CASOS]
        self.unidades = {g: un.unidade_de_apresentacao(g) for g in ("forca", "momento")}

        entrada = QWidget()
        col = QVBoxLayout(entrada)
        resumo = QLabel(f"{bloco.nome}: {len(bloco.estacas)} estaca(s) de Ø {bloco.estacas[0].diametro * 100:.0f} cm, "
                        f"h = {bloco.altura:.2f} m".replace(".", ",") if bloco.estacas else bloco.nome)
        resumo.setWordWrap(True)
        col.addWidget(resumo)
        col.addWidget(QLabel(f"Esforços característicos no topo do bloco ({self.unidades['forca']}, "
                             f"{self.unidades['momento']})"))
        self.tabela = QTableWidget(len(self.linhas), len(COLUNAS))
        self.tabela.setVerticalHeaderLabels([f"{nome} · {caso[0]}" for _, nome, caso in self.linhas])
        self.tabela.setHorizontalHeaderLabels([c for c, _ in COLUNAS])
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, (pid, _, caso) in enumerate(self.linhas):
            e = {(self._chave.get(k, k), c): v for (k, c), v in (esforcos or {}).items()}.get((pid, caso[0]))
            for j, (campo, grandeza) in enumerate(COLUNAS):
                valor = un.de_interna(getattr(e, campo), grandeza, self.unidades[grandeza]) if e else 0.0
                texto = (f"{valor:.3f}".rstrip("0").rstrip(".") if valor else "0").replace(".", ",")
                item = QTableWidgetItem(texto)
                item.setData(Qt.ItemDataRole.UserRole, (texto, getattr(e, campo) if e else 0.0))   # valor exato (kN)
                self.tabela.setItem(i, j, item)
        nota = QLabel("Convenção: N > 0 compressão; My > 0 comprime +x; Mx > 0 comprime −y (eixos do bloco).")
        nota.setWordWrap(True)
        nota.setObjectName("textoSecundario")
        col.addWidget(self.tabela, 1)
        col.addWidget(nota)
        self.calcular_bt = botao_principal("Calcular")
        self.calcular_bt.setShortcut("F5")
        self.calcular_bt.setDefault(True)
        self.calcular_bt.clicked.connect(self.calcular)
        self.erro = QLabel()
        self.erro.setWordWrap(True)
        self.erro.setObjectName("textoErro")
        col.addWidget(self.calcular_bt)
        col.addWidget(self.erro)
        rolagem = QScrollArea()
        rolagem.setWidget(entrada)
        rolagem.setWidgetResizable(True)
        rolagem.setMinimumWidth(320)
        self.area = QWidget()
        self._layout_area = QVBoxLayout(self.area)
        self._layout_area.setContentsMargins(0, 0, 0, 0)
        # P.12d1: lateral redimensionável (antes 420 px fixos) e o visualizador sem lateral própria
        self.divisor = QSplitter(Qt.Orientation.Horizontal)
        self.divisor.addWidget(rolagem)
        self.divisor.addWidget(self.area)
        self.divisor.setStretchFactor(1, 1)
        self.divisor.setSizes([420, 1080])
        lay = QVBoxLayout(self)
        lay.addWidget(self.divisor, 1)
        self._corpo = lay
        aplicar_estilo(self)
        self.tabela.itemChanged.connect(self._entrada_mudou)
        if esforcos:
            self.calcular()

    def persistir_edicao(self, pedido: str, dado):
        """Q.8b4: a edição da treliça pelo comando de domínio (`editar_trelica_bloco`, `remover_edicao_trelica`,
        `limpar_edicao_trelica`), no desfazer da janela principal. Devolve a lista guardada no modelo, com os nomes da
        tela, ou None se o comando foi recusado (o motivo vai à barra de estado ou sobe como ValueError)."""
        from estructo.modelo import comandos_modelador as cmd
        from estructo.modelo.comandos import ComandoRecusado
        volta = {v: k for k, v in self._chave.items()}
        try:
            if pedido == "acrescentar":
                e = et.traduzir((dado,), volta)[0]
                dif = cmd.editar_trelica_bloco(self.edificio, self.bloco_id, e.acao, e.de, e.para, e.tipo)
            elif pedido == "remover":
                dif = cmd.remover_edicao_trelica(self.edificio, self.bloco_id, dado)
            else:
                dif = cmd.limpar_edicao_trelica(self.edificio, self.bloco_id)
        except ComandoRecusado as recusa:
            raise ValueError(str(recusa)) from recusa
        if not self.executar_dominio(dif):
            return None
        bloco = next(b for pav in self.edificio.pavimentos for b in pav.blocos if b.id == self.bloco_id)
        nova = et.traduzir(bloco.edicao_trelica, self._chave)
        self.contrato = replace(self.contrato, edicao_trelica=nova)
        return nova

    def _entrada_mudou(self, *_args) -> None:
        if self.visualizador is not None:
            self.visualizador.marcar_desatualizado()

    def casos(self) -> list[cg.CasoCarga]:
        """Casos de carga com os esforços da tabela convertidos para kN e kN·m (casos todos nulos ficam de fora)."""
        por_caso: dict[str, dict[str, Esforcos]] = {}
        for i, (pid, nome, caso) in enumerate(self.linhas):
            vals = {}
            for j, (campo, grandeza) in enumerate(COLUNAS):
                item = self.tabela.item(i, j)
                guardado = item.data(Qt.ItemDataRole.UserRole) if item else None
                if guardado and guardado[0] == item.text():
                    vals[campo] = float(guardado[1])           # não editado: o valor exato, sem o arredondamento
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
            casos = self.casos()
            if not casos and self._processado is not None:      # tabela zerada: as combinações do edifício
                return self._visualizar(self._processado.combinacoes)
            if not casos:
                raise ValueError("informe os esforços de ao menos um caso de carga")
            combs, avisos = cg.gerar(casos, self.coef, finalidades=(cg.ELU, cg.CARACTERISTICA))
        except ValueError as erro:
            self.erro.setText(f"⚠ {erro}")
            if self.visualizador is not None:
                self.visualizador.marcar_falha(f"Entrada inválida: {erro}.")
            return False
        return self._visualizar(combs, avisos)

    def mostrar_elemento(self, verificacao, processado, modelo_mudou: bool = False) -> None:
        """R.15: abre com o bloco do processamento do edifício (`BlocoProcessado`): os esforços das combinações dele no alto
        e o visualizador com elas (a altura é a ajustada pelo processamento, quando ele a aumentou)."""
        from estructo_ui.janelas.painel_verificacao import PainelVerificacao, por_painel
        self._processado = processado
        if processado.altura_ajustada:
            self.contrato = replace(self.contrato, altura=processado.altura_ajustada)
        por_painel(self, self._corpo, PainelVerificacao(
            verificacao, "Clique numa combinação para vê-la nas vistas. " + TEXTO_SIMULAR, modelo_mudou,
            linhas_visiveis=3))                       # a vista 3D não rola: a tabela fica menor
        self.divisor.setSizes([350, self.width() - 350])
        self._visualizar(processado.combinacoes)
        self.painel_verificacao.escolhida.connect(
            lambda i: self.visualizador.escolher_combinacao(verificacao.linhas[i].dados))

    def _visualizar(self, combs, avisos=()) -> bool:
        self.erro.setText("\n".join(f"⚠ {a}" for a in avisos))
        contexto = None
        if self.visualizador is not None:
            contexto = self.visualizador.contexto()
            self._layout_area.removeWidget(self.visualizador)
            self.visualizador.deleteLater()
        self.visualizador = VisualizadorBloco(self.contrato, combs, criterios=self.criterios,
                                              persistir_edicao=self.persistir_edicao if self.executar_dominio else None)
        if contexto is not None:
            self.visualizador.aplicar_contexto(contexto)
        self._layout_area.addWidget(self.visualizador)
        return True
