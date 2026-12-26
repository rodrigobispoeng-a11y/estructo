"""GD.23 (22/12/2026): as folhas de fôrmas do «Gerar detalhamento» em processos de trabalho. Sem Qt.

Na 1ª geração, cada pavimento desenha a planta, lança as cotas dele e escolhe o formato da folha, uma conta que só lê a
estrutura e os desenhos do próprio pavimento (na OBRA-7, 94 % do tempo das fôrmas). Aqui cada pavimento é uma tarefa: o
processo monta a folha no edifício dele (`gerar_folhas._planta_e_corte`, a mesma conta), desfaz e devolve as diferenças;
quem chamou as aplica na ordem de sempre, com os índices das listas de agora. O processo principal também monta folhas
enquanto espera.

Os cortes do edifício (`cortes_edificio.documento`), que só leem a estrutura, vão junto quando a mesma geração os pede.

Vão na mesma tarefa, em ordem, os pavimentos em que um lê o que o outro acabou de lançar: os de Fundação (os documentos
livres do edifício entram na folha do primeiro), as outras fundações desenhadas neles e o pavimento encartado que tem
folha própria.

No Windows o processo começa do zero: o que a janela liga em variáveis de módulo e muda o desenho vai com cada tarefa
(`_estado_da_janela`).
"""
from __future__ import annotations

from collections.abc import Callable
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass, field
from typing import Any

MINIMO_DE_TAREFAS = 3           # com menos, abrir os processos custa mais do que eles devolvem
LISTAS_DO_EDIFICIO = ("DocumentoDesenho", "VistaFolha", "CotagemPlanta")     # crescem com os outros pavimentos


@dataclass
class Processos:
    """Como abrir os processos: `desenhos(projeto, edificio)` dá (planta, corte) no processo (vai em pickle: função de
    módulo ou `functools.partial`); `n` processos novos com o `projeto`, ou o `executor` já aberto por quem chama com
    `vigas.processamento.iniciadores` (os dos textos das lajes)."""
    projeto: Any
    desenhos: Callable
    n: int = 1
    executor: Any = None


@dataclass
class _Folha:
    """Uma folha a montar: `folhas` é a lista do edifício como estava quando chegou a vez dela."""
    folha: Any
    pavimento_id: str
    locacao: str
    folhas: list
    resumo: list


@dataclass
class _Montada:
    diferencas: list
    campos: dict                # os da folha depois de montada (formato, área do corte, planta no pé)
    resumo: list
    nao_couberam: list


@dataclass
class _Tarefa:
    nomes: list                 # os pavimentos dela, para o andamento
    folhas: list = field(default_factory=list)
    peso: int = 0
    futuro: Any = None
    prontas: list | None = None
    corte: Any = None           # o corte do edifício desta tarefa (sem folhas); em `prontas`, o documento dele


def montar(edificio, pavimentos, planta, corte, criterios, r, escritorio, novas, trocadas, criados, passo,
           processos: Processos, cortes_prontos: dict, com_cortes: bool = False) -> bool:
    """O laço das fôrmas do `gerar_folhas.gerar` com as folhas montadas em processos; o que ele poria em `r`, `novas`,
    `trocadas` e `criados`, na mesma ordem. False, sem mexer em nada, quando não compensa (quem chama segue sozinho).
    `com_cortes`: também os documentos dos cortes do edifício, em `cortes_prontos` ({id do corte: documento})."""
    if processos.executor is None and processos.n < 2:
        return False
    if len(_grupos(edificio, _sem_planta(edificio, _com_folha(edificio, pavimentos)))) < MINIMO_DE_TAREFAS:
        return False
    ordem, tarefas = _preparar(edificio, pavimentos, criterios, r, escritorio, novas, trocadas)
    if com_cortes:
        from estructo.desenho import gerar_folhas as gf
        tarefas += [_Tarefa([], corte=c) for c in gf._cortes_sem_folha(edificio)]
    _executar(edificio, tarefas, planta, corte, criterios, passo, processos)
    cortes_prontos.update({t.corte.id: t.prontas for t in tarefas if t.corte is not None})
    prontas = {id(x): m for t in tarefas if t.corte is None for x, m in zip(t.folhas, t.prontas)}
    for item in ordem:
        r.resumo += item.resumo
        if item.folha is None:
            continue
        m = prontas[id(item)]
        for nome, valor in m.campos.items():
            setattr(item.folha, nome, valor)
        for dif in m.diferencas:
            criados.append(_aplicar(edificio, dif))
        r.resumo += m.resumo
        r.nao_couberam += m.nao_couberam
    return True


