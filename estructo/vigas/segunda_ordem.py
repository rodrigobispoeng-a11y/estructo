"""VI.10b3f (D-1850, 11/12/2026): 2ª ordem global no ELU das vigas pelo pórtico, como o TQS. Sem Qt; kN, m.

NBR 6118:2023 15.7.2: os esforços finais (1ª + 2ª ordem) saem da majoração ADICIONAL das ações horizontais da
combinação por 0,95·γz. Os pilares já fazem isso (`desaprumo.segunda_ordem_global`, D-1711); as vigas tomavam o
pórtico em 1ª ordem.

O TQS faz o mesmo na transferência do pórtico para as vigas (CRITPOR «aplica auto GAMAZ na transferência» = 1 e
«Multiplicador de GamaZ p/transf esfor» = 0,95): o arquivo de transferência das vigas (VIGAS/PRJ-nnnn.TEV) lista
«Carregamentos multiplicados por GAMAZ», e o valor de cada combinação é o MultH = 0,95·FAVt do PORALF (FAVt nas
combinações com um caso de vento, mínimo = γz do caso simples). Conferido na V327 da OBRA-8 (04-TIPO_02): a envoltória
do VGESFS sai, nos oito extremos de vão, da soma dos casos do pórtico do TQS (FOR0001.RSX) com o vento × MultH, ao
milésimo de tf·m (relatório privado da OBRA-8, VI.10b3f). Lá o FAVt passa de 1,3 (até 1,509) e o TQS NÃO corta o MultH:
avisa («Obs E») e transfere mesmo assim.

Regra das vigas (este módulo):
- γz (ou FAVt) até o limite de nós fixos (critério `gama_z_nos_fixos`, 15.5.3): fator 1;
- acima dele: fator 0,95·γz, sem corte em 1,3; acima de 1,3 a combinação sai com aviso (o processo simplificado não
  vale lá, 15.7.2; o TQS faz o mesmo). Hipótese registrada na D-1850: os pilares, nesse caso, vão ao P-Δ ou recusam;
  as vigas não param o dimensionamento do edifício por isso;
- γz não aplicável (ΔM ≥ M1): fator 1 com aviso; sem tombamento: fator 1.
Os horizontais são os mesmos casos nos três pórticos das vigas (principal, transição enrijecida e VTN), mas o FAVt é o de
cada um (D-2623, `dos_auxiliares`): o deslocamento das verticais muda. As combinações sem FAVt levam o fator do principal.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.analitico import desaprumo as dp
from estructo.fundacoes.blocos import cargas as cb

ATRIBUTO = "segunda_ordem_das_vigas"      # cache no `PorticoResolvido` (o pórtico é resolvido uma vez por global)
ATRIBUTO_AUXILIARES = "segunda_ordem_das_vigas_auxiliares"


@dataclass(frozen=True)
class FatorViga:
    combinacao: str
    fator: float                 # multiplicador das ações horizontais da combinação
    valor: float | None          # γz ou FAVt que decidiu
    aviso: str | None = None


def fator(valor: float | None, limite_nos_fixos: float = 1.1, inteiro_acima: float = math.inf) -> tuple[float, str | None]:
    """(fator dos horizontais, aviso) pelo γz/FAVt da combinação (15.5.3 e 15.7.2; sem corte em 1,3, como o TQS)."""
    if valor is None:
        return 1.0, "γz não aplicável (ΔM ≥ M1): vigas com os horizontais em 1ª ordem"
    if valor <= limite_nos_fixos:
        return 1.0, None
    f = dp.multiplicador(valor, inteiro_acima)
    if valor > dp.GAMA_Z_LIMITE:
        return f, (f"γz = {valor:.3f} > {dp.GAMA_Z_LIMITE:g}: horizontais × {dp.nome_do_multiplicador(valor, inteiro_acima)} = {f:.3f} mesmo assim, como a "
                   "transferência do TQS (D-1850); o 15.7.2 pede outro processo")
    return f, None


def fatores(snap, resultados, combs, limite_nos_fixos: float = 1.1, favt=None) -> dict[str, FatorViga]:
    """{nome da combinação de ELU com horizontal: FatorViga}. O γz de cada combinação é o de
    `desaprumo.segunda_ordem_global` (com `favt`, D-1711: o FAVt nas combinações de um caso de vento)."""
    elu = [c for c in combs if c.finalidade == cb.ELU]
    gamas, _mapa = dp.segunda_ordem_global(snap, resultados, elu, limite_nos_fixos, favt=favt)
    saida = {}
    for g in gamas:
        if g.valor is None and any(a.startswith(("S6-GAMA-Z-SEM-HORIZONTAL", "S6-GAMA-Z-M1")) for a in g.avisos):
            continue                                   # sem tombamento: a 2ª ordem global é desprezável
        f, aviso = fator(g.valor, limite_nos_fixos, dp.gama_z_inteiro_acima(snap))
        saida[g.combinacao] = FatorViga(g.combinacao, f, g.valor, aviso)
    return saida


def majorar(snap, combs, mapa: dict[str, FatorViga]) -> list:
    """As combinações com os casos horizontais (vento e desaprumo) × o fator da combinação."""
    if not mapa:
        return list(combs)
    hor = dp.horizontais(snap, [k.id for k in snap.casos])
    inteiro = dp.gama_z_inteiro_acima(snap)
    saida = []
    for c in combs:
        x = mapa.get(c.nome)
        if x is None or abs(x.fator - 1.0) < 1e-12:
            saida.append(c)
            continue
        saida.append(replace(c, parcelas=tuple((n, f * x.fator if n in hor else f) for n, f in c.parcelas),
                             regra=f"{c.regra}; horizontais × {dp.nome_do_multiplicador(x.valor or 0.0, inteiro)} = "
                                   f"{x.fator:.4f} (15.7.2, D-1850)"))
    return saida


def do_projeto(projeto, edificio, portico) -> dict[str, FatorViga]:
    """Os fatores das vigas do pórtico resolvido (`pilares_do_modelo.portico_resolvido`), com os critérios do projeto:
    `vigas_segunda_ordem_global` (0 desliga), `gama_z_nos_fixos` e `gama_z_favt`. Calculado uma vez por pórtico."""
    guardado = getattr(portico, ATRIBUTO, None)
    if guardado is not None:
        return guardado
    from estructo import criterios as cr
    from estructo.analitico import estabilidade as es
    saida: dict[str, FatorViga] = {}
    if cr.valor_efetivo("vigas_segunda_ordem_global", projeto.criterios, edificio.norma,
                        edificio=edificio.id).valor >= 0.5:
        snap, resultados, combs, _av = portico
        favt = es.favt_do_projeto(projeto, edificio, snap, resultados, cache=es.cache_do_portico(portico))
        saida = fatores(snap, resultados, combs, dp.limite_do_projeto(projeto, edificio), favt=favt)
    try:
        setattr(portico, ATRIBUTO, saida)
    except AttributeError:                              # tupla simples (testes): sem cache
        pass
    return saida


def dos_auxiliares(projeto, edificio, portico) -> dict[str, dict[str, FatorViga]]:
    """D-2623: {"enrijecido" | "vtn": fatores} com o FAVt do próprio pórtico nas combinações de um caso de vento e o fator
    do principal nas outras e onde o do próprio pórtico não se aplica (com aviso). Vazio sem 2ª ordem ou com o critério `favt_por_portico` desligado."""
    from estructo.analitico import combinacoes as cm
    from estructo.analitico import estabilidade as es
    from estructo.aplicacoes.pilares_do_modelo import _soltar_indices
    principal = do_projeto(projeto, edificio, portico)
    if not principal:
        return {}
    guardado = getattr(portico, ATRIBUTO_AUXILIARES, None)
    if guardado is not None:
        return guardado
    limite = dp.limite_do_projeto(projeto, edificio)
    saida = {}
    _soltar_indices(portico[0])                  # PG.68: os índices de um pórtico grande por vez
    for qual in ("enrijecido", "vtn"):
        favt = es.favt_do_auxiliar(projeto, edificio, portico, qual)
        if favt is None:
            continue
        mapa = dict(principal)
        with cm.deslocamentos_guardados():       # PG.68: as cargas e os deslocamentos de cada caso, uma vez para todas
            favts = {c.nome: favt(c) for c in portico[2] if c.nome in principal}
        _soltar_indices(getattr(portico, qual)[0])
        for c in portico[2]:
            f = favts.get(c.nome)
            if f is None:
                continue
            if f[0] is None:                # o pórtico instável não pode levar menos vento que o principal
                mapa[c.nome] = replace(principal[c.nome], aviso="FAVt não aplicável neste pórtico (ΔM ≥ M1): fica o do "
                                                                "principal (D-2623)")
                continue
            x, aviso = fator(f[0], limite, dp.gama_z_inteiro_acima(portico[0]))
            mapa[c.nome] = FatorViga(c.nome, x, f[0], aviso)
        saida[qual] = mapa
    try:
        setattr(portico, ATRIBUTO_AUXILIARES, saida)
    except AttributeError:
        pass
    return saida


def avisos_dos_auxiliares(auxiliares: dict[str, dict[str, FatorViga]] | None) -> tuple[str, ...]:
    """Os avisos de fora do 0,95·γz até 1,3 da transição enrijecida e do VTN (D-2623), com o nome do pórtico."""
    nomes = {"enrijecido": "transição enrijecida", "vtn": "VTN"}
    return tuple(f"{nomes[q]}: {avisos(m)[-1]}" for q, m in (auxiliares or {}).items() if any(x.aviso for x in m.values()))


def avisos(mapa: dict[str, FatorViga]) -> tuple[str, ...]:
    """Um aviso por viga: o maior fator e as combinações acima de 1,3 ou instáveis."""
    if not mapa:
        return ()
    maior = max(mapa.values(), key=lambda x: x.fator)
    saida = []
    if maior.fator > 1.0:
        qual = "γz" if maior.valor and abs(maior.fator - maior.valor) < 1e-9 else "0,95·γz"         # γz inteiro: PRE.7
        saida.append(f"VI.10b3f: horizontais do pórtico × {qual} nas combinações de ELU (15.7.2, como o TQS); maior "
                     f"fator {maior.fator:.3f} ({maior.combinacao})")
    acima = [x.combinacao for x in mapa.values() if x.aviso]
    if acima:
        saida.append(f"2ª ordem global das vigas com γz acima de 1,3 ou não aplicável em {len(acima)} combinação(ões) "
                     f"({', '.join(acima[:4])}{'…' if len(acima) > 4 else ''}): {mapa[acima[0]].aviso}")
    return tuple(saida)


__all__ = ["ATRIBUTO", "FatorViga", "avisos", "avisos_dos_auxiliares", "do_projeto", "dos_auxiliares", "fator", "fatores", "majorar"]
