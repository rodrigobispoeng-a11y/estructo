"""O steel deck que muda de uma repetição do piso para outra, no serviço das vigas (AS.9i8, D-4228). Sem Qt.

A flecha e a fissuração saem da grelha da primeira ocorrência da planta. O steel deck é lançado por cota: pode estar só em outra ocorrência, ou ser mais
pesado nela. Para cada ocorrência com outras cargas de steel deck, os casos que o recebem se repetem na mesma grelha com as cargas dela, e cada combinação se
repete com esses casos: vale a pior."""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace

from estructo.analitico import contrato as ct
from estructo.analitico.combinacoes import TIPO_DO_CASO
from estructo.modelo import cargas_steel_deck as csd

CASOS = ("Permanente", "Variável")
MOTIVO = "carga_steel_deck"                    # o das cargas dele na grelha (`cargas._steel_deck`)
MARCA = " (ocorrência {k} do piso)"
CARGAS = ("cargas", "cargas_concentradas", "cargas_nodais", "cargas_de_superficie", "engastamentos", "deformacoes_impostas")


@dataclass(frozen=True)
class Outras:
    """A grelha com os casos das outras ocorrências."""
    snapshot: ct.AnalysisSnapshot
    resultados: dict
    trocas: tuple[tuple[int, dict[str, str]], ...]         # (ocorrência, {caso: o caso dela})
    concentrada: tuple | None = None                       # a carga concentrada nesta grelha (`carga_concentrada_piso.na_grelha_das_vigas`), resolvida uma vez

    def repetidas(self, combinacoes) -> list:
        """Cada uma das `combinacoes` com os casos de cada uma das outras ocorrências."""
        return [replace(c, nome=c.nome + MARCA.format(k=k), parcelas=tuple((troca.get(q, q), f) for q, f in c.parcelas))
                                for k, troca in self.trocas for c in combinacoes if any(q in troca for q, _f in c.parcelas)]

    def por_ocorrencia(self, combinacoes) -> list[tuple[int, list]]:
        """(ocorrência, as `combinacoes` com os casos dela), com os mesmos nomes e com as que não mudam."""
        return [(k, [replace(c, parcelas=tuple((troca.get(q, q), f) for q, f in c.parcelas)) for c in combinacoes]) for k, troca in self.trocas]


def na_ocorrencia_de(c, outra):
    """A combinação `c` com os casos da ocorrência do piso que a combinação `outra` usa."""
    marca = next((q.removeprefix(CASOS[0]) for q, _f in outra.parcelas if q.startswith(CASOS[0] + MARCA.split("{")[0])), "")
    return replace(c, parcelas=tuple((q + marca if q in CASOS else q, f) for q, f in c.parcelas)) if marca else c


def _diferentes(edificio, pavimento_id: str, ocorrencia: int, gama: float) -> list[int]:
    """As ocorrências com outras cargas de steel deck nas vigas, uma de cada."""
    repeticoes = [i.indice for i in edificio.instancias_de(pavimento_id)]
    if len(repeticoes) < 2 or not edificio.conjuntos_metalicos:
        return []
    cargas = {k: [] for k in repeticoes}
    for c in csd.do_edificio(edificio, gama)[0]:
        if c.apoio.tipo == "Viga" and c.apoio.pavimento_id == pavimento_id:
            cargas[c.apoio.ocorrencia].append((c.apoio.id, *(round(x, 4) for x in (c.x0, c.x1, c.permanente, c.variavel))))
    vistas, saida = [sorted(cargas.pop(ocorrencia))], []
    for k, dela in cargas.items():
        if sorted(dela) not in vistas:
            vistas.append(sorted(dela))
            saida.append(k)
    return saida


def outras(projeto, edificio, proc) -> Outras | None:
    """A `Outras` da grelha `proc` (`ProcessamentoGrelha`), guardada nela; None quando o steel deck é o mesmo em todas as ocorrências."""
    snap, chave = getattr(proc, "snapshot", None), "_outras_ocorrencias"
    if snap is None:
        return None
    guardada = proc.__dict__.get(chave)
    if guardada is None or guardada[0] is not snap:
        guardada = proc.__dict__[chave] = snap, _montar(projeto, edificio, proc)
    return guardada[1]


def _montar(projeto, edificio, proc) -> Outras | None:
    from estructo.analitico import carga_concentrada_piso as ccp
    from estructo.analitico import cargas as cg
    from estructo.analitico.solver.casos import ResolvedorDeCasos
    from estructo.cargas.somatorios import peso_especifico
    snap = proc.snapshot
    pavimento_id, ocorrencia = next((p.valor for p in snap.parametros if p.chave == "planta"), (proc.pavimento_id, 1))
    diferentes = _diferentes(edificio, pavimento_id, ocorrencia, peso_especifico(projeto, edificio))
    if not diferentes:
        return None
    por_id = {c.id: c for c in snap.casos}
    novos, trocas, mais = [], [], {campo: [] for campo in CARGAS}
    for k in diferentes:
        troca = {q: q + MARCA.format(k=k) for q in CASOS if q in por_id}
        trocas.append((k, troca))
        novos += [replace(por_id[q], id=novo, tipo=TIPO_DO_CASO[q], descricao=f"{q}, com o steel deck da ocorrência {k}") for q, novo in troca.items()]
        for campo in CARGAS:
            for c in getattr(snap, campo):
                if c.caso in troca and not (c.origem and c.origem[0].motivo == MOTIVO):
                    mais[campo].append(replace(c, id=f"{c.id}-{k}", caso=troca[c.caso]))
        for c in cg.steel_deck_na_grelha(projeto, edificio, pavimento_id, k, snap, []):
            mais["cargas_concentradas"].append(replace(c, id=f"{c.id}-{k}", caso=troca[c.caso]))
    com = ct.com_hash(replace(snap, casos=(*snap.casos, *novos), **{campo: (*getattr(snap, campo), *x) for campo, x in mais.items() if x}))
    resolver = ResolvedorDeCasos(minimo=0)
    resultados = {caso: replace(r, hash_snapshot=com.hash) for caso, r in proc.resultados.items()}
    resultados.update((c.id, resolver(com, c.id)) for c in novos)
    return Outras(com, resultados, tuple(trocas), (com, ccp.nas_da_grelha(edificio, com)))


def com_as_outras(projeto, edificio, proc, finalidade: str | None = None):
    """`proc` com os casos e as combinações (só as da `finalidade`, se dada) das outras ocorrências; o próprio `proc` quando não há diferença."""
    dela = outras(projeto, edificio, proc)
    if dela is None:
        return proc
    com = copy.copy(proc)
    com.snapshot, com.resultados, com.combinacoes = dela.snapshot, dela.resultados, \
        [*proc.combinacoes, *dela.repetidas([c for c in proc.combinacoes if finalidade in (None, c.finalidade)])]
    com.__dict__["_outras_ocorrencias"] = dela.snapshot, None                 # já está com elas
    com.__dict__["_carga_concentrada"] = dela.concentrada
    return com
