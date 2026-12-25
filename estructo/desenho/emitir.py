"""P.7l (DOC-19, DOC-23, D-264): Emitir — as folhas escolhidas (fôrmas e armaduras) nos formatos escolhidos, DXF e PDF,
numa pasta; cada folha emitida ganha a revisão (P.7g), a não ser que o usuário peça para emitir sem gerar revisão
(opção desligada por padrão, com aviso). Sem Qt.

- Folha com vistas (armação, detalhes): `saida_folha.exportar_dxf` e `exportar_pdf` (P.7f).
- Folha de fôrmas, locação ou cargas sem vistas: a planta do pavimento da folha em DXF, pelo gravador da P.7l1
  (`gravar_planta(pavimento_id, caminho)`, que a tela fornece, porque os traços saem da vista da planta; devolve o N da
  escala 1:N da vista). O PDF (P.7l2) é a folha com moldura e carimbo e essa planta num bloco na escala da vista
  (`saida_folha.exportar_pdf_planta`), ou reduzida se os critérios permitem e ela não cabe.
- A folha é emitida (revisão nova, P.7g) antes de gravar, para o carimbo e o nome do arquivo já levarem a revisão
  desta emissão: `<código da folha>_<título>_<revisão>.<ext>`. Se nada for gravado, a folha fica como estava.

A emissão trabalha numa cópia da lista de folhas; quem chama grava a lista nova pelo comando da lista de emissão.
"""
from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field

from estructo.modelo import emissao as em

FORMATOS = ("dxf", "pdf")
CONTEUDOS_DE_PLANTA = ("Formas", "Locação", "Cargas")
AVISO_SEM_REVISAO = ("Emitir sem gerar revisão: os arquivos saem com a revisão atual e a lista de emissão não "
                     "registra esta emissão. Use só para reimpressão de folhas que não mudaram.")


@dataclass
class ResultadoEmissao:
    folhas: list                                         # a lista de folhas depois da emissão (cópia)
    arquivos: list = field(default_factory=list)        # caminhos gravados
    avisos: list = field(default_factory=list)
    emitidas: list = field(default_factory=list)        # ids das folhas que ganharam revisão
    pasta: str = ""                                      # P.7p: onde os arquivos foram gravados
    trocas: list = field(default_factory=list)          # EM.16: Diferencas dos desenhos refeitos nos processos
    nao_refeitas: dict = field(default_factory=dict)    # SF.6: id da folha → [desenhos que os processos não refizeram]


def _limpo(texto: str) -> str:
    return re.sub(r"[^\w\-]+", "_", str(texto or ""), flags=re.UNICODE).strip("_") or "folha"


def e_de_planta(edificio, folha) -> bool:
    """Folha de fôrmas, locação ou cargas sem vistas: sai a planta do pavimento (P.7l1). O memorial não é planta."""
    com_vista = any(v.folha_id == folha.id for v in edificio.vistas_folha)
    return folha.conteudo in CONTEUDOS_DE_PLANTA and not com_vista


def nome_do_arquivo(projeto, edificio, folha, formato: str, criterios=None) -> str:
    """`<código>_<título>_<revisão>.<ext>`; a folha nunca emitida (sem revisão) sai como «R--». Com o código na
    nomenclatura do escritório, que já termina na revisão (…-R00), o nome do arquivo é o próprio código (07/12/2026,
    modelo 000-MODELO-NOMENCLATURA DE ARQUIVOS_R00)."""
    import re
    from estructo.desenho import carimbo as cb
    codigo = cb.codigo_do_carimbo(projeto, edificio, folha, criterios)
    if re.search(r"-R\d{2,}$", codigo):
        return f"{_limpo(codigo)}.{formato}"
    revisao = folha.rotulo_revisao if folha.revisao >= 0 else "R--"
    return f"{_limpo(codigo)}_{_limpo(folha.titulo)}_{revisao}.{formato}"


def pasta_da_emissao(pasta, data: str):
    """P.7p: «Emissão aaaa-mm-dd» dentro de `pasta`; a segunda do mesmo dia, «… (2)», e assim por diante."""
    from pathlib import Path
    d, m, a = (data.split("/") + ["", "", ""])[:3]
    base = f"Emissão {a}-{m}-{d}" if a and m and d else "Emissão"
    alvo, n = Path(pasta) / base, 2
    while alvo.exists():
        alvo, n = Path(pasta) / f"{base} ({n})", n + 1
    return alvo


def plantas_de_lajes_rapidas_na_folha(edificio, folha_id: str) -> list[str]:
    """PG.34: os nomes das plantas de lajes da folha que saíram do processamento global sem o arranjo fino dos
    textos (a emissão avisa)."""
    from estructo.aplicacoes import laje_desenho as ld
    from estructo.modelo.documentos_sob_demanda import por_id
    docs = por_id(edificio.documentos)     # EM.15: monta só os documentos pedidos
    nomes = []
    for v in edificio.vistas_folha:
        d = docs.get(v.documento_id) if v.folha_id == folha_id else None       # EM.25: os das outras não se montam
        if d is not None and ld.tem_textos_rapidos(d) and d.nome not in nomes:
            nomes.append(d.nome)
    return nomes


