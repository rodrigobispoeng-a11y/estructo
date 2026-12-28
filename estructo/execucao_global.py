"""Execução do processamento global do edifício (pedido do Eng. Rodrigo, 22/11/2026). Sem Qt.

«O dimensionamento do edifício sempre deve passar pelo processamento global; quero uma janela de progresso e
andamento.» Antes, cada Dimensionar (vigas, pilares, fundações) refazia o pórtico por conta própria e rodava na
linha da interface: a tela congelava minutos no edifício-modelo. Aqui fica a sequência do global, na ordem do plano
(`estructo.processamento.GRUPOS`), sem cálculo próprio (só chama os processamentos já validados de cada frente):

1. pórtico espacial: `aplicacoes.pilares_do_modelo.portico_resolvido`, resolvido UMA vez e entregue a pilares,
   sapatas e blocos (antes cada um resolvia o seu);
2. grelhas e vigas: `vigas.processamento.processar_pavimento` em cada planta com vigas;
3. pilares: `pilares.processamento.processar` com o pórtico pronto, lance a lance com andamento;
4. fundações: `fundacoes.sapatas.processamento.processar`, `fundacoes.blocos.processamento.processar` e as estacas
   broca pela reação (`fundacoes.estacas.broca_carga.processar`, BR.3);
5. detalhamento (pedido de 22/11/2026, «integrar o detalhamento e dimensionamento ao processamento global»): com
   `detalhar=True` (o Processar do plano), os detalhes dos grupos escolhidos pelas aplicações validadas
   (`aplicacoes.detalhar.gerar`) com o que o global acabou de calcular: as grelhas resolvidas (vigas, lajes e punção
   não resolvem de novo), os pilares, as sapatas e os blocos dimensionados e os muros pelo MuroCalc. Os documentos
   voltam prontos; a janela principal os compara com os do projeto e aplica pelo comando «Detalhar elementos»
   (regras D-345/D-391: editado e verificado não se sobrescrevem).

Desempenho («garantir um processamento rápido, pilares em paralelo, utilizando todos os processadores», 22/11/2026):
com `processos` > 1, as flechas das vigas (grelha não linear de Branson por viga, o passo mais demorado das grelhas)
rodam em paralelo num `ProcessPoolExecutor` e os lances de pilar também (`pilares.dimensionamento`). O resultado é o
mesmo do serial (as mesmas chamadas, em outro processo). Travamento da máquina relatado em 23/11/2026 (D-560): os
processos de trabalho são os processadores lógicos menos um, limitados pela memória livre, com um fio de álgebra
linear cada e prioridade abaixo do normal (`estructo.processos_trabalho`).

Quem chama (a janela de andamento) roda isto fora da linha da interface e recebe o andamento por `aviso`; o
cancelamento é cooperativo (`cancelar()` consultado entre os passos e a cada lance de pilar). Um passo que falha não
derruba os outros: o erro fica em `ResultadoGlobal.erros` e o passo seguinte roda (o pórtico que não monta deixa
pilares e fundações com o mesmo erro). Os resultados voltam ao modelo e à Central pela janela principal, na linha da
interface (comandos de domínio), nunca daqui.
"""
from __future__ import annotations

import os
import threading
import time
from estructo import processos_trabalho as _pt
from concurrent.futures import BrokenExecutor, TimeoutError
from collections.abc import Callable
from dataclasses import dataclass, field

PORTICO, VIGAS, PILARES, SAPATAS, BLOCOS = "portico", "vigas", "pilares", "sapatas", "blocos"
BROCAS = "brocas"                                # BR.3: estacas broca pela reação (FundaCalc)
RADIER = "radier"                                # SE.4b: radier sobre base elástica
DETALHAR = "detalhamento"
METALICAS = "metalicas"                          # MET.21: perfis de aço com os esforços do pórtico
INCENDIO = "incendio"                            # INC.3: verificação pela NBR 15200, com o que os outros passos deixaram
TITULOS = {PORTICO: "Pórtico espacial", VIGAS: "Grelhas e vigas", PILARES: "Pilares", SAPATAS: "Sapatas",
           BLOCOS: "Blocos sobre estacas", BROCAS: "Estacas broca", RADIER: "Radier", DETALHAR: "Detalhamento",
           METALICAS: "Perfis de aço", INCENDIO: "Situação de incêndio"}
# grupos do plano (estructo.processamento.CHAVES) → passos desta execução
DO_GRUPO = {"grelhas": (VIGAS,), "vigas": (VIGAS,), "portico": (PORTICO,), "pilares": (PORTICO, PILARES),
            "fundacoes": (PORTICO, SAPATAS, BLOCOS, BROCAS, RADIER), "metalicas": (PORTICO, METALICAS)}
ORDEM = (PORTICO, VIGAS, PILARES, SAPATAS, BLOCOS, BROCAS, RADIER, METALICAS, DETALHAR, INCENDIO)
# grupos do plano → tipos do «Detalhar elementos» (`aplicacoes.detalhar.TIPOS`) que o passo de detalhamento gera
# GD.2 (Eng. Rodrigo, 11/12/2026): os cabos de protensão (planta e elevação das lajes, «cabos_lajes») saem no «Gerar
# detalhamento», etapa Protensão (`desenho.etapas_detalhamento.protensao`), depois de lançadas as RPUs; fora do global
DETALHES_DO_GRUPO = {"vigas": ("vigas", "consolos"), "lajes": ("lajes", "puncao", "diafragma"), "pilares": ("pilares",),
                     "fundacoes": ("sapatas", "blocos", "tubuloes", "brocas", "radier", "muros", "cortinas", "piscinas", "calices"),
                     "escadas": ("escadas",)}
# grupos que o Dimensionar de cada aba manda ao global (o pórtico e as grelhas sempre entram)
DIMENSIONAR = {"vigas": ("formas", "grelhas", "portico", "vigas"),
               "pilares": ("formas", "grelhas", "portico", "pilares"),
               "fundacoes": ("formas", "grelhas", "portico", "fundacoes"),
               "sapatas": ("formas", "grelhas", "portico", "fundacoes"),
               "blocos": ("formas", "grelhas", "portico", "fundacoes")}


class Cancelado(Exception):
    """O usuário cancelou o processamento na janela de andamento."""


@dataclass(frozen=True)
class Andamento:
    passo: str            # PORTICO, VIGAS, ...
    feitos: int           # dentro do passo
    total: int            # dentro do passo (0 = indeterminado)
    texto: str
    estado: str = "rodando"     # "rodando", "ok", "erro", "pulado"
    fracao: float | None = None  # fração pronta do passo, quando mais fina que feitos/total (vigas: por viga)


@dataclass
class ResultadoGlobal:
    passos: tuple[str, ...]
    vigas: dict = field(default_factory=dict)            # id do pavimento → ProcessamentoGrelha
    erros_vigas: dict = field(default_factory=dict)      # id do pavimento → mensagem
    pilares: object = None                               # ProcessamentoPilares
    sapatas: object = None                               # ProcessamentoSapatas
    blocos: object = None                                # ProcessamentoBlocos
    brocas: object = None                                # broca_carga.ProcessamentoBrocas (BR.3)
    radiers: object = None                               # radier.ProcessamentoRadiers (SE.4b)
    recalques: object = None                             # interacao.modelo_conjunto.ModeloConjunto, sem blocos (SE.10)
    lispil: dict = field(default_factory=dict)           # PL.3b: (pilar, lance) → (LanceLispil, opções)
    avisos_portico: list = field(default_factory=list)
    diafragmas: list | None = None                       # PRE.23i: lajes.diafragma_pre.Diafragma por piso e direção do vento; None: não rodou
    detalhes: list | None = None                         # documentos do passo de detalhamento (None: não rodou)
    tipos_detalhados: tuple = ()                         # tipos do Detalhar elementos que geraram `detalhes`
    avisos_detalhes: list = field(default_factory=list)
    tipos_com_falha: tuple = ()                          # SF.7: tipos cujo detalhamento não foi gerado
    detalhes_aplicados: bool = True                      # SF.7: falso se o projeto recusou os detalhes
    muros: dict = field(default_factory=dict)            # id do muro → ResultadoMuro (calculado no detalhamento)
    cortinas: dict = field(default_factory=dict)         # id da cortina → ResultadoCortina (P.6h3, idem)
    lajes: dict = field(default_factory=dict)            # id do pavimento → ProcessamentoLajes (R.4, idem)
    metalicas: object = None                             # aco.verificacao_edificio.ResultadoMetalicas (MET.21; None: não rodou)
    incendio: object = None                              # incendio.verificacao.ResultadoIncendio (INC.3; None: não rodou)
    piscinas: dict = field(default_factory=dict)         # id da piscina → ResumoPiscina (R.9, idem)
    escadas: dict = field(default_factory=dict)          # id da escada → ResumoEscada (R.9, idem)
    erros: dict = field(default_factory=dict)            # passo → mensagem
    duracao: dict = field(default_factory=dict)          # passo → segundos
    cancelado: bool = False
    pavimento: str = ""                                  # G.9: id da planta do processamento isolado ("": o edifício)

    @property
    def ok(self) -> bool:
        return not self.cancelado and not self.erros and not self.erros_vigas


def tipos_a_detalhar(grupos) -> tuple[str, ...]:
    """Os tipos do «Detalhar elementos» dos grupos escolhidos, na ordem do Rodrigo (17/11/2026: vigas, pilares,
    fundações, muro, lajes) seguida das escadas."""
    from estructo.aplicacoes import detalhar as dt
    pedidos = {t for g in grupos for t in DETALHES_DO_GRUPO.get(g, ())}
    ordem = ("vigas", "pilares", "sapatas", "blocos", "tubuloes", "brocas", "radier", "muros", "cortinas", "piscinas", "lajes", "puncao", "diafragma",
             "cabos_lajes", "consolos", "calices", "escadas")
    return tuple(t for t in ordem if t in pedidos and t in dt.TIPOS)


def _tem_radier(edificio) -> bool:
    from estructo.fundacoes import radier
    return bool(radier.lajes_radier(edificio))


def passos_do_plano(edificio, grupos, detalhar: bool = False, trrf: int = 0) -> tuple[str, ...]:
    """Os passos que rodam para os grupos escolhidos, só os que o edifício tem (planta sem vigas, edifício sem
    pilares ou sem sapatas/blocos ficam fora). `detalhar`: o passo de detalhamento no fim, quando algum grupo
    escolhido tem detalhe. `trrf` (min, do projeto): sem ele não há o que verificar em incêndio e o passo fica fora."""
    from estructo.modelo.barras_de_aco import barras_do_edificio
    tem = {VIGAS: any(p.vigas for p in edificio.pavimentos),
           PILARES: bool(edificio.pilares),
           SAPATAS: any(getattr(p, "sapatas", None) for p in edificio.pavimentos),
           BLOCOS: any(getattr(p, "blocos", None) for p in edificio.pavimentos),
           BROCAS: any(getattr(p, "estaca_broca", False) for p in edificio.pilares),
           RADIER: _tem_radier(edificio), METALICAS: bool(barras_do_edificio(edificio))}
    escolhidos = {s for g in grupos if g != "metalicas" or tem[METALICAS] for s in DO_GRUPO.get(g, ())}
    passos = [s for s in ORDEM if s in escolhidos and (s == PORTICO or tem[s])]
    if PORTICO in passos and not (set(passos) & {PILARES, SAPATAS, BLOCOS, BROCAS, RADIER}) and not edificio.pilares \
            and not edificio.barras_metalicas:           # MET.20g: a estrutura só de barras tem pórtico
        passos.remove(PORTICO)                   # sem pilares não há pórtico a montar
    if detalhar and tipos_a_detalhar(grupos):
        passos.append(DETALHAR)
    if "incendio" in grupos and trrf and set(passos) & {VIGAS, PILARES}:
        passos.append(INCENDIO)                  # por último: as barras das lajes saem no detalhamento
    return tuple(passos)


def trrf_do_projeto(projeto) -> int:
    """O TRRF (min) a verificar; 0 com a funcionalidade Incêndio desligada, sem o tempo informado ou com a escolha de
    não verificar."""
    from estructo.normas.durabilidade_6118 import NAO_VERIFICAR_INCENDIO
    inc = getattr(projeto, "incendio", None)
    if inc is None or "incendio" not in (getattr(projeto, "funcionalidades", None) or ()):
        return 0
    return 0 if inc.metodo == NAO_VERIFICAR_INCENDIO else int(inc.trrf or 0)


def registrar(projeto, edificio, grupos, r: ResultadoGlobal, da_analise: dict | None = None) -> bool | None:
    """SF.7: grava no edifício que o global foi processado (`processamento.registrar_global`), depois de os resultados
    entrarem no modelo. Só o global que resolveu o pórtico e as grelhas de todas as plantas conta; o cancelado, o com
    erro neles ou o que não os rodou deixa o registro como estava (None). O grupo com detalhamento só fica em dia
    quando os detalhes dele saíram: o Dimensionar de uma aba registra os esforços, não o grupo. Devolve se o registro
    mudou."""
    import datetime

    from estructo import processamento as prc
    esforcos = set(passos_do_plano(edificio, ("grelhas", "portico")))
    if r.cancelado or not esforcos or not esforcos <= set(r.passos) or esforcos & set(r.erros) or r.erros_vigas:
        return None
    detalhou = r.detalhes is not None and r.detalhes_aplicados and DETALHAR not in r.erros
    feitos, falharam = {"formas", "grelhas", "portico"}, set()
    for g in set(grupos) - feitos - set(prc.SEM_EXECUCAO) - {prc.INCENDIO, prc.METALICAS}:
        tipos = set(DETALHES_DO_GRUPO.get(g, ()))
        if set(DO_GRUPO.get(g, ())) & set(r.erros) or tipos & set(r.tipos_com_falha):
            falharam.add(g)
        elif detalhou and tipos <= set(r.tipos_detalhados):
            feitos.add(g)
    return prc.registrar_global(edificio, edificio.processamento, projeto.revisao,
                                datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), projeto.criterios,
                                grupos=sorted(feitos), refazer=falharam, da_analise=da_analise)


