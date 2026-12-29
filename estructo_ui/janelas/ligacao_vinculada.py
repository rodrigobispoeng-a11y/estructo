"""MET.29: a calculadora de ligação metálica ligada a uma ligação do projeto.

Os perfis vêm dos nós e os esforços do pórtico; o Calcular guarda o detalhe e o resultado no projeto, e «Importar para o 3D» leva o detalhe a
todos os nós da ligação. A faixa de cima diz de quem é o detalhe e se o 3D consegue repeti-lo.
"""
from __future__ import annotations

import copy
from dataclasses import replace

import shiboken6
from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QMessageBox, QPushButton

from estructo.aco import ligacao_guardada as gd
from estructo.aco import ligacao_tipos as lt
from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.aplicacoes import concreto_da_base as cb
from estructo.aplicacoes import importar_ligacoes as il
from estructo.aplicacoes import ligacoes_do_portico as lp
from estructo.aplicacoes import ligacoes_do_projeto as lj
from estructo.aplicacoes import nos_na_base as nb
from estructo.aplicacoes.rigidez_no_portico import agrupadas
from estructo.geometria import ligacoes_portico as gp
from estructo.modelo import ligacoes_projeto as lgp
from estructo_ui.ferramenta_isolada import DESATUALIZADO, FALHA

DO_PROJETO = "Vem dos nós desta ligação: mude no modelador"
DAS_DUAS = "As vigas opostas têm o mesmo detalhe: o que muda de um lado para o outro são os esforços, sempre os da mesma combinação"
DIFERENTES = "As vigas opostas têm perfis, níveis ou inclinações diferentes: cada uma tem o seu detalhe. Troque a viga à vista em «Lado nos campos»"
DA_FUNDACAO = "Vem de {}, a fundação lançada sob o pilar: mude-a no modelo e use «Atualizar esforços» na lista de ligações"
SO_UMA = "Nenhum nó desta ligação tem viga igual, no mesmo nível, do outro lado do apoio"
ESFORCOS = {lgp.DO_PORTICO: "esforços do pórtico", lgp.DIGITADOS: "esforços digitados", lgp.DE_EXEMPLO: "esforços de exemplo: digite os do projeto"}


def _nos_de(entrada: dict) -> list:
    """As chapas de nó da base, sem as forças, que vão com os casos, nem os nomes das barras (`_nomear`)."""
    return [{**n, "barras": [{k: v for k, v in b.items() if k not in ("forcas", "nome", "vista")} for b in n["barras"]]} for n in entrada.get("nos", ())]


def _casos_de(entrada: dict) -> tuple[dict, dict]:
    return entrada.get("casos", {}), gd.casos_da_outra(entrada)


def _esforcos_de(entrada: dict) -> tuple:
    """Os casos, a compressão do tubo que recebe a chapa de nó (D-3522), que vem do pórtico com eles, e a força de cada contraventamento preso na base."""
    barras = [b.get("forcas") or {} for n in entrada.get("nos", ()) for b in n["barras"]]
    return *_casos_de(entrada), entrada.get("uso_do_apoio", 0.0), {k: [f.get(k, 0.0) for f in barras] for k in entrada.get("casos", {})}