def emitir(projeto, edificio, folha_ids, pasta, data: str, formatos=FORMATOS, sem_revisao: bool = False,
           criterios=None, gravar_planta=None, subpasta: bool = False, processamentos=None,
           aviso=None, processos: int = 1, refazer=None, desenho_no_processo=None,
           entrada: str | None = None, prontos: ProcessosProntos | None = None) -> ResultadoEmissao:
    """Grava os arquivos das folhas `folha_ids` em `pasta` e devolve a lista de folhas com as revisões novas. Com
    `subpasta` (P.7p), o pacote DXF + PDF vai para uma pasta própria da emissão (`pasta_da_emissao`).
    `processamentos` (M.1): os resultados do último processamento global que o memorial usa ({"pilares": …}).
    `aviso(feitos, total, texto)` (04/12/2026, janela de andamento): chamado antes de cada folha.
    `processos` > 1 (EM.14): as folhas com vistas são montadas e gravadas em processos de trabalho, enquanto este
    processo segue com as de planta, o memorial e as perspectivas; o resultado (arquivos, avisos, ordem) é o mesmo.
    `refazer()` (EM.15): refaz as plantas, cortes e notas das folhas (a tela, `refazer_plantas_das_folhas`) antes de
    montá-las; com processos, as folhas que não levam esses desenhos já vão aos processos antes, e o refazer corre aqui
    enquanto eles trabalham.
    `desenho_no_processo(projeto, edificio, folha, vista, doc)` (EM.16): a conta do refazer de um documento (a tela,
    `desenhos_da_folha.refeito`, que se leva em pickle): com processos, cada processo refaz a planta, o corte e as notas
    da folha que grava, e o refazer daqui fica só com o resto (`refazer(excluir)`). As trocas voltam em
    `resultado.trocas`, para quem chama aplicar no modelo (antes, o refazer daqui as aplicava). Enquanto espera, este
    processo grava as últimas folhas da fila que nenhum processo começou; as que refazem desenhos, pelo
    `refazer(excluir, folhas=[id])` da tela.
    `entrada` (EM.19): a marca do modelo (`planta_folha.entrada_do_modelo`); o processo não refaz o desenho que já foi
    refeito do mesmo modelo, e grava a marca no que refaz.
    `prontos` (EM.26): os processos já abertos e aquecidos, no lugar de abrir outros; quem os abriu os fecha."""
    from pathlib import Path
    formatos = [f for f in formatos if f in FORMATOS]
    folhas = copy.deepcopy(edificio.folhas)
    resultado = ResultadoEmissao(folhas)
    if not formatos:
        resultado.avisos.append("Escolha ao menos um formato (DXF ou PDF).")
        return resultado
    if getattr(edificio, "variante_de", ""):              # pedido de 21/11/2026: só o principal emite
        from estructo.modelo.variantes import AVISO_EMISSAO
        resultado.avisos.append(f"{edificio.nome}: {AVISO_EMISSAO}")
        return resultado
    pasta = pasta_da_emissao(pasta, data) if subpasta else Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    resultado.pasta = str(pasta)
    if sem_revisao:
        resultado.avisos.append(AVISO_SEM_REVISAO)
    escolhidas = [f for f in folhas if f.id in folha_ids]
    feitas = 0
    paralelo = _Paralelo(projeto, processos, sum(1 for f in escolhidas if _vai_ao_processo(f, edificio)),
                         desenho_no_processo, entrada, prontos)
    no_processo = (_refeitos_no_processo(edificio, escolhidas)
                   if desenho_no_processo is not None and paralelo.n >= 2 else {})
    excluir = frozenset(i for ids in no_processo.values() for i in ids)
    tabelas_de = _tabelas_das_plantas(edificio) if paralelo.n >= 2 else {}
    por_folha = {}                  # EM.14: k → (arquivos, avisos, emitida) ou o futuro da folha num processo

    def uma(k, f):
        nonlocal feitas
        antes = len(resultado.arquivos), len(resultado.avisos), len(resultado.emitidas)
        futuro = _emitir_folha(projeto, edificio, folhas, k, f, pasta, formatos, sem_revisao, data, criterios,
                               gravar_planta, processamentos, resultado, paralelo, no_processo.get(f.id, ()),
                               lambda f=f, n=feitas: aviso and aviso(n, len(escolhidas),
                                                                     f"Folha {n + 1} de {len(escolhidas)}: {f.titulo}"))
        feitas += 1
        por_folha[k] = (resultado.arquivos[antes[0]:], resultado.avisos[antes[1]:],
                        bool(resultado.emitidas[antes[2]:]), futuro)
        del resultado.arquivos[antes[0]:], resultado.avisos[antes[1]:], resultado.emitidas[antes[2]:]
    try:
        if refazer is not None and paralelo.n >= 2:
            # EM.15 (14/12/2026): as folhas sem planta, corte ou notas (que o refazer troca) vão logo aos processos,
            # e as plantas são refeitas aqui enquanto eles trabalham (OBRA-3: os processos só começavam depois dele)
            # EM.16: primeiro as que refazem os próprios desenhos no processo (as mais demoradas)
            for k, f in enumerate(folhas):
                if f.id in no_processo and not _leva_desenho_da_tela(edificio, f, excluir, tabelas_de):
                    uma(k, f)
            for k, f in enumerate(folhas):
                if (f.id in folha_ids and k not in por_folha and _vai_ao_processo(f, edificio)
                        and not _leva_desenho_da_tela(edificio, f, excluir, tabelas_de)):
                    uma(k, f)
        if refazer is not None:
            if excluir:
                refazer(excluir)
            else:
                refazer()
        for k, f in enumerate(folhas):
            if f.id in folha_ids and k not in por_folha:
                uma(k, f)
        # EM.16: o processo principal, parado à espera, pega as últimas folhas da fila que nenhum processo começou
        feitas_aqui = {}
        from estructo.desenho import folha as fl
        with fl.memoria():                           # EM.31: os sólidos da tabela de consumo uma vez para todas
            while paralelo.n >= 2 and (t := paralelo.pegar(refazer is not None)) is not None:
                feitas_aqui[id(t[0])] = _gravar_aqui(projeto, edificio, refazer, *t[1])
        prontas = 0
        for k in sorted(por_folha):                  # na ordem da lista, como a emissão de uma folha por vez
            arquivos, avisos, emitida, futuro = por_folha[k]
            if futuro is not None:                   # a folha do processo: espera e põe no lugar dela
                futuro, alvo = futuro
                feito = feitas_aqui.get(id(futuro))
                feitos, erros, trocas, travada, falhas = feito if feito is not None else futuro.result()
                resultado.trocas += trocas
                if falhas:
                    resultado.nao_refeitas[alvo.id] = falhas
                if travada:                          # EM.16: só o aviso do conflito, como a folha travada daqui
                    arquivos, avisos = [], []
                prontas += 1
                if aviso is not None:
                    aviso(len(escolhidas), len(escolhidas), f"Gravando as folhas: {prontas} de {paralelo.enviadas}")
                arquivos, avisos = arquivos + feitos, avisos + erros
                emitida = bool(feitos) and alvo != folhas[k]
                if emitida:
                    folhas[k] = alvo
            resultado.arquivos += arquivos
            resultado.avisos += avisos
            if emitida:
                resultado.emitidas.append(folhas[k].id)
    finally:
        paralelo.fechar()
    return resultado


# --- EM.14 (13/12/2026, Eng. Rodrigo «Pode fazer», emitir em paralelo) -----------------------------------------------
# Cada folha com vistas é independente das outras: montada (`saida_folha.dxf_da_folha`) e gravada em DXF e PDF num
# processo de trabalho, que recebe o projeto uma vez. Ficam neste processo: a folha de planta (o gravador da planta é
# da tela), o memorial e a folha das perspectivas (as imagens renderizadas ficam na memória deste processo).
MINIMO_DE_FOLHAS_POR_PROCESSO = 2
_PROJETO_DO_PROCESSO = None
_DESENHO_DO_PROCESSO = None             # EM.16: a conta do refazer dos desenhos da tela (`desenho_no_processo`)
_ESTRUTURA_DO_PROCESSO: dict = {}       # EM.31: os sólidos da obra (`folha.da_estrutura`), os mesmos em todas as plantas
_ENTRADA_DO_PROCESSO = None             # EM.19: a marca do modelo da emissão (`planta_folha.entrada_do_modelo`)


def _vai_ao_processo(folha, edificio) -> bool:
    """EM.15 (14/12/2026): a folha de fôrmas, locação ou cargas com vistas (a planta e o corte como desenhos da folha)
    também vai ao processo; só a de planta sem vistas (o gravador da planta é da tela) fica aqui."""
    return (not em.e_memorial(folha) and folha.conteudo != "Perspectivas"
            and not (folha.conteudo in CONTEUDOS_DE_PLANTA and e_de_planta(edificio, folha)))


def _documentos_da_folha(edificio, folha) -> list:
    ids = {v.documento_id for v in edificio.vistas_folha if v.folha_id == folha.id}
    from estructo.modelo.documentos_sob_demanda import id_do_item, itens_crus
    return [k for k, item in enumerate(itens_crus(edificio.documentos)) if id_do_item(item) in ids]


def _leve(item):
    """EM.16: o documento só para as perguntas de tipo (`e_planta`, `e_corte`, `TIPO_NOTAS`, a tabela da planta),
    sem montar o pendente: o processo principal não monta os documentos das folhas que vão aos processos."""
    from types import SimpleNamespace

    from estructo.modelo.documentos_sob_demanda import Pendente
    if isinstance(item, Pendente) and isinstance(item.dados, dict):
        d = item.dados
        return SimpleNamespace(id=d.get("id"), nome=d.get("nome"), escala=d.get("escala"),
                               tipo=d.get("tipo"), aplicacao=d.get("aplicacao") or {},
                               pavimento_id=d.get("pavimento_id") or "")
    return item