def _com_folha(edificio, pavimentos) -> list:
    """Os pavimentos com folha de fôrmas própria (os outros saem na locação ou encartados)."""
    from estructo.desenho import formas_entrega as fe
    from estructo.desenho import locacao_estacas as le
    com = {f.pavimento_id for f in edificio.folhas if f.conteudo == "Formas"}
    return [p for p in pavimentos if not le.so_na_locacao(edificio, p)
            and (fe.destino_do_encarte(edificio, p) is None or p.id in com)]


def _sem_planta(edificio, pavimentos) -> list:
    """Os pavimentos sem planta na folha de fôrmas: os outros já estão prontos e quase não custam."""
    from estructo.desenho import planta_folha as plf
    docs = {d.id: d for d in edificio.documentos}
    formas = {f.id: f.pavimento_id for f in edificio.folhas if f.conteudo == "Formas"}
    com = {formas[v.folha_id] for v in edificio.vistas_folha if v.folha_id in formas and v.documento_id in docs
           and plf.e_planta(docs[v.documento_id])}
    return [p for p in pavimentos if p.id not in com]


def _grupos(edificio, pavimentos) -> list[list]:
    """Os pavimentos que se leem juntos no mesmo grupo, cada grupo na ordem de `pavimentos`."""
    from estructo.desenho import formas_entrega as fe
    from estructo.desenho import locacao_estacas as le
    from estructo.modelo.emissao import TIPO_FUNDACAO
    grupo = {p.id: {p.id} for p in pavimentos}

    def juntar(a, b) -> None:
        if a.id in grupo and b.id in grupo and grupo[a.id] is not grupo[b.id]:
            grupo[a.id] |= grupo[b.id]
            for i in grupo[b.id]:
                grupo[i] = grupo[a.id]
    fundacoes = [p for p in pavimentos if getattr(p, "tipo", "") == TIPO_FUNDACAO]
    for p in fundacoes[1:]:
        juntar(fundacoes[0], p)
    for p in pavimentos:
        for outra in le.outras_fundacoes(edificio, p):
            juntar(p, outra)
        destino = fe.destino_do_encarte(edificio, p)
        if destino is not None:
            juntar(p, destino)
    vistos, saida = set(), []
    for p in pavimentos:
        if p.id not in vistos:
            vistos |= grupo[p.id]
            saida.append([q for q in pavimentos if q.id in grupo[p.id]])
    return saida


def _preparar(edificio, pavimentos, criterios, r, escritorio, novas, trocadas) -> tuple[list, list]:
    """(as folhas e avisos na ordem do laço, as tarefas), com as folhas já criadas ou copiadas na lista do edifício."""
    from estructo.desenho import gerar_folhas as gf
    from estructo.desenho import locacao_estacas as le
    from estructo.modelo import emissao as em
    com_folha = _com_folha(edificio, pavimentos)
    tarefa_de, tarefas = {}, []
    for grupo in _grupos(edificio, com_folha):
        t = _Tarefa([p.nome for p in grupo])
        tarefas.append(t)
        for p in grupo:
            tarefa_de[p.id] = t
    ordem = []

    def folha(p, criar, locacao="") -> None:
        aviso = gf.ResultadoGerar()
        f = criar(edificio, p, criterios, escritorio, aviso, novas, trocadas)
        item = _Folha(f, p.id, locacao, list(edificio.folhas), aviso.resumo)
        ordem.append(item)
        t = tarefa_de[p.id]
        t.folhas.append(item)
        t.peso += _peso(p)
    for p in pavimentos:
        if p.id in tarefa_de:
            folha(p, gf._folha_de_formas)
            if getattr(p, "tipo", "") == em.TIPO_FUNDACAO and le.tem_estacas(edificio):
                folha(p, gf._folha_das_estacas, le.LOCACAO_ESTACAS)
        elif le.so_na_locacao(edificio, p):
            ordem.append(_Folha(None, p.id, "", [], [f"Fôrmas — {p.nome}: na planta de locação (D-1494)"]))
    return ordem, tarefas