class LigacaoVinculada(QObject):
    def __init__(self, controle, x: lgp.LigacaoDeProjeto) -> None:
        from estructo_ui.janelas.calculadora_ligacao_metalica import CalculadoraLigacaoMetalica
        from estructo_ui.teclas_globais import vigiar_verificacao
        self.calc = c = vigiar_verificacao(CalculadoraLigacaoMetalica(calcular_ao_abrir=False))
        super().__init__(c)
        c.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)     # a vista 3D dela não reabre
        self.controle, self.x = controle, copy.deepcopy(x)
        self.mensagem, self._dois_lados, self.ilegivel = "", False, ""
        self._em_calculo: dict | None = None
        self._partida: dict | None = None
        vigas = [(q or {}).get("viga") for q in (x.entrada, x.entrada.get("outra"))]
        tipos = set.intersection(*(set(lp.tipos_para(x.no, (v or {}).get("perfil", ""), bool((v or {}).get("sobe")))) for v in vigas))
        for i in reversed(range(c.tipo.count())):
            if c.tipo.itemData(i) not in tipos or x.dois_detalhes and c.tipo.itemData(i) not in lt.COM_OUTRA:
                c.tipo.blockSignals(True)
                c.tipo.removeItem(i)
                c.tipo.blockSignals(False)
        c.nome.setReadOnly(True)
        c.faixa.texto.setMinimumWidth(700)                   # sem isto a altura mínima da janela conta o texto quebrado em sete linhas
        c.mesmo_detalhe, c.casos_da_oposta = not x.dois_detalhes, self._com_a_oposta
        if x.no in lgp.DE_PORTICO:
            c.do_no = self._medidas_do_no
        if x.no == lgp.TRELICA:
            c.sobra_do_apoio = self._sobra_do_apoio
        for w in (c.viga, c.pilar, c.banzo, c.mesa_de_baixo, c.variavel_viga, c.variavel_pilar, c.aco_viga, c.aco_pilar, c.apoio, c.desnivel, c.rebaixo, c.sobe_viga,
                  c.inclinacao, c.inclinacao_outra, c.ponta_viga, c.ponta_pilar, c.comprimento_viga, c.comprimento_pilar, c.reta_viga, c.reta_pilar, c.outro_lado, c.abre_outro, c.costas, c.fim_do_pilar):
            w.setEnabled(False)
            w.setToolTip(DO_PROJETO)
        self.guardar_bt, self.importar_bt, self.parecidos_bt = QPushButton("Guardar"), QPushButton("Importar para o 3D"), QPushButton()
        self.guardar_bt.setToolTip("Guarda o detalhe no projeto sem calcular. O Calcular já guarda")
        self.importar_bt.setToolTip("Põe ou refaz este detalhe em todos os nós da ligação, no 3D da estrutura")
        self.parecidos_bt.setToolTip("Os nós ainda sem ligação, de mesmos perfis e esforços parecidos, passam a usar este detalhe")
        self.rigidez_bt = QPushButton("Levar a rigidez ao pórtico")       # MET.43
        self.rigidez_bt.setToolTip("A ponta da viga, o pé do pilar, a emenda ou a cumeeira passa a ter no pórtico a rigidez desta ligação: engaste, rótula ou a mola da semirrígida. Os esforços mudam")
        for b, f in ((self.rigidez_bt, self.levar_rigidez), (self.parecidos_bt, self.juntar_parecidos), (self.guardar_bt, self.guardar), (self.importar_bt, self.importar)):
            b.setMinimumHeight(40)
            b.clicked.connect(lambda *_, f=f: f())
            c.cabecalho.adicionar_acao(b)
        self.parecidos_bt.hide()
        self.rigidez_bt.hide()
        c.pode_fechar = self.pode_fechar
        c.impede = self._impede
        c.vai_calcular.connect(self._vai_calcular)
        c.calculada.connect(self._calculada)
        c.redesenhada.connect(self._redesenhada)
        controle.mudou.connect(self.modelo_mudou)
        self._ligado = True
        self._carregar()
        self._ver_parecidos()

    def _com_a_oposta(self, casos: dict) -> tuple[dict, dict]:
        lida = self.controle.leitura(pai=self.calc)
        self.calc._marcar_costas(lj.costas_do_mesmo_lado(lida, self.x))  # noqa: SLF001
        return lj.com_a_oposta(lida, self.x, casos)

    def _sobra_do_apoio(self, p) -> float | None:
        todos = self.controle.leitura(com_esforcos=False).por_pecas()
        lugares = [q for x in self.x.lugares if (q := todos.get(tuple(x.pecas))) is not None]
        return lp.sobra_dos(lugares, p) if lugares else None

    def _medidas_do_no(self, chapa: str) -> gp.Medidas:
        """Com a chapa onde a entrada a tem, as da entrada: quem as relê do modelo é a lista. Noutra posição, as do nó de agora."""
        p = gd.ler(self.x.entrada)
        if self.x.dois_detalhes and self.calc.no_outro:     # a segunda viga, com o ângulo contado com o pilar como na primeira
            return replace(gp.Medidas.de(p), viga=p.outra.viga, angulo=p.outra.portico.angulo)
        if p.portico.chapa == chapa:
            return gp.Medidas.de(p)
        lugar = self.controle.leitura(com_esforcos=False).por_pecas().get(tuple(self.x.lugares[0].pecas))
        if lugar is None or lugar.quadro is None:
            return gp.Medidas.de(p)
        try:
            return lugar.quadro.medidas(chapa)
        except ValueError as erro:                           # a da macro, que a calculadora não conhece
            raise LigacaoInvalida(str(erro)) from None

    # --- entre o projeto e os campos --------------------------------------------------------------------------------------
    def _carregar(self) -> None:
        e = self.x.entrada
        self.calc.setWindowTitle(f"Ligação {self.x.nome}")
        self.calc.cabecalho.titulo.setText(f"Estructo / Ligação {self.x.nome}")
        self.calc.nome.setText(self.x.nome)
        try:
            self.calc.abrir_dados(gd.ler(e), e.get("limite", gd.LIMITE), e.get("vao", gd.VAO), self.x.origem == lgp.DE_EXEMPLO)
            if self.x.no in lgp.COM_BARRAS:
                self.calc.travar_barras(DO_PROJETO)
            self.ilegivel = ""
        except LigacaoInvalida as erro:
            self.ilegivel = str(erro)
        self._ver_concreto()
        self._nomear()
        self._partida = self.entrada()                      # como os campos a escrevem: é com ela que se vê o que mudou
        self.calc.atualizar_previa()
        r = self.x.resultado
        if motivo := self._impede():
            self.calc.estado.definir(FALHA, motivo)
        elif r and r.get("assinatura") == lgp.assinatura(e):
            self.calc.estado.definir(DESATUALIZADO, f"calculada antes: {'atende' if r['ok'] else 'não atende'}, com "
                                     f"{100 * r['aproveitamento']:.0f} % em {r['governa'].lower()}. Calcule para ver de novo as tensões")
        self.mostrar()

    def _ver_concreto(self) -> None:
        """Com fundação lançada sob as bases, o bloco é o dela."""
        c, achado = self.calc, lj.concreto(self.controle.leitura(com_esforcos=False), self.x)
        c.do_modelo = achado.nomes if achado is not None else ()
        for w in (c.bloco_x, c.bloco_y, c.bloco_h, c.bloco_dx, c.bloco_dy, c.fck):
            w.setEnabled(achado is None)
            if achado is not None:
                w.setToolTip(DA_FUNDACAO.format(" e ".join(achado.nomes)))

    def _nomear(self) -> None:
        """As colunas das forças com o nome que cada contraventamento tem agora no modelo."""
        c = self.calc
        if not c.nos or self.x.no != lgp.BASE or (pe := lp.na_ligacao(self.controle.leitura(com_esforcos=False).por_pecas(), self.x.lugares[0])) is None:
            return
        nos = nb.com_os_nomes(c.nos, self.controle.edificio, pe)
        if nos != c.nos:
            c.nos = nos
            c._colunas_dos_casos()  # noqa: SLF001
            c._explicar_esforcos()  # noqa: SLF001
            if self._partida is not None:
                nb.guardar(self._partida, nb.com_os_nomes(gd.ler(self._partida).nos, self.controle.edificio, pe))

    def _trocar_casos(self, digitados: bool = False) -> None:
        """Os esforços novos do projeto entram sem perder a edição do detalhe; os que o usuário digitou aqui ficam, a não ser com `digitados`."""
        if self._partida is None or not digitados and self._esforcos_da_tela() != _esforcos_de(self._partida):
            return
        self.calc.nos = gd.ler(self.x.entrada).nos
        self.calc._colunas_dos_casos()  # noqa: SLF001
        self.calc.escrever_casos_dos_lados(*({k: tuple(v) for k, v in c.items()} for c in _casos_de(self.x.entrada)))
        self.calc.casos_de_exemplo = self.x.origem == lgp.DE_EXEMPLO
        casos, dela = self._casos_da_tela()
        self._partida["casos"] = casos
        if self.calc._apoio_em_tubo():  # noqa: SLF001
            self.calc.uso_do_apoio.setValue(self.x.entrada.get("uso_do_apoio", 0.0))
            self._partida["uso_do_apoio"] = self.calc.uso_do_apoio.value()
        nb.guardar(self._partida, self.calc.nos)
        gd.por_a_outra(self._partida, dela, self.x.dois_detalhes)
        self.calc._entrada_mudou()  # noqa: SLF001

    def _casos_da_tela(self) -> tuple[dict, dict] | None:
        """Só os esforços, os da viga e os da do outro lado: outro campo que não se lê não impede de trocá-los."""
        try:
            return tuple({k: list(v) for k, v in c.items()} for c in self.calc.casos_dos_lados())
        except LigacaoInvalida:
            return None

    def _esforcos_da_tela(self) -> tuple | None:
        try:
            linhas = self.calc._linhas_dos_casos()  # noqa: SLF001
        except LigacaoInvalida:
            return None
        n = len(self.calc._barras_do_no())  # noqa: SLF001
        return *self._casos_da_tela(), self.calc.uso_do_apoio.value(), {k: list(v[len(v) - n:]) for k, v in linhas.items()}

    def entrada(self) -> dict | None:
        """A dos campos; None quando algum não se lê."""
        c = self.calc
        try:
            return gd.guardar(c.dados(), c.limite.value(), c.vao.value())
        except LigacaoInvalida:
            return None

    @property
    def mudada(self) -> bool:
        return self.entrada() != self._partida

    def _pronta(self, resultado: dict | None = None) -> lgp.LigacaoDeProjeto | None:
        """A ligação com o que está nos campos."""
        e = self.entrada()
        if e is None:
            return None
        y = copy.deepcopy(self.x)
        if e != self._partida or resultado is not None:
            if _esforcos_de(e) != _esforcos_de(self.x.entrada):
                if self.x.origem != lgp.DE_EXEMPLO or e["casos"] != self.x.entrada["casos"] or _esforcos_de(e)[3] != _esforcos_de(self.x.entrada)[3]:      # só os da oposta: os desta ainda são de exemplo
                    y.origem = lgp.DIGITADOS
                y.modelo = ""
            y.entrada = e
        if resultado is not None:
            y.resultado = resultado
        return y

    def _gravar(self, y: lgp.LigacaoDeProjeto, descricao: str) -> bool:
        if y == self.controle.ligacao(self.x.id):
            return True
        if not self.controle.guardar(y, descricao):
            return False
        self.x, self._partida = copy.deepcopy(self.controle.ligacao(y.id)), self.entrada()
        return True

    # --- os botões --------------------------------------------------------------------------------------------------------
    def _impede(self) -> str:
        """«Não verificada», com o motivo, quando a chapa de nó do modelo mudou a nervura ou a travessa que a conta teria inteira."""
        y = self._pronta()
        motivo = il.nao_verificada(self.controle.edificio, y) if y is not None else ""
        return f"Não verificada: {motivo}" if motivo else ""

    def _vai_calcular(self) -> None:
        """A entrada do cálculo é a dos campos de agora, já com o que mudou no projeto."""
        if self.controle.ligacao(self.x.id) is not None and not self.ilegivel:
            self._sincronizar()
        self._em_calculo = self.entrada()

    def _calculada(self, r) -> None:
        if self.controle.ligacao(self.x.id) is None or self.ilegivel:
            self.mostrar()
            return
        self._sincronizar()
        e = self.entrada()
        # a entrada mudou enquanto o cálculo corria: o resultado é da anterior
        if e is None or self._em_calculo is None or lgp.assinatura(e) != lgp.assinatura(self._em_calculo):
            self.mensagem = "O projeto mudou enquanto a ligação era calculada: calcule de novo."
            self.mostrar()
            return
        self._gravar(self._pronta(lj.resumo(e, r)), f"Dimensionar {self.x.nome}")
        self.mensagem = ""
        self.mostrar()

    def guardar(self) -> bool:
        self._sincronizar()
        y = self._pronta()
        if y is None:
            self.mensagem = "Corrija a entrada antes de guardar."
            self.mostrar()
            return False
        feito = self._gravar(y, f"Guardar {self.x.nome}")
        if feito:
            self.mensagem = f"{self.x.nome} guardada no projeto."
        self.mostrar()
        return feito

    def importar(self) -> bool:
        if self.mudada and not self.guardar():
            return False
        textos = []
        self.controle.avisou.connect(textos.append)
        feito = self.controle.importar([self.x.id])
        self.controle.avisou.disconnect(textos.append)
        self.x = copy.deepcopy(self.controle.ligacao(self.x.id))            # com a macro de cada nó
        self.mensagem = " ".join(textos)
        self.mostrar()
        return feito

    def levar_rigidez(self) -> bool:
        textos = []
        self.controle.avisou.connect(textos.append)
        feito = self.controle.levar_rigidez([self.x.id])
        self.controle.avisou.disconnect(textos.append)
        self.mensagem = " ".join(textos)
        self.mostrar()
        return feito

    def _ver_rigidez(self) -> str:
        """MET.43: o que a ligação guardada tem de diferente do pórtico."""
        divergem = [c for c in self.controle.rigidezes([self.x.id]) if c.diverge]
        self.rigidez_bt.setVisible(bool(divergem))
        return f"<b>Rigidez diferente da do pórtico:</b> {agrupadas(divergem, nos=False)}." if divergem else ""

    def _ver_parecidos(self) -> None:
        lida = self.controle.leitura(com_esforcos=False)
        duas = not self.x.dois_detalhes and lj.tem_as_duas(lida, self.x)
        self.calc.dois_lados.setEnabled(duas)
        self.calc.dois_lados.setToolTip(DIFERENTES if self.x.dois_detalhes else DAS_DUAS if duas else SO_UMA)
        antes, self._dois_lados = self._dois_lados, lj.falta_o_outro_lado(lida, self.x)
        if antes != self._dois_lados:
            self.mostrar()
        self._parecidos = lj.parecidos(lida, self.x) if self.x.origem == lgp.DO_PORTICO else []
        n = len(self._parecidos)
        self.parecidos_bt.setVisible(n > 0)
        self.parecidos_bt.setText(f"Usar em mais {n} nó{'s' if n > 1 else ''} parecido{'s' if n > 1 else ''}")

    def juntar_parecidos(self) -> bool:
        """Os nós parecidos entram, e os casos passam a ser os que governam no grupo inteiro."""
        y = self._pronta()
        if y is None or not self._parecidos:
            return False
        lida = self.controle.leitura(pai=self.calc)
        try:
            y = lj.com_lugares(lida, y, [*(q.pecas for q in y.lugares), *(q.pecas for q in self._parecidos)])
        except LigacaoInvalida as erro:
            self.mensagem = f"{erro}."
            self.mostrar()
            return False
        if not self.controle.guardar(y, f"Juntar nós a {self.x.nome}"):
            return False
        self.x = copy.deepcopy(self.controle.ligacao(y.id))
        self._carregar()
        self._ver_parecidos()
        return True

    def _redesenhada(self) -> None:
        self.mensagem = ""
        self.mostrar()

    # --- a faixa ----------------------------------------------------------------------------------------------------------
    def mostrar(self) -> None:
        if not shiboken6.isValid(self.calc):
            return
        c, e = self.calc, self.controle.edificio
        existe = self.controle.ligacao(self.x.id) is not None
        for b in (self.guardar_bt, self.importar_bt):
            b.setEnabled(existe)
        self.rigidez_bt.hide()
        if not existe:
            c.faixa.texto.setText(f"{self.x.nome} saiu do projeto: o cálculo continua aqui, sem vínculo com o modelo.")
            return
        for b in (self.calc.calcular_bt, self.calc.ajustar_bt):
            b.setEnabled(not self.ilegivel)
        if self.ilegivel:
            for b in (self.guardar_bt, self.importar_bt, self.parecidos_bt):
                b.setEnabled(False)
            c.faixa.texto.setText(f"<b>{self.x.nome}</b>: {self.ilegivel}. Apague-a na lista e crie de novo.")
            return
        nomes = lj.nomes_dos_lugares(e, [q.pecas for q in self.x.lugares])
        sobre = f" · sobre {', '.join(c.do_modelo[:3])}" + (f" e mais {len(c.do_modelo) - 3}" if len(c.do_modelo) > 3 else "") if c.do_modelo else ""
        ao_lado = list(dict.fromkeys(v.nome for no in c.vizinhas for v in no))
        sobre += f", ao lado da base de {', '.join(ao_lado[:3])}" + (f" e mais {len(ao_lado) - 3}" if len(ao_lado) > 3 else "") if ao_lado else ""
        if presas := [b.nome for n in c.nos for b in n.barras]:
            sobre += f", com a chapa de nó de {' e '.join(presas)}"
        nos = ", ".join(nomes[:3]) + (f" e mais {len(nomes) - 3}" if len(nomes) > 3 else "")
        y = self._pronta()
        texto = [f"<b>{self.x.nome}</b> · {len(nomes)} nó{'s' if len(nomes) > 1 else ''}: {nos} · {ESFORCOS[y.origem if y else self.x.origem]}{sobre}"]
        pode = False
        if y is None:
            texto.append("Corrija a entrada.")
        else:
            try:
                il.dos_lados(y)
                s = il.situacao(e, y, self.controle.chave(), self.controle.j.projeto, self.controle.leitura(com_esforcos=False).por_pecas())
                pode = s.nome == il.PRONTA
                texto.append("No 3D com este detalhe." if s.nome == il.NO_3D else "Pronta para o 3D." if pode else
                             f"{s.nome}: {s.motivo}.")
            except (il.NaoVaiAo3D, LigacaoInvalida) as erro:
                texto.append(f"<b>Não vai ao 3D:</b> {erro}.")
        if y is not None and "outra" in y.entrada:
            texto.append("As vigas dos dois lados do apoio estão na mesma conta, " + ("cada uma com o seu detalhe." if self.x.dois_detalhes else "com um detalhe só."))
        if self._dois_lados:
            texto.append("Há viga do outro lado do apoio fora desta conta: a alma dele com as duas juntas fica para conferir à parte.")
        if rigidez := self._ver_rigidez():
            texto.append(rigidez)
        if self.mensagem:
            texto.append(self.mensagem)
        self.importar_bt.setEnabled(pode)
        c.faixa.texto.setText(texto[0] + "<br>" + " ".join(texto[1:]))

    def modelo_mudou(self) -> None:
        if not self._ligado or not shiboken6.isValid(self.calc):
            return
        self._sincronizar()
        if self.controle.ligacao(self.x.id) is not None and not self.ilegivel:
            self._nomear()
            if self.calc.resultado is not None and (motivo := self._impede()):
                self.calc._falhou(motivo)  # noqa: SLF001 — a chapa de nó lançada com a calculadora aberta
        self.mostrar()
        if self.controle.ligacao(self.x.id) is not None:
            self._ver_parecidos()

    def _sincronizar(self) -> None:
        """Desfeita, refeita ou mudada na lista: os campos seguem o projeto. A edição em curso fica, com os esforços novos."""
        atual = self.controle.ligacao(self.x.id)
        if atual is not None and atual != self.x:
            antes, editando = self.x.entrada, self.mudada
            nova = atual.entrada != antes or atual.resultado != self.x.resultado
            self.x = copy.deepcopy(atual)
            barras = lambda e, dois=atual.dois_detalhes: [e.get("viga"), e.get("pilar"), e.get("desnivel"), e.get("distancia"), e.get("cone_outro"), e.get("outra_espelhada"), e.get("fim_do_pilar"), *(e.get(k) for k in (*cb.CAMPOS, "vizinhas")), _nos_de(e), *((e.get("portico") or {}).get(c) for c in ("angulo", "angulo_outro")), *([(e.get("outra") or {}).get(c) for c in ("viga", "desnivel")] + [((e.get("outra") or {}).get("portico") or {}).get("angulo")] if dois else []),
                                                               *([d[c] for c in ("perfil", "aco", "angulo", "vira", "atras")] for d in e.get("diagonais", ()))]  # noqa: E731
            if atual.dois_detalhes == self.calc.mesmo_detalhe or barras(atual.entrada) != barras(antes):
                self.calc.mesmo_detalhe = not atual.dois_detalhes
                self._carregar()                            # outro perfil, aço ou desnível, ou a oposta com detalhe próprio: a edição não vale mais
            elif nova and not editando:
                self._carregar()
            elif ("outra" in atual.entrada) != ("outra" in antes):
                try:
                    self._trocar_casos(digitados=True)      # ganhou ou perdeu a viga do outro lado: o detalhe é o mesmo e a edição dele fica
                    self.mensagem = "As vigas do pilar mudaram no projeto: os esforços são os de lá, e o detalhe continua como estava aqui."
                except LigacaoInvalida:                     # um campo que não se lê: valem os do projeto
                    self._carregar()
            elif _esforcos_de(atual.entrada) != _esforcos_de(antes):
                self._trocar_casos()

    def perguntar(self) -> str:
        r = QMessageBox.question(self.calc, self.x.nome, f"Guardar no projeto as mudanças de {self.x.nome}?",
                                 QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        return {QMessageBox.StandardButton.Save: "guardar", QMessageBox.StandardButton.Discard: "descartar"}.get(r, "cancelar")

    def pode_fechar(self) -> bool:
        if not self._ligado or self.ilegivel or self.controle.ligacao(self.x.id) is None or not self.mudada:
            return True
        resposta = self.perguntar()
        return resposta == "descartar" or resposta == "guardar" and self.guardar()

    def soltar(self) -> None:
        """O projeto fechou: a calculadora fecha sem perguntar."""
        self._ligado = False
        if shiboken6.isValid(self.calc):
            self.calc.close()