def _leves_da_folha(edificio, folha) -> list:
    from estructo.modelo.documentos_sob_demanda import itens_crus
    crus = itens_crus(edificio.documentos)
    return [_leve(crus[k]) for k in _documentos_da_folha(edificio, folha)]


def _tabelas_das_plantas(edificio) -> dict:
    """{id da planta: id da tabela de consumo dela} (`planta_folha.tabela_da_planta`, sem montar os pendentes)."""
    from estructo.desenho import planta_folha as plf
    from estructo.modelo.documentos_sob_demanda import itens_crus
    saida = {}
    for item in itens_crus(edificio.documentos):
        d = _leve(item)
        if plf.e_tabela(d) and d.aplicacao.get("planta") not in saida:
            saida[d.aplicacao.get("planta")] = d.id
    return saida


def _leva_desenho_da_tela(edificio, folha, excluir=frozenset(), tabelas_de=None) -> bool:
    """A folha tem planta, corte, tabela ou notas desenhados pela tela (`planta_folha`), que o refazer daqui pode
    trocar (fora os de `excluir`, refeitos no processo, e a tabela da planta refeita no processo)."""
    from estructo.desenho import planta_folha as plf
    # EM.28 (23/12/2026): a simbologia é da tela, mas o refazer da emissão não a troca: por causa dela, as folhas de
    # fôrmas (as mais demoradas) entravam na fila por último e a emissão esperava por elas
    docs = [d for d in _leves_da_folha(edificio, folha) if d.tipo != plf.TIPO_SIMBOLOGIA]
    if not any(plf.e_desenho_da_tela(d) for d in docs):
        return False
    tabelas_de = _tabelas_das_plantas(edificio) if tabelas_de is None else tabelas_de
    tabelas = {tabelas_de[d.id] for d in docs if d.id in excluir and plf.e_planta(d) and d.id in tabelas_de}
    return any(plf.e_desenho_da_tela(d) and d.id not in excluir and d.id not in tabelas for d in docs)


def _refeitos_no_processo(edificio, folhas) -> dict:
    """EM.16: {folha.id: [ids dos documentos]}: as notas, plantas e cortes (com pavimento) de cada folha que vai ao
    processo, que ele mesmo refaz. Uma planta cuja tabela de consumo está noutra folha fica para o refazer daqui (a
    troca muda as duas folhas). O mesmo desenho nunca está em duas folhas (`comandos.criar` recusa)."""
    from estructo.desenho import planta_folha as plf
    folha_da_vista = {v.documento_id: v.folha_id for v in edificio.vistas_folha}
    tabelas_de = _tabelas_das_plantas(edificio)
    saida = {}
    for f in folhas:
        if not _vai_ao_processo(f, edificio):
            continue
        ids = []
        for d in _leves_da_folha(edificio, f):
            if d.tipo == plf.TIPO_NOTAS or d.tipo in plf.TIPOS_DO_EDIFICIO:        # SF.3: e os cortes do edifício
                ids.append(d.id)
            elif (plf.e_planta(d) or plf.e_corte(d)) and d.pavimento_id:
                t = tabelas_de.get(d.id) if plf.e_planta(d) else None
                if t is None or folha_da_vista.get(t) == f.id:
                    ids.append(d.id)
        if ids:
            saida[f.id] = ids
    return saida


def _itens_da_folha(edificio, folha) -> list:
    """EM.20 (14/12/2026): os documentos da folha como estão agora (os pendentes sem montar), mais a origem das
    chamadas de detalhe: vão com a folha ao processo, que recebe a obra sem os documentos (o processo tinha a obra
    inteira, ~1,2 GB na OBRA-7, e a meta de 3 GB só deixava 2 processos)."""
    from estructo.modelo.documentos_sob_demanda import id_do_item, itens_crus
    crus = itens_crus(edificio.documentos)
    ks = _documentos_da_folha(edificio, folha)
    origens = {str((getattr(_leve(crus[k]), "aplicacao", None) or {}).get("origem", "")) for k in ks} - {""}
    if origens:
        ja = set(ks)
        ks = ks + [k for k, item in enumerate(crus) if k not in ja and id_do_item(item) in origens]
    return [crus[k] for k in ks]


def _sem_documentos(projeto):
    """EM.20: cópia rasa do projeto com os edifícios sem documentos (o que vai em pickle aos processos)."""
    import copy as _copy

    from estructo.modelo.documentos_sob_demanda import ListaDocumentos
    leve = _copy.copy(projeto)
    leve.edificios = []
    for e in projeto.edificios:
        x = _copy.copy(e)
        x.documentos = ListaDocumentos()
        leve.edificios.append(x)
    return leve


