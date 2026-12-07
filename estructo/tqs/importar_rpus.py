"""VI.10d2b: as RPUs do Editor de Lajes Protendidas do TQS (EAGLPRO) entram no pavimento importado.

Fonte: os binários da planta, lidos por `estructo.tqs.rpu_dat` (índice ``FOR<nnnn>.RPP`` + ``RPU-<nnnn>.DAT``). Só
entram campos conferidos com as listagens de perdas (ver ``docs/inventario/TQS-RPU-DAT.md``) e as hipóteses de D-1261,
marcadas abaixo. As RTE e os cabos em planta não vêm do TQS: os cabos saem de «Gerar todos» do editor depois do
processamento global, com o número da RPU, como no EAGLPRO.

Unidades: o TQS grava cm; o modelo usa m (o perfil da RPU fica em cm, como o editor guarda).
"""
from __future__ import annotations

import math
from pathlib import Path

from estructo.modelo.protensao_lajes import RegiaoProtensaoUniforme
from estructo.tqs.rpu_dat import V_YCG, EntradaRPP, ErroRPU, RegistroRPU, ler_pavimento

CM = 0.01
_DIRECAO = {1: "Principal", 2: "Secundária"}


def _perfil(reg: RegistroRPU) -> list[tuple[float, float, float]]:
    """(x cm, z cm, θ graus) do cabo, como `RegiaoProtensaoUniforme.perfil`.

    HIPÓTESE (D-1261): z = CG da seção no ponto (vetor 40, medido do fundo) + excentricidade; θ pela diferença central
    entre os pontos vizinhos (o TQS não grava a tangente num campo conferido)."""
    xs, es, ycg = reg.x, reg.excentricidade, reg.vetor(V_YCG)
    zs = [y + e for y, e in zip(ycg, es)]
    n = len(xs)
    saida = []
    for i in range(n):
        a, b = max(i - 1, 0), min(i + 1, n - 1)
        dx = xs[b] - xs[a]
        th = math.degrees(math.atan((zs[b] - zs[a]) / dx)) if dx > 1e-9 else 0.0
        saida.append((round(xs[i], 3), round(zs[i], 4), round(th, 5)))
    return saida


def rpu_do_tqs(entrada: EntradaRPP, reg: RegistroRPU) -> RegiaoProtensaoUniforme:
    """A RPU do Estructo a partir da entrada do índice e do registro vivo.

    Eixo do .RPP no centro da faixa (conferido: o meio do eixo cai no centro dos 4 cantos do registro) → alinhamento
    «Central». Lado −1 da listagem de perdas → «Ativa à esquerda» (início do eixo); +1 → «Ativa à direita»
    (HIPÓTESE D-1261: P0 maior em x = 0 nas RPUs com −1, 119 de 127 na OBRA-4)."""
    return RegiaoProtensaoUniforme(
        nome=f"RPU {entrada.numero}",
        pontos=[(round(x * CM, 4), round(y * CM, 4)) for x, y in entrada.eixo],
        largura=round(entrada.largura * CM, 4),
        alinhamento="Central",
        ancoragem="Ativa à esquerda" if reg.lado_ativo < 0 else "Ativa à direita",
        direcao=_DIRECAO.get(entrada.direcao, "Principal"),
        numero_cabos=int(reg.num_cabos),
        cordoalhas_por_cabo=max(int(reg.cordoalhas_por_cabo), 1),
        perfil=_perfil(reg) if reg.num_pontos >= 2 else [],
        descricao="importada do TQS (EAGLPRO)",
    )


def importar_rpus(edificio, pastas: dict[str, Path]) -> list[str]:
    """Na importação pela pasta do TQS: as RPUs vivas de cada planta (`pastas`: id do pavimento → pasta da planta)
    entram em `pavimento.rpus` (o pavimento não é marcado protendido: ver abaixo). Os cabos em planta NÃO vêm: como no TQS,
    saem de «Gerar todos» do editor depois do processamento global (as alturas deles dependem da elevação). Planta sem
    RPU: nada.
    Arquivos ilegíveis: a planta fica sem RPUs, com aviso; as outras seguem."""
    avisos: list[str] = []
    for pav in edificio.pavimentos:
        pasta = pastas.get(pav.id)
        if pasta is None or not Path(pasta).is_dir():
            continue
        dats = sorted(Path(pasta).glob("RPU-*.DAT"))
        if not dats:
            continue
        try:
            planta = int(dats[0].stem[4:])
            indice, vivas = ler_pavimento(pasta, planta)
        except (OSError, ValueError, ErroRPU) as erro:
            avisos.append(f"{pav.nome}: RPUs do TQS não lidas ({dats[0].name}: {erro})")
            continue
        entradas = {e.numero: e for e in indice.rpus}
        novas = []
        for reg in vivas:
            rpu = rpu_do_tqs(entradas[reg.numero], reg)
            pav.rpus.append(rpu)
            novas.append(rpu)
        if novas:
            # o pavimento NÃO é marcado protendido aqui: a marca troca o fck das vigas e lajes da planta
            # (`Edificio.fck_protendidos`); quem decide é o engenheiro (a consistência do editor avisa)
            avisos.append(f"{pav.nome}: {len(novas)} RPU(s) do TQS trazidas para o editor de lajes protendidas "
                          f"({dats[0].name}; RTE não importadas; cabos pelo «Gerar todos» do editor)")
    return avisos
