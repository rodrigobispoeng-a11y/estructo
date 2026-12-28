"""SE.6b2: o tubulão na base do pórtico, com as molas do solo (interação solo-estrutura). Sem Qt.

Só na fundação discretizada (critério `portico_molas_dos_blocos` = 3): o fuste entra com uma mola horizontal por metro e a base com a vertical e a de
giro (`interacao.profundas.tubulao`), condensados no nó do apoio, como as estacas do bloco (`molas_blocos`). O solo é a média das sondagens do critério
`portico_molas_sondagens`. O CRV da base não depende da carga: não há volta com as reações. Atrito do fuste desprezado (D-2841).

O peso do tubulão não é carga do pórtico: `recalque_do_peso` dá o que ele acrescenta ao fuste, com cada nó recebendo a sua parte.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes import tubuloes as tb
from estructo.fundacoes.interacao import bases, padrao, perfis, profundas


@dataclass(frozen=True)
class DadosTubulao:
    """O tubulão e o solo dele, prontos para as molas e para a verificação."""
    geometria: tb.Tubulao
    planta: tuple[float, float]           # m, no edifício: o eixo do fuste
    z: float                              # m, cota do topo
    base: bases.Base
    solo: bases.SoloDaBase
    perfis: tuple                         # [(`Perfil`, peso)] das sondagens que valem nele
    topo: float                           # m, da boca do furo mais próximo ao topo do tubulão
    fck: float                            # MPa
    parametros: object                    # `fundacalc.parametros.Parametros` do fuste
    fuste: profundas.Fuste
    avisos: tuple[str, ...]
    cobrimento: float | None = None       # m, do tubulão; None: o do motor das estacas

    @property
    def sondagem(self) -> str:
        return " e ".join(p.nome for p, _w in self.perfis)

    @property
    def distancia(self) -> float:
        return min(math.dist(self.planta, (p.x, p.y)) for p, _w in self.perfis)


def dados_do_tubulao(projeto, edificio, pavimento, tubulao) -> DadosTubulao:
    """ValueError com o motivo quando falta dado."""
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.estacas.fundacalc import calculo as calc
    from estructo.modelo import tubuloes as mt
    t, (x, y), z = mt.geometria(tubulao), tubulao.origem, mt.cota_do_topo(tubulao, pavimento.cota)
    criterio = valor_efetivo("portico_molas_sondagens", projeto.criterios, edificio.norma, edificio=edificio.id).valor
    (regra, furo), furos = perfis.da_fundacao(tubulao, mbl.SONDAGENS[round(float(criterio))]), perfis.do_edificio(edificio)
    if not furos:
        raise ValueError("sem sondagem com camadas classificadas e NSPT no edifício")
    usados = tuple(perfis.pesos(furos, (x, y), regra, furo))
    base = bases.Base.circular(tubulao.nome, float(x), float(y), z - t.comprimento, t.base)
    solo = bases.solo(base, furos, regra, furo, tensao=tubulao.tensao_admissivel)
    if solo.kv <= 0.0:
        raise ValueError("NSPT zero na cota da base")
    avisos = [f"topo do tubulão acima da boca da {p.nome}: molas do fuste contadas do topo dele" for p, _w in usados
              if p.profundidade(z) < -1e-6]
    fck = float(tubulao.fck if tubulao.fck is not None else edificio.fck_fundacoes)
    do_fuste, par = tb.parametros_do_fuste(), padrao.parametros(t.fuste)
    ecs = 1000.0 * calc.modulo_concreto(fck, do_fuste)
    partes = [profundas.tubulao(p, t.fuste, t.base, max(p.profundidade(z), 0.0), t.comprimento, ecs=ecs, par=par) for p, _w in usados]
    nos = [profundas.MolaNo(a[0].z, 0.0, sum(w * n.kh for n, (_p, w) in zip(a, usados))) for a in zip(*(f.nos for f in partes))]
    nos[-1] = replace(nos[-1], kz=solo.kv * t.area, kr=solo.kv * math.pi * t.base ** 4 / 64.0)
    return DadosTubulao(t, (float(x), float(y)), z, base, solo, usados, max(usados[0][0].profundidade(z), 0.0), fck, do_fuste,
                        replace(partes[0], nos=tuple(nos)), (*avisos, *solo.avisos), tubulao.cobrimento)


def fundacao(d: DadosTubulao, no: tuple[float, float, float], fatores: tuple[float, float] = (1.0, 1.0)) -> mbl.FundacaoDiscretizada:
    """O fuste e a base condensados no ponto `no` (m, no edifício), com os `fatores` sobre o CRV e o CRH."""
    from estructo.fundacoes.interacao import discretizada as dz
    sub = dz.Subestrutura([dz.Estaca(*d.planta, d.fuste.com_fatores(*fatores))], no, d.z)
    return mbl.FundacaoDiscretizada(sub, d.sondagem, d.distancia, d.avisos)


def pesos_dos_nos(t: tb.Tubulao, zs) -> np.ndarray:
    """kN do tubulão em cada nó do fuste nas profundidades `zs` (m): metade de cada trecho vizinho; o alargamento, no nó do fundo."""
    linear = tb.GAMA_CONCRETO * math.pi * t.fuste ** 2 / 4.0
    trechos = linear * np.diff(np.asarray(zs, dtype=float))
    nos = np.append(trechos, 0.0) / 2.0 + np.insert(trechos, 0, 0.0) / 2.0
    nos[-1] += t.peso - linear * t.comprimento
    return nos


def recalque_do_peso(t: tb.Tubulao, fuste: profundas.Fuste) -> np.ndarray:
    """Recalque (m) de cada nó do `fuste` com o peso próprio: a base recebe tudo, e cada trecho encurta com o que está acima dele."""
    zs = np.array([n.z for n in fuste.nos])
    acima = np.cumsum(pesos_dos_nos(t, zs))
    encurta = acima[:-1] * np.diff(zs) / fuste.ea
    return acima[-1] / fuste.nos[-1].kz + np.append(np.cumsum(encurta[::-1])[::-1], 0.0)


def aplicar(gerador, modelo: int, pilares: dict, por_pilar: dict, metalicos: dict | None = None) -> None:
    """Troca a base dos critérios pela rigidez acoplada do tubulão nos vínculos do pórtico. `por_pilar`: {pilar: índices dos vínculos};
    `metalicos`: o de `molas_blocos.aplicar`."""
    for pav in gerador.ed.pavimentos:
        for t in mbl.da_vez(gerador, getattr(pav, "tubuloes", ()), metalicos):
            membros = [pilares[i] for i in t.pilares if i in pilares]
            if not membros:
                continue
            nos = set().union(*(por_pilar.get(p.id, set()) for p in membros))
            try:
                if modelo != mbl.DISCRETIZADA:
                    raise ValueError("as molas do tubulão pedem a fundação discretizada")
                if len(nos) != 1 or any(p.id not in por_pilar for p in membros):
                    raise ValueError("sem um apoio só para os pilares dele")
                if any(mbl.base_informada(p) for p in membros):
                    raise ValueError("mola ou articulação informada no pilar")
                d = dados_do_tubulao(gerador.projeto, gerador.ed, pav, t)
                [i] = nos
                v = gerador.vinculos[i]
                f = fundacao(d, gerador.xyz(v.no), mbl.fatores(gerador.projeto, gerador.ed))
            except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
                gerador.aviso(mbl.CODIGO, f"tubulão {t.nome}: sem as molas da sondagem, base pelos critérios ({erro})", t.id)
                continue
            gerador.vinculos[i] = mbl._com_rigidez(v, f.subestrutura.k, True, 0.0)
            gerador.aviso(mbl.CODIGO, mbl._texto_do_bloco(t, f, [gerador.vinculos[i]], tipo="tubulão", hipotese="D-2841"), t.id)


__all__ = ["DadosTubulao", "aplicar", "dados_do_tubulao", "fundacao", "pesos_dos_nos", "recalque_do_peso"]