class ProcessosProntos:
    """EM.26 (23/12/2026): os processos da emissão abertos e aquecidos (`_aquecer`) enquanto a janela «Emitir» está na
    tela. No notebook, a 1ª folha de cada processo levava ~5 s e as outras ~1,5 s: módulos, template, carimbo e fontes
    lidos do zero em cada um. Abrem numa linha à parte (cada `spawn` prende quem o pede por ~0,2 s). Servem a uma
    emissão; quem os abriu chama `fechar`, com ou sem ela."""

    _adianta = None                         # EM.32: a linha do `adiantar`; `_adiantadas`, os futuros que ela enviou

    def __init__(self, n: int, com_legenda: bool = False) -> None:
        import tempfile
        import threading
        self.n, self._executor, self._parar = int(n), None, threading.Event()
        self._com_legenda = com_legenda
        self._adiantadas = []
        # criada aqui e apagada no `fechar`: o processo encerrado no meio do aquecimento não apagaria a dele
        self._pasta = tempfile.mkdtemp(prefix="estructo-aquecer-")
        self._linha = threading.Thread(target=self._abrir, name="processos-da-emissao", daemon=True)
        self._linha.start()

    def _abrir(self) -> None:
        from concurrent.futures import ProcessPoolExecutor

        from estructo import processos_trabalho as pt
        pt.limitar_fios_de_algebra()
        try:
            executor = self._executor = ProcessPoolExecutor(self.n, initializer=_iniciar_aquecido,
                                                            initargs=(self._pasta,))
            for _ in range(self.n):                 # um pedido por processo: cada um abre o seu
                if self._parar.is_set():
                    break
                executor.submit(int)
        except (OSError, RuntimeError):             # sem memória ou programa fechando: ficam os que abriram
            pass
        if self._com_legenda and not self._parar.is_set():
            # EM.28: a legenda dos detalhes típicos (~0,5 s de leitura) também fica pronta antes do clique
            from estructo.desenho import detalhes_tipicos as dt
            dt.legenda_do_escritorio()

    def adiantar(self, projeto, edificio, desenho, conta_da_entrada) -> None:
        """EM.32 (24/12/2026, 1ª emissão depois de atualizar o programa): com a janela «Emitir» na tela, os processos já
        refazem as plantas, cortes e notas cuja marca não é a do modelo de agora (OBRA-7: ~35 s de processador) e deixam
        as trocas na pasta deles; a emissão usa as de mesma entrada (`_chave_das_trocas`) e refaz só o que faltar.
        `desenho`: o `desenho_no_processo` da emissão; `conta_da_entrada(projeto, edificio)`: a marca do modelo, contada
        no processo (`planta_folha.entrada_do_modelo` prende a tela por ~0,4 s na OBRA-7). Quem chama não mexe no
        projeto até `parar_de_adiantar`."""
        import threading
        self._adianta = threading.Thread(target=self._adiantar, args=(projeto, edificio, desenho, conta_da_entrada),
                                         name="desenhos-da-emissao", daemon=True)
        self._adianta.start()

    def _adiantar(self, projeto, edificio, desenho, conta_da_entrada) -> None:
        import os
        import pickle
        self._linha.join()
        if self._executor is None or self._parar.is_set():
            return
        folhas = [f for f in edificio.folhas if _vai_ao_processo(f, edificio)]
        no_processo = _refeitos_no_processo(edificio, folhas)
        if not no_processo:
            return
        arquivo = os.path.join(self._pasta, "obra.pickle")
        try:
            with open(arquivo, "wb") as saida:
                pickle.dump(_sem_documentos(projeto), saida, protocol=pickle.HIGHEST_PROTOCOL)
            carga = (arquivo, desenho, conta_da_entrada, _estado_da_janela(projeto))
            for f in folhas:
                if self._parar.is_set():
                    return
                if f.id in no_processo:
                    self._adiantadas.append(self._executor.submit(
                        _adiantar_no_processo, carga, edificio.id, f, _itens_da_folha(edificio, f),
                        tuple(no_processo[f.id]), [v for v in edificio.vistas_folha if v.folha_id == f.id]))
        except (OSError, RuntimeError):     # processo caído, disco cheio: a emissão refaz tudo, como sem adiantar
            pass

    def parar_de_adiantar(self) -> None:
        """O que não começou fica para a emissão. O executor já pôs algumas tarefas na fila dos processos e elas não se
        cancelam: cada uma olha o arquivo `PARAR` antes de começar."""
        import contextlib
        import os
        if self._adianta is None:
            return
        self._parar.set()
        with contextlib.suppress(OSError):
            open(os.path.join(self._pasta, PARAR), "w").close()
        self._adianta.join()
        for futuro in self._adiantadas:
            futuro.cancel()

    def executor(self):
        """O executor aberto, ou None se um processo caiu ou não abriu."""
        self._linha.join()
        self.parar_de_adiantar()
        e = self._executor
        if e is None or getattr(e, "_broken", False) or getattr(e, "_shutdown_thread", False):
            return None
        # o `_broken` só aparece quando a linha de controle do executor vê o processo morto: olha os processos também
        return e if all(p.is_alive() for p in list((getattr(e, "_processes", None) or {}).values())) else None

    def fechar(self) -> None:
        import shutil

        from estructo import processos_trabalho as pt
        self._parar.set()
        self._linha.join()
        self.parar_de_adiantar()
        if self._executor is not None:
            processos = list((getattr(self._executor, "_processes", None) or {}).values())
            pt.encerrar_processos(self._executor)
            for p in processos:
                p.join(2)                           # o arquivo aberto por ele prenderia a pasta no Windows
            self._executor = None
        shutil.rmtree(self._pasta, ignore_errors=True)


def processos_prontos(edificio, processos: int) -> ProcessosProntos | None:
    """Os `ProcessosProntos` para emitir as folhas do edifício, ou None quando a emissão não abriria nenhum."""
    n = min(int(processos or 1), sum(1 for f in edificio.folhas if _vai_ao_processo(f, edificio))
            // MINIMO_DE_FOLHAS_POR_PROCESSO)
    return ProcessosProntos(n, _tem_tipico(edificio)) if n >= 2 else None


def _tem_tipico(edificio) -> bool:
    from estructo.modelo.documentos_sob_demanda import campo_do_item, itens_crus
    return any(campo_do_item(x, "tipo") == "detalhe_tipico" for x in itens_crus(edificio.documentos))


class _Paralelo:
    def __init__(self, projeto, processos: int, folhas: int, desenho=None, entrada=None, prontos=None) -> None:
        self.n = min(int(processos or 1), int(folhas // MINIMO_DE_FOLHAS_POR_PROCESSO))
        self.projeto, self.executor, self.enviadas, self.desenho = projeto, None, 0, desenho
        self.entrada, self.prontos, self.carga = entrada, prontos, None
        if self.n < 2 and prontos is not None:
            prontos.fechar()        # poucas folhas escolhidas: os processos abertos não serão usados
        self.tarefas = []           # EM.16: (futuro, argumentos) na ordem de envio, para o principal pegar as últimas

    def enviar(self, *args):
        if self.n < 2:
            return None
        if self.executor is None:
            from concurrent.futures import ProcessPoolExecutor

            from estructo import processos_trabalho as pt
            pt.limitar_fios_de_algebra()
            # EM.15 (14/12/2026): o projeto vai em pickle num arquivo temporário, feito uma vez (antes, um pickle por
            # processo, na linha principal) e lido por cada processo, que não segura os bytes depois de ler
            import os
            import pickle
            import tempfile
            fd, self.arquivo = tempfile.mkstemp(prefix="estructo-emissao-", suffix=".pickle")
            with os.fdopen(fd, "wb") as saida:
                pickle.dump(_sem_documentos(self.projeto), saida, protocol=pickle.HIGHEST_PROTOCOL)
            carga = (self.arquivo, self.desenho, self.entrada, _estado_da_janela(self.projeto))
            self.executor = self.prontos.executor() if self.prontos is not None else None
            if self.executor is not None:
                self.carga = carga                  # EM.26: já abertos: cada um lê o projeto na 1ª folha dele
            else:
                self.executor = ProcessPoolExecutor(self.n, initializer=_iniciar_processo, initargs=carga)
        self.enviadas += 1
        futuro = (self.executor.submit(_gravar_no_processo, *args) if self.carga is None
                  else self.executor.submit(_gravar_no_aquecido, self.carga, *args))
        self.tarefas.append((futuro, args))
        return futuro

    def pegar(self, com_refazer: bool):
        """EM.16: a última folha enviada que nenhum processo começou (cancelada na fila), para o processo principal
        gravar enquanto espera; `com_refazer` False deixa as que refazem desenhos no processo. None: nenhuma."""
        for futuro, args in reversed(self.tarefas):
            if (com_refazer or not args[6]) and not futuro.done() and futuro.cancel():
                return futuro, args
        return None

    def fechar(self) -> None:
        if self.executor is not None:
            self.executor.shutdown(wait=True, cancel_futures=True)
        if getattr(self, "arquivo", None):
            import os
            try:
                os.remove(self.arquivo)
            except OSError:
                pass
            self.arquivo = None


def _estado_da_janela(projeto) -> tuple:
    """EM.27: (o que a janela liga em variáveis de módulo, a legenda dos detalhes típicos ou None se a obra não tem
    nenhum), para os processos."""
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho import formas_em_processos as fp
    tem = any(_tem_tipico(e) for e in projeto.edificios)
    return fp._estado_da_janela(), dt.legenda_do_escritorio() if tem else None


def _iniciar_processo(arquivo, desenho=None, entrada=None, estado=None) -> None:
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()
    _ler_a_obra(arquivo, desenho, entrada, estado)


PARAR = "parar"                         # EM.32: o arquivo que manda parar de adiantar
_PASTA_DO_PROCESSO = None               # EM.32: onde os processos aquecidos deixam as trocas adiantadas
ESPERA_DA_ADIANTADA_S = 30.0


def _iniciar_aquecido(pasta) -> None:
    global _PASTA_DO_PROCESSO
    _PASTA_DO_PROCESSO = pasta
    from estructo.processos_trabalho import preparar_processo_de_trabalho
    preparar_processo_de_trabalho()
    import contextlib
    with contextlib.suppress(Exception):    # aquecer só adianta: sem ele, a 1ª folha lê o que faltar
        _aquecer(pasta)


def _aquecer(pasta) -> None:
    """Confere e grava, na `pasta` temporária, uma folha de mentira com uma barra e o carimbo: carrega o que toda folha
    usa (módulos, template, fontes)."""
    import os
    from pathlib import Path

    from estructo.desenho import documento as dd
    from estructo.desenho import folha as fl
    from estructo.desenho.ferro_desenho import Ferro
    from estructo.modelo import Edificio, Projeto
    from estructo.modelo import comandos as cm
    edificio = Edificio("E")
    projeto = Projeto(edificios=[edificio])
    folha = em.Folha("Aquecer", "Armação de vigas", "A1")
    edificio.folhas.append(folha)
    doc = dd.DocumentoDesenho(nome="V1", escala=50, objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 0.0), (2.0, 0.0)]))])
    cm.aplicar(edificio, fl.documento_no_projeto(edificio, doc))
    cm.aplicar(edificio, fl.inserir_vista(edificio, folha.id, doc.id, criterios=projeto.criterios_pranchas))
    _conferir(edificio, folha, projeto.criterios_pranchas)
    _gravar_folha(projeto, edificio, folha, [(f, Path(pasta) / f"{os.getpid()}.{f}") for f in FORMATOS],
                  projeto.criterios_pranchas, folha.titulo)