def completar(edificio, r: ResultadoGlobal, anterior: ResultadoGlobal) -> None:
    """G.9: o resultado do pavimento isolado recebe do último global do mesmo modelo (`anterior`) o que ele não refez: as
    fundações, os pilares não pedidos, as lajes das outras plantas, as piscinas, as escadas e os avisos dos detalhes que
    ficaram como estavam. Assim os Relatórios continuam os do edifício inteiro. Quem chama garante que o modelo é o mesmo."""
    import re

    from estructo.aplicacoes import detalhar as dt
    for c in ("pilares", "sapatas", "blocos", "brocas", "metalicas", "diafragmas"):
        if getattr(r, c) is None:
            setattr(r, c, getattr(anterior, c))
    for c in ("lispil", "muros", "cortinas", "lajes", "piscinas", "escadas"):
        setattr(r, c, {**getattr(anterior, c), **getattr(r, c)})
    if r.incendio is None:
        r.incendio = anterior.incendio
    elif anterior.incendio is not None:              # INC: o elemento refeito entra no lugar do antigo; os outros ficam
        def chave(e):
            return e.grupo, e.pavimento_id, e.elemento_id, e.local
        r.incendio.elementos = list({**{chave(e): e for e in anterior.incendio.elementos},
                                     **{chave(e): e for e in r.incendio.elementos}}.values())
    r.erros = {**{p: e for p, e in anterior.erros.items() if p not in r.passos}, **r.erros}
    nomes = {p.id: p.nome for p in edificio.pavimentos}
    pilares = dt.pilares_do_pavimento(edificio, {r.pavimento})

    def refeito(aviso: str) -> bool:
        tipo = next((t for t in r.tipos_detalhados if aviso.startswith(dt.ROTULOS[t] + ": ")), None)
        if tipo is None:
            return False
        resto = aviso[len(dt.ROTULOS[tipo]) + 2:]
        if tipo == "pilares":
            return not pilares.isdisjoint(resto.split(":")[0].split("="))
        planta = max((n for n in nomes.values() if re.match(re.escape(n) + "[ :]", resto)), key=len, default="")
        return planta == nomes.get(r.pavimento)
    r.avisos_detalhes = [a for a in anterior.avisos_detalhes if not refeito(a) and a not in r.avisos_detalhes] \
        + list(r.avisos_detalhes)
    r.tipos_detalhados = (*anterior.tipos_detalhados,
                          *(t for t in r.tipos_detalhados if t not in anterior.tipos_detalhados))


def processos_disponiveis(fixo: int = 0) -> int:
    """Processos de trabalho do global: o número `fixo` das Configurações (1 a 15) ou, com 0, os processadores lógicos
    menos um, limitados pela memória livre (D-560, travamento da máquina relatado em 23/11/2026;
    `estructo.processos_trabalho`)."""
    import os
    from estructo import processos_trabalho as pt
    return pt.processos_escolhidos(fixo, os.cpu_count(), pt.memoria_livre_mb())


