"""Edição das faixas de esforços das lajes (fatia 4 de lajes, 22/11/2026; pedido do Eng. Rodrigo: «ferramentas de
edição da faixa: explodir, juntar, cortar, com grips que possibilitem aumentar ou diminuir o comprimento da faixa»).
Sem Qt.

As faixas editadas ficam no modelo (`Laje.faixas_editadas`) e mudam só pelo comando de domínio `alterar` (desfazer e
refazer, PLANEJAMENTO 10.1). A primeira edição de uma chave (positivos em x ou y, ou o negativo de um lado) copia as
faixas que estão na tela dessa chave e aplica a operação; daí em diante as faixas da chave são as editadas, e o Md de
cada uma sai dos alinhamentos da grelha dentro dela (`faixas._editada`). «Restaurar» volta às automáticas.

Operações (sobre a lista de faixas da chave, cada uma {"chave", "t0", "t1", "a0", "a1"}; t transversal às barras,
a ao longo delas):
- explodir: uma faixa por alinhamento da grelha dentro dela, com as divisas no meio entre alinhamentos;
- juntar: duas ou mais faixas da mesma chave viram uma, com a união das larguras e dos comprimentos;
- cortar: a faixa vira duas na coordenada transversal dada;
- esticar (grip): muda uma das quatro bordas (a0, a1, t0, t1) para o valor dado;
- usar: fixa a bitola e o espaçamento da faixa (botão «Usar» da tabela de esforços resistentes, como no TQS); a
  edição guarda também "bitola" (mm) e "s" (m), e o Md continua saindo da grelha.
"""
from __future__ import annotations

from estructo.lajes import faixas as fx
from estructo.modelo import comandos as cmd

BORDAS = ("a0", "a1", "t0", "t1")
MINIMO = 0.05          # m: largura e comprimento mínimos de uma faixa editada


class EdicaoRecusada(ValueError):
    pass


def como_edicao(r: fx.FaixaDesenho) -> dict:
    (a0, a1), (t0, t1) = r.intervalos
    e = {"chave": r.chave, "t0": round(t0, 4), "t1": round(t1, 4), "a0": round(a0, 4), "a1": round(a1, 4)}
    if r.armadura_fixa:
        e.update(bitola=float(r.bitola), s=round(float(r.espacamento), 4))
    return e


def _mesma(e: dict, r: fx.FaixaDesenho) -> bool:
    c = como_edicao(r)
    return all(abs(float(e[k]) - c[k]) < 1e-3 for k in BORDAS) and e["chave"] == c["chave"]


def _da_chave(regs: list[fx.FaixaDesenho], r: fx.FaixaDesenho) -> list[dict]:
    """As faixas da mesma laje e chave de `r`, como edições."""
    return [como_edicao(x) for x in regs if x.chave == r.chave and x.laje_id == r.laje_id]


def explodir(regs, r: fx.FaixaDesenho) -> list[dict]:
    lista = _da_chave(regs, r)
    cs = sorted(set(r.alinhamentos))
    if len(cs) < 2:
        raise EdicaoRecusada("a faixa tem um alinhamento só da grelha")
    (a0, a1), (t0, t1) = r.intervalos
    divisas = [t0] + [(p + q) / 2 for p, q in zip(cs, cs[1:])] + [t1]
    novas = [{"chave": r.chave, "t0": round(p, 4), "t1": round(q, 4), "a0": round(a0, 4), "a1": round(a1, 4)}
             for p, q in zip(divisas, divisas[1:])]
    return [e for e in lista if not _mesma(e, r)] + novas


