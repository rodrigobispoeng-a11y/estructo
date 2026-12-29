"""MET.29: a lista «Ligações do projeto»: os grupos de nós com o mesmo detalhe, os esforços de cada nó, o que atende e o que já está no 3D.

Não toca no modelo: pede ao `ligacoes_tela.ControleLigacoes`.
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QMenu, QPushButton, QSpinBox, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from estructo import unidades as un
from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import rigidez_no_portico as rp
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_projeto as lgp
from estructo_ui.ferramenta_isolada import CabecalhoFerramenta, aplicar_estilo, botao_principal
from estructo_ui.tema import CORES
from estructo_ui.tema.qt import pintar

COLUNAS = ("Ligação e nós", "Perfis", "Detalhe", "Maiores esforços", "Uso", "Situação")
PAPEL = Qt.ItemDataRole.UserRole
NO = il.NOME_DO_NO
VAZIA = ("Ainda não há ligações. «Sugerir grupos» lê os esforços do pórtico em cada nó e junta os de mesmos perfis e esforços parecidos num detalhe só. "
         "Para uma ligação de cada vez, escolha o nó na vista «Nós e barras 3D» e use «Criar ligação».")
CORES_DA_SITUACAO = {il.NO_3D: "verde_ok", il.PRONTA: "petroleo", il.NAO_ATENDE: "vermelho", il.DESATUALIZADA: "ambar", il.NAO_VERIFICADA: "ambar", il.A_DIMENSIONAR: "texto_secundario"}


def texto_da_situacao(s, n: int) -> str:
    """O que a lista diz da situação da ligação de `n` nós."""
    if s.diferentes:
        return f"No 3D, diferente do calculado em {s.diferentes} de {n}"
    return s.nome + (f" em {s.no_3d} de {n}" if s.no_3d and s.nome != il.NO_3D else "") + (f": {s.motivo}" if s.motivo else "")


def _detalhe(x) -> str:
    """O tipo de ligação com o apoio do nó, que os nomes da calculadora não dizem ou dão como a mesa do pilar."""
    nome = lt.TIPOS[x.entrada["tipo"]]
    if x.entrada["tipo"] == lt.TOPO:
        return "Chapa de topo " + {lgp.ALMA: "na alma do pilar", lgp.VIGA: "na alma de outra viga"}.get(x.no, "na mesa do pilar")
    return nome.replace("na mesa do pilar", "na alma do pilar") if x.no == lgp.ALMA else nome


def _perfil(b: dict) -> str:
    """O da barra da entrada, com a inclinação da viga que a tem: as ligações dos dois extremos dela só diferem nisso (D-4373)."""
    return b["perfil"] + (f" a {lp.em_cem(b['sobe'])}" if b.get("sobe") else "")


class JanelaLigacoesDoProjeto(QWidget):
    def __init__(self, controle, pai: QWidget | None = None) -> None:
        super().__init__(pai, Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setObjectName("janelaLigacoesDoProjeto")
        self.setWindowTitle(f"Ligações do projeto: {controle.edificio.nome}")
        self.resize(1180, 680)
        aplicar_estilo(self, so_folha=True)
        self.controle = controle
        cabecalho = CabecalhoFerramenta("Ligações do projeto", "Um detalhe para cada grupo de nós de mesmos perfis e esforços parecidos")
        self.importar_bt = botao_principal("Importar ligações")
        self.importar_bt.setToolTip("Leva ao 3D da estrutura as ligações que atendem: chapas, furos, parafusos e soldas em todos os nós de cada uma")
        self.importar_bt.clicked.connect(lambda *_: controle.importar(self.escolhidas_ids() or None))
        cabecalho.adicionar_acao(self.importar_bt)
        self.tolerancia = QSpinBox(minimum=0, maximum=100, value=round(100 * lp.SEMELHANTES), suffix=" %", singleStep=5)
        self.tolerancia.setToolTip("Quanto os esforços de um nó podem ficar abaixo dos maiores do grupo. Menor dá mais grupos, cada um com menos folga")
        self.sugerir_bt = QPushButton("Sugerir grupos")
        self.sugerir_bt.setToolTip("Lê os esforços do pórtico em cada nó e agrupa. As ligações já calculadas ou editadas ficam como estão")
        self.sugerir_bt.clicked.connect(lambda *_: controle.sugerir(self.tolerancia.value() / 100, self))
        topo = QHBoxLayout()
        for w in (QLabel("Diferença aceita entre os esforços do grupo"), self.tolerancia, self.sugerir_bt):
            topo.addWidget(w)
        topo.addStretch(1)
        self.resumo = QLabel()
        topo.addWidget(self.resumo)
        self.arvore = t = QTreeWidget(alternatingRowColors=True, uniformRowHeights=True)
        t.setObjectName("arvoreLigacoesDoProjeto")
        t.setHeaderLabels(COLUNAS)
        t.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        t.itemSelectionChanged.connect(self._escolheu)
        t.itemDoubleClicked.connect(lambda i, _c: self._abrir_item(i))
        self.vazia = QLabel(VAZIA, wordWrap=True)
        self.vazia.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.botoes: dict[str, QPushButton] = {}
        linha, do_portico = QHBoxLayout(), QHBoxLayout()
        for nome, texto, dica, funcao in (
                ("dimensionar", "Dimensionar", "Abre a ligação escolhida na calculadora, ou cria a dos nós escolhidos. O duplo clique faz o mesmo", self.dimensionar),
                ("calcular", "Calcular as que faltam", "Calcula em sequência as ligações ainda sem resultado", lambda: controle.calcular(self.escolhidas_ids() or None, self)),
                ("ajustar", "Ajustar até passar", "Engrossa solda, chapa e parafuso das ligações que não atendem, só no que reprova, até passarem. Sem escolha, "
                 "vale para todas as que não atendem ou ainda não têm resultado", lambda: controle.ajustar(self.escolhidas_ids() or None, self)),
                ("juntar", "Juntar", "As ligações escolhidas passam a usar o detalhe da primeira", self.juntar),
                ("por", "Pôr na ligação", "Os nós sem ligação escolhidos entram na ligação escolhida junto ou, sem ela, na que o detalhe deles já segue no 3D. "
                 "Os esforços deles entram na conta", self.por),
                ("separar", "Separar", "Os nós escolhidos saem para uma ligação nova", self.separar),
                ("esforcos", "Atualizar esforços", "Lê de novo o pórtico. O resultado fica valendo onde os esforços não mudaram", self.atualizar_esforcos),
                ("rigidez", "Levar a rigidez ao pórtico", "Onde a ligação calculada não é a do modelo, a ponta da viga, o pé do pilar, a emenda ou a cumeeira passa a ter a dela: engaste, "
                 "rótula ou a mola da semirrígida. Vale para as escolhidas ou, sem escolha, para todas. Os esforços mudam", lambda: controle.levar_rigidez(self.escolhidas_ids() or None)),
                ("repetir", "Repetir até estabilizar", "Atualiza os esforços, calcula as ligações de viga, as bases, as emendas e as cumeeiras e leva a rigidez delas ao pórtico, quantas vezes for preciso até ela parar "
                 "de mudar. Vale para as escolhidas ou, sem escolha, para todas", lambda: controle.repetir_rigidez(self.escolhidas_ids() or None, self)),
                ("apagar", "Apagar", "Tira do projeto as ligações escolhidas. O que já está no 3D fica", self.apagar)):
            b = self.botoes[nome] = QPushButton(texto)
            b.setToolTip(dica)
            b.clicked.connect(lambda *_, f=funcao: f())
            (do_portico if nome in ("esforcos", "rigidez", "repetir") else linha).addWidget(b)
        self.menu_biblioteca = QMenu(self)              # AS.3
        self.menu_biblioteca.aboutToShow.connect(self._montar_menu_da_biblioteca)
        b = self.botoes["biblioteca"] = QPushButton("Biblioteca")
        b.setToolTip("Os detalhes do escritório: guardar o da ligação escolhida ou usar um já guardado nela")
        b.setMenu(self.menu_biblioteca)
        linha.addWidget(b)
        linha.addStretch(1)
        do_portico.addStretch(1)
        self.aviso = QLabel(wordWrap=True)
        pintar(self.aviso, lambda: f"color:{CORES.texto_secundario};")
        self.nota = QLabel(wordWrap=True)              # D-3262
        pintar(self.nota, lambda: f"color:{CORES.ambar};")
        corpo = QWidget()
        coluna = QVBoxLayout(corpo)
        coluna.setContentsMargins(12, 10, 12, 10)
        coluna.setSpacing(8)
        coluna.addLayout(topo)
        coluna.addWidget(self.vazia)
        coluna.addWidget(t, 1)
        coluna.addLayout(linha)
        coluna.addLayout(do_portico)
        coluna.addWidget(self.nota)
        coluna.addWidget(self.aviso)
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(cabecalho)
        raiz.addWidget(corpo, 1)
        controle.mudou.connect(self.recarregar)
        controle.avisou.connect(self.aviso.setText)
        self.recarregar()

    # --- conteúdo ---------------------------------------------------------------------------------------------------------
    def recarregar(self) -> None:
        e = self.controle.edificio
        if e is None:
            self.close()
            return
        lida, chave = self.controle.leitura(com_esforcos=False), self.controle.chave()
        t = self.arvore
        abertos = {t.topLevelItem(k).data(0, PAPEL): t.topLevelItem(k).isExpanded() for k in range(t.topLevelItemCount())}
        marcados = {i.data(0, PAPEL) for i in t.selectedItems()}
        t.blockSignals(True)
        t.clear()
        ocupados, contas = set(), {}
        self._divergem: dict[str, dict[str, str]] = {}               # MET.43: ligação → nó → o que não bate
        divergem = [c for c in self.controle.rigidezes() if c.diverge]
        for c in divergem:
            self._divergem.setdefault(c.ligacao, {})[c.onde] = c.texto[:1].upper() + c.texto[1:]
        por_pecas = lida.por_pecas()
        for x in e.ligacoes_projeto:
            s = il.situacao(e, x, chave, self.controle.j.projeto, por_pecas)
            contas[s.nome] = contas.get(s.nome, 0) + 1
            r = x.resultado if s.nome != il.NAO_VERIFICADA and x.resultado.get("assinatura") == lgp.assinatura(x.entrada) else {}
            perfis = " em ".join(dict.fromkeys(_perfil(x.entrada[c]) for c in ("viga", "pilar") if x.entrada.get(c)))
            if x.no in lgp.COM_BARRAS:
                barras = [d["perfil"] for d in x.entrada["diagonais"]]
                do_banzo = [_perfil(x.entrada["viga"])] if x.no == lgp.CANTO else []
                perfis = f"{' e '.join(dict.fromkeys(do_banzo + barras))} em {_perfil(x.entrada['pilar'])}"
            if x.dois_detalhes:
                perfis = f"{_perfil(x.entrada['viga'])} e {_perfil(x.entrada['outra']['viga'])} em {x.entrada['pilar']['perfil']}"
            n = len(x.lugares)
            item = QTreeWidgetItem([f"{x.nome} ({n} nó{'s' if n > 1 else ''})", perfis, _detalhe(x), self._dos_casos(x),
                                    f"{100 * r['aproveitamento']:.0f} %" if r else "", texto_da_situacao(s, n)])
            item.setData(0, PAPEL, x.id)
            fonte = item.font(0)
            fonte.setBold(True)
            item.setFont(0, fonte)
            item.setForeground(5, QBrush(QColor(getattr(CORES, "ambar" if s.diferentes else CORES_DA_SITUACAO[s.nome]))))
            t.addTopLevelItem(item)
            for q, texto in zip(x.lugares, lj.nomes_dos_lugares(e, [q.pecas for q in x.lugares])):
                chave_do_lugar = tuple(q.pecas)
                ocupados.add(chave_do_lugar)
                item.addChild(self._no(f"{texto} (girada 180°)" if q.girada else texto, chave_do_lugar, lida, por_pecas.get(chave_do_lugar), x, rigidez=self._divergem.get(x.id, {}).get(texto, "")))
            item.setExpanded(abertos.get(x.id, len(e.ligacoes_projeto) <= 4))
        soltos, sem_calculo = [x for x in lida.lugares if x.pecas not in ocupados], lgi.sem_calculo(e)
        for titulo, deles in (("Nós sem ligação", [x for x in soltos if x.calculavel]),
                              ("Nós que a calculadora ainda não trata", [x for x in soltos if not x.calculavel])):
            if not deles:
                continue
            pai = QTreeWidgetItem([f"{titulo} ({len(deles)})"])
            pai.setData(0, PAPEL, titulo)
            pai.setFlags(Qt.ItemFlag.ItemIsEnabled)
            t.addTopLevelItem(pai)
            for x, texto in zip(deles, lj.nomes_dos_lugares(e, [x.pecas for x in deles])):
                pai.addChild(self._no(texto, x.pecas, lida, x, None, sem_calculo.get(x.pecas, "")))
            pai.setExpanded(abertos.get(titulo, not e.ligacoes_projeto))
        for item in self._todos():
            item.setSelected(item.data(0, PAPEL) in marcados)
        t.blockSignals(False)
        for c in range(len(COLUNAS) - 1):
            t.resizeColumnToContents(c)
        t.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        t.header().setStretchLastSection(True)
        self.vazia.setVisible(not e.ligacoes_projeto)
        partes = [f"{len(ocupados)} de {len(ocupados) + sum(x.calculavel for x in soltos)} nós com ligação"]
        partes += [f"{n} {um if n == 1 else varios}" for s, um, varios in (
            (il.A_DIMENSIONAR, "a dimensionar", "a dimensionar"), (il.DESATUALIZADA, "desatualizada", "desatualizadas"),
            (il.NAO_ATENDE, "não atende", "não atendem"), (il.NAO_VERIFICADA, "não verificada", "não verificadas"), (il.PRONTA, "pronta para importar", "prontas para importar")) if (n := contas.get(s))]
        self.resumo.setText(" · ".join(partes))
        lados = [x.nome for x in e.ligacoes_projeto if lj.falta_o_outro_lado(lida, x)]
        notas = [f"{', '.join(lados)}: há viga do outro lado do apoio fora da conta. Junte as duas ligações ou confira à parte "
                 "a alma do apoio com as duas vigas juntas."] if lados else []
        if divergem:
            nomes = list(dict.fromkeys(c.nome for c in divergem))
            notas.append(f"{', '.join(nomes)}: a rigidez calculada não é a que o pórtico usa na ponta da viga, no pé do pilar, na emenda ou na cumeeira. Leve a rigidez ao pórtico ou mude o detalhe.")
        self.nota.setText("\n".join(notas))
        self.nota.setVisible(bool(notas))
        self.importar_bt.setEnabled(contas.get(il.PRONTA, 0) > 0)
        self.botoes["calcular"].setEnabled(contas.get(il.A_DIMENSIONAR, 0) > 0)
        self.botoes["ajustar"].setEnabled(contas.get(il.A_DIMENSIONAR, 0) + contas.get(il.NAO_ATENDE, 0) > 0)
        self._ligar_botoes()

    def _todos(self):
        for k in range(self.arvore.topLevelItemCount()):
            pai = self.arvore.topLevelItem(k)
            yield pai
            yield from (pai.child(j) for j in range(pai.childCount()))

    def _no(self, texto: str, pecas: tuple, lida, lugar, ligacao, no_3d: str = "", rigidez: str = "") -> QTreeWidgetItem:
        """`no_3d`: a macro lançada neste nó sem passar pelo cálculo (MET.29e). `rigidez`: o que ela não tem de igual ao modelo (MET.43)."""
        d = lida._demandas.get(pecas)  # noqa: SLF001 (só o que já foi lido: a lista não espera o pórtico)
        motivo = lugar.motivo if lugar is not None else "o nó não existe mais"
        if ligacao is not None:
            motivo = motivo or il.mudou_no_lugar(ligacao, lugar)
        perfis = " em ".join(dict.fromkeys(_perfil({"perfil": q, "sobe": lugar.medida(k).sobe}) for k, q in enumerate(lugar.perfis) if q)) if lugar is not None else ""
        item = QTreeWidgetItem([texto, perfis, NO.get(lugar.no, "") if lugar is not None and ligacao is None else "",
                                _maiores(d.valores, _barras_do_no(ligacao) if lugar is None else len(lugar.barras) if lugar.no == lgp.TRELICA else 0) if d is not None else "", "", "; ".join(q for q in (no_3d, motivo, rigidez) if q)])
        item.setData(0, PAPEL, pecas)
        if rigidez:
            item.setForeground(5, QBrush(QColor(CORES.ambar)))
        return item

    @staticmethod
    def _dos_casos(x) -> str:
        casos = [v for c in (x.entrada.get("casos", {}), gd.casos_da_outra(x.entrada)) for v in c.values()]
        if x.origem == lgp.DE_EXEMPLO or not casos:
            return "faltam os do projeto"
        return _maiores(np.array(casos), _barras_do_no(x)) + (" (digitados)" if x.origem == lgp.DIGITADOS else "")

    # --- a escolha --------------------------------------------------------------------------------------------------------
    def escolhidas_ids(self) -> list[str]:
        """As ligações escolhidas, também pelos nós delas."""
        achados = []
        for i in self.arvore.selectedItems():
            pai = i.parent() or i
            if self.controle.ligacao(str(pai.data(0, PAPEL))) is not None:
                achados.append(pai.data(0, PAPEL))
        return list(dict.fromkeys(achados))

    def _nos_escolhidos(self) -> list[tuple[QTreeWidgetItem, tuple]]:
        return [(i.parent(), tuple(i.data(0, PAPEL))) for i in self.arvore.selectedItems() if i.parent() is not None]

    def _escolheu(self) -> None:
        """A seleção acende as peças no modelo."""
        pecas = {q for _p, nos in self._nos_escolhidos() for q in nos}
        for i in self.escolhidas_ids():
            if any(not x.parent() and x.data(0, PAPEL) == i for x in self.arvore.selectedItems()):
                pecas |= self.controle.ligacao(i).pecas
        self.controle.j._selecionar_do_3d(pecas)  # noqa: SLF001
        self._ligar_botoes()

    def _ligar_botoes(self) -> None:
        ids, nos = self.escolhidas_ids(), self._nos_escolhidos()
        livres = self._lugares_livres()
        self.botoes["dimensionar"].setEnabled(len(ids) == 1 or not ids and bool(livres))
        self.botoes["dimensionar"].setText("Criar ligação" if livres and not ids else "Dimensionar")
        self.botoes["juntar"].setEnabled(len(ids) > 1)
        recebe = self._recebe()
        self.botoes["por"].setEnabled(recebe is not None)
        self.botoes["por"].setText(f"Pôr em {recebe.nome}" if recebe is not None else "Pôr na ligação")
        self.botoes["separar"].setEnabled(len(ids) == 1 and bool(nos) and len(nos) < len(self.controle.ligacao(ids[0]).lugares))
        self.botoes["esforcos"].setEnabled(bool(self.controle.edificio.ligacoes_projeto))
        self.botoes["rigidez"].setEnabled(any(i in self._divergem for i in ids) if ids else bool(self._divergem))
        self.botoes["repetir"].setEnabled(any(x.no in rp.COM_RIGIDEZ and x.origem != lgp.DE_EXEMPLO and (not ids or x.id in ids) for x in self.controle.edificio.ligacoes_projeto))
        self.botoes["apagar"].setEnabled(bool(ids))

    def _lugares_livres(self) -> list[lp.Lugar]:
        todos = self.controle.leitura(com_esforcos=False).por_pecas()
        return [x for pai, pecas in self._nos_escolhidos() if self.controle.ligacao(str(pai.data(0, PAPEL))) is None
                and (x := todos.get(pecas)) is not None and x.calculavel]

    def _recebe(self):
        """MET.29f: a ligação em que entram os nós livres escolhidos: a escolhida com eles ou a que as macros deles seguem."""
        livres, ids = self._lugares_livres(), self.escolhidas_ids()
        if not livres or len(ids) > 1:
            return None
        if ids:
            return self.controle.ligacao(ids[0])
        seguem = lgi.seguem_o_projeto(self.controle.edificio)
        donas = {seguem[x.pecas][0].id if x.pecas in seguem else "" for x in livres}
        return self.controle.ligacao(donas.pop()) if len(donas) == 1 else None

    def _abrir_item(self, item) -> None:
        if item.childCount() == 0 or self.controle.ligacao(str(item.data(0, PAPEL))) is not None:
            self.dimensionar()

    # --- os botões --------------------------------------------------------------------------------------------------------
    def dimensionar(self):
        ids = self.escolhidas_ids()
        if len(ids) == 1:
            return self.controle.abrir(ids[0])
        livres = self._lugares_livres()
        return self.controle.criar(livres, self) if livres and not ids else None

    def _montar_menu_da_biblioteca(self) -> None:
        from estructo.aplicacoes import ligacoes_da_biblioteca as lb
        m, bib, ids = self.menu_biblioteca, self.controle.biblioteca, self.escolhidas_ids()
        m.clear()
        x = self.controle.ligacao(ids[0]) if len(ids) == 1 else None
        if x is not None:
            servem = bib.ler().calculados(lb.encontro_da_ligacao(x))
            for d in servem:
                a = m.addAction(f"Usar «{d.nome}» em {x.nome}")
                a.setCheckable(True)
                a.setChecked(lb.ja_tem(x, d))
                a.triggered.connect(lambda _=False, i=x.id, d=d.id: bib.usar_na_ligacao(i, d))
            if not servem:
                m.addAction(f"Sem detalhe calculado para os perfis de {x.nome}").setEnabled(False)
            m.addSeparator()
            m.addAction(f"Guardar o detalhe de {x.nome}…").triggered.connect(lambda _=False: bib.guardar_ligacao(x, self))
        else:
            m.addAction("Escolha uma ligação para guardar ou usar um detalhe").setEnabled(False)
        m.addSeparator()
        m.addAction("Abrir a biblioteca").triggered.connect(lambda _=False: bib.abrir())

    def _com(self, comando, descricao: str) -> bool:
        try:
            feitas = comando(self.controle.leitura(pai=self))
        except LigacaoInvalida as erro:
            self.controle.avisar(f"Não feito: {erro}.")
            return False
        return self.controle.guardar(feitas, descricao)

    def juntar(self) -> bool:
        xs = [self.controle.ligacao(i) for i in self.escolhidas_ids()]
        return self._com(lambda lida: lj.juntar(lida, xs), "Juntar " + ", ".join(x.nome for x in xs))

    def por(self) -> bool:
        x, nos = self._recebe(), [q.pecas for q in self._lugares_livres()]
        if x is None:
            return False
        quantos = f"{len(nos)} {'nó' if len(nos) == 1 else 'nós'}"
        if not self._com(lambda lida: lj.por_nos(lida, x, nos), f"Pôr {quantos} em {x.nome}"):
            return False
        y = self.controle.ligacao(x.id)
        vale = bool(y.resultado) and y.resultado.get("assinatura") == lgp.assinatura(y.entrada)
        self.controle.avisar(f"{quantos} a mais em {y.nome}. " + ("Os esforços que governam não mudaram: o resultado continua valendo." if vale else
                                                                "Os esforços mudaram: calcule de novo antes de importar."))
        return True

    def separar(self) -> bool:
        x, nos = self.controle.ligacao(self.escolhidas_ids()[0]), [pecas for _p, pecas in self._nos_escolhidos()]
        feitas = []

        def comando(lida):
            feitas[:] = lj.separar(lida, x, nos)
            return feitas
        feito = self._com(comando, f"Separar nós de {x.nome}")
        sem = [y.nome for y in feitas if lj.perdeu_a_forca(x, y)]
        outras = [y.nome for y in feitas if y.nome not in sem and lj.mudou_de_direcao(x, y)]
        if feito and sem:
            self.controle.avisar(f"{' e '.join(sem)}: sem o contraventamento de antes no pé, a força digitada nele saiu. Confira os esforços.")
        elif feito and outras:
            self.controle.avisar(lj.OUTRA_DIRECAO.format(" e ".join(outras)))
        return feito

    def atualizar_esforcos(self) -> bool:
        """Sem escolha, todas; as de esforços digitados só voltam aos do pórtico quando escolhidas."""
        ids, lida = self.escolhidas_ids(), self.controle.leitura(pai=self)
        if lida.esforcos is None:
            return False
        novas, falhas, viradas, mudaram = [], [], [], 0
        for x in self.controle.edificio.ligacoes_projeto:
            if ids and x.id not in ids:
                continue
            try:
                y = lj.reler(lida, x, do_portico=x.id in ids)
            except LigacaoInvalida as erro:
                falhas.append(str(erro))
                continue
            if y != x:
                novas.append(y)
                mudaram += lgp.assinatura(y.entrada) != lgp.assinatura(x.entrada)
                viradas += [y.nome] if lj.mudou_de_direcao(x, y) else []
        feito = bool(novas) and self.controle.guardar(novas, "Atualizar esforços das ligações")
        texto = (f"Esforços atualizados: {mudaram} {'ligação mudou' if mudaram == 1 else 'ligações mudaram'} e pede{'' if mudaram == 1 else 'm'} cálculo novo."
                 if mudaram else "" if falhas else "Os esforços não mudaram: os resultados continuam valendo.")
        self.controle.avisar(" ".join([*([texto] if texto else []), *(f"{f}." for f in falhas), *([lj.OUTRA_DIRECAO.format(" e ".join(viradas))] if feito and viradas else [])]))
        return feito

    def apagar(self) -> bool:
        return self.controle.guardar([], apagar=self.escolhidas_ids())


def _barras_do_no(x: lgp.LigacaoDeProjeto) -> int:
    """Quantas barras chegam ao nó de treliça; zero nas outras ligações."""
    return len(x.entrada.get("diagonais", ())) if x.no == lgp.TRELICA else 0


def _maiores(v: np.ndarray, so_normal: int = 0) -> str:
    """Os maiores esforços, só os que contam: tração e compressão, cortante e momento. `so_normal`: no nó de treliça, de quantas barras são as primeiras colunas."""
    uf, um = (un.unidade_de_apresentacao(g) for g in ("forca", "momento"))
    n = v[:, :so_normal] if so_normal else v[:, [0, *range(6, v.shape[1])]]              # no canto da treliça, com a normal das barras
    pares = [("N +", max(n.max(), 0.0), "forca"), ("N −", max(-n.min(), 0.0), "forca")]
    if not so_normal:
        pares += [("V ", float(np.hypot(v[:, 1], v[:, 2]).max()), "forca"), ("M ", float(np.abs(v[:, 4]).max()), "momento")]
    textos = [f"{nome}{un.formatar_numero(un.de_interna(float(x), g, uf if g == 'forca' else um), 2)}" for nome, x, g in pares if x >= 0.05]
    return f"{'  '.join(textos)}  ({uf if so_normal else f'{uf}, {um}'})" if textos else "nenhum"