def executar(projeto, edificio, grupos, aviso: Callable[[Andamento], None] | None = None,
             cancelar: Callable[[], bool] | None = None, processos: int = 1,
             detalhar: bool = False, pavimento: str = "") -> ResultadoGlobal:
    """Roda os passos do global para `grupos` (chaves de `estructo.processamento`). Devolve o `ResultadoGlobal`; com
    `cancelar()` verdadeiro, para no próximo ponto de checagem e marca `cancelado` (o que já ficou pronto volta).
    `detalhar`: no fim, os detalhes dos grupos escolhidos (passo DETALHAR). `pavimento` (id, G.9): os esforços e os
    pilares são os do edifício, da memória quando o modelo não mudou, e só os detalhes dessa planta são gerados."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.fundacoes.sapatas import processamento as ps
    from estructo.pilares import processamento as pp
    from estructo.pilares.dimensionamento import processar_esforcos
    from estructo.vigas import processamento as pv

    from estructo import processos_trabalho as pt
    if processos > 1:
        pt.limitar_fios_de_algebra()               # um fio de álgebra linear por processo de trabalho (D-560)
    chave_portico = chave_do_portico(projeto, edificio)     # IU.F10: o modelo como entrou (o pórtico é dele)
    passos = passos_do_plano(edificio, grupos, detalhar, trrf_do_projeto(projeto))
    r = ResultadoGlobal(passos, pavimento=pavimento)
    # PG.56 (14/12/2026, item 4 do 3º ranking): o pórtico e as vigas do último global voltam da memória em disco se o
    # modelo, o programa e o modo da rodada forem os mesmos (`memoria_global`, regra do G3: nenhum acerto falso)
    from estructo import memoria_global as mg
    conteudo = mg.conteudo_do_modelo(projeto, edificio) if mg.pasta() is not None else None
    k_portico = (mg.chave(mg.PORTICO, conteudo, "processo" if processos > 1 and VIGAS in passos else "serial")
                 if PORTICO in passos else None)
    k_vigas = mg.chave(mg.VIGAS, conteudo, min(processos, 3), PORTICO in passos) if VIGAS in passos else None
    del conteudo
    portico_da_memoria = None                      # PG.56: o arquivo da memória de onde o pórtico veio (para reler)
    gravando_vigas = None                          # PG.56: a linha que guarda as vigas na memória
    paralelo = None                                # ProcessPoolExecutor das flechas, criado no primeiro uso
    # PG.55 (13/12/2026): o pórtico num processo só dele, que começa assim que as grelhas da transferência ficam prontas;
    # os processos das plantas fecham quando elas acabam e o pórtico ainda roda (OBRA-7: 2 × 1,8 GB parados enquanto o
    # pórtico, de 7 GB, terminava e voltava ao processo principal; o limite da máquina estourava)
    paralelo_portico = None
    arquivo_portico = None                         # PG.55: por onde o pórtico volta do processo dele

    def executor():
        nonlocal paralelo
        if paralelo is None:
            from concurrent.futures import ProcessPoolExecutor
            paralelo = ProcessPoolExecutor(processos, initializer=pv.iniciar_processo, initargs=(projeto,))
        return paralelo

    def avisar(passo, feitos, total, texto, estado="rodando", fracao=None):
        if aviso is not None:
            aviso(Andamento(passo, feitos, total, texto, estado, fracao))

    def checar():
        if cancelar is not None and cancelar():
            raise Cancelado

    portico = None
    # com processos, o pórtico roda num processo de trabalho ao mesmo tempo que as grelhas (os dois não dependem um
    # do outro); o passo seguinte às grelhas espera por ele
    portico_futuro, inicio_portico = None, 0.0

    def resultado_portico():
        nonlocal portico, portico_futuro, paralelo_portico
        if portico_futuro is None:
            return
        futuro, portico_futuro = portico_futuro, None
        try:
            while True:
                checar()
                try:
                    portico = futuro.result(timeout=0.5)
                    break
                except TimeoutError:
                    continue
            if isinstance(portico, PorticoEmArquivo):  # PG.55: o processo do pórtico fecha antes de o ler
                if paralelo_portico is not None:
                    paralelo_portico.shutdown(wait=True)
                    paralelo_portico = None
                portico = _portico_do_arquivo(portico, apagar=False)     # fica para as flechas (abaixo)
            r.avisos_portico = list(portico[3])
        except Cancelado:
            futuro.cancel()
            raise
        except Exception as erro:                    # noqa: BLE001 (o pórtico que não monta vira erro do passo)
            from estructo.analitico import barras_soltas
            r.erros[PORTICO] = barras_soltas.erro_com_nomes(edificio, erro)
        if paralelo_portico is not None:              # PG.55: o processo do pórtico fecha assim que ele volta
            paralelo_portico.shutdown(wait=True)
            paralelo_portico = None
        r.duracao[PORTICO] = time.monotonic() - inicio_portico
        avisar(PORTICO, 1, 1, r.erros.get(PORTICO, "concluído"), "erro" if PORTICO in r.erros else "ok")

    acoes: dict = {}                               # PG.64: {passo da fundação: o que ela lê do pórtico}
    contas_do_portico = None                       # PG.64: (arquivo, contas do FAVt) do pórtico que saiu nos pilares

    def voltar_portico():
        """PG.64: o pórtico que saiu do processo principal nos pilares volta do arquivo dele."""
        nonlocal portico, contas_do_portico
        if contas_do_portico is None:
            return
        (caminho, contas), contas_do_portico = contas_do_portico, None
        portico = _portico_do_arquivo(caminho, apagar=False)
        pm.retomar_contas_do_portico(portico, contas)
        if r.pilares is not None:
            r.pilares.portico = portico

    def esforcos_das_lajes():
        """D-2739 e D-3944: no Modelo VI, os esforços das lajes e da punção delas saem do pórtico assim que ele está à
        mão, antes das flechas (que dimensionam as lajes) e dos processos do detalhamento."""
        from estructo.lajes import do_portico as ldp
        from estructo.puncao import do_portico as dp
        if not dp.vale_no_edificio(projeto, edificio) and not ldp.vale_no_edificio(projeto, edificio):
            return
        resultado_portico()
        _guardar_esforcos_das_lajes(projeto, edificio, portico, falhou=PORTICO in r.erros)

    def portico_da_fundacao(passo):
        """O pórtico para o passo da fundação, ou None se o que ela lê dele já está em `acoes`."""
        if passo in acoes:
            return None
        voltar_portico()
        return portico

    def _da_memoria(passo, k) -> bool:
        """PG.56: o passo PORTICO ou VIGAS pelo que ficou guardado do último global (verdadeiro: pronto, pular)."""
        nonlocal portico, portico_da_memoria
        if k is None:
            return False
        inicio = time.monotonic()
        if passo == PORTICO:
            caminho, guardado = mg.ler_portico(k)
            if guardado is None:
                return False
            portico, portico_da_memoria = guardado, caminho
            r.avisos_portico = list(portico[3])
        else:
            guardadas = mg.ler_vigas(k)
            if guardadas is None:
                return False
            r.vigas, erros = guardadas
            r.erros_vigas.update(erros)                # RR.14: o erro de modelo da planta, o mesmo da rodada guardada
        r.duracao[passo] = time.monotonic() - inicio
        avisar(passo, 1, 1, "o mesmo do último processamento (modelo sem mudança)", "ok")
        return True

    from estructo.analitico import grelha as _grelha
    mesas = _grelha.mesas_guardadas()             # PG.7: o pórtico das mesas uma vez por global
    mesas.__enter__()
    try:
        if (pavimento and PORTICO in passos and not set(passos) & {PILARES, SAPATAS, BLOCOS, BROCAS}
                and _da_memoria(VIGAS, k_vigas)):
            # G.9: lajes e vigas saem das grelhas; com elas na memória, o pórtico (GB na obra grande) não é nem lido
            avisar(PORTICO, 1, 1, "o mesmo do último processamento (modelo sem mudança)", "ok")
            passos = tuple(p for p in passos if p not in (PORTICO, VIGAS))
        for passo in passos:
            checar()
            if passo not in (PORTICO, VIGAS):
                resultado_portico()
                if paralelo is not None:              # os pilares abrem os processos deles: libera a memória
                    paralelo.shutdown(wait=True)
                    paralelo = None
            inicio = time.monotonic()
            if passo in (PORTICO, VIGAS) and _da_memoria(passo, k_portico if passo == PORTICO else k_vigas):
                continue
            if passo == PORTICO and processos > 1 and VIGAS in passos:
                avisar(passo, 0, 0, "Pórtico espacial num processo próprio, ao mesmo tempo que as grelhas")
                inicio_portico = inicio
                from concurrent.futures import ProcessPoolExecutor
                paralelo_portico = ProcessPoolExecutor(1, initializer=pv.iniciar_processo, initargs=(projeto,))
                # o processo nasce aqui, na linha principal, e não no 1º submit da linha que espera as grelhas (fork
                # numa linha secundária, com as outras vivas, matava o processo filho)
                paralelo_portico.submit(int)
                # PG.56: com a memória ligada, o arquivo nasce na pasta dela (passa à memória só trocando o nome)
                arquivo_portico = mg.arquivo_temporario("portico") if k_portico is not None else None
                if arquivo_portico is None:
                    import tempfile
                    descritor, arquivo_portico = tempfile.mkstemp(prefix="estructo-portico-", suffix=".pk")
                    os.close(descritor)
                portico_futuro = _portico_com_grelhas_em_paralelo(executor(), edificio, ex_portico=paralelo_portico,
                                                                  arquivo=arquivo_portico,
                                                                  cedo=_portico_cedo(processos),
                                                                  vigas=VIGAS in passos)
                continue
            if passo == PORTICO:
                avisar(passo, 0, 0, "Montando e resolvendo o pórtico espacial (casos e combinações)")
                try:
                    portico = pm.portico_resolvido(projeto, edificio, "processamento global")
                    r.avisos_portico = list(portico[3])
                except Exception as erro:            # noqa: BLE001 (o pórtico que não monta vira erro do passo)
                    from estructo.analitico import barras_soltas
                    r.erros[passo] = barras_soltas.erro_com_nomes(edificio, erro)
            elif passo == VIGAS:
                grelhas_prontas = getattr(portico_futuro, "grelhas", None) or {}     # PG.23
                if processos <= 1:
                    esforcos_das_lajes()
                pavs = [p for p in edificio.pavimentos if p.vigas]
                n_pavs = len(pavs)
                # PG.8 (28/11/2026): com 3 processos ou mais, a grelha e as vigas de cada planta vão aos processos de
                # trabalho (a mesma chamada do serial, sem a flecha); os resultados entram na ordem das plantas
                em_paralelo = processos > 2 and n_pavs > 1
                # RR.18 (15/12/2026): com o pórtico a caminho, a planta com pilar nascendo ou aço solto em viga não faz a 1ª conta
                # (a grelha com a carga do pilar pela descida das grelhas de cima, D-995), que se jogava fora quando
                # ela se refaz com a normal do pórtico (S.13c, abaixo): OBRA-7, ~900 s de processador. Sem pórtico no
                # fim, ela faz essa conta lá (`sem_primeira`)
                sem_primeira = [p.id for p in pavs if pv.muda_com_o_portico(edificio, p.id)] if (
                    em_paralelo and (portico_futuro is not None or portico is not None)) else []
                prontos = _grelhas_em_paralelo(executor(), edificio, [p for p in pavs if p.id not in sem_primeira],
                                               checar, avisar, grelhas_prontas) if em_paralelo else {}
                # RR.8 (15/12/2026, OBRA-3): com processos, a planta com pilar nascendo ou aço solto em viga refaz a grelha com o
                # pórtico (S.13c) e as protendidas dela se refazem depois; a 1ª conta delas (3,7–4,9 s por planta no
                # processo principal) era jogada fora. Ficam para depois; a planta que não refizer faz a conta lá.
                # D-2530: com as vigas pelo pórtico, as protendidas de todas as plantas também esperam por ele
                adiadas = {p.id for p in pavs if processos > 1 and (
                    pv.muda_com_o_portico(edificio, p.id) or (pv.esforcos_do_portico(projeto, edificio) and (
                        portico is not None or portico_futuro is not None)))}
                for k, pav in enumerate(pavs):
                    checar()
                    if pav.id in sem_primeira:
                        continue
                    if pav.id in prontos:
                        try:
                            r.vigas[pav.id] = prontos[pav.id].result()
                            if pav.id in adiadas:
                                continue
                            from estructo.protensao import processamento as ppr
                            ppr.processar_protendidas(projeto, edificio, r.vigas[pav.id],
                                                      andamento=lambda texto, k=k: avisar(VIGAS, k, n_pavs, texto))
                        except Cancelado:
                            raise
                        except Exception as erro:    # noqa: BLE001 (uma planta que não fecha não para as outras)
                            r.erros_vigas[pav.id] = str(erro)
                        continue
                    avisar(passo, k, len(pavs), f"Grelha e vigas do pavimento {pav.nome}")

                    def por_viga(feitos, total, texto, k=k, pav=pav, n=n_pavs):
                        checar()
                        avisar(VIGAS, k, n, f"Pavimento {pav.nome} ({k + 1} de {n}): {texto}",
                               fracao=(k + feitos / max(total, 1)) / n)
                    try:
                        # com processos, a flecha (ELS) fica para depois, em paralelo, de todas as plantas juntas
                        # D-379: no serial o pórtico já está pronto (passo anterior) e entra no ELU das vigas
                        r.vigas[pav.id] = pv.processar_pavimento(projeto, edificio, pav.id, andamento=por_viga,
                                                                 servico=processos <= 1,
                                                                 portico=portico if processos <= 1 else None)
                        if pav.id in adiadas:
                            continue
                        # vigas protendidas (23/11/2026): VigaCalc + passiva na armação das vigas de concreto armado
                        from estructo.protensao import processamento as ppr
                        ppr.processar_protendidas(projeto, edificio, r.vigas[pav.id],
                                                  andamento=lambda texto, k=k: avisar(VIGAS, k, n_pavs, texto),
                                                  portico=portico if processos <= 1 else None)
                    except Cancelado:
                        raise
                    except Exception as erro:        # noqa: BLE001 (uma planta que não fecha não para as outras)
                        r.erros_vigas[pav.id] = str(erro)
                if (portico_futuro is not None and not portico_futuro.done() and paralelo is not None
                        and processos > 1):
                    # PG.55: as plantas acabaram e o pórtico ainda roda: os processos delas fecham (terminam as grelhas
                    # da transferência que faltarem); os processos novos da troca e das flechas nascem já, do processo
                    # principal ainda sem o pórtico (OBRA-7: nascidos depois, cada um começava com os 11 GB dele, e as
                    # flechas estouravam a memória)
                    _esperar_atento(getattr(portico_futuro, "etapas", ()), checar)
                    paralelo.shutdown(wait=True)
                    paralelo = None
                    executor().submit(int)
                if processos > 1 and (r.vigas or sem_primeira):
                    # S.13c (D-1055): a planta com pilar que nasce em viga refaz a grelha com a carga dele pela normal
                    # do pórtico enrijecido (as grelhas rodaram sem o pórtico); sem pórtico fica a descida, avisada
                    refazer = [p.id for p in pavs if (p.id in r.vigas or p.id in sem_primeira)
                               and pv.muda_com_o_portico(edificio, p.id)]
                    if refazer:
                        resultado_portico()
                    def primeira_conta(ids):
                        # RR.18: a 1ª conta (pela descida) das plantas que a pularam, como a das outras plantas
                        avisar(passo, 0, n_pavs, "Grelhas e vigas das plantas com pilar nascendo ou barra metálica")
                        for pid, f in _grelhas_em_paralelo(executor(), edificio, [p for p in pavs if p.id in ids],
                                                           checar, avisar, grelhas_prontas).items():
                            try:
                                r.vigas[pid] = f.result()
                            except Cancelado:
                                raise
                            except Exception as erro:    # noqa: BLE001 (uma planta que não fecha não para as outras)
                                r.erros_vigas[pid] = str(erro)
                    if portico is None and sem_primeira:
                        primeira_conta(sem_primeira)     # o pórtico não veio: fica a descida, como antes
                    refazer = refazer if portico is not None else []
                    trocar = processos > 1 and pv.esforcos_do_portico(projeto, edificio)
                    if trocar:
                        # D-379: as grelhas rodaram junto com o pórtico; com ele pronto, o ELU das vigas sai do pórtico
                        avisar(passo, n_pavs, n_pavs, "Vigas pelos esforços do pórtico espacial")
                        resultado_portico()
                    # PG.53 (13/12/2026): as plantas refeitas e as trocadas pelo pórtico nos processos de trabalho, uma
                    # tarefa por planta (antes, em série no processo principal com os processos parados: OBRA-3, 20 s)
                    a_trocar = [pid for pid in r.vigas if pid not in refazer] if trocar and portico is not None else []
                    # PG.58: o pórtico grande sai do processo principal enquanto os outros trabalham com a cópia deles
                    reler = arquivo_portico or portico_da_memoria
                    fora = bool(refazer or a_trocar) and _soltar_portico(portico, reler)
                    if fora:
                        portico = None
                        _pt.soltar_memorias_de_conta()
                    feitas = _vigas_com_portico_em_paralelo(executor(), projeto, edificio, portico, refazer, a_trocar,
                                                            r.vigas, grelhas_prontas, checar, reler)
                    if fora:
                        portico = _portico_do_arquivo(reler, apagar=False)
                    falhas = []
                    for pid in refazer:
                        _receber_grelha(projeto, edificio, pid, grelhas_prontas.get((pid, 1, 0)))
                        if feitas[pid].exception() is not None and pid in sem_primeira and pid not in r.vigas:
                            falhas.append(pid)
                    if falhas:
                        # RR.18: a planta sem a 1ª conta que não se refez com o pórtico faz a 1ª conta agora, para
                        # ficar como antes (com a descida e a troca pelo pórtico, e o erro da refeita, abaixo)
                        primeira_conta(falhas)
                        refazer = [pid for pid in refazer if pid not in falhas or pid in r.vigas]
                    for pid in refazer:
                        try:
                            r.vigas[pid] = feitas[pid].result()
                            adiadas.discard(pid)
                            from estructo.protensao import processamento as ppr
                            ppr.processar_protendidas(projeto, edificio, r.vigas[pid], portico=portico)
                        except Cancelado:
                            raise
                        except Exception as erro:    # noqa: BLE001 (uma planta que não fecha não para as outras)
                            r.erros_vigas[pid] = str(erro)
                            if trocar and pid in r.vigas:    # como antes: a que não refez fica com a troca pelo pórtico
                                pv.trocar_pelo_portico(r.vigas[pid], projeto, edificio, portico)
                    for pid, proc in r.vigas.items():
                        if pid not in refazer and pid in feitas:
                            proc.vigas = feitas[pid].result()
                    # RR.18: as plantas na ordem de sempre (as sem a 1ª conta entraram só agora)
                    ordem = {p.id: k for k, p in enumerate(pavs)}
                    vigas_em_ordem = sorted(r.vigas.items(), key=lambda kv: ordem.get(kv[0], len(ordem)))
                    r.vigas.clear()
                    r.vigas.update(vigas_em_ordem)
                    if sem_primeira:
                        erros_em_ordem = sorted(r.erros_vigas.items(), key=lambda kv: ordem.get(kv[0], len(ordem)))
                        r.erros_vigas.clear()
                        r.erros_vigas.update(erros_em_ordem)
                    for pid in [p for p in r.vigas if p in adiadas]:    # RR.8: não refeita (sem pórtico ou falha)
                        try:
                            from estructo.protensao import processamento as ppr
                            ppr.processar_protendidas(projeto, edificio, r.vigas[pid], portico=portico)
                        except Cancelado:
                            raise
                        except Exception as erro:    # noqa: BLE001 (como na 1ª conta: a planta fica com o erro)
                            r.erros_vigas[pid] = str(erro)
                if processos > 1 and r.vigas:
                    def por_flecha(feitos, total, texto):
                        checar()
                        avisar(VIGAS, n_pavs, n_pavs, f"Flechas em paralelo ({processos} processos): {texto} "
                               f"({feitos} de {total})", fracao=feitos / max(total, 1))
                    esforcos_das_lajes()
                    avisar(passo, 0, 0, f"Flechas das vigas em paralelo ({processos} processos)")
                    # PG.55: sem memória para as flechas, o pórtico sai do processo principal enquanto elas rodam e
                    # volta do arquivo dele depois (OBRA-7: 9,4 GB no principal, as flechas estouravam a máquina)
                    reler = arquivo_portico or portico_da_memoria
                    fora = _soltar_portico(portico, reler)
                    if fora:
                        portico = None
                        _pt.soltar_memorias_de_conta()
                    try:
                        pv.flechas_em_paralelo(r.vigas, edificio, executor(), por_flecha, projeto=projeto)
                    finally:
                        if fora:
                            portico = _portico_do_arquivo(reler, apagar=False)
                # RR.14: com erro de modelo numa planta (o mesmo em toda rodada), as outras e o erro ficam guardados
                if (k_vigas is not None and mg.erros_de_modelo(r.erros_vigas) and PORTICO not in r.erros
                        and set(r.vigas) | set(r.erros_vigas) == {p.id for p in pavs}
                        and not set(r.vigas) & set(r.erros_vigas)):
                    # PG.56: para o próximo global sem mudança no modelo, numa linha à parte (a conferência do pickle
                    # leva ~4 s na OBRA-3) enquanto pilares e fundações rodam; nada até o detalhamento mexe nas vigas
                    import threading
                    gravando_vigas = threading.Thread(target=mg.gravar_vigas,
                                                      args=(k_vigas, dict(r.vigas), dict(r.erros_vigas)),
                                                      name="memoria-global-vigas", daemon=True)
                    gravando_vigas.start()
                avisar(passo, len(pavs), len(pavs), f"{len(r.vigas)} de {len(pavs)} pavimento(s) com vigas")
            elif passo == DETALHAR:
                if gravando_vigas is not None:        # PG.56: o detalhamento pode mexer nas vigas
                    gravando_vigas.join()
                voltar_portico()
                esforcos_das_lajes()
                if PORTICO in r.passos and PORTICO not in r.erros:
                    checar()
                    _diafragmas(projeto, edificio, r, portico)     # PRE.23j: as pranchas levam o aço dele
                _detalhar(projeto, edificio, grupos, r, avisar, checar, processos)
            elif passo == INCENDIO:
                avisar(passo, 0, 0, "Vigas, lajes e pilares em situação de incêndio")
                voltar_portico()                     # as combinações sem vento são as do pórtico
                try:
                    from estructo.incendio import verificacao as vi
                    r.incendio = vi.verificar_edificio(projeto, edificio, r, checar=checar)
                except Cancelado:
                    raise
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            elif PORTICO in r.erros:
                r.erros[passo] = f"pórtico não resolvido ({r.erros[PORTICO]})"
            elif passo == PILARES:
                def por_lance(feitos, total, passo=passo):
                    checar()
                    avisar(passo, feitos, total, f"Dimensionando os lances de pilar ({feitos} de {total})")
                avisar(passo, 0, 0, "Segunda ordem global e esforços dos lances")
                try:
                    esforcos, av_pilares, p_delta = pm.esforcos_do_dimensionamento(projeto, edificio, portico)
                    # PG.63: o pórtico (5 GB na OBRA-7 depois da 2ª ordem) sai do processo principal enquanto os lances e a
                    # LISPIL são calculados, e volta do arquivo para as fundações. Com o P-Δ fica: os casos dele não
                    # estão no arquivo, e as fundações os reaproveitam
                    reler = arquivo_portico or portico_da_memoria
                    so_combinacoes = (None, None, *portico[2:4])      # o que a LISPIL lê do pórtico
                    fora = not p_delta and _soltar_portico(portico, reler)
                    if fora:
                        # PG.64: as fundações também só leem as ações na base; com a 2ª ordem já feita, saem aqui e o
                        # pórtico só volta no fim (OBRA-7: 2,9 GB a menos no processo principal enquanto os blocos calculam)
                        acoes = _acoes_nas_fundacoes(projeto, edificio, portico, passos)
                        if SAPATAS in passos:
                            _recalques_do_edificio(projeto, edificio, portico, r)
                        checar()
                        contas_do_portico = (reler, pm.soltar_contas_do_portico(portico))
                        portico = None
                        _pt.soltar_memorias_de_conta()
                    r.pilares = pp.montar(edificio, processar_esforcos(projeto, edificio, esforcos, processos=processos,
                                                                       andamento=por_lance),
                                          esforcos, av_pilares, so_combinacoes if fora else portico)
                    del esforcos
                except Cancelado:
                    raise
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
                if r.pilares is not None and passo not in r.erros:
                    # PL.3b (Eng. Rodrigo, 15/12/2026): a listagem de armadura por bitola sai pronta do global
                    avisar(passo, 0, 0, "Armadura por bitola dos lances (listagem LISPIL)")
                    try:
                        from estructo import relatorios_pilares_tqs as rpt
                        rpt.lispil_no_global(edificio, r, processos)
                    except Cancelado:
                        raise
                    except Exception:                # noqa: BLE001 (a página monta o que faltar ao abrir)
                        r.lispil.clear()
            elif passo == SAPATAS:
                avisar(passo, 0, 0, "Ações na fundação e cálculo das sapatas")
                if portico is not None and r.recalques is None:
                    _recalques_do_edificio(projeto, edificio, portico, r)
                try:
                    r.sapatas = ps.processar(projeto, edificio, portico=portico_da_fundacao(passo), pilares=r.pilares,
                                             processos=processos, acoes=acoes.get(passo))
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            elif passo == BLOCOS:
                avisar(passo, 0, 0, "Ações na fundação e cálculo dos blocos sobre estacas")
                try:
                    r.blocos = pb.processar(projeto, edificio, portico=portico_da_fundacao(passo), pilares=r.pilares,
                                             processos=processos, acoes=acoes.get(passo))
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            elif passo == BROCAS:
                avisar(passo, 0, 0, "Reação na base e carga admissível das estacas broca (FundaCalc)")
                try:
                    from estructo.fundacoes.estacas import broca_carga as bcg
                    r.brocas = bcg.processar(projeto, edificio, portico=portico_da_fundacao(passo),
                                             acoes=acoes.get(passo))
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            elif passo == RADIER:
                avisar(passo, 0, 0, "Tensão no solo, recalque, flexão, cortante e punção do radier")
                try:
                    from estructo.fundacoes import radier
                    pronto = acoes.pop(passo, None)          # PG.75: calculado antes de o pórtico sair, ou com ele de volta
                    r.radiers = pronto if pronto is not None else radier.processar(projeto, edificio, portico=portico_da_fundacao(passo))
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            elif passo == METALICAS:
                avisar(passo, 0, 0, "Combinações e verificação dos perfis de aço e das soldas")
                voltar_portico()
                try:
                    from estructo.aplicacoes import soldas_do_modelo as sdm
                    r.metalicas = sdm.com_os_perfis(projeto, edificio, portico, checar=checar)
                except Cancelado:
                    raise
                except Exception as erro:            # noqa: BLE001
                    r.erros[passo] = str(erro)
            r.duracao[passo] = time.monotonic() - inicio
            falhou = passo in r.erros or (passo == VIGAS and r.erros_vigas)
            texto = r.erros.get(passo, "concluído")
            if passo == VIGAS and r.erros_vigas:
                nomes = {p.id: p.nome for p in edificio.pavimentos}
                texto = "grelha não resolvida em " + "; ".join(f"{nomes.get(k, k)} ({e})"
                                                             for k, e in r.erros_vigas.items())
            avisar(passo, 1, 1, texto, "erro" if falhou else "ok")
        resultado_portico()
        voltar_portico()
    except Cancelado:
        r.cancelado = True
        voltar_portico()                         # PG.64: os relatórios dos pilares já calculados leem o pórtico
    finally:
        if gravando_vigas is not None:
            gravando_vigas.join()
        mesas.__exit__(None, None, None)
        pm._SEGUNDA_ORDEM[0] = None          # PG.23: a 2ª ordem guardada não segura o pórtico depois do global
        for ex in (paralelo, paralelo_portico):
            if ex is None:
                continue
            if r.cancelado:                  # ES.6: o Cancelar não espera o pórtico ou a flecha em curso
                pt.encerrar_processos(ex)
            else:
                ex.shutdown(wait=True, cancel_futures=True)
        if (not r.cancelado and portico is not None and PORTICO not in r.erros and portico_da_memoria is None
                and arquivo_portico is not None and os.path.exists(arquivo_portico)):
            mg.gravar_portico_do_arquivo(k_portico, arquivo_portico)      # PG.56: o mesmo arquivo que o global leu
        if (portico is None and not r.cancelado and r.diafragmas is None and PORTICO not in r.erros and arquivo_portico is not None
                and os.path.exists(arquivo_portico) and _diafragma_com_desaprumo(projeto, edificio)):
            try:                               # PRE.23m: com as cargas verticais; sem ele, o diafragma monta as dele
                portico = _portico_do_arquivo(arquivo_portico, apagar=False)
            except Exception:                  # noqa: BLE001
                portico = None
        if arquivo_portico is not None and os.path.exists(arquivo_portico):    # PG.55: o pórtico não lido
            try:
                os.remove(arquivo_portico)
            except OSError:
                pass
    if PORTICO in r.passos and PORTICO not in r.erros and not r.cancelado and r.diafragmas is None:
        _diafragmas(projeto, edificio, r, portico)
    if portico is not None and PORTICO not in r.erros and not r.cancelado:
        guardar_portico(chave_portico, portico)      # IU.F10: o visualizador de esforços abre com ele
        if portico_da_memoria is None and arquivo_portico is None:
            mg.gravar_portico(k_portico, portico)    # PG.56: sem processos, se o pickle voltar igual
    return r


def _diafragma_com_desaprumo(projeto, edificio) -> bool:
    from estructo.lajes import diafragma_pre as dgp
    return dgp.tem_paineis(edificio) and dgp.desaprumo_ligado(projeto, edificio)


def _diafragmas(projeto, edificio, r: ResultadoGlobal, portico=None) -> None:
    """PRE.23i: o vento no diafragma das lajes de painéis pré-moldados. O que falhar vira aviso, não erro do global."""
    from estructo.lajes import diafragma_pre as dgp
    try:
        r.diafragmas = dgp.do_modelo(projeto, edificio, dgp.verificar(projeto, edificio, portico))
    except Exception as erro:                        # noqa: BLE001 (conferência à parte: não derruba o processamento)
        r.avisos_portico.append(f"diafragma da laje de painéis não verificado ({erro})")
    else:
        r.avisos_portico += dgp.avisos(r.diafragmas)


# --- pórtico para consulta (IU.F10, 05/12/2026, interface fluida) ---------------------------------------------------
# O visualizador de esforços resolvia o pórtico inteiro a cada abertura (49 s no edifício-modelo, com a janela de
# andamento). Agora: (1) o pórtico do último global ou da última consulta fica guardado pela chave do conteúdo do
# modelo (`chave_do_portico`: qualquer dado do projeto ou do edifício que não seja só desenho ou documentação muda a
# chave; a mesma regra do hash das revisões, D-16); (2) sem pórtico guardado, as grelhas da transferência vão aos
# processos de trabalho, como no global (PG.16, mesmo resultado do serial); (3) sem o enrijecido e o VTN, que só o
# dimensionamento usa. Os números mostrados são os mesmos (teste bit a bit no edifício-modelo).
_PORTICOS: dict = {}                 # chave → PorticoResolvido, do mais antigo ao mais novo
_PORTICOS_MAXIMO = 2                 # um pórtico do edifício-modelo ocupa algumas centenas de MB
_FORA_DA_CHAVE = ("edificios", "registro_ia", "revisao", "objetos_parametricos")      # N.4e: volumetria não calcula


def chave_do_portico(projeto, edificio) -> str | None:
    """O conteúdo do modelo que o pórtico usa: o hash das revisões do edifício (`revisoes.calcular_hash`: edifício sem
    desenho e documentação, critérios e norma) e os demais dados do projeto (materiais, seções, regiões, incêndio...).
    None quando o conteúdo não se converte (o pórtico não fica guardado)."""
    import hashlib
    import json
    from dataclasses import asdict, fields
    from estructo.aco import biblioteca
    from estructo.modelo import revisoes
    try:
        biblioteca.sincronizar(projeto)          # BP.1: as medidas dos perfis próprios entram na chave
        resto = {f.name: getattr(projeto, f.name) for f in fields(projeto) if f.name not in _FORA_DA_CHAVE}
        texto = json.dumps({k: asdict(v) if hasattr(v, "__dataclass_fields__") else
                            [asdict(x) if hasattr(x, "__dataclass_fields__") else x for x in v]
                            if isinstance(v, list) else v for k, v in resto.items()},
                           sort_keys=True, ensure_ascii=False, default=str)
        if edificio.conjuntos_metalicos:             # AS.9i5: as cargas do steel deck saem das macros, que ficam fora do hash das revisões
            from estructo.analitico import carga_concentrada_piso
            from estructo.modelo import cargas_steel_deck
            cargas, falhas = cargas_steel_deck.do_edificio(edificio)
            do_deck = sorted([c.apoio.id, c.apoio.ocorrencia, c.x0, c.x1, c.permanente, c.variavel] for c in cargas), falhas, carga_concentrada_piso.para_a_chave(edificio)
            texto += json.dumps(do_deck) if any(do_deck) else ""
        return (f"{edificio.id}:{revisoes.calcular_hash(projeto, _sem_o_que_a_analise_nao_le(edificio))}:"
                f"{hashlib.sha256(texto.encode('utf-8')).hexdigest()}")
    except Exception:                    # noqa: BLE001 (conteúdo que não converte: sem guardar, resolve de novo)
        return None


def _sem_o_que_a_analise_nao_le(edificio):
    """RR.12: cópia rasa do edifício com os campos dos pavimentos que o pórtico e as grelhas não leem vazios
    (`processamento.FORA_DA_ANALISE`: os cabos em planta que o «Gerar detalhamento» acrescenta depois do global). O
    original não muda."""
    import copy
    from estructo.processamento import FORA_DA_ANALISE, sem_opcoes_de_desenho
    edificio = sem_opcoes_de_desenho(edificio)
    if not any(getattr(p, c, None) for p in edificio.pavimentos for c in FORA_DA_ANALISE):
        return edificio
    leve = copy.copy(edificio)
    leve.pavimentos = []
    for p in edificio.pavimentos:
        q = copy.copy(p)
        for c in FORA_DA_ANALISE:
            if hasattr(q, c):
                setattr(q, c, [])
        leve.pavimentos.append(q)
    return leve


def guardar_portico(chave: str | None, portico) -> None:
    if chave is None or portico is None:
        return
    _PORTICOS.pop(chave, None)
    _PORTICOS[chave] = portico
    while len(_PORTICOS) > _PORTICOS_MAXIMO:
        _PORTICOS.pop(next(iter(_PORTICOS)))


def portico_guardado(projeto, edificio):
    """O pórtico guardado do modelo como está agora, ou None."""
    return _guardado(projeto, edificio, chave_do_portico(projeto, edificio))


def _guardado(projeto, edificio, chave):
    """O pórtico do modelo como está agora: o da sessão (`_PORTICOS`) ou, sem ele, o do último global guardado em disco
    com o mesmo modelo e o mesmo programa (RR.12, `memoria_global`: obra aberta de novo); o do disco passa à sessão.
    None sem nenhum."""
    if chave is None:
        return None
    if chave in _PORTICOS:
        return _PORTICOS[chave]
    portico = _portico_do_ultimo_global(projeto, edificio)
    if portico is not None:
        guardar_portico(chave, portico)
    return portico


def portico_da_sessao(projeto, edificio):
    """MET.25b: o pórtico do modelo como está agora, se já está na memória; None sem ele. Não resolve nem lê o disco."""
    return _PORTICOS.get(chave_do_portico(projeto, edificio))


def _portico_do_ultimo_global(projeto, edificio):
    """RR.12 (15/12/2026, pedido do Eng. Rodrigo: nada resolve de novo depois do global sem mudança no modelo): o
    pórtico que o global guardou em disco (PG.56) com o conteúdo exato do modelo de agora e o código de agora, ou None.
    É o mesmo objeto que o global usou e deixou em `_PORTICOS` na sessão dele (com o enrijecido e o VTN). O global o
    guarda pelo modo da rodada (pórtico num processo ou na linha principal); os dois dão o mesmo pórtico, e serve o
    que houver."""
    from estructo import memoria_global as mg
    if mg.pasta() is None:
        return None
    conteudo = mg.conteudo_do_modelo(projeto, edificio)
    for modo in ("processo", "serial"):
        _caminho, portico = mg.ler_portico(mg.chave(mg.PORTICO, conteudo, modo))
        if portico is not None:
            return portico
    return None


def esquecer_porticos() -> None:
    _PORTICOS.clear()


def portico_para_consulta(projeto, edificio, quem: str = "visualizador", processos: int | None = None, checar=None):
    """(snapshot, resultados, combinações, avisos) do pórtico para mostrar os esforços: o guardado, se o modelo não
    mudou; senão resolvido (com `processos` > 2 e grelhas na transferência, as grelhas em processos de trabalho, como
    no global) e guardado. `processos=None`: os do global (`processos_disponiveis`). `checar` (SE.10d): chamada a cada
    meio segundo enquanto os processos trabalham; a exceção dela os encerra e sobe."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    chave = chave_do_portico(projeto, edificio)
    guardado = _guardado(projeto, edificio, chave)
    if guardado is not None:
        return guardado
    if processos is None:
        processos = processos_disponiveis()
    portico = None
    if processos > 2:
        from estructo.analitico import grelha
        if grelha.grelhas_da_transferencia(edificio):
            portico = _portico_em_processos(projeto, edificio, processos, checar)
    if portico is None:
        portico = pm.portico_resolvido(projeto, edificio, quem, extras=False)
    guardar_portico(chave, portico)
    return portico