def _peso(p) -> float:
    """O tamanho da folha de um pavimento, para as mais demoradas saírem primeiro (OBRA-7: a garagem, com 41 vigas e
    lajes e 3445 cubetas, leva o dobro do térreo, com 75 e 1707; os blocos levam as cotas e a tabela da locação)."""
    elementos = sum(len(getattr(p, lista, ())) for lista in ("vigas", "lajes", "blocos", "sapatas"))
    vazios = sum(len(lj.nervura.vazios or ()) for lj in p.lajes if getattr(lj, "nervura", None) is not None)
    return 1 + elementos + vazios / 25


class _Entrega:
    """GD.31 (24/12/2026): as tarefas entregues aos processos uma a uma, da mais pesada para a mais leve: cada processo
    recebe a seguinte quando acaba a dele. Entregues todas de uma vez, o `ProcessPoolExecutor` já reservava as próximas, e
    o principal ficava parado com plantas por fazer (OBRA-7: 11 s)."""

    def __init__(self, executor, tarefas, pedido) -> None:
        import threading
        self.executor, self.pedido, self.trava = executor, pedido, threading.Lock()
        self.fila = sorted(tarefas, key=lambda t: -t.peso)          # as que ninguém pegou ainda
        for _ in range(max(1, int(getattr(executor, "_max_workers", 1) or 1))):
            self.entregar()

    def entregar(self, acabou=None) -> None:
        """A próxima da fila a um processo; chamada também na linha do executor, quando uma tarefa acaba (`acabou`)."""
        # com um processo caído o executor avisa segurando a trava dele, e o `submit` esperaria por ela para sempre
        if acabou is not None and (acabou.cancelled() or isinstance(acabou.exception(), BrokenProcessPool)):
            return
        with self.trava:
            if not self.fila:
                return
            try:
                futuro = self.executor.submit(*self.pedido(self.fila[0]))
            except RuntimeError:            # um processo já caiu (BrokenProcessPool) ou fechou: as que faltam saem aqui
                return
            self.fila.pop(0).futuro = futuro
        futuro.add_done_callback(self.entregar)

    def a_mais_leve(self):
        """Uma tarefa para o principal, ou None."""
        with self.trava:
            return self.fila.pop() if self.fila else None

    def parar(self) -> None:
        with self.trava:
            self.fila.clear()


