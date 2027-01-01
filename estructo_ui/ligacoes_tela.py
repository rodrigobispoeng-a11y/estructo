"""MET.29: as ligações do projeto na janela principal: ler os esforços do pórtico, criar a de um nó, dimensionar na calculadora e importar para o
3D da estrutura (pedido do Eng. Rodrigo de 25/12/2026). As telas pedem aqui; o modelo só muda pelas diferenças de `modelo.ligacoes_projeto` e
`aplicacoes.importar_ligacoes`."""
from __future__ import annotations

import copy

import shiboken6
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QMenu, QMessageBox

from estructo.aco.ligacao_mef import LigacaoInvalida
from estructo.modelo import comandos as cm
from estructo.modelo import ligacoes_iguais as lgi
from estructo.modelo import ligacoes_projeto as lgp
from estructo_ui.biblioteca_ligacoes_tela import ControleBiblioteca

SEM_PROJETO = "Crie ou abra um projeto primeiro (Ctrl+N / Ctrl+O)"
TITULO = "Ligações do projeto"
SO_MACRO = "Use a macro da barra «Ligações», sem cálculo"


def _de_fora(partes: list[str], r) -> None:
    if r.fora:
        partes.append("Fora do 3D: " + "; ".join(f"{n}, {m}" for n, m in r.fora[:4]) + (f"; e mais {len(r.fora) - 4}" if len(r.fora) > 4 else "") + ".")
    if r.antigas:
        partes.append(f"No 3D continuam, de um cálculo anterior: {', '.join(r.antigas[:6])}" + (f" e mais {len(r.antigas) - 6}" if len(r.antigas) > 6 else "") + ". Apague ou corrija.")


