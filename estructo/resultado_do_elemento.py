"""R.11 (Eng. Rodrigo, 24/12/2026: otimizar a apresentação dos resultados): o resultado do último processamento de um elemento,
em poucas linhas, para o alto do painel Propriedades. Só lê o que as páginas dos Relatórios já mostram; nada é
recalculado aqui."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo import relatorios_resultados as rr
from estructo import resultados_grupos as rgp

LINHAS_LAJE_MAX = 6


PERFIS = "perfis"


@dataclass(frozen=True)
class LinhaResultado:
    rotulo: str
    valor: str
    fracao: float | None = None         # aproveitamento (1 = limite): a barra ao lado do valor
    cor: str | None = None              # da barra; None = a escala dos Relatórios
    acao: str = ""                      # o rótulo vira atalho: PERFIS abre a lista de perfis da peça (MET.21g)


@dataclass(frozen=True)
class ResultadoElemento:
    elemento_id: str
    situacao: str
    linhas: tuple[LinhaResultado, ...]
    motivo: str                         # o primeiro motivo, na unidade da tela («» se não há)
    outros_motivos: int
    endereco: str                       # a página dele nos Relatórios


def _pilar(ctx, el) -> list[LinhaResultado]:
    lances = [la for la in ctx.lances(el.elemento_id) if la.rho is not None]
    if not lances:
        return []
    la = max(lances, key=lambda x: x.aproveitamento if x.aproveitamento is not None else -1.0)
    linhas = [LinhaResultado("Lance que governa", la.nivel)] if len(lances) > 1 else []
    if la.aproveitamento is not None:
        linhas.append(LinhaResultado("Flexão composta", rr._pct(la.aproveitamento), la.aproveitamento))
    if la.n_barras and la.bitola:
        linhas.append(LinhaResultado("Armadura", f"{la.n_barras} Ø{la.bitola:g}".replace(".", ",")
                                     + f" (ρ = {rr._n(la.rho * 100, 2)} %)"))
    if la.estribo:
        linhas.append(LinhaResultado("Estribos", la.estribo))
    return linhas


def _viga(ctx, el) -> list[LinhaResultado]:
    r = ctx.resumo_viga(el.elemento_id)
    if r is None or r.erro:
        return []
    linhas = []
    for rotulo, secoes in (("As positiva máx.", [s for s in r.secoes if s.md > 0]),
                           ("As negativa máx.", [s for s in r.secoes if s.md < 0])):
        if secoes:
            s = max(secoes, key=lambda x: x.as_adot)
            linhas.append(LinhaResultado(rotulo, f"{rr._n(s.as_adot, 2)} cm², {s.rotulo}"))
    for rotulo, f in (("Cortante, VSd/VRd2", r.vsd_vrd2_max), ("Torção com cortante", r.torcao_max),
                      ("Flecha / limite", r.flecha_rel_max)):
        if f is not None:
            linhas.append(LinhaResultado(rotulo, rr._pct(f), f))
    return linhas


def _fundacao(el, sapata: bool) -> list[LinhaResultado]:
    v = el.valores
    if len(v) < 12:
        return []
    campo, grandeza, casas = (4, "pressao", 0) if sapata else (5, "forca", 1)
    f = rr._fracao(el, campo)
    rotulo = "σ solo / admissível" if sapata else "Estaca / admissível"
    if f is not None:
        linhas = [LinhaResultado(rotulo, rr._pct(f), f)]
    else:
        valor = rr._sem_admissivel(v[campo], grandeza, casas)
        linhas = [LinhaResultado(rotulo, f"{valor} {rr._u(grandeza)}")] if valor != "—" else []
    x, y = (v[5], v[6]) if sapata else (v[6], v[7])
    return linhas + [LinhaResultado(f"Inferior {d}", str(t)) for d, t in (("x", x), ("y", y)) if t and t != "—"]


def _laje(el) -> list[LinhaResultado]:
    if len(el.valores) != 3:
        return []
    return [LinhaResultado(rotulo.replace("Negativo de borda", "Negativo").replace(" sobre ", ", "), str(armadura), nec / ef if ef else None)
            for rotulo, _md, nec, ef, armadura in el.valores[2][:LINHAS_LAJE_MAX]]


def do_elemento(ctx, elemento_id: str) -> ResultadoElemento | None:
    """O resultado do elemento no último processamento, ou None se ele não entrou."""
    for g in ctx.grupos:
        for el in g.elementos:
            if el.elemento_id != elemento_id:
                continue
            linhas = (_pilar(ctx, el) if g.chave == rgp.PILARES else _viga(ctx, el) if g.chave == rgp.VIGAS
                      else _fundacao(el, g.chave == rgp.SAPATAS) if g.chave in (rgp.SAPATAS, rgp.BLOCOS)
                      else _laje(el) if g.chave == rgp.LAJES else [])
            motivos = el.motivos
            if (aco := _perfil_de_aco(ctx, elemento_id)) is not None:        # pilar com lances de concreto e de aço: vale o pior dos dois
                if rgp.pior(el.situacao, aco.situacao) != el.situacao:
                    return aco
                linhas = [*linhas, *aco.linhas]
            return ResultadoElemento(elemento_id, el.situacao, tuple(linhas),
                                     rr.motivo_curto(el.nome, motivos[0]) if motivos else "", max(0, len(motivos) - 1),
                                     rr.endereco_do_elemento(ctx, elemento_id))
    return _perfil_de_aco(ctx, elemento_id)


def _perfil_de_aco(ctx, elemento_id: str) -> ResultadoElemento | None:
    """MET.21b: a peça de aço, pelo trecho que governa, com as duas verificações mais altas dele."""
    metalicas = getattr(getattr(ctx, "resultado", None), "metalicas", None)
    trechos = [p for p in getattr(metalicas, "perfis", ()) if p.elemento_id == elemento_id]
    if not trechos:
        return None
    sem = [p for p in trechos if not p.verificado]
    p = sem[0] if sem else max(trechos, key=lambda q: q.aproveitamento or 0.0)
    linhas = [LinhaResultado("Trecho que governa", p.nome)] if len(trechos) > 1 else []
    linhas.append(LinhaResultado("Perfil", p.perfil))
    a = p.aproveitamento
    if a is None:
        linhas.append(LinhaResultado("Aproveitamento", "—", acao=PERFIS))
    else:
        a = max(v.aproveitamento for v in p.verificacoes)
        linhas.append(LinhaResultado("Aproveitamento", rr._pct(a) if math.isfinite(a) else "não resiste", min(a, 9.99), rr.cor_do_perfil(a), PERFIS))
    linhas += [LinhaResultado(v.nome, rr._pct(v.aproveitamento) if math.isfinite(v.aproveitamento) else "não resiste", min(v.aproveitamento, 9.99),
                              rr.cor_do_perfil(v.aproveitamento))
               for v in p.verificacoes[:2]]
    return ResultadoElemento(elemento_id, rgp.pior(*(q.situacao for q in trechos)), tuple(linhas), p.motivo, 0, rr.endereco_do_elemento(ctx, elemento_id))