def juntar(regs, escolhidas: list[fx.FaixaDesenho]) -> list[dict]:
    if len(escolhidas) < 2:
        raise EdicaoRecusada("escolha duas ou mais faixas para juntar")
    r0 = escolhidas[0]
    if any(x.chave != r0.chave or x.laje_id != r0.laje_id for x in escolhidas):
        raise EdicaoRecusada("só se juntam faixas da mesma laje, do mesmo tipo e direção")
    lista = _da_chave(regs, r0)
    ivs = [x.intervalos for x in escolhidas]
    nova = {"chave": r0.chave, "t0": round(min(i[1][0] for i in ivs), 4), "t1": round(max(i[1][1] for i in ivs), 4),
            "a0": round(min(i[0][0] for i in ivs), 4), "a1": round(max(i[0][1] for i in ivs), 4)}
    return [e for e in lista if not any(_mesma(e, x) for x in escolhidas)] + [nova]


def cortar(regs, r: fx.FaixaDesenho, t: float) -> list[dict]:
    (a0, a1), (t0, t1) = r.intervalos
    if not t0 + MINIMO <= t <= t1 - MINIMO:
        raise EdicaoRecusada("o corte tem de ficar dentro da faixa, a pelo menos 5 cm das bordas")
    lista = [e for e in _da_chave(regs, r) if not _mesma(e, r)]
    return lista + [{"chave": r.chave, "t0": round(t0, 4), "t1": round(t, 4), "a0": round(a0, 4), "a1": round(a1, 4)},
                    {"chave": r.chave, "t0": round(t, 4), "t1": round(t1, 4), "a0": round(a0, 4), "a1": round(a1, 4)}]


def esticar(regs, r: fx.FaixaDesenho, borda: str, valor: float) -> list[dict]:
    if borda not in BORDAS:
        raise EdicaoRecusada(f"borda desconhecida: {borda}")
    lista = [e for e in _da_chave(regs, r) if not _mesma(e, r)]
    e = como_edicao(r)
    e[borda] = round(float(valor), 4)
    if e["a1"] - e["a0"] < MINIMO or e["t1"] - e["t0"] < MINIMO:
        raise EdicaoRecusada("a faixa ficaria com menos de 5 cm")
    return lista + [e]


def usar(regs, r: fx.FaixaDesenho, bitola: float, s: float) -> list[dict]:
    """A faixa `r` com a armadura ø`bitola` c/`s` escolhida pelo engenheiro. Recusa a que não cobre a As necessária
    (cálculo ou mínima, que já cobre o Md) ou passa do espaçamento máximo da camada (NBR 6118:2023 20.1)."""
    from estructo.lajes.dimensionamento import area_barra
    if bitola <= 0 or s <= 0:
        raise EdicaoRecusada("bitola e espaçamento têm de ser positivos")
    if area_barra(bitola) / s < r.as_ - 1e-6:
        raise EdicaoRecusada(f"ø{bitola:g} c/{s * 100:.1f} não cobre a As necessária de {r.as_:.2f} cm²/m")
    if r.h > 0 and bitola > r.h * 1000 / 8 + 1e-6:
        raise EdicaoRecusada(f"ø{bitola:g} passa de h/8 = {r.h * 1000 / 8:.1f} mm")
    if s > r.s_max + 1e-6:
        raise EdicaoRecusada(f"o espaçamento passa do máximo de {r.s_max * 100:.0f} cm")
    lista = [e for e in _da_chave(regs, r) if not _mesma(e, r)]
    e = como_edicao(r)
    e.update(bitola=float(bitola), s=round(float(s), 4))
    return lista + [e]


def comando(edificio, laje, chave: str, edicoes: list[dict] | None, descricao: str) -> cmd.Diferenca:
    """O comando de domínio: troca as faixas editadas da `chave` na `laje` por `edicoes` (None: restaura as
    automáticas da chave)."""
    outras = [dict(e) for e in laje.faixas_editadas if e.get("chave") != chave]
    novas = outras + ([dict(e) for e in edicoes] if edicoes else [])
    dif = cmd.alterar(edificio, laje.id, faixas_editadas=novas)
    import dataclasses
    return dataclasses.replace(dif, descricao=descricao)
