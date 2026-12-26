"""Processos de trabalho do processamento global sem travar a máquina (relato do Eng. Rodrigo, 23/11/2026). Sem Qt.

Relato: «o processamento global está demorado e causou o completo travamento do sistema (qualquer outro aplicativo
aberto travou)». Causas no código de 22/11 (PR #571), todas de uso de recurso, nenhuma de cálculo:

1. Um processo de trabalho por processador lógico, e cada um com a biblioteca de álgebra linear do numpy/scipy
   (OpenBLAS) abrindo outra vez um fio por processador lógico: N processos × N fios disputando N processadores.
2. Os processos de trabalho na prioridade normal do Windows, a mesma da área de trabalho e dos outros programas.
3. Nenhum limite pela memória: cada processo recebe o projeto inteiro e monta grelha e pórtico; com muitos processos
   a memória física acaba, o Windows passa a paginar no disco e a máquina toda para.

O que muda aqui (D-560): o número de processos é o dos processadores lógicos menos um (fica um para a tela e para o
sistema), limitado pela memória livre; cada processo de trabalho roda com UM fio de álgebra linear e em prioridade
abaixo do normal (ociosa desde 28/11/2026, D-980). Com a prioridade baixa, os processadores continuam todos ocupados quando a máquina está livre
(pedido de 22/11, «utilizando todos os processadores»), mas qualquer outro programa passa na frente.
O resultado do cálculo não muda (as mesmas chamadas, em outro processo).
"""
from __future__ import annotations

import contextlib
import os
import sys
from concurrent.futures import InvalidStateError
from concurrent.futures.process import BrokenProcessPool

# Memória reservada por processo de trabalho (D-560): o processo leva o interpretador, numpy, scipy, o projeto e uma
# grelha ou os lances de pilar. Medido em 24/11/2026 no edifício-modelo: pico de 204 MB por processo nas grelhas e
# 122 MB nos pilares; reserva-se o dobro do maior, arredondado.
MEMORIA_POR_PROCESSO_MB = 400
# Teto de processos (Eng. Rodrigo, 24/11/2026: com 6 processos no Predator o global caiu à metade e a máquina seguiu
# respondendo normalmente; «vamos fazer isso»).
PROCESSOS_MAXIMO = 6
# Fração da memória física livre que o global pode ocupar; o resto fica para o sistema e os outros programas.
FRACAO_DA_MEMORIA_LIVRE = 0.6

# Bibliotecas de álgebra linear: um fio por processo de trabalho (o paralelismo já vem dos processos).
VARIAVEIS_FIOS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
                  "NUMEXPR_NUM_THREADS")

# D-980 (Eng. Rodrigo, 28/11/2026, cartão «Prioridade ociosa»: «sem comprometer completamente o uso do PC durante o
# processamento»): os processos de trabalho rodam na prioridade ociosa, só com o processador que os outros programas
# deixam livre; com a máquina parada, o tempo é o mesmo. A linha de cálculo do processo principal segue na normal (ela
# segura o GIL que a janela de andamento precisa; ociosa, a janela congelaria com a máquina ocupada).
IDLE_PRIORITY_CLASS = 0x00000040           # Windows, SetPriorityClass
NICE_OCIOSO = 19                           # POSIX: a menor prioridade


def memoria_livre_mb() -> float | None:
    """Memória física livre em MB, ou None se não der para ler (aí só o número de processadores limita)."""
    try:
        if sys.platform == "win32":
            import ctypes

            class _Estado(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            estado = _Estado()
            estado.dwLength = ctypes.sizeof(_Estado)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(estado)):
                return None
            return estado.ullAvailPhys / 2**20
        with open("/proc/meminfo", encoding="ascii") as f:
            for linha in f:
                if linha.startswith("MemAvailable:"):
                    return int(linha.split()[1]) / 1024
    except (OSError, ValueError, AttributeError):
        return None
    return None