def portico_completo(projeto, edificio, quem: str = "planta de cargas"):
    """RR.10 (15/12/2026, OBRA-3): o pórtico com o enrijecido e o VTN (`extras`), para a planta de cargas: o guardado
    pelo último global (ou consulta completa), se o modelo não mudou; senão resolvido (`portico_resolvido`, como
    antes) e guardado. O guardado sem os extras (o do visualizador de esforços) não serve: a planta usa os dois."""
    from estructo.aplicacoes import pilares_do_modelo as pm
    chave = chave_do_portico(projeto, edificio)
    guardado = _guardado(projeto, edificio, chave)
    if guardado is not None and getattr(guardado, "com_extras", False):
        return guardado
    portico = pm.portico_resolvido(projeto, edificio, quem)
    guardar_portico(chave, portico)
    return portico


def portico_transferido(projeto, edificio, processos: int | None = None):
    """IU.F13: o pórtico carregado e transferido (`PorticoResolvido.transferido`) para a estabilidade global: o do
    pórtico guardado, se o modelo não mudou; senão o de `portico_para_consulta` (grelhas em processos), que fica
    guardado também para o visualizador de esforços."""
    try:
        portico = portico_para_consulta(projeto, edificio, "estabilidade", processos)
    except Exception:                    # noqa: BLE001 (a estabilidade refaz o pórtico e dá a mensagem dela)
        return None
    return getattr(portico, "transferido", None)