_OBRA_LIDA = None                       # EM.26: o arquivo da obra que este processo aquecido já leu


def _gravar_no_aquecido(carga, *args):
    global _OBRA_LIDA
    if _OBRA_LIDA != carga[0]:
        _ler_a_obra(*carga)
        _OBRA_LIDA = carga[0]
    return _gravar_no_processo(*args)


def _ler_a_obra(arquivo, desenho, entrada, estado=None) -> None:
    global _PROJETO_DO_PROCESSO, _DESENHO_DO_PROCESSO, _ENTRADA_DO_PROCESSO
    _DESENHO_DO_PROCESSO, _ENTRADA_DO_PROCESSO = desenho, entrada
    _ESTRUTURA_DO_PROCESSO.clear()
    if estado is not None:
        # EM.27: a biblioteca de detalhes típicos e as unidades que a janela liga. Sem elas o detalhe típico gravado num
        # processo saía sem o tipo de linha e a camada da legenda (e certo quando era o principal que gravava a folha)
        from estructo.desenho import detalhes_tipicos as dt
        from estructo.desenho.formas_em_processos import _por_estado
        da_janela, legenda = estado
        _por_estado(da_janela)
        if legenda is not None:
            dt.receber_legenda(legenda)
    import pickle
    with open(arquivo, "rb") as lido:
        _PROJETO_DO_PROCESSO = pickle.load(lido)
    # EM.30: a obra e os módulos ficam no processo até o fim; o coletor de lixo não os percorre a cada folha
    import gc
    gc.freeze()


def _chave_das_trocas(edificio, folha, documentos, ids, vistas, entrada) -> str | None:
    """EM.32: o resumo de tudo o que o `_refazer_aqui` desta folha lê: a marca do modelo com a vista e a folha de cada
    desenho (`planta_folha.chave_de_entrada`), os documentos da folha como estão e a conta do refazer."""
    import hashlib
    import json
    import pickle

    from estructo.desenho import planta_folha as plf
    leves = {d.id: d for d in map(_leve, documentos)}
    chaves = [(v.id, v.documento_id, plf.chave_de_entrada(entrada, leves[v.documento_id], v, folha))
              for v in vistas if v.documento_id in set(ids) and v.documento_id in leves]
    if not chaves or any(c[2] is None for c in chaves):
        return None
    h = hashlib.sha1(repr((edificio.id, folha.id, chaves)).encode("utf-8"))
    h.update(pickle.dumps(_DESENHO_DO_PROCESSO))
    for d in leves.values():
        h.update(json.dumps([d.id, d.nome, d.escala, d.tipo, d.pavimento_id, d.aplicacao], sort_keys=True,
                            default=repr).encode("utf-8"))
    return h.hexdigest()


def _em_dia(edificio, folha, documentos, ids, vistas, entrada) -> bool:
    from estructo.desenho import planta_folha as plf
    leves = {d.id: d for d in map(_leve, documentos)}
    return all(plf.refeito_com_a_marca(leves[v.documento_id], plf.chave_de_entrada(entrada, leves[v.documento_id], v, folha))
               for v in vistas if v.documento_id in set(ids) and v.documento_id in leves)