def memoria_deste_processo_mb() -> float | None:
    """Memória residente (working set) deste processo em MB, ou None se não der para ler. EM.14: um processo de
    trabalho que recebe o projeto inteiro ocupa perto disso (OBRA-7: 2,3 GB o principal, ~2,1 GB cada um)."""
    import ctypes
    try:
        if sys.platform == "win32":
            from ctypes import wintypes

            class _Contadores(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                            ("PeakPagefileUsage", ctypes.c_size_t)]
            c = _Contadores()
            c.cb = ctypes.sizeof(_Contadores)
            # RR.4 (15/12/2026, Emitir na OBRA-3): bibliotecas próprias com os tipos declarados. Com o
            # `ctypes.windll` (compartilhado) e o GetCurrentProcess devolvendo HANDLE, o pseudo-handle -1 vinha como
            # 0xFFFF...FFFF e o GetProcessMemoryInfo sem `argtypes` o recusava («OverflowError: int too long to
            # convert»), derrubando o Emitir no Windows.
            k32 = _kernel32()
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
            psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Contadores), wintypes.DWORD]
            if not psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
                return None
            return c.WorkingSetSize / 2**20
        with open("/proc/self/statm", encoding="ascii") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20
    except (OSError, ValueError, AttributeError, ctypes.ArgumentError):
        return None             # a leitura que falha não derruba quem pergunta (a emissão segue sem a conta da memória)


# EM.16 (metas do Eng. Rodrigo no cartão de 14/12/2026): a emissão usa no máximo 3 GB além da obra aberta. Cada processo
# de trabalho da emissão leva o modelo e refaz plantas. EM.20 (14/12/2026): sem os documentos da obra (cada tarefa leva
# os da folha), medido ~0,8 × a memória da janela com a obra aberta (OBRA-7: 0,9 GB aberta, processos de ~690 MB; com a
# obra inteira eram 1,0 a 1,2 GB, 1,3 ×).
MEMORIA_EXTRA_DA_EMISSAO_MB = 3000
PROCESSO_DA_EMISSAO_POR_PRINCIPAL = 0.8