def _portico_em_processos(projeto, edificio, processos: int, checar=None):
    from concurrent.futures import ProcessPoolExecutor, wait
    from estructo import processos_trabalho as pt
    from estructo.vigas import processamento as pv
    pt.limitar_fios_de_algebra()
    with ProcessPoolExecutor(processos, initializer=pv.iniciar_processo, initargs=(projeto,)) as ex:
        futuro = _portico_com_grelhas_em_paralelo(ex, edificio, extras=False)
        while checar is not None and not futuro.done():
            try:
                checar()
            except BaseException:
                pt.encerrar_processos(ex)
                raise
            wait([futuro], timeout=0.5)
        return futuro.result()


def _grelhas_em_paralelo(executor, edificio, pavs, checar, avisar, grelhas: dict | None = None) -> dict:
    """PG.8: {id da planta: futuro} da grelha e das vigas de cada planta num processo de trabalho; volta quando todas
    terminam (o cancelamento é checado a cada meio segundo). A exceção de uma planta fica no futuro dela. `grelhas`
    (PG.23): {(planta, ocorrência, nível): futuro} das grelhas da transferência ao pórtico, que já rodam nos processos;
    a planta espera a dela (ocorrência 1, nível 0, a mesma chave do serial) e a recebe pronta, sem gerar, carregar e
    resolver de novo (OBRA-4: ~370 s de processador)."""
    from concurrent.futures import FIRST_COMPLETED, wait
    grelhas = grelhas or {}
    futuros = {pav.id: _planta_depois_da_grelha(executor, edificio.id, pav.id, grelhas.get((pav.id, 1, 0)),
                                                {k: grelhas[k] for k in _grelhas_de_cima(edificio, pav.id)
                                                 if k in grelhas})
               for pav in pavs}
    pendentes = set(futuros.values())
    while pendentes:
        checar()
        feitos, pendentes = wait(pendentes, timeout=0.5, return_when=FIRST_COMPLETED)
        if feitos:
            n = len(futuros) - len(pendentes)
            avisar(VIGAS, n, len(futuros), f"Grelhas e vigas dos pavimentos em paralelo ({n} de {len(futuros)})",
                   fracao=n / len(futuros))
    return futuros


def _receber_grelha(projeto, edificio, pavimento_id, futuro) -> None:
    """PG.23: põe no contexto do processo principal a grelha da transferência da planta (ocorrência 1, nível 0) que um
    processo de trabalho já resolveu, para a planta refeita com o pórtico não gerar, carregar e resolver de novo."""
    if futuro is None or not futuro.done() or futuro.cancelled() or futuro.exception() is not None:
        return
    from estructo.analitico import grelha
    grelha.guardar_grelha(projeto, edificio, pavimento_id, 1, 0, *futuro.result())


def _grelhas_de_cima(edificio, pavimento_id: str, ocorrencia: int = 1) -> list[tuple[str, int, int]]:
    """RR.39: (planta, ocorrência, 0) das grelhas que a descida dos pilares que nascem em viga nesta planta carrega
    (`pilares_nascendo.carga_de_cima`, pela `vigas.processamento.grelha_carregada`), de cima para baixo, sem repetir."""
    from estructo.analitico import pilares_nascendo as pn
    saida: list = []
    pendentes = [(pavimento_id, ocorrencia)]
    vistas = set(pendentes)
    while pendentes:
        pid, k = pendentes.pop(0)
        for pilar in pn.nascendo_na_planta(edificio, pid, k):
            for t in pn.trechos_do_pilar(edificio, pilar):
                topo = (t.topo.pavimento_id, t.topo.indice)
                if topo not in vistas:
                    vistas.add(topo)
                    saida.append(topo + (0,))
                    pendentes.append(topo)
    return saida


def _planta_depois_da_grelha(executor, edificio_id, pavimento_id, grelha_futura, de_cima: dict | None = None):
    """PG.23: o futuro de `_pavimento_no_processo` da planta, mandado ao processo quando a grelha da transferência dela
    (`grelha_futura`, ou None) termina, já com ela. Grelha que falhou: a planta segue sem ela (refaz e o erro sobe lá,
    como antes). RR.39: `de_cima` ({(planta, ocorrência, 0): futuro}, `_grelhas_de_cima`): as grelhas da transferência
    que a descida dos pilares nascendo nela carrega; a planta espera também essas e as recebe prontas (OBRA-7 sem
    pórtico: cada planta com pilar nascendo gerava, carregava e resolvia de novo as grelhas de cima, ~130 s cada)."""
    from concurrent.futures import Future
    de_cima = de_cima or {}
    if grelha_futura is None and not de_cima:
        return executor.submit(_pavimento_no_processo, edificio_id, pavimento_id)
    externo: Future = Future()

    def passar(origem, destino=externo):
        if destino.cancelled():
            return
        try:
            destino.set_result(origem.result())
        except BaseException as erro:            # noqa: BLE001 (o erro da planta fica no futuro dela)
            try:
                destino.set_exception(erro)
            except Exception:                    # noqa: BLE001 (cancelado no meio)
                pass

    def resultado(g):
        try:
            return g.result()
        except BaseException:                    # noqa: BLE001 (sem a grelha pronta, a planta gera a dela)
            return None

    esperando = [g for g in [grelha_futura, *de_cima.values()] if g is not None]
    faltam = [len(esperando)]
    trava = threading.Lock()

    def mandar(_g):
        with trava:
            faltam[0] -= 1
            if faltam[0]:
                return
        # PG.57: os processos morreram (Cancelar, falta de memória). Este aviso vem da linha de controle do executor com
        # a trava dele presa, e o `submit` abaixo esperaria a mesma trava para sempre («Cancelando…» sem fim)
        quebrado = None if _g.cancelled() else _g.exception()
        if isinstance(quebrado, BrokenExecutor):
            try:
                externo.set_exception(quebrado)
            except Exception:                    # noqa: BLE001 (cancelado no meio)
                pass
            return
        pronta = resultado(grelha_futura) if grelha_futura is not None else None
        prontas_de_cima = []
        for (pid, k, nivel), g in de_cima.items():
            r = resultado(g)
            if r is not None:
                prontas_de_cima.append((pid, k, nivel, r))
        try:
            f = executor.submit(_pavimento_no_processo, edificio_id, pavimento_id, pronta, tuple(prontas_de_cima))
        except BaseException as erro:            # noqa: BLE001 (executor encerrado: cancelamento)
            try:
                externo.set_exception(erro)
            except Exception:                    # noqa: BLE001
                pass
            return
        f.add_done_callback(passar)
    for g in esperando:
        g.add_done_callback(mandar)
    return externo


@_pt.soltando_memorias
def _pavimento_no_processo(edificio_id, pavimento_id, pronta=None, de_cima=()):
    """A grelha e as vigas de uma planta num processo de trabalho (PG.8), como no serial com processos: sem a flecha.
    `pronta` (PG.23): (grelha carregada, {caso: resultado}) da ocorrência 1, nível 0, vinda da transferência.
    `de_cima` (RR.39): [(planta, ocorrência, nível, (grelha carregada, {caso: resultado}))] das grelhas de cima que a
    descida dos pilares nascendo na planta carrega, vindas da transferência."""
    from estructo.analitico import grelha
    from estructo.vigas import processamento as pv
    projeto = pv._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    with grelha.mesas_guardadas():
        if pronta is not None:
            grelha.guardar_grelha(projeto, edificio, pavimento_id, 1, 0, *pronta)
        for (pid, k, nivel), de_uma in _abertas([(g[:3], g[3]) for g in de_cima]):
            grelha.guardar_grelha(projeto, edificio, pid, k, nivel, *de_uma)
        return _compacto(pv.processar_pavimento(projeto, edificio, pavimento_id, servico=False))


_PORTICO_DO_PROCESSO: tuple = (None, None)     # PG.53: (chave, pórtico) desempacotado uma vez por processo


def _portico_do_processo(chave, caminho):
    global _PORTICO_DO_PROCESSO
    if _PORTICO_DO_PROCESSO[0] != chave:
        _PORTICO_DO_PROCESSO = (None, None)
        _PORTICO_DO_PROCESSO = (chave, _portico_do_arquivo(caminho, apagar=False))
    return _PORTICO_DO_PROCESSO[1]


@_pt.soltando_memorias
def _refazer_no_processo(edificio_id, pavimento_id, pronta, chave, caminho):
    """PG.53: a planta com pilar que nasce em viga refeita com o pórtico (S.13c), num processo de trabalho: a mesma
    chamada do serial, com a grelha da transferência dela já pronta (PG.23)."""
    from estructo.analitico import grelha
    from estructo.vigas import processamento as pv
    projeto = pv._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    portico = _portico_do_processo(chave, caminho)
    with grelha.mesas_guardadas():
        if pronta is not None:
            grelha.guardar_grelha(projeto, edificio, pavimento_id, 1, 0, *pronta)
        return _compacto(pv.processar_pavimento(projeto, edificio, pavimento_id, servico=False, portico=portico))


@_pt.soltando_memorias
def _trocar_no_processo(edificio_id, proc, chave, caminho):
    """PG.53: o ELU das vigas da planta trocado pelo do pórtico (D-379) num processo de trabalho; devolve só as vigas
    (`trocar_pelo_portico` não mexe em mais nada do processamento da planta)."""
    from estructo.analitico import grelha
    from estructo.vigas import processamento as pv
    projeto = pv._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    portico = _portico_do_processo(chave, caminho)
    with grelha.mesas_guardadas():
        pv.trocar_pelo_portico(proc, projeto, edificio, portico)
    return _compacto(proc).vigas


def _compacto(proc):
    """PG.58: os diagramas das vigas da planta em matriz (`vigas.esforcos.DiagramaViga.compactar`), para a volta ao
    processo principal e para o tempo em que ficam guardados nele (OBRA-7: 0,86 → 0,22 GB)."""
    for vp in proc.vigas.values():
        for d in vp.esforco.diagramas if vp.esforco is not None else ():
            d.compactar()
    return proc


_CONTADOR_PORTICO = [0]