def _adiantar_no_processo(carga, edificio_id, folha, documentos, ids, vistas) -> None:
    """EM.32: refaz os desenhos da folha e deixa (trocas, falhas) na pasta dos processos, pela chave da entrada."""
    global _OBRA_LIDA, _ENTRADA_DO_PROCESSO
    import contextlib
    import os
    import pickle
    if os.path.exists(os.path.join(_PASTA_DO_PROCESSO, PARAR)):
        return
    if _OBRA_LIDA != carga[0]:
        _ler_a_obra(*carga)
        _OBRA_LIDA = carga[0]
    edificio = _obra_da_folha(edificio_id, folha, documentos, vistas)
    if callable(_ENTRADA_DO_PROCESSO):
        _ENTRADA_DO_PROCESSO = _ENTRADA_DO_PROCESSO(_PROJETO_DO_PROCESSO, edificio)
    chave = _chave_das_trocas(edificio, folha, documentos, ids, vistas, _ENTRADA_DO_PROCESSO)
    if chave is None or _em_dia(edificio, folha, documentos, ids, vistas, _ENTRADA_DO_PROCESSO):
        return
    destino = os.path.join(_PASTA_DO_PROCESSO, chave)
    open(destino + ".fazendo", "w").close()
    try:
        falhas = []
        trocas = _refazer_na_obra(edificio, folha, ids, falhas)
        with open(destino + ".parte", "wb") as saida:
            pickle.dump((trocas, falhas), saida, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(destino + ".parte", destino + ".trocas")
    finally:
        with contextlib.suppress(OSError):          # preso por outro programa (Windows): quem espera vê o `.trocas`
            os.remove(destino + ".fazendo")


def _trocas_adiantadas(edificio, folha, documentos, ids, vistas) -> tuple | None:
    """EM.32: (trocas, falhas) desta folha com a mesma entrada, deixadas com a janela «Emitir» aberta, ou None. A que
    outro processo ainda faz é esperada (ele começou antes: acaba antes do que refazer aqui)."""
    import os
    import pickle
    import time
    if _PASTA_DO_PROCESSO is None or not os.path.exists(os.path.join(_PASTA_DO_PROCESSO, PARAR)):
        return None
    chave = _chave_das_trocas(edificio, folha, documentos, ids, vistas, _ENTRADA_DO_PROCESSO)
    if chave is None:
        return None
    destino = os.path.join(_PASTA_DO_PROCESSO, chave)
    fim = time.monotonic() + ESPERA_DA_ADIANTADA_S
    while os.path.exists(destino + ".fazendo") and not os.path.exists(destino + ".trocas") and time.monotonic() < fim:
        time.sleep(0.02)
    try:
        with open(destino + ".trocas", "rb") as lido:
            return pickle.load(lido)
    except (OSError, EOFError, pickle.UnpicklingError):
        return None


def _refazer_na_obra(edificio, folha, ids, falhas) -> list:
    # EM.31 (24/12/2026): na 1ª emissão depois de atualizar o programa todas as plantas são refeitas, e cada uma montava
    # os sólidos do edifício inteiro para a tabela de consumo (OBRA-7: ~0,8 s por planta)
    from estructo.desenho import folha as fl
    with fl.memoria(estrutura=_ESTRUTURA_DO_PROCESSO):
        return _refazer_aqui(_PROJETO_DO_PROCESSO, edificio, folha, ids, _ENTRADA_DO_PROCESSO, falhas)


def _obra_da_folha(edificio_id, folha, documentos, vistas):
    """O edifício deste processo com os documentos e as vistas da `folha`, como estavam no envio."""
    edificio = next(e for e in _PROJETO_DO_PROCESSO.edificios if e.id == edificio_id)
    # EM.20: os documentos são só os da folha, como estavam no envio (os de antes saem com a tarefa anterior)
    from estructo.modelo.documentos_sob_demanda import ListaDocumentos
    lista = ListaDocumentos()
    list.extend(lista, documentos)
    edificio.documentos = lista
    # SF.5: e as vistas dela: o refazer da tela pode ter mudado o lugar de uma depois de o projeto ir aos processos
    edificio.vistas_folha = [v for v in edificio.vistas_folha if v.folha_id != folha.id] + list(vistas)
    return edificio


def _gravar_no_processo(edificio_id, alvo, caminhos, criterios, titulo, documentos=(), refazer_ids=(),
                        vistas=()):
    edificio = _obra_da_folha(edificio_id, alvo, documentos, vistas)
    # EM.16: refaz os desenhos da tela da folha e confere a folha depois
    falhas = []
    trocas = []
    if refazer_ids:
        prontas = _trocas_adiantadas(edificio, alvo, documentos, refazer_ids, vistas)
        if prontas is None:
            trocas = _refazer_na_obra(edificio, alvo, refazer_ids, falhas)
        else:
            from estructo.modelo import comandos as cm
            trocas, falhas = prontas
            for dif in trocas:
                cm.aplicar(edificio, dif)
    travada, antes = _conferir(edificio, alvo, criterios)
    if travada:
        return [], [travada], trocas, True, falhas
    arquivos, avisos = _gravar_folha(_PROJETO_DO_PROCESSO, edificio, alvo, caminhos, criterios, titulo)
    return arquivos, antes + avisos, trocas, False, falhas


def _gravar_aqui(projeto, edificio, refazer, _edificio_id, alvo, caminhos, criterios, titulo, _desenhos=(),
                 refazer_ids=(), _vistas=()):
    """EM.16: a folha que um processo gravaria, gravada no principal: os desenhos dela refeitos pelo refazer da tela
    (que os põe no modelo), os conflitos conferidos depois e a folha gravada; mesmo resultado do processo."""
    if refazer_ids:
        refazer(frozenset(), folhas=[alvo.id])
    travada, antes = _conferir(edificio, alvo, criterios)
    if travada:
        return [], [travada], [], True, []
    arquivos, avisos = _gravar_folha(projeto, edificio, alvo, caminhos, criterios, titulo)
    return arquivos, antes + avisos, [], False, []


def _aviso_de_conflito(titulo, conflitos) -> str:
    return f"{titulo}: emissão travada até resolver: " + " ".join(conflitos)


def _conferir(edificio, folha, criterios):
    """Antes de gravar a folha com vistas: (o aviso do conflito que trava a emissão, ou None; os avisos que não
    travam: armadura do TQS com a fôrma alterada, textos das lajes sem otimizar)."""
    from estructo.desenho import folha as fl
    conflitos = fl.conflitos_da_folha(edificio, folha, criterios)
    if conflitos:                                    # pedido de 25/11/2026: conflito trava a emissão
        return _aviso_de_conflito(folha.titulo, conflitos), []
    avisos = []
    from estructo.tqs.forma_importada import detalhes_alterados_nas_folhas
    alterados = detalhes_alterados_nas_folhas(edificio, [folha.id])
    if alterados:                                    # T.9 (R15): a tela confirma antes; aqui fica o aviso
        avisos.append(f"{folha.titulo}: armadura importada do TQS com a fôrma alterada depois da "
                      "importação: " + ", ".join(d.nome for d in alterados) + ".")
    rapidas = plantas_de_lajes_rapidas_na_folha(edificio, folha.id)
    if rapidas:                                      # PG.34: avisa, não trava
        avisos.append(f"{folha.titulo}: textos das lajes sem otimizar ({', '.join(rapidas)}); a tela "
                      "otimiza antes de emitir (ou otimizar_textos_lajes).")
    return None, avisos


def _refazer_aqui(projeto, edificio, folha, ids, entrada=None, falhas=None) -> list:
    """EM.16: o refazer da tela (`refazer_plantas_das_folhas`) para os desenhos `ids` da folha, neste processo: cada
    desenho refeito que mudou troca o guardado aqui (a folha sai com ele) e a troca volta a quem emitiu. EM.19: o
    desenho já refeito do modelo de marca `entrada` fica; o refeito ganha a marca (igual ao guardado, só a marca).
    `falhas` (SF.6): a lista que recebe os desenhos que não deu para refazer, com o motivo."""
    from estructo.desenho import planta_folha as plf
    from estructo.modelo import comandos as cm
    from estructo.modelo.documentos_sob_demanda import por_id
    docs = por_id(edificio.documentos)
    trocas = []
    for v in [x for x in edificio.vistas_folha if x.folha_id == folha.id and x.documento_id in set(ids)]:
        doc = docs.get(v.documento_id)
        if doc is None:
            continue
        chave = plf.chave_de_entrada(entrada, doc, v, folha)
        if plf.refeito_com_a_marca(doc, chave):
            continue
        try:
            dxf = _DESENHO_DO_PROCESSO(projeto, edificio, folha, v, doc)
        except (ValueError, KeyError) as erro:      # como na tela: o desenho guardado fica
            if falhas is not None:
                falhas.append(f"{doc.nome}: {erro}")
            continue
        if dxf is None:
            continue
        contada = []
        if not plf.mesmo_desenho(doc, dxf, contada=contada):
            dif = plf.trocar_dxf(edificio, doc.id, dxf, entrada=chave, assinatura=contada[0] if contada else None)
        elif chave is not None:
            dif = plf.marcar_entrada(edificio, doc.id, chave)
        else:
            continue
        cm.aplicar(edificio, dif)
        trocas.append(dif)
    return trocas


def _gravar_folha(projeto, edificio, alvo, caminhos, criterios, titulo):
    """A folha com vistas montada uma vez (EM.7) e gravada em cada formato; devolve (arquivos, avisos)."""
    from estructo.desenho import saida_folha as sf
    arquivos, avisos, montada = [], [], None
    for formato, caminho in caminhos:
        try:
            if montada is None:
                montada = sf.dxf_da_folha(projeto, edificio, alvo, criterios)
            if formato == "dxf":
                sf.exportar_dxf(projeto, edificio, alvo, caminho, criterios, montada=montada)
            else:
                sf.exportar_pdf(projeto, edificio, alvo, caminho, criterios, montada=montada)
        except (OSError, ValueError) as erro:
            avisos.append(f"{titulo} ({formato.upper()}): {erro}")
            continue
        arquivos.append(str(caminho))
    return arquivos, avisos


def _emitir_folha(projeto, edificio, folhas, k, f, pasta, formatos, sem_revisao, data, criterios, gravar_planta,
                  processamentos, resultado, paralelo, refazer_ids, avisar):
    """Uma folha da emissão, como antes; a folha com vistas enviada a um processo devolve (futuro, alvo)."""
    avisar()
    alvo = copy.deepcopy(f)
    if not sem_revisao and alvo.status != em.EMITIDA:
        em.emitir(alvo, data)
    if em.e_memorial(alvo):
        gravou = _emitir_memorial(projeto, edificio, alvo, pasta, formatos, criterios, resultado, processamentos)
        if gravou and alvo != f:
            folhas[k] = alvo
            resultado.emitidas.append(f.id)
        return None
    planta = e_de_planta(edificio, alvo)
    if not planta and not any(v.folha_id == f.id for v in edificio.vistas_folha):
        resultado.avisos.append(f"{f.titulo}: folha vazia; puxe os detalhes antes de emitir.")
        return None
    # EM.16: a folha que vai a um processo é conferida lá (conflitos e avisos), depois de refeitos os desenhos dela
    # (a planta nova pode crescer e passar a sobrepor), e este processo não monta os documentos dela
    if not planta and not (paralelo.n >= 2 and formatos and _vai_ao_processo(alvo, edificio)):
        travada, antes = _conferir(edificio, f, criterios)
        if travada:                                  # pedido de 25/11/2026: conflito trava a emissão
            resultado.avisos.append(travada)
            return None
        resultado.avisos += antes
    gravou = False
    if planta:
        gravou = _emitir_planta(projeto, edificio, alvo, pasta, formatos, criterios, gravar_planta, resultado)
        formatos_folha = []
    else:
        formatos_folha = formatos
    caminhos = [(formato, pasta / nome_do_arquivo(projeto, edificio, alvo, formato, criterios))
                for formato in formatos_folha]
    if caminhos and _vai_ao_processo(alvo, edificio):
        futuro = paralelo.enviar(edificio.id, alvo, caminhos, criterios, f.titulo,
                                 _itens_da_folha(edificio, alvo), tuple(refazer_ids),
                                 [v for v in edificio.vistas_folha if v.folha_id == alvo.id])
        if futuro is not None:
            return futuro, alvo
    arquivos, avisos = _gravar_folha(projeto, edificio, alvo, caminhos, criterios, f.titulo)
    resultado.arquivos += arquivos
    resultado.avisos += avisos
    gravou = gravou or bool(arquivos)
    if gravou and alvo != f:                         # emitida: a revisão nova entra na lista
        folhas[k] = alvo
        resultado.emitidas.append(f.id)
    return None


def regravar_na_pasta(projeto, edificio, folha_ids, pasta, criterios=None) -> list[str]:
    """G14V.10 (08/12/2026): grava de novo, por cima, os arquivos (DXF e PDF) das folhas `folha_ids` que já estão em
    `pasta` com o nome da emissão (mesma revisão, sem revisão nova). Serve para a folha das perspectivas levar o QR do
    viewer recém-publicado para dentro do próprio viewer. Folhas de planta e memoriais ficam de fora. Devolve os
    caminhos regravados."""
    from pathlib import Path

    from estructo.desenho import saida_folha as sf
    feitos = []
    for f in edificio.folhas:
        if f.id not in folha_ids or em.e_memorial(f) or e_de_planta(edificio, f):
            continue
        for formato in FORMATOS:
            caminho = Path(pasta) / nome_do_arquivo(projeto, edificio, f, formato, criterios)
            if not caminho.is_file():
                continue
            if formato == "dxf":
                sf.exportar_dxf(projeto, edificio, f, caminho, criterios)
            else:
                sf.exportar_pdf(projeto, edificio, f, caminho, criterios)
            feitos.append(str(caminho))
    return feitos


def _emitir_planta(projeto, edificio, folha, pasta, formatos, criterios, gravar_planta, resultado) -> bool:
    """A folha de planta: o DXF da planta (P.7l1) e o PDF da folha com a planta (P.7l2). Sem DXF pedido, a planta vai
    para um arquivo temporário só para montar o PDF."""
    import tempfile
    from pathlib import Path

    import ezdxf

    from estructo import planta as pl
    from estructo.desenho import saida_folha as sf
    if gravar_planta is None or not folha.pavimento_id:
        resultado.avisos.append(f"{folha.titulo}: folha de planta sem pavimento; nada gravado.")
        return False
    gravou = False
    with tempfile.TemporaryDirectory() as tmp:
        if "dxf" in formatos:
            dxf = pasta / nome_do_arquivo(projeto, edificio, folha, "dxf", criterios)
        else:
            dxf = Path(tmp) / "planta.dxf"
        try:
            escala = gravar_planta(folha.pavimento_id, str(dxf)) or pl.ESCALA_VISTA_PADRAO
        except (OSError, ValueError) as erro:
            resultado.avisos.append(f"{folha.titulo} (DXF): {erro}")
            return False
        if "dxf" in formatos:
            resultado.arquivos.append(str(dxf))
            gravou = True
        if "pdf" in formatos:
            pdf = pasta / nome_do_arquivo(projeto, edificio, folha, "pdf", criterios)
            try:
                n = sf.exportar_pdf_planta(projeto, edificio, folha, ezdxf.readfile(str(dxf)), escala, pdf, criterios)
            except (OSError, ValueError, ezdxf.DXFError) as erro:
                resultado.avisos.append(f"{folha.titulo} (PDF): {erro}")
            else:
                resultado.arquivos.append(str(pdf))
                gravou = True
                if n != escala:
                    resultado.avisos.append(f"{folha.titulo}: a planta não cabe na folha em 1:{escala:g}; o PDF saiu "
                                            f"em 1:{n}.")
        if "dxf" in formatos:
            # 20/12/2026 (Eng. Rodrigo): o DXF entregue nas layers do modelo do escritório; depois do PDF, que lê as
            # layers internas para as cores e penas
            try:
                _dxf_nas_layers_do_escritorio(edificio, dxf)
            except (OSError, ValueError, ezdxf.DXFError) as erro:
                resultado.avisos.append(f"{folha.titulo} (DXF): layers do escritório não aplicadas ({erro})")
    return gravou


def _dxf_nas_layers_do_escritorio(edificio, caminho) -> None:
    """O arquivo `caminho` nas layers do modelo do escritório (o PDF da folha move a tabela no documento que lê, por
    isso o arquivo é lido de novo)."""
    from estructo.desenho import config_dwg as cd
    from estructo.desenho import esquema_plotagem as ep
    from estructo.desenho import layers_escritorio as le
    try:
        config = cd.do_edificio(edificio.config_dwg, ep.do_edificio(edificio.esquema_plotagem))
    except (ep.EsquemaInvalido, cd.ConfigDwgInvalida, AttributeError):
        config = cd.padrao()
    le.aplicar_no_arquivo(caminho, config)


def opcoes_do_memorial(projeto, edificio) -> dict:
    """Os critérios de emissão do memorial (P.9e) efetivos no edifício."""
    from estructo import criterios as cr

    def v(chave):
        return cr.valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id).valor
    return {"nivel": v("memorial_nivel"), "agrupamento": v("memorial_agrupamento"),
            "secoes": list(v("memorial_secoes")), "formato": v("memorial_formato")}