def processos_da_emissao(processos: int, memoria_livre: float | None, principal: float | None) -> int:
    """EM.16: os processos da emissão: `processos` limitado pela memória livre (`processos_pela_memoria`) e pela meta
    de `MEMORIA_EXTRA_DA_EMISSAO_MB` além da obra aberta, com cada processo estimado em
    `PROCESSO_DA_EMISSAO_POR_PRINCIPAL` × a memória deste processo (`principal`); nunca menos de 1."""
    if not principal:
        return processos_pela_memoria(processos, memoria_livre, principal)
    cada = PROCESSO_DA_EMISSAO_POR_PRINCIPAL * float(principal)
    n = processos_pela_memoria(processos, memoria_livre, cada)
    return max(1, min(n, int(MEMORIA_EXTRA_DA_EMISSAO_MB // cada)))


def processos_pela_memoria(processos: int, memoria_livre: float | None, por_processo: float | None) -> int:
    """EM.14: `processos` limitado a `FRACAO_DA_MEMORIA_LIVRE` × memória livre / memória de cada um (sem leitura de
    uma delas, `processos` como está); nunca menos de 1."""
    if memoria_livre is None or not por_processo:
        return max(1, int(processos))
    return max(1, min(int(processos), int(memoria_livre * FRACAO_DA_MEMORIA_LIVRE // por_processo)))


def numero_de_processos(processadores: int | None, memoria_mb: float | None) -> int:
    """Processos de trabalho do global: processadores lógicos menos um, até `PROCESSOS_MAXIMO`, limitado por
    `FRACAO_DA_MEMORIA_LIVRE` × memória livre / `MEMORIA_POR_PROCESSO_MB`; nunca menos de 1."""
    n = min(PROCESSOS_MAXIMO, max(1, (processadores or 1) - 1))
    if memoria_mb is not None:
        n = min(n, int(memoria_mb * FRACAO_DA_MEMORIA_LIVRE // MEMORIA_POR_PROCESSO_MB))
    return max(1, n)


# Número fixo escolhido nas Configurações (Eng. Rodrigo, 24/11/2026: o Predator informa só cerca de 1,7 GB livres, e a
# regra automática caía para 2 processos; com 6 a máquina seguiu respondendo normalmente). 0 = automático.
PROCESSOS_FIXOS = tuple(range(1, 16))


def processos_escolhidos(fixo: int, processadores: int | None, memoria_mb: float | None) -> int:
    """Processos do global: `fixo` (1 a 15, Configurações › Desempenho) usado como está, sem olhar a memória livre;
    0 ou fora da faixa = regra automática de `numero_de_processos`."""
    if fixo in PROCESSOS_FIXOS:
        return int(fixo)
    return numero_de_processos(processadores, memoria_mb)


def limitar_fios_de_algebra() -> None:
    """Um fio de álgebra linear nos processos que este processo abrir (as variáveis passam ao filho na criação; o
    processo principal já carregou o numpy e não muda). Valor já definido pelo usuário é respeitado."""
    for v in VARIAVEIS_FIOS:
        os.environ.setdefault(v, "1")


_FIOS_DO_OPENBLAS: list | None = None        # [(ler, mudar)] de cada OpenBLAS do numpy e do scipy; lido uma vez


def _controles_do_openblas() -> list:
    """As funções que leem e mudam o número de fios do OpenBLAS que veio no pacote do numpy e no do scipy (cada um traz o
    seu). Vazio se não for esse o pacote instalado: aí vale o número de fios que estiver."""
    global _FIOS_DO_OPENBLAS
    if _FIOS_DO_OPENBLAS is not None:
        return _FIOS_DO_OPENBLAS
    import ctypes
    import importlib.util
    saida = []
    for pacote in ("numpy", "scipy"):
        raiz = os.path.dirname(importlib.util.find_spec(pacote).origin)
        pasta = raiz + ".libs"
        for nome in sorted(os.listdir(pasta)) if os.path.isdir(pasta) else ():
            if "openblas" not in nome.lower():
                continue
            try:
                lib = ctypes.CDLL(os.path.join(pasta, nome))         # já carregada pelo pacote: a mesma
            except OSError:
                continue
            for sufixo in ("64_", ""):
                ler = getattr(lib, f"scipy_openblas_get_num_threads{sufixo}", None)
                mudar = getattr(lib, f"scipy_openblas_set_num_threads{sufixo}", None)
                if ler is not None and mudar is not None:
                    ler.restype, mudar.argtypes, mudar.restype = ctypes.c_int, [ctypes.c_int], None
                    saida.append((ler, mudar))
                    break
    _FIOS_DO_OPENBLAS = saida
    return saida


@contextlib.contextmanager
def um_fio_de_algebra():
    """PG.61: um fio de álgebra linear enquanto dura a conta, no processo que for. Em sistemas pequenos (a treliça de um
    bloco) os fios do OpenBLAS gastam mais tempo se esperando do que somando (3 a 5 vezes mais lento num bloco de 9
    estacas), e o último algarismo muda com o número de fios: com um só, o resultado é o mesmo em qualquer máquina, no
    processo principal ou num processo de trabalho."""
    controles = _controles_do_openblas()
    antes = [ler() for ler, _ in controles]
    for _, mudar in controles:
        mudar(1)
    try:
        yield
    finally:
        for (_, mudar), n in zip(controles, antes):
            mudar(n)


def _kernel32():
    """kernel32 com os tipos declarados: sem eles o ctypes passa o HANDLE de 64 bits como int de 32 e a chamada falha
    em silêncio (CI de 24/11/2026: GetPriorityClass devolvia 0)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.GetCurrentProcess.argtypes = []
    k32.SetPriorityClass.restype = wintypes.BOOL
    k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.GetPriorityClass.restype = wintypes.DWORD
    k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
    return k32


def prioridade_atual() -> int:
    """Classe de prioridade do processo atual (Windows) ou o nice (POSIX)."""
    if sys.platform == "win32":
        k32 = _kernel32()
        return int(k32.GetPriorityClass(k32.GetCurrentProcess()))
    return os.nice(0)


# Com esta variável em "1" os processos de trabalho ficam na prioridade normal. Só a suíte de testes liga (conftest):
# lá os processos do global disputam a máquina com os outros testes em paralelo, todos na prioridade normal, e abaixo
# do normal quase não recebem processador (CI de 24/11/2026 parado 21 min em 93 % e cortado no limite de 1 h).
VARIAVEL_PRIORIDADE_NORMAL = "ESTRUCTO_PRIORIDADE_NORMAL"


def baixar_prioridade() -> bool:
    """Põe o processo atual na prioridade ociosa (D-980). Devolve se conseguiu (falha não impede o cálculo)."""
    if os.environ.get(VARIAVEL_PRIORIDADE_NORMAL) == "1":
        return False
    try:
        if sys.platform == "win32":
            k32 = _kernel32()
            return bool(k32.SetPriorityClass(k32.GetCurrentProcess(), IDLE_PRIORITY_CLASS))
        atual = os.nice(0)
        if atual < NICE_OCIOSO:
            os.nice(NICE_OCIOSO - atual)
        return True
    except (OSError, AttributeError):
        return False


def esquecer_executores_herdados() -> None:
    """PG.55: no processo filho (fork), esquece os `ProcessPoolExecutor` do pai. O filho herda o registro deles
    (`concurrent.futures.process._threads_wakeups`) e, ao sair, acorda cada um tomando a trava dele; se uma linha do pai
    segurava essa trava no instante do fork (dois executores vivos ao mesmo tempo: plantas e pórtico), o filho travava
    para sempre na saída, e o `shutdown` do pai com ele. Os executores do pai não são do filho: nada a acordar."""
    from concurrent.futures import process
    process._threads_wakeups.clear()


def congelar_herdados() -> None:
    """PG.59 (23/12/2026): no processo filho, o coletor de lixo do Python deixa de percorrer o que já existia (o que veio
    do pai no fork). Cada passada completa escreve em todos os objetos e, com isso, o Linux copiava para o filho a memória
    inteira do pai: nos pilares da OBRA-7, com o principal em 8 GB, dois processos chegaram a 9,8 GB cada. Só muda quem
    o coletor visita; o que o filho cria continua sendo recolhido. No Windows o filho nasce vazio e quase nada muda."""
    import gc
    import multiprocessing
    if multiprocessing.parent_process() is not None:
        gc.freeze()


@contextlib.contextmanager
def sem_copiar_o_principal():
    """PG.59: enquanto os filhos (fork) usam a memória do principal, o coletor de lixo dele também não a percorre: a
    primeira passada completa copiava ~1,5 GB na OBRA-7. No fim volta tudo ao coletor. Só no Linux; no Windows os
    filhos não partilham memória com o principal."""
    import gc
    if not sys.platform.startswith("linux"):
        yield
        return
    gc.collect()
    gc.freeze()
    try:
        yield
    finally:
        gc.unfreeze()


def preparar_processo_de_trabalho() -> None:
    """Chamada no início de todo processo de trabalho do global (os `initializer` dos `ProcessPoolExecutor`)."""
    esquecer_executores_herdados()
    congelar_herdados()
    baixar_prioridade()
    try:                                   # se o numpy já veio carregado antes das variáveis, limita agora
        from threadpoolctl import threadpool_limits  # opcional; não está no requirements
        threadpool_limits(1)
    except ImportError:
        pass


# PG.55 (13/12/2026, item 13 do 3º ranking de desempenho): as memórias de conta do pórtico e das grelhas (texto do hash
# por item, `analitico.contrato`; geometria, rigidez e dados dos elementos do solver; eixos locais do snapshot) ficavam
# presas no processo de trabalho depois de cada tarefa, até o limite delas (400 mil itens no hash, 20 mil matrizes no
# solver), com os objetos analíticos da grelha que já tinha sido entregue. OBRA-7: os processos parados enquanto o
# pórtico resolvia seguravam 2,3 a 2,8 GB cada, e o processo do pórtico morria por falta de memória. Cada tarefa monta
# a grelha ou o pórtico dela (objetos novos): nada guardado de uma tarefa servia à seguinte. As memórias são só
# atalhos de conta (a mesma conta refeita dá o mesmo número): soltá-las não muda nenhum resultado.
def soltar_memorias_de_conta() -> None:
    """Esvazia as memórias de conta do processo e devolve ao sistema a memória livre (no Linux, `malloc_trim`)."""
    import gc
    from estructo.analitico import contrato
    from estructo.analitico.solver import nucleo, snapshot
    contrato._ITENS.clear()
    contrato._PEDACOS.clear()
    nucleo.soltar_memorias_grandes()
    for memo in (nucleo._MEMORIA_GEOMETRIA, nucleo._MEMORIA_RIGIDEZ, nucleo._MEMORIA_ELEMENTOS, snapshot._MEMORIA_EIXOS):
        memo.clear()
    gc.collect()
    devolver_memoria()


def devolver_memoria() -> None:
    """Devolve ao sistema a memória que o processo já soltou (no Linux, `malloc_trim`; o Windows devolve sozinho os
    vetores grandes)."""
    if sys.platform.startswith("linux"):
        try:
            import ctypes
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except (OSError, AttributeError):
            pass


def programa_morto() -> bool:
    """O processo que abriu este já terminou (falso no próprio programa). PRE.10b3: vale também quando ele morreu antes da pergunta, e no
    Windows, onde `os.getppid` devolve o mesmo número depois da morte dele."""
    import multiprocessing
    pai = multiprocessing.parent_process()
    if pai is None:
        return False
    if os.name == "posix":                       # com fork, os irmãos herdam o aviso do pai e o `is_alive` não o vê morrer
        try:
            os.kill(pai.pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            pass
    return not pai.is_alive()


def soltando_memorias(tarefa):
    """Decorador das tarefas dos processos de trabalho: `soltar_memorias_de_conta` no fim de cada uma (PG.55)."""
    import functools

    @functools.wraps(tarefa)
    def envolvida(*args, **kwargs):
        try:
            return tarefa(*args, **kwargs)
        finally:
            soltar_memorias_de_conta()
    return envolvida


def encerrar_processos(executor) -> None:
    """Fecha o `ProcessPoolExecutor` sem esperar o trabalho em curso (ES.6, 28/11/2026: no Cancelar do processamento
    global, o `shutdown(wait=True)` esperava o pórtico ou a flecha que já rodava num processo, e a janela de andamento
    ficava em «Cancelando…» por minutos). Cancela o que está na fila, termina os processos de trabalho e
    solta a linha de controle do executor. O resultado do que foi interrompido é
    descartado (quem cancela não usa). `_processes` é interno do `concurrent.futures` (o Python 3.14 traz
    `terminate_workers`, que este usa quando existe)."""
    pendentes = dict(getattr(executor, "_pending_work_items", None) or {})
    linha = getattr(executor, "_executor_manager_thread", None)                # o `shutdown` solta as duas referências
    resultados = getattr(executor, "_result_queue", None)
    terminar = getattr(executor, "terminate_workers", None)
    if terminar is not None:
        terminar()
    else:
        _terminar_processos(executor)
    if linha is not None and resultados is not None:
        _soltar_linha_de_controle(linha, resultados)
    # No Windows a linha de controle pode sair sem marcar o futuro da tarefa interrompida (falha no Predator,
    # 28/11/2026): quem espera um futuro depois do Cancelar não pode ficar preso, então todo futuro termina aqui.
    for item in pendentes.values():
        futuro = getattr(item, "future", None)
        if futuro is not None and not futuro.done():
            futuro.cancel()
            if not futuro.done():
                try:
                    futuro.set_exception(BrokenProcessPool("processo de trabalho encerrado pelo Cancelar"))
                except InvalidStateError:
                    pass


def _soltar_linha_de_controle(linha, resultados, limite: float = 2.0) -> None:
    """CN.3 (26/12/2026): com os processos já terminados, faz a linha de controle do executor parar de esperar resultado; volta
    quando ela termina, ou em `limite` segundos. O processo terminado no meio da escrita deixa a linha lendo um resto que não
    vem, e o Python, que a espera ao sair, não encerrava. O pipe só dá fim de arquivo quando ninguém mais pode escrever: este
    processo também tem a ponta de escrita, que se fecha aqui. No Windows pode sobrar outra, que o `multiprocessing` guarda neste
    processo para um filho que ainda está abrindo e fica perdida se ele é terminado antes de a buscar: lá, a leitura é cancelada
    (repetida, porque a linha pode ainda não ter chegado a ela)."""
    resultados._writer.close()
    if sys.platform != "win32":
        linha.join(limite)
        return
    import ctypes
    from ctypes import wintypes
    cancelar = ctypes.WinDLL("kernel32").CancelIoEx
    cancelar.argtypes, cancelar.restype = [wintypes.HANDLE, ctypes.c_void_p], wintypes.BOOL
    leitura = resultados._reader.fileno()
    for _ in range(max(1, round(limite / 0.05))):
        linha.join(0.05)
        if not linha.is_alive():
            return
        cancelar(leitura, None)


def _terminar_processos(executor) -> None:
    processos = list((getattr(executor, "_processes", None) or {}).values())
    executor.shutdown(wait=False, cancel_futures=True)
    for p in processos:
        if p.is_alive():
            p.terminate()
    for p in processos:
        p.join(5.0)


def maiores_primeiro(ids, grelha_de) -> list:
    """RR.28 (16/12/2026): `ids` com a grelha maior (`grelha_de(id)`, um snapshot ou None, contado pelas barras) antes,
    a ordem original no empate: com os processos de trabalho livres, a tarefa mais longa começa logo e não fica sozinha
    no fim (a regra «maior tarefa primeiro», LPT, de Graham, «Bounds on multiprocessing timing anomalies», SIAM J. Appl.
    Math. 17, 1969). Só a ordem de início muda; cada tarefa e o resultado dela são os mesmos."""
    def barras(i):
        g = grelha_de(i)
        return len(getattr(g, "barras", ()) or ()) if g is not None else 0
    return sorted(ids, key=lambda i: -barras(i))