def _vigas_com_portico_em_paralelo(executor, projeto, edificio, portico, refazer, trocar, procs, grelhas_prontas,
                                   checar, arquivo: str | None = None) -> dict:
    """PG.53: {planta: futuro} das plantas `refazer` (`_refazer_no_processo`, o processamento da planta) e `trocar`
    (`_trocar_no_processo`, as vigas), nos processos de trabalho; volta quando todas terminam (cancelamento checado a
    cada meio segundo). Cada processo lê o pórtico uma vez, de `arquivo` (o de onde veio o `portico`) ou, sem ele, de um
    temporário (PG.57; antes ia empacotado em cada tarefa, uma cópia dele por tarefa na fila)."""
    if not refazer and not trocar:
        return {}
    if arquivo and os.path.exists(arquivo) and os.path.getsize(arquivo):
        return _com_portico_no_arquivo(executor, projeto, edificio, portico, refazer, trocar, procs, grelhas_prontas,
                                       checar, arquivo)
    import pickle
    import tempfile
    descritor, arquivo = tempfile.mkstemp(prefix="estructo-portico-vigas-", suffix=".pk")
    try:
        with os.fdopen(descritor, "wb") as f:
            pickle.dump(portico, f, pickle.HIGHEST_PROTOCOL)
        return _com_portico_no_arquivo(executor, projeto, edificio, portico, refazer, trocar, procs, grelhas_prontas,
                                       checar, arquivo)
    finally:
        _apagar_se_der(arquivo)


def _apagar_se_der(caminho: str) -> None:
    try:
        os.remove(caminho)
    except OSError:                              # no Windows, um processo de trabalho cancelado no meio ainda o lê
        pass


def _com_portico_no_arquivo(executor, projeto, edificio, portico, refazer, trocar, procs, grelhas_prontas, checar,
                            caminho: str) -> dict:
    """O corpo de `_vigas_com_portico_em_paralelo`, com o pórtico em `caminho`. Com memória para menos cópias do que os
    processos do `executor` (PG.57), as plantas vão a um grupo menor, só desta etapa (processos novos e limpos: no
    `executor` cada processo acabaria com a cópia dele); sem memória para duas, ficam no processo principal."""
    processos = min(len(refazer) + len(trocar), _processos_do(executor))
    cabem = _copias_do_portico(os.path.getsize(caminho), processos)
    args = (projeto, edificio, refazer, trocar, procs, grelhas_prontas, checar, caminho)
    if cabem >= processos:
        return _mandar_com_portico(executor, *args)
    if portico is None:                          # PG.58: já saiu do processo principal: pelo menos um, limpo
        cabem = max(1, cabem)
    elif cabem < 2:
        return _vigas_com_portico_aqui(projeto, edificio, portico, refazer, trocar, procs, grelhas_prontas, checar)
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    from estructo.vigas import processamento as pv
    menor = ProcessPoolExecutor(cabem, mp_context=multiprocessing.get_context("spawn"),
                                initializer=pv.iniciar_processo, initargs=(projeto,))
    try:
        futuros = _mandar_com_portico(menor, *args)
    except BaseException:
        _pt.encerrar_processos(menor)
        raise
    menor.shutdown(wait=True)
    return futuros


def _mandar_com_portico(executor, projeto, edificio, refazer, trocar, procs, grelhas_prontas, checar,
                        caminho: str) -> dict:
    """As tarefas `_refazer_no_processo` e `_trocar_no_processo` nos processos do `executor`; volta quando terminam."""
    from concurrent.futures import FIRST_COMPLETED, wait
    _CONTADOR_PORTICO[0] += 1
    chave = (os.getpid(), _CONTADOR_PORTICO[0])
    futuros = {}
    prontas = {}
    for pid in refazer:
        g = grelhas_prontas.get((pid, 1, 0))
        prontas[pid] = g.result() if (g is not None and g.done() and not g.cancelled() and g.exception() is None) \
            else None
    # RR.28 (16/12/2026): a planta maior primeiro (`processos_trabalho.maiores_primeiro`); na ordem do edifício, a 06-LAZER da OBRA-7
    # (58 s) entrava por último e terminava sozinha, com os outros processos parados (~10 s no fim do passo)
    for pid in sorted(refazer, key=lambda pid: -prontas[pid].n_barras if prontas[pid] is not None else 0):
        futuros[pid] = executor.submit(_refazer_no_processo, edificio.id, pid, prontas[pid], chave, caminho)
    for pid in _pt.maiores_primeiro(trocar, lambda pid: procs[pid].snapshot):
        futuros[pid] = executor.submit(_trocar_no_processo, edificio.id, procs[pid], chave, caminho)
    pendentes = set(futuros.values())
    try:
        while pendentes:
            checar()
            _, pendentes = wait(pendentes, timeout=0.5, return_when=FIRST_COMPLETED)
    except BaseException:
        for f in futuros.values():
            f.cancel()
        raise
    return futuros


# PG.55 (13/12/2026, item 13 do 3º ranking de desempenho): cada processo que recebe o pórtico (PG.53) guarda uma cópia
# viva dele. PG.57 (23/12/2026): vão tantas cópias quantas cabem na memória livre; sem lugar para duas, as plantas usam
# o pórtico no processo principal, uma a uma, com as mesmas chamadas de antes da PG.53 (mesmo resultado). Com os números
# em matriz (`Tabela`), o da OBRA-7 (principal, enrijecido e VTN) tem 1,05 GB empacotado e 3 GB vivo, mais o que a
# planta usa (PG.58, medido no processo de trabalho); em dicionários eram ~15 vezes.
PORTICO_VIVO_POR_EMPACOTADO = 4


def _processos_do(executor) -> int:
    return int(getattr(executor, "_max_workers", 1) or 1)