def _emitir_memorial(projeto, edificio, folha, pasta, formatos, criterios, resultado, processamentos=None) -> bool:
    """P.9f: o memorial do edifício (ou do pavimento do item) em PDF, com a revisão desta emissão no rodapé e na capa.
    O memorial não tem DXF: pedido só em DXF, fica avisado."""
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import memorial_pdf as mp
    if "pdf" not in formatos:
        resultado.avisos.append(f"{folha.titulo}: o memorial sai só em PDF; marque o PDF para emiti-lo.")
        return False
    memorias, avisos = mm.memorias_do_edificio(edificio, folha.pavimento_id or "", processamentos, projeto)
    if not memorias:
        resultado.avisos.append(f"{folha.titulo}: nenhum elemento detalhado para o memorial.")
        return False
    o = opcoes_do_memorial(projeto, edificio)
    caminho = pasta / nome_do_arquivo(projeto, edificio, folha, "pdf", criterios)
    try:
        mp.gerar_pdf(projeto, edificio, folha, memorias, caminho, o["nivel"], o["agrupamento"], o["secoes"], avisos,
                     (processamentos or {}).get("estabilidade"), corte=_corte(processamentos))
    except (OSError, ValueError) as erro:
        resultado.avisos.append(f"{folha.titulo} (PDF): {erro}")
        return False
    resultado.avisos += avisos
    resultado.arquivos.append(str(caminho))
    return True


