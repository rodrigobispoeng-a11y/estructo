"""Q.4c: envoltória das reações por estaca sobre as combinações, com a combinação que governa (proposta, seção 6).
Sem Qt; kN.

Para cada combinação, as reações vêm do método escolhido (R1 Nokkentved ou R2 rígido de 6 GL). Por estaca, a envoltória
guarda a maior compressão e a maior tração, cada uma com a combinação de origem. A verificação geotécnica (G1, carga
admissível da NBR 6122:2022) usa as combinações características (D-205). Com vento ou desaprumo, a admissível é
multiplicada pelo `fator_horizontal`, que vale 1,0 até a D-201 ser respondida (hipótese conservadora). A taxa é
R/adm, e a combinação crítica é a de maior taxa, que pode não ser a de maior R.
Efeito de grupo (G3, `geotecnia.py`): a soma das reações de cada combinação característica contra η·Σadm
(Converse-Labarre), com o mesmo `fator_horizontal`.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.fundacoes.blocos.cargas import CARACTERISTICA, Combinacao
from estructo.fundacoes.blocos.contrato import Bloco
from estructo.fundacoes.blocos.geotecnia import verificar_grupo
from estructo.fundacoes.blocos.reacoes import ResultadoReacoes, rigido_6gl


@dataclass(frozen=True)
class EnvoltoriaEstaca:
    id: str
    r_max: float
    comb_max: str
    r_min: float
    comb_min: str
    taxa: float | None              # maior R/adm na geotecnia (compressão ou tração); None sem admissível
    comb_critica: str
    situacao: str                   # "OK", "NÃO ATENDE" ou "-" (sem admissível ou sem característica)


@dataclass(frozen=True)
class ResultadoEnvoltoria:
    estacas: tuple[EnvoltoriaEstaca, ...]
    por_combinacao: dict            # nome da combinação -> ResultadoReacoes
    avisos: tuple[str, ...]
    grupo_taxa: float | None = None # ΣR/(η·Σadm) na combinação característica crítica (G3)
    grupo_comb: str = ""

    def estaca(self, id_: str) -> EnvoltoriaEstaca:
        return next(e for e in self.estacas if e.id == id_)


def calcular(bloco: Bloco, combinacoes: list[Combinacao], metodo=rigido_6gl,
             fator_horizontal: float = 1.0, criterios=None) -> ResultadoEnvoltoria:
    """`criterios` (`blocos.criterios.ParametrosBlocos`, opcional) traz espaçamento, borda e a escolha da eficiência
    de grupo do catálogo; o `fator_horizontal` explícito vale quando não há critérios."""
    if criterios is not None:
        fator_horizontal = criterios.fator_horizontal
        if metodo is rigido_6gl:
            metodo = criterios.reacoes()
    if not combinacoes:
        raise ValueError("sem combinações para a envoltória")
    res: dict[str, ResultadoReacoes] = {}
    avisos: list[str] = []
    for c in combinacoes:
        r = metodo(bloco, c.carregamento)
        res[c.nome] = r
        avisos += [f"{c.nome}: {a}" for a in r.avisos]
    saida = []
    for est in bloco.estacas:
        rmax, cmax, rmin, cmin = -math.inf, "", math.inf, ""
        taxa, critica = None, ""
        for c in combinacoes:
            n = res[c.nome].reacao(est.id).normal
            if n > rmax:
                rmax, cmax = n, c.nome
            if n < rmin:
                rmin, cmin = n, c.nome
            if c.finalidade != CARACTERISTICA:
                continue
            f = fator_horizontal if c.com_horizontal else 1.0
            adm = est.adm_compressao if n >= 0 else est.adm_tracao
            if adm is None:
                if n < 0 and est.adm_compressao is not None:          # tração sem admissível informada: não atende
                    t = math.inf
                else:
                    continue
            else:
                t = abs(n) / (adm * f)
            if taxa is None or t > taxa:
                taxa, critica = t, c.nome
        situacao = "-" if taxa is None else ("OK" if taxa <= 1.0 + 1e-9 else "NÃO ATENDE")
        saida.append(EnvoltoriaEstaca(est.id, rmax, cmax, rmin, cmin, taxa, critica, situacao))
    caracteristicas = {c.nome: [res[c.nome].reacao(e.id).normal / (fator_horizontal if c.com_horizontal else 1.0)
                                for e in bloco.estacas]
                       for c in combinacoes if c.finalidade == CARACTERISTICA}
    extra = {} if criterios is None else dict(espacamento_min_d=criterios.espacamento_min_d,
                                              folga_borda=criterios.folga_borda, eficiencia=criterios.eficiencia_grupo)
    gtaxa, gcomb, gav = verificar_grupo(bloco, caracteristicas, **extra)
    avisos += gav
    return ResultadoEnvoltoria(tuple(saida), res, tuple(dict.fromkeys(avisos)), gtaxa, gcomb)