def _copias_do_portico(empacotado: int, processos: int) -> int:
    """Quantos dos `processos` podem ter uma cópia viva do pórtico (`empacotado` bytes no arquivo) na memória livre."""
    livre = _pt.memoria_livre_mb()
    if livre is None or empacotado <= 0:
        return processos
    return min(processos, int(livre * _pt.FRACAO_DA_MEMORIA_LIVRE * 2**20 // (empacotado * PORTICO_VIVO_POR_EMPACOTADO)))


def _vigas_com_portico_aqui(projeto, edificio, portico, refazer, trocar, procs, grelhas_prontas, checar) -> dict:
    """PG.55: o mesmo que `_vigas_com_portico_em_paralelo`, no processo principal (futuros já resolvidos): as plantas
    `refazer` com `processar_pavimento` e as `trocar` com `trocar_pelo_portico`, como em `_refazer_no_processo` e
    `_trocar_no_processo`."""
    from concurrent.futures import Future
    from estructo.analitico import grelha
    from estructo.vigas import processamento as pv
    futuros = {}

    def rodar(pid, conta):
        checar()
        f = Future()
        try:
            with grelha.mesas_guardadas():
                f.set_result(conta())
        except Cancelado:
            raise
        except Exception as erro:                # noqa: BLE001 (o erro da planta fica no futuro dela, como no processo)
            f.set_exception(erro)
        futuros[pid] = f

    for pid in refazer:
        g = grelhas_prontas.get((pid, 1, 0))
        pronta = g.result() if (g is not None and g.done() and not g.cancelled() and g.exception() is None) else None

        def refeita(pid=pid, pronta=pronta):
            if pronta is not None:
                grelha.guardar_grelha(projeto, edificio, pid, 1, 0, *pronta)
            return _compacto(pv.processar_pavimento(projeto, edificio, pid, servico=False, portico=portico))
        rodar(pid, refeita)
    for pid in trocar:
        def trocada(pid=pid):
            pv.trocar_pelo_portico(procs[pid], projeto, edificio, portico)
            return _compacto(procs[pid]).vigas
        rodar(pid, trocada)
    _pt.soltar_memorias_de_conta()           # as memórias de conta da troca não servem ao que vem depois
    return futuros


@_pt.soltando_memorias
def _etapa_no_processo(edificio_id, k: int):
    """PRE.10b3: a `k`-ésima etapa de montagem do pré-moldado num processo de trabalho."""
    from estructo.aplicacoes import etapas_no_calculo as ec
    from estructo.vigas import processamento as pv
    projeto = pv._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    return ec.num_processo(projeto, edificio, edificio.pre_moldado.etapas[k])


@_pt.soltando_memorias
def _portico_no_processo(edificio_id, prontas=(), extras: bool = True, arquivo: str | None = None,
                         grelhas_em: str | None = None, hiperestatico_em: str | None = None, vigas: bool = False,
                         etapas_em: str | None = None):
    """O pórtico resolvido num processo de trabalho (iniciado com `vigas.processamento.iniciar_processo`). `prontas`
    (PG.16): [((planta, ocorrência, nível), (grelha carregada, {caso: resultado}))] calculadas em outros processos.
    `arquivo` (PG.55): o pórtico vai para esse arquivo e volta `PorticoEmArquivo` (o processo principal fecha este
    processo antes de lê-lo: os dois pórticos, o daqui e o recebido, nunca ficam vivos juntos).
    `grelhas_em` (RR.25): as `prontas` chegam depois, nesse arquivo (`_esperar_grelhas`): o pórtico se monta e se
    carrega enquanto as grelhas rodam nos outros processos.
    `hiperestatico_em` (RR.26): o hiperestático das RPUs de cada planta, feito nos processos das grelhas
    (`_hiperestatico_no_processo`), chega nesse arquivo depois das grelhas e entra no contexto antes do pórtico pedir.
    `vigas` (PG.57): o global faz as vigas depois; a 2ª ordem delas vai pronta (`_segunda_ordem_das_vigas`).
    `etapas_em` (PRE.10b3): as etapas de montagem, feitas nos processos das grelhas, chegam nesse arquivo."""
    from estructo.aplicacoes import etapas_no_calculo as ec
    from estructo.aplicacoes import pilares_do_modelo as pm
    from estructo.vigas import processamento as pv
    from estructo.analitico import grelha
    projeto = pv._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    if isinstance(prontas, bytes):               # PG.55: empacotadas, para a lista viva não ficar presa nos argumentos
        import pickle
        prontas = pickle.loads(prontas)
    with grelha.mesas_guardadas(), ec.recebendo(etapas_em):     # PG.7: as grelhas da transferência leem o mesmo pórtico das mesas
        for (pav_id, k, nivel), (snap, res) in _abertas(prontas):
            grelha.guardar_grelha(projeto, edificio, pav_id, k, nivel, snap, res)
        prontas = snap = res = None              # PG.55: soltas depois da transferência (`soltar_grelhas`)

        def receber():
            if grelhas_em:
                for (pav_id, k, nivel), (s_, r_) in _abertas(_esperar_grelhas(grelhas_em)):
                    grelha.guardar_grelha(projeto, edificio, pav_id, k, nivel, s_, r_)
            if hiperestatico_em:
                from estructo.lajes import hiperestatico as hp
                feitos = _esperar_grelhas(hiperestatico_em)
                for pav in edificio.pavimentos:
                    if feitos.get(pav.id):
                        novos, resolvidas = _portico_do_arquivo(feitos[pav.id])
                        hp.guardar_novos(projeto, edificio, pav, novos)
                        grelha.guardar_resolvidas(resolvidas)       # a descida dos pilares (RR.24 na transferência)
                feitos = novos = resolvidas = None
        antes = receber if (grelhas_em or hiperestatico_em) else None
        if arquivo is None:
            portico = pm.portico_resolvido(projeto, edificio, "processamento global", extras=extras,
                                           soltar_grelhas=True, antes_das_grelhas=antes)
            if vigas:
                _segunda_ordem_das_vigas(projeto, edificio, portico)
            return portico
        from estructo.aplicacoes import portico_em_etapas
        portico_em_etapas.resolvido(projeto, edificio, "processamento global", extras, antes, arquivo,
                                    _segunda_ordem_das_vigas if vigas else None)
    return PorticoEmArquivo(arquivo)


def _segunda_ordem_das_vigas(projeto, edificio, portico) -> None:
    """PG.57 (23/12/2026): os fatores de 2ª ordem das vigas (`segunda_ordem.do_projeto` e `dos_auxiliares`) ficam no
    pórtico antes de ele ir ao arquivo. Cada processo das vigas os calculava de novo, com a memória de milhões de
    estações (OBRA-7: ~2 GB e alguns minutos em cada um). Os mesmos números; se falham, falham lá como antes."""
    from estructo.analitico import estabilidade as es
    from estructo.vigas import processamento as pv
    from estructo.vigas import segunda_ordem as so
    if not pv.esforcos_do_portico(projeto, edificio):
        return
    try:
        so.do_projeto(projeto, edificio, portico)
        so.dos_auxiliares(projeto, edificio, portico)
    except Exception:                            # noqa: BLE001 (a planta refaz a conta e o erro sobe nela)
        pass
    if hasattr(portico, es.CACHE_FAVT):          # memória da conta: não vai ao arquivo
        delattr(portico, es.CACHE_FAVT)


ESPERA_DAS_GRELHAS = 0.1               # RR.25: s entre as olhadas do processo do pórtico ao arquivo das grelhas


ESPERA_DO_ARQUIVO_PRESO = 15.0         # VI.11b2: s de insistência num arquivo que outro programa segura


def _insistir(acao):
    """VI.11b2: no Windows o antivírus (ou o indexador) segura por instantes o arquivo recém-gravado, e abrir ou renomear
    dá PermissionError (EST-OP-PROTENDIDAS-5P, 22/12/2026: o pórtico do global caiu por isso). Tenta de novo por
    `ESPERA_DO_ARQUIVO_PRESO`; depois, o erro sobe."""
    fim = time.monotonic() + ESPERA_DO_ARQUIVO_PRESO
    while True:
        try:
            return acao()
        except PermissionError:
            if time.monotonic() >= fim:
                raise
            time.sleep(ESPERA_DAS_GRELHAS)


def _esperar_atento(futuros, checar) -> None:
    """PRE.10b3: espera as etapas de montagem sem deixar de atender o Cancelar."""
    from concurrent.futures import wait
    faltam = set(futuros)
    while faltam:
        checar()
        faltam = wait(faltam, timeout=0.2).not_done


def _esperar_grelhas(caminho: str) -> list:
    """RR.25: as grelhas da transferência que `_portico_com_grelhas_em_paralelo` grava em `caminho` quando todas
    terminam (`_entregar_grelhas`); a falha de uma delas chega no lugar e sobe aqui. Sem o processo principal (pai
    morto), desiste."""
    import pickle
    while not os.path.exists(caminho):
        if _pt.programa_morto():
            raise RuntimeError("processo principal encerrado antes das grelhas")
        time.sleep(ESPERA_DAS_GRELHAS)
    try:
        with _insistir(lambda: open(caminho, "rb")) as f:
            entrega = pickle.load(f)
    finally:
        try:
            os.remove(caminho)
        except OSError:
            pass
    if isinstance(entrega, BaseException):
        raise entrega
    return entrega


def _entregar_grelhas(caminho: str, conteudo) -> None:
    """RR.25: grava as grelhas (ou a exceção) para o processo do pórtico; o nome final só aparece com o arquivo
    inteiro (gravado ao lado e renomeado)."""
    import pickle
    temporario = caminho + ".parcial"
    try:
        dados = pickle.dumps(conteudo, pickle.HIGHEST_PROTOCOL)
    except Exception as erro:                    # noqa: BLE001 (exceção que não se empacota: vai o texto dela)
        dados = pickle.dumps(RuntimeError(str(erro) or type(erro).__name__), pickle.HIGHEST_PROTOCOL)
    with open(temporario, "wb") as f:
        f.write(dados)
    _insistir(lambda: os.replace(temporario, caminho))


class PorticoEmArquivo(str):
    """PG.55: o caminho do arquivo com o pórtico que um processo de trabalho gravou (`_portico_no_processo`)."""


def _portico_do_arquivo(caminho: str, apagar: bool = True):
    import pickle
    try:
        with _insistir(lambda: open(caminho, "rb")) as f:
            return pickle.load(f)
    finally:
        if apagar:
            try:
                os.remove(caminho)
            except OSError:
                pass


VEZES_O_PORTICO = 12
MEMORIA_PARA_FLECHAS_MB = 6000         # PG.55: abaixo disso livre, o pórtico sai do processo principal nas flechas


def _soltar_portico(portico, arquivo) -> bool:
    """PG.55 (flechas) e PG.58 (vigas com o pórtico): o pórtico pode sair do processo principal enquanto os outros
    trabalham: há o arquivo dele para voltar e falta memória livre (`MEMORIA_PARA_FLECHAS_MB`, ou `VEZES_O_PORTICO` o
    arquivo dele: o da OBRA-7, de 1,2 GB, sai com menos de 14 GB livres; reler leva ~8 s). Verdadeiro: quem chama solta a
    referência e o relê depois; o pórtico relido é o mesmo arquivo de onde veio o que estava na memória."""
    if portico is None or not arquivo or not os.path.exists(arquivo):
        return False
    livre = _pt.memoria_livre_mb()
    return livre is not None and livre < max(MEMORIA_PARA_FLECHAS_MB, VEZES_O_PORTICO * os.path.getsize(arquivo) / 2**20)


def _acoes_nas_fundacoes(projeto, edificio, portico, passos) -> dict:
    """PG.64 (24/12/2026): {passo: o que ele lê do pórtico} das fundações do plano, com o pórtico ainda na memória e a 2ª
    ordem dos pilares já feita (a mesma conta, que cada fundação repetia depois de reler o pórtico). A que falha fica de
    fora: o passo dela relê o pórtico e o erro sai nele, como antes. PG.75: o radier lê a laje inteira dentro do pórtico, não
    só a base dos pilares; como leva poucos segundos com a 2ª ordem pronta, sai daqui já dimensionado (sem isso, o passo dele
    recebia o pórtico vazio e resolvia outro: 601 s e o pico do global na OBRA-7)."""
    from estructo.fundacoes.blocos import processamento as pb
    from estructo.fundacoes.estacas import broca_carga as bcg
    from estructo.fundacoes.sapatas import processamento as ps
    saida = {}
    for passo, modulo in ((SAPATAS, ps), (BLOCOS, pb), (BROCAS, bcg)):
        if passo in passos:
            try:
                saida[passo] = modulo.acoes_do_portico(projeto, edificio, portico)
            except Exception:                    # noqa: BLE001 (o passo da fundação repete a conta e mostra o erro)
                pass
    if RADIER in passos:
        from estructo.fundacoes import radier
        try:
            saida[RADIER] = radier.processar(projeto, edificio, portico=portico)
        except Exception:                        # noqa: BLE001 (o passo do radier repete a conta e mostra o erro)
            pass
    return saida


def _recalques_do_edificio(projeto, edificio, portico, r) -> None:
    """SE.10: a bacia de recalques do edifício só com sapatas (e radier), que não muda o pórtico. Com blocos sobre estacas ou tubulões ela sai da janela da
    interação, que resolve o edifício com eles."""
    from estructo.fundacoes.interacao import bacia, modelo_conjunto
    if modelo_conjunto.tem_fundacao_profunda(edificio):
        return
    try:
        modelo = modelo_conjunto.calcular(projeto, edificio, lambda _p, _e: portico, etapas=False)
        if modelo.rasas:
            bacia.dos_pilares(modelo)
        r.recalques = modelo
    except Exception as erro:                    # noqa: BLE001 (a bacia não derruba o dimensionamento das sapatas)
        r.avisos_portico.append(f"bacia de recalques não calculada ({erro})")


class GrelhaPronta:
    """PG.57 (23/12/2026): o par (grelha carregada, {caso: resultado}) de um processo de trabalho, empacotado até quem o
    usa o desempacotar (`grelha, resultados = pronta`). O processo principal guarda as grelhas da transferência até o fim
    das vigas e só as repassa: abertas, ocupavam na OBRA-7 ~4 vezes o que ocupam empacotadas. Cada abertura dá objetos
    novos (guardar o par aberto onde a identidade importa)."""
    __slots__ = ("dados", "n_barras")

    def __init__(self, snap, resultados):
        import pickle
        self.dados, self.n_barras = pickle.dumps((snap, resultados), pickle.HIGHEST_PROTOCOL), len(snap.barras)

    def __iter__(self):
        import pickle
        return iter(pickle.loads(self.dados))


class GrelhaRepetida:
    """PG.74 (24/12/2026): a grelha de um andar igual a outro de baixo da mesma planta (`analitico.grelha_repetida`), no
    lugar da `GrelhaPronta`: o processo de trabalho devolve só a ocorrência `de`, e o principal põe em `base` a
    `GrelhaPronta` dela (`_com_a_de_origem`). Aberta, dá o mesmo par."""
    __slots__ = ("de", "ocorrencia", "z", "base")

    def __init__(self, de: int, ocorrencia: int, z: float):
        self.de, self.ocorrencia, self.z, self.base = de, ocorrencia, z, None

    @property
    def n_barras(self) -> int:
        return self.base.n_barras

    def da(self, snap, resultados) -> tuple:
        from estructo.analitico import grelha_repetida as gr
        nova = gr.copia(snap, self.ocorrencia, self.z)
        return nova, {caso: gr.do_resultado(r, nova) for caso, r in resultados.items()}

    def __iter__(self):
        return iter(self.da(*self.base))


def _abertas(prontas):
    """PG.74: [(chave, (grelha, {caso: resultado}))] das `prontas` [(chave, par ou grelha empacotada)], com cada grelha de
    origem aberta uma vez só: os andares iguais dividem os números dela na memória."""
    origens = {id(g.base) for _c, g in prontas if isinstance(g, GrelhaRepetida)}
    feitas: dict = {}
    for chave, g in prontas:
        repetida = isinstance(g, GrelhaRepetida)
        base = g.base if repetida else g
        if id(base) not in origens:
            yield chave, tuple(g)
            continue
        if id(base) not in feitas:
            feitas[id(base)] = tuple(base)
        yield chave, (g.da(*feitas[id(base)]) if repetida else feitas[id(base)])


def _com_a_de_origem(lista, futs) -> list:
    """PG.74: os futuros das grelhas da transferência (`futs`, na ordem de `lista`) para quem as espera: o do andar
    repetido termina quando a grelha de origem também terminou, já com ela. A falha da origem é a dele."""
    from concurrent.futures import Future
    por_chave = dict(zip(lista, futs))

    def ligar(chave, fut) -> Future:
        externo: Future = Future()

        def por(valor=None, erro=None):
            try:
                externo.set_exception(erro) if erro is not None else externo.set_result(valor)
            except Exception:                    # noqa: BLE001 (cancelado no meio)
                pass

        def pronta(f):
            try:
                r = f.result()
            except BaseException as erro:        # noqa: BLE001 (vai a quem espera a grelha)
                return por(erro=erro)
            if not isinstance(r, GrelhaRepetida):
                return por(r)

            def com_a_base(f_base):
                try:
                    r.base = f_base.result()
                except BaseException as erro:    # noqa: BLE001
                    return por(erro=erro)
                por(r)
            por_chave[(chave[0], r.de, chave[2])].add_done_callback(com_a_base)
        fut.add_done_callback(pronta)
        return externo
    return [ligar(c, f) if c[1] > 1 else f for c, f in zip(lista, futs)]


@_pt.soltando_memorias
def _grelha_no_processo(edificio_id, pavimento_id, ocorrencia, nivel):
    """PG.16: uma grelha da transferência (carregada e com os casos resolvidos) num processo de trabalho. PG.74: a do
    andar igual a um de baixo volta como `GrelhaRepetida`, sem ser gerada."""
    from estructo.analitico import grelha
    from estructo.analitico import grelha_repetida as gr
    from estructo.vigas import processamento as pv
    projeto = pv._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    with grelha.mesas_guardadas():
        de = gr.representante_no_processo(projeto, edificio, pavimento_id, ocorrencia, nivel)
        if de != ocorrencia:
            return GrelhaRepetida(de, ocorrencia, gr.cota(edificio, pavimento_id, ocorrencia))
        return GrelhaPronta(*grelha.resolver_grelha_completa(projeto, edificio, pavimento_id, ocorrencia, nivel))


@_pt.soltando_memorias
def _hiperestatico_no_processo(edificio_id, pavimento_id, prontas, saida: str):
    """RR.26: (alterações das RPUs da planta que o `pavimento_efetivo` do pórtico faz, `hiperestatico.
    novos_do_processamento`; grelhas que a conta resolveu, `grelha.resolvidas_aqui`), ou None sem nada a calcular,
    com as grelhas da transferência no contexto como no processo do pórtico. As resolvidas (a descida dos pilares que
    nascem, D-995) vão junto porque a transferência do pórtico as reaproveitava (RR.24; sem elas, +12 s na OBRA-7).
    `prontas`: a lista [((planta, ocorrência, nível), (grelha, {caso: resultado}))] ou o arquivo com ela. O par vai
    direto ao arquivo `saida` (devolve o caminho; ~5 s a menos na OBRA-7 do que voltar pelo processo principal)."""
    from estructo.analitico import grelha
    from estructo.lajes import hiperestatico as hp
    from estructo.vigas import processamento as pv
    projeto = pv._PROJETO_DO_PROCESSO
    edificio = next(e for e in projeto.edificios if e.id == edificio_id)
    if isinstance(prontas, str):
        import pickle
        with open(prontas, "rb") as f:
            prontas = pickle.load(f)
    with grelha.mesas_guardadas():
        for (pav_id, k, nivel), (snap, res) in _abertas(prontas):
            grelha.guardar_grelha(projeto, edificio, pav_id, k, nivel, snap, res)
        prontas = snap = res = None
        pav = next(p for p in edificio.pavimentos if p.id == pavimento_id)
        novos = hp.novos_do_processamento(projeto, edificio, pav)
        if novos is None:
            return None
        import pickle
        with open(saida, "wb") as f:
            pickle.dump((novos, grelha.resolvidas_aqui()), f, pickle.HIGHEST_PROTOCOL)
        return saida


def _plantas_do_hiperestatico(edificio) -> list:
    """RR.26: as plantas com RPU sem o «Calcular hiperestático», as que o pórtico calcula (`pavimento_efetivo`)."""
    from estructo.lajes import hiperestatico as hp
    return [p.id for p in edificio.pavimentos if getattr(p, "rpus", None) and hp._sem_calculo(p)]


def _hiperestatico_em_paralelo(ex, edificio, lista, resultados, dados: bytes | None, caminho: str) -> dict:
    """RR.26: o hiperestático de cada planta (`_plantas_do_hiperestatico`) num processo de trabalho, com as grelhas da
    transferência prontas (`resultados`, na ordem de `lista`; `dados`, elas empacotadas), entregue ao processo do
    pórtico em `caminho` ({planta: arquivo com (alterações, grelhas resolvidas) ou None}). A planta sem pilar nascendo leva só a grelha dela; a com
    pilar nascendo (a descida lê as grelhas de cima, D-995) lê todas de um arquivo. Planta que falha vai como None
    (o pórtico refaz e o erro, se houver, sobe lá como antes). Devolve o que entregou (quem chama apaga, depois do
    pórtico, os arquivos que ele não leu)."""
    import pickle
    import tempfile

    from estructo.vigas import processamento as pv
    todas = None
    futs = {}
    try:
        for pid in _plantas_do_hiperestatico(edificio):
            descritor, saida = tempfile.mkstemp(prefix="estructo-hiperestatico-planta-", suffix=".pk")
            os.close(descritor)
            propria = [(g, r) for g, r in zip(lista, resultados) if tuple(g) == (pid, 1, 0)]
            if propria and not pv.tem_pilar_nascendo(edificio, pid):
                futs[pid] = (ex.submit(_hiperestatico_no_processo, edificio.id, pid, propria, saida), saida)
                continue
            if todas is None:
                descritor, todas = tempfile.mkstemp(prefix="estructo-grelhas-hp-", suffix=".pk")
                with os.fdopen(descritor, "wb") as f:
                    f.write(dados if dados is not None else
                            pickle.dumps(list(zip(lista, resultados)), pickle.HIGHEST_PROTOCOL))
            futs[pid] = (ex.submit(_hiperestatico_no_processo, edificio.id, pid, todas, saida), saida)
        feitos = {}
        for pid, (f, _saida) in futs.items():
            try:
                feitos[pid] = f.result()
            except Exception:                    # noqa: BLE001 (o pórtico refaz a planta e o erro sobe lá)
                feitos[pid] = None
    except Exception:                            # noqa: BLE001 (sem o hiperestático daqui, o pórtico faz como antes)
        feitos = {}
    finally:
        _apagar(todas, *(saida for _f, saida in futs.values() if saida not in feitos.values()))
    _entregar_grelhas(caminho, feitos)
    return feitos


def _apagar(*caminhos) -> None:
    for c in caminhos:
        if c and os.path.exists(c):
            os.remove(c)


def _portico_cedo(processos: int) -> bool:
    """RR.25: o processo do pórtico começa junto com as grelhas só com um processador lógico sobrando para ele (além
    do principal e dos `processos` de trabalho). Na nuvem, 4 processadores e 3 processos: o pórtico cedo atrasava as
    grelhas em ~24 s e o global não ganhava nada (OBRA-7, 15/12/2026)."""
    return (os.cpu_count() or 1) >= processos + 2


def _portico_com_grelhas_em_paralelo(ex, edificio, extras: bool = True, ex_portico=None, arquivo: str | None = None,
                                     cedo: bool = False, vigas: bool = False):
    """PG.16 (29/11/2026): as grelhas da transferência ao pórtico, cada uma num processo de trabalho, e depois o pórtico
    num processo com elas prontas (antes, o processo do pórtico gerava e resolvia todas as grelhas uma a uma: no
    edifício de teste do TQS, 80 % do tempo dele). As mesmas chamadas, só distribuídas; o resultado é o do serial.
    Devolve um Future com o resultado de `_portico_no_processo`. `ex_portico` (PG.55): o executor do pórtico (senão,
    o mesmo das grelhas); `arquivo`: o pórtico volta por ele (`_portico_no_processo`)."""
    import threading
    from concurrent.futures import Future
    from estructo.analitico import grelha
    lista = grelha.grelhas_da_transferencia(edificio)
    futs = _com_a_de_origem(lista, [ex.submit(_grelha_no_processo, edificio.id, *g) for g in lista])
    externo: Future = Future()
    externo.grelhas = dict(zip(lista, futs))     # PG.23: as plantas das vigas esperam a delas e a recebem pronta

    # RR.25 (15/12/2026): com o processo do pórtico à parte e `cedo` (`_portico_cedo`), ele começa já (monta e carrega
    # o pórtico, ~30 s na OBRA-7, enquanto as grelhas rodam) e recebe as grelhas por arquivo quando todas terminam;
    # as mesmas chamadas
    import tempfile

    def _nome_livre(prefixo):
        descritor, nome = tempfile.mkstemp(prefix=prefixo, suffix=".pk")
        os.close(descritor)
        os.remove(nome)                          # o processo do pórtico espera o nome aparecer
        return nome
    caminho = None
    futuro_portico = None
    # RR.26 (15/12/2026): com o pórtico num processo à parte, o hiperestático das RPUs que ele calcularia (~32 s na
    # OBRA-7, no caminho crítico) sai nos processos das grelhas, parados enquanto o pórtico se monta e se carrega
    caminho_hp = _nome_livre("estructo-hiperestatico-") if (
        ex_portico is not None and _plantas_do_hiperestatico(edificio)) else None
    # PRE.10b3: as etapas de montagem nos processos das grelhas, depois delas; o do pórtico as recebe por arquivo. Com RPUs, não: ficariam na
    # frente do hiperestático delas, que está no caminho crítico
    from estructo.aplicacoes import etapas_no_calculo as ec
    caminho_et = _nome_livre("estructo-etapas-") if (
        ex_portico is not None and extras and not caminho_hp and ec.nos_processos(edificio)) else None
    if caminho_et and ec.anunciar(caminho_et):
        etapas = externo.etapas = [ex.submit(_etapa_no_processo, edificio.id, k) for k in range(len(edificio.pre_moldado.etapas))]
        entrega = threading.Thread(target=ec.entregar, args=(caminho_et, etapas), name="etapas-pre10b3", daemon=True)
        entrega.start()

        def limpar():                            # o pórtico que falhou ou foi cancelado antes de ler deixa o arquivo
            entrega.join()
            ec.apagar_entrega(caminho_et)
        externo.add_done_callback(lambda _f: threading.Thread(target=limpar, daemon=True).start())
    if ex_portico is not None and cedo:
        caminho = _nome_livre("estructo-grelhas-")
        futuro_portico = ex_portico.submit(_portico_no_processo, edificio.id, (), extras, arquivo, caminho,
                                           caminho_hp, vigas, caminho_et)

    def seguir():
        try:
            import pickle
            if futuro_portico is not None:
                try:
                    resultados = [f.result() for f in futs]
                except BaseException as erro:    # noqa: BLE001 (a falha vai ao processo do pórtico, que a sobe)
                    _entregar_grelhas(caminho, erro)
                    try:
                        futuro_portico.result()
                    except BaseException:        # noqa: BLE001 (o erro que vale é o das grelhas)
                        pass
                    finally:
                        _apagar(caminho, caminho_hp)
                    raise
                _entregar_grelhas(caminho, list(zip(lista, resultados)))
                feitos = {}
                try:
                    if caminho_hp:
                        feitos = _hiperestatico_em_paralelo(ex, edificio, lista, resultados, None, caminho_hp)
                    resultados = None
                    r = futuro_portico.result()
                finally:                         # o pórtico que falhou antes de ler deixa os arquivos
                    _apagar(caminho, caminho_hp, *feitos.values())
            else:
                resultados = [f.result() for f in futs]
                prontas = pickle.dumps(list(zip(lista, resultados)), pickle.HIGHEST_PROTOCOL)
                futuro = (ex_portico or ex).submit(_portico_no_processo, edificio.id, prontas, extras, arquivo,
                                                   None, caminho_hp, vigas, caminho_et)
                feitos = {}
                try:
                    if caminho_hp:
                        feitos = _hiperestatico_em_paralelo(ex, edificio, lista, resultados, prontas, caminho_hp)
                    resultados = prontas = None
                    r = futuro.result()
                finally:
                    _apagar(caminho_hp, *feitos.values())
        except BaseException as erro:            # noqa: BLE001 (o erro vai para quem espera o pórtico)
            if not externo.cancelled():
                try:
                    externo.set_exception(erro)
                except Exception:                # noqa: BLE001 (cancelado no meio)
                    pass
            return
        if not externo.cancelled():
            try:
                externo.set_result(r)
            except Exception:                    # noqa: BLE001 (cancelado no meio)
                pass
    threading.Thread(target=seguir, name="portico-pg16", daemon=True).start()
    return externo


def _textos_das_lajes_no_global(projeto, edificio) -> bool:
    """PG.34: o critério `lajes_textos_otimizados_no_global` (padrão: não, o arranjo fino fica para o detalhamento)."""
    from estructo import criterios as cr
    return bool(cr.valor_efetivo("lajes_textos_otimizados_no_global", getattr(projeto, "criterios", ()) or (),
                                 edificio.norma, edificio=edificio.id).valor)


def _guardar_esforcos_das_lajes(projeto, edificio, portico, falhou: bool = False) -> None:
    """D-2739 e D-3944: os esforços da punção e das lajes pelo pórtico do global, guardados no projeto (os processos de
    trabalho recebem o projeto, não o pórtico). Sem o pórtico à mão e sem erro nele (planta isolada pela memória do global), o guardado em
    disco. O que falha fica com a grelha, com aviso."""
    from estructo.lajes import do_portico as ldp
    from estructo.puncao import do_portico as dp
    for modulo in (dp, ldp):
        if not modulo.vale_no_edificio(projeto, edificio) or modulo.em_dia(projeto, edificio):
            continue
        if portico is None and not falhou:
            modulo.garantir(projeto, edificio)
        else:
            modulo.guardar(projeto, edificio, None if falhou else portico)


def _detalhar(projeto, edificio, grupos, r: ResultadoGlobal, avisar, checar, processos: int = 1) -> None:
    """Passo de detalhamento: os documentos dos tipos dos grupos escolhidos, com o que o global calculou. Um tipo que
    falha vira aviso e não para os outros (como o Detalhar elementos). Com `r.pavimento` (G.9), só os da planta."""
    from estructo.aplicacoes import detalhar as dt
    tipos = tipos_a_detalhar(grupos)
    docs, avisos, falhas = [], [], []
    grelhas = dict(r.vigas)
    pavimentos = frozenset({r.pavimento}) if r.pavimento else None
    lances = getattr(r.pilares, "resultados", None) or {}      # (pilar_id, lance) → resultado
    if pavimentos is not None:
        nomes = dt.pilares_do_pavimento(edificio, pavimentos)
        ids = {p.id for p in edificio.pilares if p.nome in nomes}
        lances = {k: x for k, x in lances.items() if k[0] in ids}
    das_lajes = {k: g for k, g in grelhas.items() if pavimentos is None or k in pavimentos}
    from contextlib import ExitStack

    from estructo.aplicacoes import laje_desenho as ld
    from estructo.aplicacoes import vigas_do_modelo as vm
    from estructo.pilares import armacao_modelo as am

    with ExitStack() as pilha:
        pilha.enter_context(am.tracionadas_guardadas())   # PG.25: tração nas barras uma vez por lance, em paralelo
        # GD.2: a viga protendida sai do global só com a passiva e a tarja «CABOS NÃO GERADOS»; os cabos, no «Gerar
        # detalhamento» (etapa Protensão)
        pilha.enter_context(vm.sem_cabos())
        if "lajes" in tipos and not _textos_das_lajes_no_global(projeto, edificio):
            # PG.34 (Eng. Rodrigo, 11/12/2026): plantas de lajes sem o arranjo fino dos textos; o engenheiro otimiza
            # depois as que quiser («Otimizar textos das lajes»)
            pilha.enter_context(ld.textos_rapidos())
        ex = None
        # G.9: uma planta só não paga a abertura dos processos, a não ser com os pilares para fazer ao lado
        if (processos > 1 and "lajes" in tipos and (pavimentos is None or "pilares" in tipos)
                and any(p.lajes and p.id in das_lajes for p in edificio.pavimentos)):
            # PG.27: as plantas de lajes de cada pavimento começam já, nos processos de trabalho, enquanto os outros
            # tipos saem aqui; a tração das barras dos pilares vai aos mesmos processos
            from concurrent.futures import ProcessPoolExecutor

            from estructo.processos_trabalho import limitar_fios_de_algebra
            from estructo.vigas import processamento as pv
            limitar_fios_de_algebra()
            ex = pilha.enter_context(ProcessPoolExecutor(processos, initializer=pv.iniciar_processo,
                                                         initargs=(projeto,)))
            pilha.enter_context(ld.encomendadas(ld.encomendar(edificio, das_lajes, ex)))
        for k, tipo in enumerate(tipos):
            checar()
            avisar(DETALHAR, k, len(tipos), f"Detalhando: {dt.ROTULOS[tipo]}")
            try:
                if tipo == "pilares" and lances:
                    am.guardar_tracionadas(list(lances.values()), processos, executor=ex)
                d, a = dt.gerar(projeto, edificio, (tipo,), pilares=r.pilares, sapatas=r.sapatas, blocos=r.blocos,
                                grelhas=grelhas, muros=r.muros, cortinas=r.cortinas, lajes=r.lajes,
                                pavimentos=pavimentos, piscinas=r.piscinas, escadas=r.escadas, radiers=r.radiers, diafragmas=r.diafragmas)
            except Exception as erro:                # noqa: BLE001 (um tipo que falha não derruba os outros)
                avisos.append(f"{dt.ROTULOS[tipo]}: detalhamento não gerado ({erro})")
                falhas.append(tipo)
                continue
            docs += d
            avisos += a
    r.detalhes, r.tipos_detalhados, r.avisos_detalhes, r.tipos_com_falha = docs, tipos, avisos, tuple(falhas)
    avisar(DETALHAR, len(tipos), len(tipos), f"{len(docs)} detalhe(s) gerado(s)")