def memorial_da_selecao(projeto, edificio, documento_ids, caminho, data: str = "", processamentos=None,
                        nivel: str | None = None) -> list:
    """P.9d: o memorial DETALHADO só dos elementos escolhidos (árvore, planta ou lista), fora da lista de emissão: não
    gera revisão nem muda o edifício. Agrupamento e seções pelos critérios do memorial (P.9e). Devolve os avisos;
    sem elemento com memória, nada é gravado. M.1: o detalhe de pilar usa a memória passo a passo do processamento
    (`processamentos["pilares"]`); sem processamento, avisa. `nivel` (níveis de 28/11/2026): Intermediário ou
    Completo; None = o do critério, e o Básico (sem memória por elemento) vira Intermediário."""
    from estructo.aplicacoes import memorias as mm
    ids = list(documento_ids)
    from estructo.modelo.documentos_sob_demanda import por_id
    docs = por_id(edificio.documentos)     # EM.15: monta só os documentos pedidos
    memorias, avisos = [], []
    for i in ids:
        doc = docs.get(i)
        if doc is None:
            continue
        viga_id = (doc.aplicacao or {}).get("viga_id") if (doc.aplicacao or {}).get("tipo") == "viga" else None
        if viga_id:                                         # M.3: a memória passo a passo do processamento
            ms = mm.memorias_de_vigas(edificio, processamentos, viga_ids=[viga_id])
            if not ms:
                avisos.append(f"{doc.nome}: viga sem resultado do processamento; processe o pavimento para a memória "
                              "de cálculo.")
            memorias += ms
            continue
        if (doc.aplicacao or {}).get("tipo") == "laje":       # M.5: a planta de armaduras das lajes do pavimento
            ms = mm.memorias_de_lajes(edificio, processamentos, doc.pavimento_id, projeto)
            novas = [m for m in ms if m.elemento_id not in {x.elemento_id for x in memorias}]
            if not ms:
                avisos.append(f"{doc.nome}: lajes sem a grelha do pavimento processada; processe o pavimento para a "
                              "memória de cálculo.")
            memorias += novas
            continue
        contencao = mm.id_da_contencao(doc)
        if contencao:                                       # M.6: muro e cortina calculados, passo a passo
            ms = [m for m in mm.memorias_de_contencoes(edificio, processamentos, ids=[contencao])
                  if m.elemento_id not in {x.elemento_id for x in memorias}]
            if ms or contencao in {x.elemento_id for x in memorias}:
                memorias += ms
                continue
            if (doc.aplicacao or {}).get("tipo") == "cortina":
                avisos.append(f"{doc.nome}: cortina sem resultado do cálculo; rode o processamento global para a "
                              "memória de cálculo.")
                continue
        fundacao = mm.nome_do_detalhe_de_fundacao(doc)
        ms = mm.memorias_de_fundacoes(edificio, processamentos, nomes=[fundacao]) if fundacao else []
        if ms:                                              # M.4: sapata e bloco processados, passo a passo
            memorias += ms
            continue
        if fundacao and (doc.aplicacao or {}).get("tipo") == "bloco":
            avisos.append(f"{doc.nome}: bloco sem resultado do processamento; rode o processamento global para a "
                          "memória de cálculo.")
            continue
        nomes = mm.nomes_do_detalhe_de_pilar(doc)
        if nomes:
            ms = mm.memorias_de_pilares(edificio, processamentos, nomes, projeto)
            if not ms:
                avisos.append(f"{doc.nome}: pilar sem resultado do processamento; rode o processamento global para "
                              "a memória de cálculo.")
            memorias += ms
            continue
        try:
            m = mm.memoria_do_documento(doc)
        except (KeyError, TypeError, ValueError) as erro:
            avisos.append(f"{doc.nome}: memória não gerada ({erro}).")
            continue
        if m is None:
            avisos.append(f"{doc.nome}: detalhe sem memória de cálculo (desenhado à mão ou de outra aplicação).")
        else:
            memorias.append(m)
    if not memorias:
        avisos.append("Nenhum elemento escolhido tem memória de cálculo.")
        return avisos
    return _gravar_memorial(projeto, edificio, memorias, caminho, data, processamentos, nivel, avisos)


def _gravar_memorial(projeto, edificio, memorias, caminho, data, processamentos, nivel, avisos) -> list:
    """O PDF do memorial detalhado de `memorias`, com o aviso dos grupos não conferidos (M.7, R.1b)."""
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import memorial_pdf as mp
    avisos += [a for a in mm.avisos_de_conferencia(getattr(edificio, "processamento", None), memorias)
               if a not in avisos]
    o = opcoes_do_memorial(projeto, edificio)
    titulo = memorias[0].elemento if len(memorias) == 1 else f"{len(memorias)} elementos"
    folha = em.Folha(f"Memorial detalhado — {titulo}", em.CONTEUDO_MEMORIAL, "A4")
    folha.data_emissao = data
    from pathlib import Path
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    nivel = mp.nivel_valido(nivel or o["nivel"])
    nivel = mp.INTERMEDIARIO if nivel == mp.BASICO else nivel
    mp.gerar_pdf(projeto, edificio, folha, memorias, caminho, nivel, o["agrupamento"], o["secoes"], avisos,
                 (processamentos or {}).get("estabilidade"), corte=_corte(processamentos))
    return avisos


def memorial_do_relatorio(projeto, edificio, chave: str, caminho, processamentos=None, elemento_id: str | None = None,
                          data: str = "", nivel: str | None = None) -> list:
    """M.7 (28/11/2026): o memorial detalhado de um grupo dos Relatórios (ou de um elemento dele) pelo último
    processamento, fora da lista de emissão, com o aviso do grupo não conferido. Devolve os avisos; sem memória,
    nada é gravado."""
    from estructo.aplicacoes import memorias as mm
    from estructo.resultados_grupos import TITULOS
    memorias = mm.memorias_do_grupo(edificio, processamentos, chave, projeto, elemento_id)
    if not memorias:
        alvo = "Elemento" if elemento_id else f"Grupo {TITULOS.get(chave, chave)}"
        return [f"Nenhum elemento com memória de cálculo ({alvo} sem resultado do processamento nesta sessão)."]
    return _gravar_memorial(projeto, edificio, memorias, caminho, data, processamentos, nivel, [])


def _corte(processamentos):
    """U.15e: o DXF do corte esquemático que a tela passa (`processamentos["corte"]`, o DXF ou uma função que o faz);
    None sem ele (o memorial usa o corte guardado no edifício)."""
    corte = (processamentos or {}).get("corte")
    return corte() if callable(corte) else corte