def _executar(edificio, tarefas, planta, corte, criterios, passo, processos: Processos) -> None:
    """Monta as `tarefas` (em `prontas`): as mais pesadas primeiro nos processos; o principal pega as do fim da fila."""
    from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
    from contextlib import ExitStack

    from estructo import processos_trabalho as pt

    def avisar(t) -> None:
        for nome in t.nomes:                # os cortes contam no passo deles
            passo(f"Planta de fôrmas e corte — {nome}")

    def aqui(t) -> None:
        t.prontas = (_montar_folhas(edificio, t.folhas, planta, corte, criterios) if t.corte is None
                     else _documento_do_corte(edificio, t.corte, criterios))
        avisar(t)
    with ExitStack() as pilha:
        executor = processos.executor
        if executor is None:
            from estructo.desenho.emitir import _sem_documentos
            from estructo.vigas import processamento as vpr
            pt.limitar_fios_de_algebra()
            inicio, args = vpr.iniciadores(_sem_documentos(processos.projeto), pilha)
            # o principal também monta: uma tarefa fica para ele
            executor = ProcessPoolExecutor(min(processos.n, len(tarefas) - 1), initializer=_iniciar,
                                           initargs=(inicio, args))
            pilha.callback(executor.shutdown, wait=True, cancel_futures=True)
        entrega = None
        try:
            estado, cortes = _estado_da_janela(), list(edificio.cortes)
            # lidos agora: o principal mexe no edifício enquanto monta as dele
            desenhos = {id(t): _desenhos_da_tarefa(edificio, t) for t in tarefas if t.corte is None}

            def pedido(t) -> tuple:
                if t.corte is not None:
                    return _corte_no_processo, estado, edificio.id, t.corte, criterios
                return (_no_processo, estado, edificio.id, processos.desenhos, t.folhas, *desenhos[id(t)], cortes,
                        criterios)
            entrega = _Entrega(executor, tarefas, pedido)
            faltam = sorted(tarefas, key=lambda t: -t.peso)
            while faltam:
                # sem mais na fila, uma já entregue que o processo ainda não começou (atrás dos textos das lajes)
                minha = entrega.a_mais_leve() or next(
                    (t for t in reversed(faltam) if t.futuro is not None and t.futuro.cancel()), None)
                if minha is not None:
                    aqui(minha)
                    faltam.remove(minha)
                else:
                    wait([t.futuro for t in faltam], return_when=FIRST_COMPLETED)
                for t in [x for x in faltam if x.futuro is not None and x.futuro.done()]:
                    faltam.remove(t)
                    try:
                        t.prontas = t.futuro.result()
                    except (BrokenProcessPool, MemoryError):    # o processo caiu ou ficou sem memória: sai aqui
                        aqui(t)
                    else:
                        avisar(t)
        except BaseException:                           # Cancelar ou erro: sem esperar as plantas em curso
            if entrega is not None:
                entrega.parar()
            for t in tarefas:
                if t.futuro is not None:
                    t.futuro.cancel()
            if processos.executor is None:
                pt.encerrar_processos(executor)
            raise


def _desenhos_da_tarefa(edificio, tarefa) -> tuple[list, list]:
    """Os documentos e as vistas que as folhas da tarefa leem: os que já estão nelas e, na Fundação, os do pavimento e
    do edifício (o detalhe das estacas, a tabela geral de cargas)."""
    from estructo.desenho import locacao_estacas as le
    from estructo.modelo.emissao import TIPO_FUNDACAO
    folhas = {x.folha.id for x in tarefa.folhas}
    pavs = {x.pavimento_id for x in tarefa.folhas}
    fundacoes = [p for p in edificio.pavimentos if p.id in pavs and getattr(p, "tipo", "") == TIPO_FUNDACAO]
    livres = {""} | {q.id for p in fundacoes for q in (p, *le.outras_fundacoes(edificio, p))} if fundacoes else set()
    na_folha = {v.documento_id for v in edificio.vistas_folha if v.folha_id in folhas}
    docs = [d for d in edificio.documentos if d.id in na_folha or d.pavimento_id in livres]
    ids = {d.id for d in docs}
    return docs, [v for v in edificio.vistas_folha if v.folha_id in folhas or v.documento_id in ids]


def _montar_folhas(edificio, folhas, planta, corte, criterios) -> list:
    """As `folhas` montadas em ordem no `edificio`, que volta como estava."""
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import comandos as cm
    antes, montadas = edificio.folhas, []
    try:
        for x in folhas:
            edificio.folhas = list(x.folhas)
            r = gf.ResultadoGerar()
            pavimento = next(p for p in edificio.pavimentos if p.id == x.pavimento_id)
            difs = gf._planta_e_corte(edificio, x.folha, pavimento,
                                      gf._planta_das_estacas(planta) if x.locacao else planta, corte, criterios, r)
            montadas.append(_Montada(difs, dict(vars(x.folha)), r.resumo, r.nao_couberam))
    finally:
        for m in reversed(montadas):
            for dif in reversed(m.diferencas):
                cm.reverter(edificio, dif)
        edificio.folhas = antes
    return montadas


