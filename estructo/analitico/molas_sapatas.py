"""SE.3f: a sapata na base do pórtico, com as molas do solo (interação solo-estrutura). Sem Qt.

Só na fundação discretizada (critério `portico_molas_dos_blocos` = 3): a sapata entra em malha de barras com CRV e CRH em cada nó
(`interacao.sapata_malha`), condensada no nó da base de cada pilar dela. Os termos entre dois pilares da mesma sapata vão em `Vinculo.entre_nos`: cada
pilar segue com o apoio e a reação dele. O critério `portico_sapatas_no_solo` escolhe a sapata rígida (padrão), a flexível ou a base dos critérios.

O CRV é o da bacia de recalques (`interacao.bases.solo`, pela média das sondagens de `portico_molas_sondagens` ou a escolhida na sapata) e não depende da carga: não há volta com
as reações. O CRH é igual ao CRV, com o fator horizontal. O peso da sapata e o do reaterro não são carga do pórtico.

Ficam com a base dos critérios, com aviso: a sapata não retangular, a ligada a viga alavanca (o equilíbrio é o dela) e a de pilar com mola ou articulação
informada.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.analitico import contrato as ct
from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes.interacao import bases, perfis, sapata_malha

CRITERIO = "portico_sapatas_no_solo"
RIGIDA, FLEXIVEL, PELA_ALTURA, DOS_CRITERIOS = OPCOES = ("rígida", "flexível", "flexível se a altura for menor que a da sapata rígida (22.6.1)", "base dos critérios")
HIPOTESE = "D-2882"


@dataclass(frozen=True)
class VigaNaBase:
    """SE.3f2: a viga de rigidez no edifício, de borda a borda."""
    nome: str
    inicio: tuple[float, float]                   # m
    fim: tuple[float, float]
    b: float
    h: float                                      # do fundo da sapata ao topo da viga


@dataclass(frozen=True)
class DadosSapata:
    """A sapata e o solo dela, prontos para as molas e para a verificação."""
    contorno: tuple[tuple[float, float], ...]     # m, no edifício
    base: bases.Base
    solo: bases.SoloDaBase
    alturas: object                               # m: número ou função do ponto (x, y) do edifício
    pilares: tuple[str, ...]                      # ids, na ordem dos nós da malha
    secoes: tuple[tuple[tuple[float, float], ...], ...]
    rigida: bool
    fck: float                                    # MPa
    peso: float                                   # kN, da sapata
    reaterro: float | None                        # kN; None: sem a cota de apoio Df
    sondagem: str
    distancia: float                              # m, em planta, ao furo mais próximo
    avisos: tuple[str, ...]
    vigas: tuple[VigaNaBase, ...] = ()
    fyk: float = 500.0                            # MPa
    cobrimento: float = 0.05                      # m


@dataclass(frozen=True)
class SapataNoPortico:
    indices: tuple[int, ...]                      # dos vínculos, na ordem dos nós da malha
    dados: DadosSapata
    malha: sapata_malha.Malha

    def deslocamentos_do_peso(self) -> np.ndarray:
        """n × 6, de todos os nós da malha."""
        return self.malha.do_peso(self.dados.peso, self.dados.reaterro or 0.0)


def altura_no_ponto(edificio, pavimento_id: str, sapata):
    """A altura (m) da sapata: o número da reta ou, na chanfrada, a função do ponto (x, y) do edifício."""
    from estructo.modelo import sapatas as sm
    plat = sm.plataforma(edificio, pavimento_id, sapata)
    h1, h0 = float(sapata.altura), float(sapata.altura_borda)
    if plat is None:
        return h1
    borda = sm._caixa(sapata.contorno)

    def alem(q, i) -> float:
        """Quanto a coordenada `q` já andou da plataforma (0) à borda (1)."""
        a, b, a0, b0 = plat[i], plat[i + 1], borda[i], borda[i + 1]
        return max((a - q) / (a - a0) if q < a and a - a0 > 1e-9 else 0.0, (q - b) / (b0 - b) if q > b and b0 - b > 1e-9 else 0.0)

    def altura(x: float, y: float) -> float:
        u, v = sm.para_local(sapata, (x, y))
        return h1 - (h1 - h0) * min(max(alem(u, 0), alem(v, 2)), 1.0)
    return altura


def _rigida(sapata, secoes_locais) -> bool:
    """NBR 6118:2023, 22.6.1, com o maior balanço da face dos pilares à borda no lugar de (a − ap)/2: h ≥ 2/3 do balanço nas duas direções. Na associada, o
    vão entre os pilares também: a metade dele é o balanço."""
    from estructo.modelo.sapatas import _caixa
    borda, caixas = _caixa(sapata.contorno), [_caixa(s) for s in secoes_locais]
    for i in (0, 2):
        faixas = sorted((c[i], c[i + 1]) for c in caixas)
        livres, fim = [faixas[0][0] - borda[i], borda[i + 1] - max(b for _a, b in faixas)], faixas[0][1]
        for a, b in faixas[1:]:
            livres.append((a - fim) / 2.0)
            fim = max(fim, b)
        if float(sapata.altura) < 2.0 / 3.0 * max(livres) - 1e-9:
            return False
    return True


def tem_molas(edificio) -> bool:
    """Se há sapata que a fundação discretizada tira da base dos critérios."""
    return any(not _presa(pav, s) and s.pilares for pav in edificio.pavimentos for s in getattr(pav, "sapatas", ()) or ())


def _presa(pav, sapata) -> str:
    """O motivo, sem olhar solo nem pilares, de ela ficar com a base dos critérios."""
    from estructo.modelo import sapatas as sm
    if any(sapata.id in (va.sapata_divisa, va.equilibrio) or va.equilibrio in sapata.pilares for va in getattr(pav, "vigas_alavanca", None) or ()):
        return "ligada a viga alavanca"
    return "" if sm.retangular(sapata) else "a base não é retangular"


def _vigas(sapata) -> tuple[VigaNaBase, ...]:
    from estructo.modelo import sapatas as sm
    erro = sm.erro_das_vigas_de_rigidez(sapata)
    if erro:
        raise ValueError(erro)
    saida = []
    for v in sapata.vigas_rigidez:
        u0, u1, v0, v1 = sm.faixa_da_viga_de_rigidez(sapata, v)
        p, q = ((u0, v.posicao), (u1, v.posicao)) if v.direcao == "x" else ((v.posicao, v0), (v.posicao, v1))
        saida.append(VigaNaBase(v.nome, *(tuple(map(float, sm.para_planta(sapata, c))) for c in (p, q)), float(v.b), float(v.h)))
    return tuple(saida)


def dados_da_sapata(projeto, edificio, pavimento, sapata) -> DadosSapata:
    """ValueError com o motivo quando falta dado ou a sapata sai do alcance."""
    from estructo.criterios import valor_efetivo
    from estructo.fundacoes.sapatas import cargas as sc
    from estructo.fundacoes.sapatas import processamento as sp
    from estructo.modelo import sapatas as sm
    from estructo.modelo.blocos import cobrimento_do_bloco
    motivo = _presa(pavimento, sapata)
    if motivo:
        raise ValueError(motivo)

    def criterio(chave):
        return valor_efetivo(chave, projeto.criterios, edificio.norma, edificio=edificio.id, elemento=sapata.id).valor
    escolha = str(criterio(CRITERIO))
    if escolha == DOS_CRITERIOS:
        raise ValueError("pelo critério do engenheiro")
    pilares, locais = sm.secoes_no_sistema_da_sapata(edificio, pavimento.id, sapata)
    furos = perfis.do_edificio(edificio)
    if not furos:
        raise ValueError("sem sondagem com camadas classificadas e NSPT no edifício")
    uc, vc, bx, by = sc._centro_da_base(sapata)
    centro = sm.para_planta(sapata, (uc, vc))
    base = bases.Base(sapata.nome, *map(float, centro), sm.cota_do_topo(sapata, pavimento.cota) - float(sapata.altura), bx, by, math.degrees(sapata.angulo))
    regra, furo = perfis.da_fundacao(sapata, mbl.SONDAGENS[round(float(criterio("portico_molas_sondagens")))])
    solo = bases.solo(base, furos, regra, furo, tensao=sapata.tensao_admissivel)
    if solo.kv <= 0.0:
        raise ValueError("NSPT zero na cota da base")
    usados = perfis.pesos(furos, centro, regra, furo)
    gc, gr = sp.gamas(projeto, edificio, sapata)
    reaterro = sm.volume_do_reaterro(edificio, pavimento.id, sapata)
    return DadosSapata(tuple(tuple(map(float, q)) for q in sm.contorno_na_planta(sapata)), base, solo, altura_no_ponto(edificio, pavimento.id, sapata),
                       tuple(p.id for p in pilares), tuple(tuple(tuple(map(float, sm.para_planta(sapata, q))) for q in s) for s in locais),
                       escolha == RIGIDA or escolha == PELA_ALTURA and _rigida(sapata, locais),
                       float(sapata.fck if sapata.fck is not None else edificio.fck_fundacoes), sm.volume_da_sapata(edificio, pavimento.id, sapata) * gc,
                       None if reaterro is None else reaterro * gr, " e ".join(p.nome for p, _w in usados), min(math.dist(centro, (p.x, p.y)) for p, _w in usados),
                       solo.avisos, _vigas(sapata), float(sapata.fyk or 500.0), cobrimento_do_bloco(edificio, sapata))


def malha(d: DadosSapata, nos, fatores: tuple[float, float] = (1.0, 1.0)) -> sapata_malha.Malha:
    """`nos`: (x, y, z) da base de cada pilar, na ordem de `d.pilares`; `fatores` sobre o CRV e o CRH."""
    from estructo.fundacoes.blocos.bielas import modulo_ecs
    return sapata_malha.malha(d.contorno, d.alturas, modulo_ecs(d.fck), nos, d.secoes, d.base.cota, d.solo.kv * fatores[0], d.solo.kv * fatores[1],
                              rigida=d.rigida, vigas=tuple((v.inicio, v.fim, v.b, v.h) for v in d.vigas))


def vinculos_da_malha(vinculos, k: np.ndarray) -> list:
    """Os `vinculos` dos pilares da sapata, na ordem dela, com a rigidez `k` (6 graus por pilar): a parte de cada um e, no primeiro de cada par, a cruzada."""
    limite, saida = 1e-9 * float(np.abs(k).max()), []
    for i, v in enumerate(vinculos):
        novo = mbl._com_rigidez(v, k[6 * i:6 * i + 6, 6 * i:6 * i + 6], False)
        entre = tuple((ct.GLS[a], outro.no, ct.GLS[b], float(k[6 * i + a, 6 * j + b])) for j, outro in enumerate(vinculos) if j > i
                      for a in range(6) for b in range(6) if abs(k[6 * i + a, 6 * j + b]) > limite)
        saida.append(replace(novo, entre_nos=entre))
    return saida


def aplicar(gerador, modelo: int, pilares: dict, por_pilar: dict, metalicos: dict | None = None) -> None:
    """Troca a base dos critérios pela rigidez da sapata em malha nos vínculos dos pilares dela. `por_pilar`: {pilar: índices dos vínculos};
    `metalicos`: o de `molas_blocos.aplicar`."""
    if modelo != mbl.DISCRETIZADA:
        return
    for pav in gerador.ed.pavimentos:
        for s in mbl.da_vez(gerador, getattr(pav, "sapatas", ()), metalicos):
            membros = [pilares[i] for i in s.pilares if i in pilares]
            if not membros:
                continue
            try:
                indices = [i for p in membros for i in sorted(por_pilar.get(p.id, ()))]
                if len(indices) != len(membros) or len(set(indices)) != len(membros):
                    raise ValueError("sem um apoio para cada pilar dela")
                if any(mbl.base_informada(p) for p in membros):
                    raise ValueError("mola ou articulação informada no pilar")
                d = dados_da_sapata(gerador.projeto, gerador.ed, pav, s)
                m = malha(d, [gerador.xyz(gerador.vinculos[i].no) for i in indices], mbl.fatores(gerador.projeto, gerador.ed))
            except (ValueError, KeyError, ZeroDivisionError, IndexError) as erro:
                gerador.aviso(mbl.CODIGO, f"sapata {s.nome}: sem as molas da sondagem, base pelos critérios ({erro})", s.id)
                continue
            for i, v in zip(indices, vinculos_da_malha([gerador.vinculos[i] for i in indices], m.k)):
                gerador.vinculos[i] = v
            gerador.aviso(mbl.CODIGO, texto(s.nome, d, m), s.id)


def texto(nome: str, d: DadosSapata, m: sapata_malha.Malha) -> str:
    return (f"sapata {nome}: {'rígida' if d.rigida else 'flexível'}, em malha de {m.divisoes[0]} × {m.divisoes[1]} divisões sobre as molas da {d.sondagem}, a "
            f"{mbl._n(d.distancia, 1)} m: CRV {mbl._n(m.crv, 0)} e CRH {mbl._n(m.crh, 0)} kN/m³ (hipótese {HIPOTESE})" + (
        f"; com {len(d.vigas)} {'vigas' if len(d.vigas) > 1 else 'viga'} de rigidez" if d.vigas else "") + "".join(f"; {a}" for a in d.avisos))


def discretizadas(edificio, snapshot) -> list[tuple[tuple[int, ...], object, object]]:
    """[(índices dos vínculos dos pilares, na ordem da sapata, pavimento, sapata)] das que estão com as molas do solo em `snapshot`."""
    from estructo.modelo.conjuntos_metalicos import pilares_da_fundacao
    do_pilar = {o.elemento_id: i for i, v in enumerate(snapshot.vinculos) if v.acopladas for o in v.origem if o.motivo in ("base_pilar", ct.BASE_TRELICADO)}
    pilares, saida = {p.id for p in pilares_da_fundacao(edificio)} if do_pilar else set(), []
    for pav in edificio.pavimentos:
        for s in getattr(pav, "sapatas", ()) or ():
            existem = [i for i in s.pilares if i in pilares]
            if existem and all(i in do_pilar for i in existem):
                saida.append((tuple(do_pilar[i] for i in existem), pav, s))
    return saida


def do_snapshot(projeto, edificio, snapshot, modelo: str = mbl.PORTICO) -> dict[str, SapataNoPortico]:
    """{id da sapata: a malha com os fatores do `modelo`}."""
    fatores, saida = mbl.fatores(projeto, edificio, modelo), {}
    for indices, pav, s in discretizadas(edificio, snapshot):
        d = dados_da_sapata(projeto, edificio, pav, s)
        nos = [snapshot.no(snapshot.vinculos[i].no) for i in indices]
        saida[s.id] = SapataNoPortico(indices, d, malha(d, [(n.x, n.y, n.z) for n in nos], fatores))
    return saida


__all__ = ["DadosSapata", "SapataNoPortico", "altura_no_ponto", "aplicar", "dados_da_sapata", "discretizadas", "do_snapshot", "malha", "tem_molas", "vinculos_da_malha"]
