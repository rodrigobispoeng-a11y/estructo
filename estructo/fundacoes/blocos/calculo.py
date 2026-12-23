"""Q.2b6: cálculo completo de um bloco sobre as combinações, sem tela (o mesmo caminho do visualizador do Q.8a).

Reações e envoltória com a geotecnia (`envoltoria.calcular`, G1 e G3) e, em cada combinação ELU, a treliça B3
(`bielas.montar`/`resolver`), a verificação dos nós e das ancoragens (`nos.verificar`, Q.5f) e as armaduras
complementares com a pressão de contato (`complementares.calcular`, Q.6a). Nada é recusado em silêncio: o motivo de
cada recusa fica no resultado, para a Central de avisos (`central.avisos_de_blocos`). Sem Qt; kN, m, kPa.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.fundacoes.blocos import bielas as bt
from estructo.fundacoes.blocos import comparacao as cmp
from estructo.fundacoes.blocos import complementares as cp
from estructo.fundacoes.blocos import envoltoria as ev
from estructo.fundacoes.blocos import fendilhamento as fd
from estructo.fundacoes.blocos import geotecnia as gt
from estructo.fundacoes.blocos import nos as vn
from estructo.fundacoes.blocos.cargas import ELU, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.reacoes import ForaDoDominio

TG_MIN_RASA = math.tan(math.radians(25.0))   # D-2590: ACI 318-19, 23.2.7 (ângulo mínimo entre a biela e o tirante)


@dataclass(frozen=True)
class ResultadoCombinacao:
    """Uma combinação ELU: a treliça e as verificações, ou o motivo da recusa (`erro`, com a etapa)."""
    combinacao: str
    trelica: bt.ResultadoBT | None = None
    nos: vn.ResultadoNos | None = None
    complementares: cp.Complementares | None = None
    erro: str | None = None                 # "bielas e tirantes: ...", "nós e ancoragem: ..." etc.
    comparacao: cmp.Quadro | None = None    # Q.3f: R1 a R4 lado a lado (só com a rigidez das estacas informada)
    # Q.6g: fendilhamento sob cada pilar conferido com a pele (D-652), só no bloco com vários pilares
    fendilhamento: tuple = ()


@dataclass(frozen=True)
class ResultadoBloco:
    """Bloco calculado. `erro_reacoes`: as reações não saíram (estaqueamento sem solução); aí não há envoltória."""
    bloco: Bloco
    envoltoria: ev.ResultadoEnvoltoria | None
    combinacoes: tuple[ResultadoCombinacao, ...] = ()
    erro_reacoes: str | None = None
    tg_min: float = bt.TG_MIN               # o critério usado na treliça (para a leitura dos ângulos)
    grupo: gt.EfeitoGrupo | None = None     # geometria do estaqueamento: espaçamento e borda pelo critério (D-242)
    momento_nao_absorvido: str = "travamento"   # critério D-210 usado ("travamento" ou "recusar")


def com_gama_n(carga, gama_n: float):
    """D-704: o carregamento com os esforços dos pilares multiplicados por γn (o peso próprio também, se houver)."""
    if gama_n == 1.0:
        return carga
    return replace(carga, esforcos={k: v * gama_n for k, v in carga.esforcos.items()},
                   fator_peso_proprio=carga.fator_peso_proprio * gama_n,
                   fator_solo=None if carga.fator_solo is None else carga.fator_solo * gama_n)


def _trelica(bloco, carga, reac, arranques, crit, solucao):
    """A treliça B3 da combinação. D-2073 (OBRA-7, BE27): se a topologia automática é mecanismo ou não tem solução só
    com bielas comprimidas, uma segunda tentativa liga cada nó do pilar também à estaca mais próxima quase sob ele
    (`bielas.montar(..., diretas=True)`); os blocos que já resolviam não mudam. Se ainda não fecha, a força horizontal não
    absorvida vai às vigas de travamento (D-2078) e, por último, se o critério permite, entram bielas até 25° (D-2590)."""
    try:
        return bt.resolver(bt.montar(bloco, carga, reac, arranques=arranques, **crit.trelica(bloco)), bloco, solucao)
    except ForaDoDominio as erro:
        if "mecanismo" not in str(erro) and "sem solução" not in str(erro):
            raise
        try:
            return bt.resolver(bt.montar(bloco, carga, reac, arranques=arranques, diretas=True, **crit.trelica(bloco)),
                               bloco, solucao)
        except ForaDoDominio:
            pass
        res = _sem_forca_horizontal(bloco, carga, reac, arranques, crit, solucao)
        if res is None:
            res = _bielas_rasas(bloco, carga, reac, arranques, crit, solucao)
        if res is None:
            raise erro from None
        return res


def _sem_forca_horizontal(bloco, carga, reac, arranques, crit, solucao):
    """D-2078 (OBRA-7, BE49/BE59: 2 estacas em linha com Mx grande): a força horizontal que as estacas verticais não
    absorvem ia às cabeças das estacas e criava, com a do topo, um binário que as estacas em linha não equilibram.
    Aqui ela vai às vigas de travamento no topo do bloco, com o momento (D-210), fora da treliça. None se não há essa
    força ou se a treliça continua sem solução."""
    if not any(abs(f) > 1e-9 for f in reac.nao_absorvido_forca[:2]):
        return None
    sem_v = replace(carga, esforcos={p: replace(e, Vx=0.0, Vy=0.0) for p, e in carga.esforcos.items()})
    try:
        res = bt.resolver(bt.montar(bloco, sem_v, crit.reacoes()(bloco, sem_v), arranques=arranques, diretas=True,
                                    **crit.trelica(bloco)), bloco, solucao)
    except ForaDoDominio:
        return None
    fx, fy = reac.nao_absorvido_forca[:2]
    return _com_aviso(res, f"força horizontal não absorvida (Fx = {fx:.1f}, Fy = {fy:.1f} kN) levada às vigas de "
                           "travamento no topo do bloco, fora da treliça (D-2078)")


def _bielas_rasas(bloco, carga, reac, arranques, crit, solucao):
    """D-2590: no bloco baixo e muito carregado o braço da treliça encolhe (z = d − x/2, D-706) e as bielas do nó do
    pilar até as estacas vizinhas caem logo abaixo de tg θ = 0,57 (22.3.1): cada nó fica só com a estaca do seu canto e
    um momento pequeno já não tem caminho. Última tentativa, só com o critério `blocos_bielas_rasas` (obra importada do
    TQS, que arma esse bloco): bielas até 25° (ACI 318-19, 23.2.7), com o ângulo apontado. None com o critério desligado
    (recusa da D-247 e subida da altura automática, D-428) ou se a treliça continua sem solução."""
    if not crit.bielas_rasas:
        return None
    args = crit.trelica(bloco)
    limite = args["tg_min"]
    args["tg_min"] = TG_MIN_RASA
    try:
        res = bt.resolver(bt.montar(bloco, carga, reac, arranques=arranques, diretas=True, **args), bloco, solucao)
    except ForaDoDominio:
        return None
    return _com_aviso(res, f"treliça só fecha com bielas abaixo de tg θ = {limite:.2f} (22.3.1), aceitas até 25° "
                           "(D-2590): bloco baixo para a carga, conferir a altura")


def _com_aviso(res, aviso: str):
    return replace(res, modelo=replace(res.modelo, avisos=tuple(res.modelo.avisos) + (aviso,)),
                   avisos=tuple(res.avisos) + (aviso,))


def calcular_bloco(bloco: Bloco, combinacoes: list[Combinacao], criterios=None,
                   solucao: str | None = None, arranques: dict | None = None) -> ResultadoBloco:
    """`criterios`: `blocos.criterios.ParametrosBlocos` (valores efetivos); sem eles, os do catálogo. `arranques`: id
    do pilar no contrato → `ArranquePilar` no sistema do bloco (Q.5d3; no global, `arranque.do_processamento`)."""
    from estructo.fundacoes.blocos.criterios import parametros
    crit = parametros() if criterios is None else criterios
    solucao = crit.solucao_trelica if solucao is None else solucao
    extra = dict(tg_min=crit.tg_min, momento_nao_absorvido=crit.momento_nao_absorvido,
                 grupo=gt.efeito_grupo(bloco, crit.espacamento_min_d, crit.folga_borda, crit.embutimento_min,
                                       crit.altura_min) if bloco.estacas else None)
    # RuntimeError: iteração sem convergir nas reações (estacas sem tração) ou na treliça; vira recusa com o motivo,
    # para um bloco não derrubar o processamento inteiro
    try:
        env = ev.calcular(bloco, combinacoes, metodo=crit.reacoes(), criterios=crit)
    except (ForaDoDominio, ValueError, RuntimeError) as erro:
        return ResultadoBloco(bloco, None, (), str(erro), **extra)
    saida = []
    # Q.3f: o quadro comparativo precisa da rigidez das estacas (D-207); sem ela, R3 e R4 não se aplicam
    compara = all(e.k_axial() is not None for e in bloco.estacas)
    sem_tracao = frozenset(e.id for e in bloco.estacas) if crit.estacas_sem_tracao else frozenset()
    pele = (cp.pele_do_bloco(bloco, **{k: v for k, v in crit.complementares().items() if k != "fracao_distribuicao"})
            if len(bloco.pilares) >= 2 else None)
    for c in combinacoes:
        if c.finalidade != ELU:
            continue
        quadro = cmp.quadro(bloco, c.carregamento, sem_tracao) if compara else None
        # D-704: γn (critério blocos_gama_n, padrão 1,2 como o TQS) sobre os esforços de cálculo do dimensionamento;
        # as reações e a geotecnia (envoltória acima) ficam sem ele
        so_pilares = com_gama_n(replace(c.carregamento, com_peso_proprio=False), crit.gama_n)
        # Q.6g (D-652, conferir primeiro com a pele): só no bloco com vários pilares e sem depender da treliça (o
        # bloco flexível costuma não ter treliça); a pele é a das faces, pela geometria (Araújo, 2012)
        fend = tuple(fd.conferir(bloco, fd.calcular(bloco, so_pilares), pele.as_face)) if pele is not None else ()
        try:
            reac = crit.reacoes()(bloco, so_pilares)
            res = _trelica(bloco, so_pilares, reac, arranques, crit, solucao)
        except (ForaDoDominio, ValueError, RuntimeError) as erro:
            saida.append(ResultadoCombinacao(c.nome, erro=f"bielas e tirantes: {erro}", comparacao=quadro,
                                             fendilhamento=fend))
            continue
        nos = compl = None
        erros = []
        try:
            nos = vn.verificar(res, bloco, **crit.ancoragem())
        except (ForaDoDominio, ValueError, RuntimeError) as erro:
            erros.append(f"nós e ancoragem: {erro}")
        try:
            compl = cp.calcular(res, bloco, carga=so_pilares, **crit.complementares())
        except (ForaDoDominio, ValueError, RuntimeError) as erro:
            erros.append(f"armaduras complementares: {erro}")
        saida.append(ResultadoCombinacao(c.nome, res, nos, compl, "; ".join(erros) or None, quadro, fend))
    return ResultadoBloco(bloco, env, tuple(saida), None, **extra)