def _documento_do_corte(edificio, corte, criterios):
    from estructo.desenho import cortes_edificio as ce
    return ce.documento(edificio, corte, criterios=criterios)


def _aplicar(edificio, dif):
    """Aplica a diferença montada noutro edifício, com o que ela cria nas listas do edifício entrando no fim das de
    agora (o processo não tem os desenhos dos outros pavimentos). Devolve a diferença aplicada."""
    from dataclasses import replace

    from estructo.modelo import comandos as cm
    fim, criados = {}, []
    for e in dif.criados:
        if e.tipo in LISTAS_DO_EDIFICIO:
            k = fim.get(e.tipo, len(cm._lista(edificio, e.tipo, e.pavimento_id)))
            fim[e.tipo] = k + 1
            e = replace(e, indice=k)
        criados.append(e)
    dif = replace(dif, criados=tuple(criados))
    cm.aplicar(edificio, dif)
    return dif


def _estado_da_janela() -> tuple:
    """O que a janela liga em variáveis de módulo e muda a planta, o corte ou a medida deles: a biblioteca de detalhes
    típicos do escritório, a unidade e as casas da apresentação e os critérios que os sólidos leem."""
    from estructo import unidades as un
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.geometria import solidos_pecas
    return dt._ESCRITORIO["caminho"], dict(un._ATIVA), dict(un._CASAS_ATIVAS), solidos_pecas.criterios_do_projeto


# --- no processo de trabalho -------------------------------------------------------------------------------------------
_MEMORIA = None                 # a `folha.memoria()` aberta enquanto o processo viver (GD.22: os sólidos e a marca)


def _iniciar(inicio, args) -> None:
    global _MEMORIA
    from estructo.desenho import folha as fl
    inicio(*args)
    _MEMORIA = fl.memoria()
    _MEMORIA.__enter__()


def _por_estado(estado) -> None:
    """O `_estado_da_janela` do principal neste processo (nele ninguém mais liga essas variáveis)."""
    from estructo import unidades as un
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.geometria import solidos_pecas
    biblioteca, unidades, casas, solidos_pecas.criterios_do_projeto = estado
    if dt._ESCRITORIO["caminho"] != biblioteca:         # a mesma fica: já pode estar lida
        dt.definir_biblioteca_do_escritorio(biblioteca)
    un.definir_apresentacao(unidades, casas)


def _no_processo(estado, edificio_id, desenhos, folhas, documentos, vistas, cortes, criterios) -> list:
    from estructo.desenho import folha as fl
    from estructo.modelo.documentos_sob_demanda import ListaDocumentos
    from estructo.vigas import processamento as vpr
    _por_estado(estado)
    projeto = vpr._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    antes = edificio.documentos, edificio.vistas_folha, edificio.cortes
    lista = ListaDocumentos()
    list.extend(lista, documentos)
    edificio.documentos, edificio.vistas_folha, edificio.cortes = lista, list(vistas), list(cortes)
    fl.esquecer(fl.SO_DESENHOS)
    try:
        with fl.memoria():
            return _montar_folhas(edificio, folhas, *desenhos(projeto, edificio), criterios)
    finally:
        edificio.documentos, edificio.vistas_folha, edificio.cortes = antes
        fl.esquecer(fl.SO_DESENHOS)


def _corte_no_processo(estado, edificio_id, corte, criterios):
    from estructo.desenho import folha as fl
    from estructo.vigas import processamento as vpr
    _por_estado(estado)
    edificio = next(e for e in vpr._PROJETO_DO_PROCESSO.edificios if e.id == edificio_id)
    with fl.memoria():
        return _documento_do_corte(edificio, corte, criterios)