class ControleLigacoes(QObject):
    mudou = Signal()                                 # o modelo mudou: as telas releem
    avisou = Signal(str)

    def __init__(self, janela) -> None:
        super().__init__(janela)
        self.j = janela
        self.calculadoras: dict[str, object] = {}    # id da ligação → a ligação aberta na calculadora
        self.lista = None
        self._dono_da_lista = None                   # o edifício em que ela foi aberta
        self._leitura = None
        self._modelo: tuple | None = None            # (versão, chave do pórtico)
        self._versao = 0
        self._projeto = None
        self._espera = QTimer(self)
        self._espera.setSingleShot(True)
        self._espera.timeout.connect(self.mudou)
        self.biblioteca = ControleBiblioteca(self)   # AS.3

    # --- o modelo ---------------------------------------------------------------------------------------------------------
    @property
    def edificio(self):
        return self.j._edificio_de_trabalho()  # noqa: SLF001

    def avisar(self, texto: str) -> None:
        self.j.statusBar().showMessage(texto, 10000)
        self.avisou.emit(texto)

    def modelo_mudou(self) -> None:
        """Chamado a cada comando, desfazer ou troca de projeto."""
        self._versao += 1
        if self.lista is not None or self.calculadoras:
            self._espera.start(0)

    def projeto_mudou(self) -> None:
        """As configurações mudaram ou outro projeto foi aberto: o que mostrava o anterior fecha."""
        if self._projeto is not self.j.projeto:
            self.fechar()
            self._projeto = self.j.projeto
        self.modelo_mudou()

    def tipo_mudou(self) -> None:
        """D-4610: a lista fecha se o edifício em que foi aberta deixou de ser metálico. A calculadora de uma ligação fica, com a edição que
        ainda não foi guardada."""
        from estructo.modelo.pre_moldado import e_metalico
        if self.lista is not None and shiboken6.isValid(self.lista) and not e_metalico(self._dono_da_lista):
            self.lista.close()
            self.lista = None

    def chave(self) -> str:
        """A do pórtico de agora: diz se os esforços guardados ainda são os do modelo."""
        from estructo.execucao_global import chave_do_portico
        e = self.edificio
        if self._modelo is None or self._modelo[0] != (self._versao, e.id):
            self._modelo = ((self._versao, e.id), chave_do_portico(self.j.projeto, e) or "")
        return self._modelo[1]

    def leitura(self, com_esforcos: bool = True, pai=None):
        """Os nós e, com `com_esforcos`, os esforços do pórtico (resolvido em segundo plano, se ainda não estiver)."""
        from estructo.aplicacoes import ligacoes_do_portico as lp
        from estructo.aplicacoes import ligacoes_do_projeto as lj
        e, chave = self.edificio, self.chave()
        lida = self._leitura
        if lida is None or lida.edificio is not e or lida.modelo != chave or not chave:
            lida = self._leitura = lj.Leitura(self.j.projeto, e, lp.lugares(e), None, chave)
        if not com_esforcos or lida.esforcos is not None or not any(x.calculavel for x in lida.lugares):
            return lida
        from estructo.execucao_global import portico_para_consulta
        from estructo_ui.janelas import em_segundo_plano

        def ler():
            esforcos = lp.Esforcos(self.j.projeto, e, portico_para_consulta(self.j.projeto, e, "ligações"))
            for x in lida.lugares:
                if x.calculavel and x.pecas not in lida._demandas:  # noqa: SLF001
                    lida._demandas[x.pecas] = esforcos.no_lugar(x, lida.lugares)  # noqa: SLF001
            return esforcos
        try:
            lida.esforcos = em_segundo_plano.executar(ler, "Lendo os esforços do pórtico em cada nó…", pai or self.j, titulo=TITULO)
        except Exception as erro:  # noqa: BLE001 (o pórtico pode não ter solução: a ligação ainda se cria, com os esforços digitados)
            lida._demandas.clear()  # noqa: SLF001
            self.avisar(f"Sem os esforços do pórtico: {erro}")
        return lida

    def executar(self, diferenca) -> bool:
        return self.j._executar_dominio(diferenca)  # noqa: SLF001

    def guardar(self, ligacoes, descricao: str = "", apagar=()) -> bool:
        try:
            return self.executar(lgp.guardar(self.edificio, ligacoes, descricao, apagar))
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return False

    def ligacao(self, ident: str):
        e = self.edificio
        return next((x for x in e.ligacoes_projeto if x.id == ident), None) if e is not None else None

    # --- os comandos ------------------------------------------------------------------------------------------------------
    def abrir_lista(self):
        from estructo_ui.janelas.ligacoes_do_projeto import JanelaLigacoesDoProjeto
        if self.edificio is None:
            self.avisar(SEM_PROJETO)
            return None
        if self.lista is None or not shiboken6.isValid(self.lista):
            self.lista = JanelaLigacoesDoProjeto(self, self.j)
            self.lista.destroyed.connect(lambda *_: setattr(self, "lista", None))
        self._dono_da_lista = self.edificio
        self.lista.show()
        self.lista.raise_()
        self.lista.activateWindow()
        return self.lista

    def sugerir(self, tolerancia: float, pai=None) -> bool:
        """Os grupos de nós com o mesmo detalhe, pelos perfis e pelos esforços."""
        from estructo.aplicacoes import ligacoes_do_projeto as lj
        lida = self.leitura(pai=pai)
        novas, saem = lj.sugerir_grupos(lida, tolerancia)
        if not novas:
            self.avisar("Todos os nós que a calculadora trata já têm ligação." if any(x.calculavel for x in lida.lugares) else
                        "Não achei nós que a calculadora trate: pé de pilar, viga no pilar ou em outra viga e emenda, com perfis I ou H, nó de treliça e canto da treliça de banzo curvo.")
            return False
        novas, da_biblioteca = self.biblioteca.nas_novas(novas)
        if not self.guardar(novas, f"Sugerir {len(novas)} ligações" if len(novas) > 1 else f"Sugerir {novas[0].nome}", saem):
            return False
        nos = sum(len(x.lugares) for x in novas)
        self.avisar(f"{_conta(nos, 'nó', 'nós')} em {_conta(len(novas), 'ligação', 'ligações')}."
                    + (" Faltam os esforços: os do pórtico não foram lidos." if any(x.origem == lgp.DE_EXEMPLO for x in novas) else "")
                    + da_biblioteca)
        return True

    def criar(self, lugares, pai=None):
        """A ligação destes nós, já aberta na calculadora."""
        from estructo.aplicacoes import ligacoes_do_projeto as lj
        try:
            [x], da_biblioteca = self.biblioteca.nas_novas([lj.nova(self.leitura(pai=pai), lugares)])
        except LigacaoInvalida as erro:
            self.avisar(f"Não criada: {erro}.")
            return None
        if not self.guardar(x):
            return None
        if da_biblioteca:
            self.avisar(da_biblioteca.strip())
        return self.abrir(x.id)

    def abrir(self, ident: str):
        """A ligação na calculadora, ligada ao projeto."""
        from estructo_ui.janelas.ligacao_vinculada import LigacaoVinculada
        x = self.ligacao(ident)
        if x is None:
            return None
        aberta = self.calculadoras.get(ident)
        if aberta is None or not shiboken6.isValid(aberta.calc) or aberta.calc.isHidden():
            aberta = self.calculadoras[ident] = LigacaoVinculada(self, x)
            aberta.calc.destroyed.connect(lambda *_, x=aberta: self.calculadoras.pop(ident) if self.calculadoras.get(ident) is x else None)
        aberta.calc.show()
        aberta.calc.raise_()
        aberta.calc.activateWindow()
        return aberta

    def importar(self, ids=None) -> bool:
        """«Importar ligações»: o que está dimensionado vai ao 3D da estrutura, com os suportes das terças e longarinas e as cantoneiras dos vãos da cobertura quando se pedem todas."""
        from estructo.aplicacoes import importar_ligacoes as il
        e = self.edificio
        if e is None:
            self.avisar(SEM_PROJETO)
            return False
        partes, feito = [], False
        suportes = ids is None and self._importar_suportes(partes)
        cantoneiras = ids is None and self._importar_cantoneiras(partes)
        if e.ligacoes_projeto:
            r = il.importar(e, ids, self.chave(), self.j.projeto, self.leitura(com_esforcos=False).por_pecas())
            feito = r.diferenca is not None and self.executar(r.diferenca)
            if feito:
                partes.append(f"{', '.join(r.ligacoes)} no 3D, em {_conta(r.lugares, 'nó', 'nós')}." if r.lugares else f"{', '.join(r.ligacoes)} no 3D.")
                juntas = lgi.sem_dona(e, r.diferenca)
                for titulo, xs in (("Com o mesmo detalhe e sem cálculo próprio", [x.nome for x in juntas if not x.problema]),
                                   ("Sem chapas, porque o detalhe novo não cabe", [x.nome for x in juntas if x.problema])):
                    if xs:
                        partes.append(f"{titulo}: {', '.join(xs[:4])}" + (f" e mais {len(xs) - 4}" if len(xs) > 4 else "") + ".")
            elif r.em_dia and not r.fora:
                partes.append("O 3D já está igual às ligações dimensionadas.")
            _de_fora(partes, r)
        elif not partes:
            partes.append("O projeto ainda não tem ligações dimensionadas. Comece pela lista «Ligações do projeto».")
        self.avisar(" ".join(partes) or "Nada foi importado.")
        return feito or suportes or cantoneiras

    def _importar_suportes(self, partes: list[str]) -> bool:
        """MET.9m: os suportes das terças e das longarinas, com os esforços do pórtico de agora."""
        from estructo.aplicacoes import importar_suportes as sp
        from estructo_ui.janelas import em_segundo_plano
        e = self.edificio
        if not sp.tem_o_que_verificar(e):
            return False

        def verificar():
            from estructo.aco import verificacao_edificio as ve
            from estructo.execucao_global import portico_para_consulta
            return ve.verificar(self.j.projeto, e, portico_para_consulta(self.j.projeto, e, "suportes das terças e longarinas"))
        try:
            resultado = em_segundo_plano.executar(verificar, "Verificando os suportes das terças e longarinas…", self.j, titulo=TITULO)
        except Exception as erro:  # noqa: BLE001 (sem pórtico não há suporte, e as ligações do projeto ainda entram)
            partes.append(f"Sem os suportes das terças e longarinas: {erro}.")
            return False
        r = sp.importar(e, resultado)
        feito = r.diferenca is not None and self.executar(r.diferenca)
        if feito:
            partes.append(f"{_conta(r.lugares, 'suporte', 'suportes')}{r.de_que} no 3D.")
        elif r.em_dia and not r.fora:
            partes.append("Os suportes já estão no 3D.")
        _de_fora(partes, r)
        return feito

    def _importar_cantoneiras(self, partes: list[str]) -> bool:
        """AS.9u4: as do contorno dos vãos da cobertura, com os esforços do pórtico de agora."""
        from estructo.aplicacoes import importar_cantoneiras as ic
        from estructo_ui.janelas import em_segundo_plano
        e = self.edificio
        if not ic.tem_o_que_verificar(e):
            return False

        def verificar():
            from estructo.aco import verificacao_edificio as ve
            from estructo.execucao_global import portico_para_consulta
            return ve.verificar(self.j.projeto, e, portico_para_consulta(self.j.projeto, e, "ligações dos vãos da cobertura"))
        try:
            resultado = em_segundo_plano.executar(verificar, "Verificando as ligações dos vãos da cobertura…", self.j, titulo=TITULO)
        except Exception as erro:  # noqa: BLE001 (sem pórtico não há cantoneira, e as ligações do projeto ainda entram)
            partes.append(f"Sem as cantoneiras dos vãos da cobertura: {erro}.")
            return False
        r = ic.importar(e, resultado)
        feito = r.diferenca is not None and self.executar(r.diferenca)
        if feito:
            partes.append(f"{_conta(r.lugares, 'cantoneira', 'cantoneiras')} dos vãos da cobertura no 3D.")
        elif r.em_dia and not r.fora:
            partes.append("As cantoneiras dos vãos da cobertura já estão no 3D.")
        _de_fora(partes, r)
        return feito

    def calcular(self, ids=None, pai=None) -> int:
        """Calcula em sequência as que ainda não têm resultado; devolve quantas."""
        from estructo.aplicacoes import importar_ligacoes as il
        from estructo.aplicacoes import ligacoes_do_projeto as lj
        feitas, falhas = self._em_sequencia(ids, (il.A_DIMENSIONAR,), lj.calcular, "Analisando as ligações por elementos finitos…", pai)
        if feitas is None:
            self.avisar("Não há ligação com esforços esperando cálculo.")
            return 0
        if feitas:
            self.guardar(feitas, f"Dimensionar {_conta(len(feitas), 'ligação', 'ligações')}")
        atendem = sum(1 for x in feitas if x.resultado["ok"])
        self.avisar(f"{_conta(len(feitas), 'ligação calculada', 'ligações calculadas')}, {atendem} {'atende' if atendem == 1 else 'atendem'}."
                    + (" Não calculadas: " + "; ".join(falhas) + "." if falhas else ""))
        return len(feitas)

    def ajustar(self, ids=None, pai=None) -> int:
        """MET.29c: engrossa o detalhe das que não atendem, e das ainda sem resultado, até passar; devolve quantas passaram."""
        from estructo.aplicacoes import importar_ligacoes as il
        from estructo.aplicacoes import ligacoes_do_projeto as lj
        lida = self.leitura(com_esforcos=False)

        def uma(x, avanco):
            return lj.ajustar(x, avanco, lj.concreto(lida, x), lida)
        feitas, falhas = self._em_sequencia(ids, (il.A_DIMENSIONAR, il.NAO_ATENDE), uma, "Ajustando as ligações por elementos finitos…", pai)
        if feitas is None:
            self.avisar("Não há ligação com esforços que precise de ajuste.")
            return 0
        viradas = [x.nome for x, a in feitas if a.ok and (antes := self.ligacao(x.id)) is not None and lj.mudou_de_direcao(antes, x)]
        if feitas and not self.guardar([x for x, _a in feitas], f"Ajustar {_conta(len(feitas), 'ligação', 'ligações')}"):
            viradas = []
        partes = [f"{x.nome} atende" + (": " + "; ".join(f"{m.o_que.lower()} de {m.antes} para {m.depois}" for m in a.mudancas) if a.mudancas else " sem mudar nada")
                  for x, a in feitas if a.ok]
        partes += [f"{x.nome} continua sem atender, e o detalhe não mudou: {a.motivo}" for x, a in feitas if not a.ok]
        texto = ". ".join(partes + falhas) + "." if partes or falhas else "Ajuste cancelado."
        self.avisar(" ".join([texto, *([lj.OUTRA_DIRECAO.format(" e ".join(viradas))] if viradas else [])]))
        return sum(1 for _x, a in feitas if a.ok)

    def rigidezes(self, ids=None) -> list:
        """MET.43: o que cada ponta de viga ligada e cada base são pelo cálculo e pelo modelo."""
        from estructo.aplicacoes import rigidez_no_portico as rp
        return rp.comparar(self.leitura(com_esforcos=False), ids)

    def levar_rigidez(self, ids=None) -> bool:
        """MET.43: põe na ponta das vigas e no pé dos pilares a rigidez calculada das ligações."""
        from estructo.aplicacoes import rigidez_no_portico as rp
        try:
            r = rp.levar(self.leitura(com_esforcos=False), ids)
        except cm.ComandoRecusado as recusa:
            self.avisar(f"Não feito: {recusa}.")
            return False
        feito = r.diferenca is not None and self.executar(r.diferenca)
        partes = [f"Rigidez de {', '.join(r.ligacoes[:6])}{f' e mais {len(r.ligacoes) - 6}' if len(r.ligacoes) > 6 else ''} levada ao pórtico em "
                  f"{rp.pontas(r)}. {rp.DEPOIS}."] if feito else [] if r.diferenca is not None else ["Nenhuma rigidez a levar."]
        if r.fora:
            partes.append(f"Ficaram fora: {rp.resumo(f'{n}, {m}' for n, m in r.fora)}.")
        if partes:
            self.avisar(" ".join(partes))
        return feito

    def repetir_rigidez(self, ids=None, pai=None):
        """MET.43b: repete esforços e ligações até a rigidez parar de mudar e mostra as repetições. O que estabilizou já vai ao modelo."""
        from estructo_ui.janelas.repetir_rigidez import JanelaRepetirRigidez
        feita = self.calcular_repeticao(ids, pai=pai)
        if feita is None:
            return None
        janela = JanelaRepetirRigidez(self, ids, *feita, pai or self.j)
        janela.show()
        return janela

    def calcular_repeticao(self, ids=None, limite: int | None = None, pai=None):
        """(a repetição, se ela está no modelo: vai sozinha quando estabilizou); None quando não há o que repetir, falhou ou foi cancelada."""
        from estructo.aplicacoes import rigidez_ate_estabilizar as rep
        from estructo_ui.janelas import em_segundo_plano
        limite = limite or rep.LIMITE

        def rodar(aviso):
            def checar():
                if aviso.cancelar():
                    raise _Parar

            def avanco(vez, feito, texto):
                aviso(int(1000 * (vez - 1 + feito)), 1000 * limite, f"Repetição {vez} de até {limite}: {texto}")
            return rep.repetir(self.j.projeto, self.edificio, ids, limite, avanco, checar)
        try:
            r = em_segundo_plano.executar(rodar, "Repetindo esforços e ligações…", pai or self.j, titulo=TITULO, com_aviso=True, cancelavel=True)
        except _Parar:
            self.avisar("Repetição cancelada: o modelo não mudou.")
            return None
        except Exception as erro:  # noqa: BLE001 (o pórtico pode não ter solução)
            self.avisar(f"Repetição não feita, e o modelo não mudou: {erro}")
            return None
        if r.situacao == rep.SEM_LIGACAO or not r.passos:
            self.avisar(" ".join([f"{rep.titulo(r)}.", *rep.explicacao(r)]))
            return None
        no_modelo = r.estavel and (r.diferenca is None or self.executar(r.diferenca))
        if no_modelo or not r.estavel:               # recusada pelo programa, fica o motivo que ele deu
            self.avisar(f"{rep.titulo(r)}.")
        return r, no_modelo

    def _em_sequencia(self, ids, situacoes, conta, texto: str, pai):
        """(`conta` de cada ligação em `situacoes`, as que nem se calculam); (None, []) quando não há nenhuma. Cancelar fica com as já feitas."""
        from estructo.aplicacoes import importar_ligacoes as il
        from estructo_ui.janelas import em_segundo_plano
        e = self.edificio
        nos = self.leitura(com_esforcos=False).por_pecas()
        quais = [copy.deepcopy(x) for x in e.ligacoes_projeto if (ids is None or x.id in ids) and x.origem != lgp.DE_EXEMPLO
                 and il.situacao(e, x, self.chave(), self.j.projeto, nos).nome in situacoes]
        if not quais:
            return None, []
        feitas, falhas = [], []

        def rodar(aviso):
            for k, x in enumerate(quais):
                nome, casos = f"{x.nome} ({k + 1} de {len(quais)})", list(x.entrada["casos"])

                def avanco(*onde, k=k, nome=nome, casos=casos):
                    if aviso.cancelar():
                        raise _Parar
                    *rodada, caso, parte = onde
                    feito = (casos.index(caso) + parte) / len(casos) if not rodada else min(rodada[0] / (rodada[0] + 2), 0.95)
                    aviso(int(1000 * (k + feito)), 1000 * len(quais), f"{nome}: {caso}" + (f", análise {rodada[0]}" if rodada else ""))
                try:
                    aviso(1000 * k, 1000 * len(quais), nome)
                    feitas.append(conta(x, avanco))
                except LigacaoInvalida as erro:
                    falhas.append(f"{x.nome}: {erro}")
                except _Parar:
                    return
        em_segundo_plano.executar(rodar, texto, pai or self.j, titulo=TITULO, com_aviso=True, cancelavel=True)
        return feitas, falhas

    # --- a partir do nó ---------------------------------------------------------------------------------------------------
    def opcoes_do_no(self, nos) -> list[tuple[str, object, bool]]:
        """(texto, o que fazer, se dá) para os nós escolhidos na vista 3D: dimensionar a que existe, criar a que falta ou o motivo de não dar."""
        from estructo.aplicacoes import ligacoes_do_portico as lp
        from estructo.aplicacoes import ligacoes_do_projeto as lj
        from estructo.modelo import nos_metalicos as nm
        lida, e = self.leitura(com_esforcos=False), self.edificio
        todos = nm.nos(e)
        escolhidos = {k for k, n in enumerate(todos) if any(_mesmo(n.ponto, q.ponto) for q in nos)}
        lugares = [x for k, xs in lj.do_no(lida.lugares, todos).items() if k in escolhidos for x in xs]
        nomes = dict(zip((x.pecas for x in lugares), lj.nomes_dos_lugares(e, [x.pecas for x in lugares])))
        saida, vistas, novas = [], set(), []
        for x in lugares:
            ja = lgp.do_lugar(e, x.pecas)
            if ja is not None:
                if ja.id not in vistas:
                    vistas.add(ja.id)
                    saida.append((f"Dimensionar {ja.nome} ({nomes[x.pecas]})", lambda i=ja.id: self.abrir(i), True))
            elif x.calculavel:
                novas.append(x)
            else:
                saida.append((f"{nomes[x.pecas]}: {x.motivo}. {SO_MACRO}", None, False))
        for xs in (g.lugares for g in lp.agrupar(e, self.j.projeto, novas, None, 1.0)):
            texto = nomes[xs[0].pecas] + (f" e mais {len(xs) - 1}" if len(xs) > 1 else "")
            saida.insert(0, (f"Criar a ligação {('da base ' if xs[0].no == lgp.BASE else 'de ')}{texto}", lambda xs=xs: self.criar(xs), True))
        return saida

    def do_no(self, nos, onde=None) -> None:
        """O botão «Criar ligação» do painel do nó: direto quando só há um caminho, em menu quando há mais."""
        opcoes = self.opcoes_do_no(nos)
        if not opcoes:
            self.avisar("Neste nó não chegam duas peças de aço, nem é pé de pilar.")
        elif len(opcoes) == 1 and opcoes[0][2]:
            opcoes[0][1]()
        elif not any(pode for *_x, pode in opcoes):
            QMessageBox.information(onde or self.j, "Criar ligação", "A calculadora ainda não trata este nó:\n\n" + "\n".join(t for t, *_x in opcoes))
        else:
            menu = QMenu(onde or self.j)
            for texto, funcao, pode in opcoes:
                acao = menu.addAction(texto)
                acao.setEnabled(pode)
                if pode:
                    acao.triggered.connect(lambda _=False, f=funcao: f())
            menu.popup(onde.mapToGlobal(onde.rect().bottomLeft()) if onde is not None else self.j.cursor().pos())

    def fechar(self) -> None:
        """A janela principal vai fechar ou trocou de projeto."""
        for x in list(self.calculadoras.values()):
            x.soltar()
        self.calculadoras.clear()
        if self.lista is not None and shiboken6.isValid(self.lista):
            self.lista.close()
        self.lista = self._leitura = self._modelo = None


class _Parar(Exception):
    pass


def _mesmo(a, b) -> bool:
    from math import dist

    from estructo.modelo import nos_metalicos as nm
    return dist(a, b) <= nm.MESMO_NO


def _conta(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"
