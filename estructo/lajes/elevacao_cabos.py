"""LP.6b: elevação dos cabos das lajes protendidas para a prancha (como o «Elevação dos cabos longitudinais» do TQS,
`L_3_9`), sem Qt e sem a grelha: tudo sai dos cabos em planta já gerados (`CaboLaje.alturas`, gravadas no «Gerar todos»
pela elevação da RPU) e do pavimento (espessura das lajes, vigas e pilares atravessados).

- Um desenho por grupo de cabos iguais (mesmo número de feixe, comprimento, perfil e ancoragens), com a quantidade:
  «F3 (4X)», como o «C3 (4X)» do TQS.
- Pontos notáveis do perfil (HIPÓTESE D-1235, a conferir no L_3_9): as pontas, o fim de cada trecho reto junto da
  ancoragem e os pontos altos e baixos (extremos locais); a altura do eixo do cabo acima do fundo LOCAL da laje em cada
  um e a distância entre eles ao longo do cabo (cm).
- A espessura da laje sob o cabo: a «Altura da laje na RPU» quando a RPU tem (`RPU.alturas`), senão a da laje do
  pavimento que contém o ponto.

Unidades: s em m ao longo do cabo (em planta), alturas e espessuras em cm.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.geometria import poligonos as pg
from estructo.lajes import edicao_cabos as ec
from estructo.modelo import protensao_lajes as pl

TOL_PLATO_CM = 0.005           # alturas iguais (gravadas a 0,01 cm) são o mesmo patamar (trecho reto)
RETO_MINIMO_M = 0.05           # patamar junto da ponta mais curto que isto não é trecho reto
PASSO_ESPESSURA_M = 0.10       # amostragem da espessura da laje ao longo do cabo


@dataclass
class PontoNotavel:
    s: float                   # m, do início do cabo
    altura: float              # cm, do fundo local ao eixo do cabo
    tipo: str                  # PONTA ou ESTACAO (antes: RETO, ALTO ou BAIXO, `pontos_notaveis`)


@dataclass
class ApoioNaElevacao:
    s0: float
    s1: float
    nome: str
    tipo: str                  # Pilar ou Viga


@dataclass
class GrupoDeCabos:
    nome: str                                      # «F3»
    quantidade: int
    comprimento: float                             # m
    perfil: list[tuple[float, float]]              # (s m, altura cm), as estações gravadas no cabo
    notaveis: list[PontoNotavel]
    espessuras: list[tuple[float, float, float]]   # (s0, s1, h cm), trechos de espessura constante
    apoios: list[ApoioNaElevacao]
    ancoragem_inicio: str
    ancoragem_fim: str
    cordoalhas: int
    bitola: float
    cabos: list[str] = field(default_factory=list)  # ids

    @property
    def rotulo(self) -> str:
        return f"{self.nome} ({self.quantidade}X)"


def perfil_do_cabo(cabo) -> list[tuple[float, float]]:
    """(s m, altura cm) das estações gravadas no cabo, em ordem."""
    L = pl.comprimento_do_cabo(cabo)
    return [(f * L, h) for f, h in sorted(cabo.alturas or [])]


def pontos_notaveis(perfil: list[tuple[float, float]], tol: float = TOL_PLATO_CM,
                    reto_minimo: float = RETO_MINIMO_M) -> list[PontoNotavel]:
    """As pontas, o fim do trecho reto junto de cada ponta e os extremos locais do perfil (um patamar no meio vale pelo
    ponto do meio dele). HIPÓTESE D-1235."""
    if not perfil:
        return []
    # patamares: corridas de estações com a mesma altura (diferença < tol)
    corridas: list[list[tuple[float, float]]] = [[perfil[0]]]
    for p in perfil[1:]:
        if abs(p[1] - corridas[-1][0][1]) < tol:
            corridas[-1].append(p)
        else:
            corridas.append([p])
    saida = [PontoNotavel(perfil[0][0], perfil[0][1], "PONTA")]
    n = len(corridas)
    if n > 1:
        c0 = corridas[0]
        if c0[-1][0] - c0[0][0] >= reto_minimo:
            saida.append(PontoNotavel(c0[-1][0], c0[-1][1], "RETO"))
        for i in range(1, n - 1):
            h = corridas[i][0][1]
            ha, hd = corridas[i - 1][0][1], corridas[i + 1][0][1]
            if h > ha and h > hd:
                tipo = "ALTO"
            elif h < ha and h < hd:
                tipo = "BAIXO"
            else:
                continue
            s = (corridas[i][0][0] + corridas[i][-1][0]) / 2.0
            saida.append(PontoNotavel(s, sum(q[1] for q in corridas[i]) / len(corridas[i]), tipo))
        cn = corridas[-1]
        if cn[-1][0] - cn[0][0] >= reto_minimo:
            saida.append(PontoNotavel(cn[0][0], cn[0][1], "RETO"))
    saida.append(PontoNotavel(perfil[-1][0], perfil[-1][1], "PONTA"))
    unicos: list[PontoNotavel] = []
    for p in sorted(saida, key=lambda q: q.s):
        if unicos and abs(p.s - unicos[-1].s) < 1e-6:
            continue
        unicos.append(p)
    return unicos


def distancias(notaveis: list[PontoNotavel]) -> list[float]:
    """Distâncias (cm) entre pontos notáveis consecutivos, ao longo do cabo."""
    return [100.0 * (b.s - a.s) for a, b in zip(notaveis, notaveis[1:])]


def _espessura_no_ponto(pavimento, rpu, p, s_rpu: float) -> float | None:
    for s0, s1, h in (getattr(rpu, "alturas", None) or []) if rpu is not None else []:
        if s0 - 1e-9 <= s_rpu <= s1 + 1e-9:
            return 100.0 * float(h)
    laje = laje_no_ponto(pavimento, rpu, p)
    return None if laje is None else 100.0 * float(laje.espessura)


def laje_no_ponto(pavimento, rpu, p):
    """A laje sob o ponto do cabo: só as que cruzam a altura da laje protendida da RPU (VI.10d5f, D-1519: na borda da
    piscina a ponta do cabo cai também na laje rebaixada, e o cabo não desce até ela); a da RPU primeiro."""
    from estructo.lajes import elevacao_rpu as er
    ref = er.laje_da_rpu(pavimento, rpu) if rpu is not None else None
    achadas = [la for la in pavimento.lajes
               if len(la.contorno) >= 3 and pg.ponto_no_poligono(tuple(p), la.contorno) != pg.FORA
               and er.na_altura_da_laje(la, ref)]
    return next((la for la in achadas if la is ref), achadas[0] if achadas else None)


def espessuras_ao_longo(pavimento, cabo, rpu=None, passo: float = PASSO_ESPESSURA_M) -> list[tuple[float, float, float]]:
    """Trechos (s0, s1, h cm) de espessura constante da laje sob o cabo; fora de laje, o trecho fica sem espessura (sai
    da lista). `rpu`: a do cabo (a «Altura da laje na RPU» vale primeiro; s da RPU ≈ s do cabo)."""
    L = pl.comprimento_do_cabo(cabo)
    if L <= 0:
        return []
    n = max(1, int(math.ceil(L / passo)))
    trechos: list[list] = []
    for i in range(n):
        s0, s1 = L * i / n, L * (i + 1) / n
        h = _espessura_no_ponto(pavimento, rpu, ec.ponto_em(cabo.pontos, (s0 + s1) / 2.0), (s0 + s1) / 2.0)
        if h is None:
            continue
        if trechos and abs(trechos[-1][1] - s0) < 1e-9 and abs(trechos[-1][2] - h) < 1e-6:
            trechos[-1][1] = s1
        else:
            trechos.append([s0, s1, h])
    return [tuple(t) for t in trechos]


def _chave(cabo) -> tuple:
    L = pl.comprimento_do_cabo(cabo)
    return (int(cabo.numero), round(L, 1), tuple((round(f, 3), round(h, 1)) for f, h in sorted(cabo.alturas or [])),
            cabo.ancoragem_inicio, cabo.ancoragem_fim, int(cabo.cordoalhas), float(cabo.bitola))


def pontos_das_estacoes(cabo, passo: float | None = None, ponta: float | None = None) -> list[PontoNotavel]:
    """Os pontos cotados na elevação: as pontas e as MESMAS estações da cotagem em planta (Eng. Rodrigo, 06/12/2026:
    «cote as elevações de metro em metro, nos mesmos alinhamentos da cotagem em planta»): a `ponta` das pontas e a cada
    `passo` (m, critérios lajes_prot_ponta_cotas_cabo / _passo_cotas_cabo, `cotas_cabos.estacoes`), com a altura do
    cabo pela mesma interpolação da planta (`edicao_cabos.altura_em`)."""
    from estructo.lajes import cotas_cabos as cc
    L = pl.comprimento_do_cabo(cabo)
    saida = []
    for s in cc.estacoes(L, cc.PASSO_COTAS if passo is None else passo, cc.PONTA_COTAS if ponta is None else ponta):
        h = ec.altura_em(cabo, s / L if L > 0 else 0.0)
        if h is not None:
            saida.append(PontoNotavel(s, round(h, 1), "PONTA" if s < 1e-6 or s > L - 1e-6 else "ESTACAO"))
    return saida


def grupos(edificio, pavimento, direcao: str | None = None, passo: float | None = None,
           ponta: float | None = None) -> list[GrupoDeCabos]:
    """Os grupos de cabos iguais do pavimento com perfil gravado, na ordem do número do feixe. `direcao`: só os de uma
    direção (Principal/Secundária). `passo` e `ponta` (m): as estações cotadas, as mesmas da planta."""
    from estructo.lajes import cabos_planta as cp
    from estructo.lajes import elevacao_rpu as er
    rpus = {r.id: r for r in getattr(pavimento, "rpus", []) or []}
    juntos: dict[tuple, list] = {}
    for c in getattr(pavimento, "cabos_laje", []) or []:
        if len(c.pontos) < 2 or not c.alturas or (direcao is not None and c.direcao != direcao):
            continue
        juntos.setdefault(_chave(c), []).append(c)
    saida = []
    for chave, lista in sorted(juntos.items(), key=lambda kv: kv[0][:2]):
        lista.sort(key=lambda c: c.indice)
        ref = lista[(len(lista) - 1) // 2]                 # o do meio do feixe (o mesmo das cotas da planta)
        perfil = perfil_do_cabo(ref)
        apoios = [ApoioNaElevacao(s0, s1, nome, tipo)
                  for s0, s1, nome, tipo in er.apoios_na_linha(edificio, pavimento, list(ref.pontos))]
        saida.append(GrupoDeCabos(cp.nome_do_feixe(chave[0]), len(lista), pl.comprimento_do_cabo(ref), perfil,
                                  pontos_das_estacoes(ref, passo, ponta), espessuras_ao_longo(pavimento, ref, rpus.get(ref.rpu_id)),
                                  apoios, ref.ancoragem_inicio, ref.ancoragem_fim, int(ref.cordoalhas),
                                  float(ref.bitola), [c.id for c in lista]))
    return saida


@dataclass(frozen=True)
class AncoragemNoCorte:
    """Um caso de ancoragem da prancha: o feixe de `cordoalhas` placas em pé, lado a lado numa linha (regra do Eng.
    Rodrigo de 06/12/2026 para as lajes), a `SEPARACAO_PLACAS_CM` entre eixos, na altura do cabo."""
    tipo: str                  # Ativa ou Passiva
    espessura: float           # cm, da laje na ponta
    altura: float              # cm, do eixo do cabo acima do fundo na ponta
    cordoalhas: int            # placas do feixe (uma por cordoalha)
    quantidade: int            # pontas de cabo iguais (o «Det. Fretagem» vale para todas)
    faixa: float = 100.0       # cm, distância entre os cabos vizinhos na RPU (o prisma horizontal do feixe)
    separacao: float = 8.0     # cm, entre eixos das placas (critério «lajes_prot_separacao_ancoragens», LP.10b)

    @property
    def placas(self) -> int:
        return self.cordoalhas * self.quantidade


FAIXA_AVULSO_CM = 100.0        # cabo avulso (sem RPU): 1 m de borda
# Placas do feixe na borda: a 8 cm entre eixos, a separação das cordoalhas abertas na planta (`cabos_planta`, medida no
# EAGLPRO, HIPÓTESE D-1232/D-1235): a placa em pé tem 5,6 cm de largura, sobram 2,4 cm entre elas
SEPARACAO_PLACAS_CM = 8.0


def ancoragens_para_corte(edificio, pavimento) -> list[AncoragemNoCorte]:
    """Um caso por feixe diferente nas pontas dos cabos: tipo, espessura da laje e altura do cabo na ponta e cordoalhas
    do cabo (1, 2, 3, 4…). Pontas iguais se juntam (`quantidade`); a faixa é a maior distância entre cabos vizinhos da
    RPU com esse feixe (a largura da RPU ÷ os cabos; avulso: 1 m), a favor da segurança no fendilhamento (o prisma
    maior dá a tração maior). Ativa antes da passiva, depois pela espessura, pela altura e pelas cordoalhas. A
    intermediária não tem detalhe (é a caixa no meio do cabo)."""
    from estructo.lajes import cabos_planta as cp
    rpus = {r.id: r for r in getattr(pavimento, "rpus", []) or []}
    por_rpu: dict[str, list] = {}
    for c in getattr(pavimento, "cabos_laje", []) or []:
        if len(c.pontos) < 2 or not c.alturas:
            continue
        por_rpu.setdefault(c.rpu_id or f"avulso:{c.id}", []).append(c)
    casos: dict[tuple, list] = {}
    for cabos in por_rpu.values():
        rpu = rpus.get(cabos[0].rpu_id) if cabos[0].rpu_id else None
        faixa = round(100.0 * float(rpu.largura) / len(cabos), 1) if rpu is not None else FAIXA_AVULSO_CM
        for c in cabos:
            perfil = perfil_do_cabo(c)
            L = pl.comprimento_do_cabo(c)
            for ponta in ("inicio", "fim"):
                tipo = c.ancoragem_inicio if ponta == "inicio" else c.ancoragem_fim
                if tipo not in ("Ativa", "Passiva"):
                    continue
                s_in = min(0.05, L / 2.0) if ponta == "inicio" else max(L - 0.05, L / 2.0)
                h = _espessura_no_ponto(pavimento, rpu, ec.ponto_em(c.pontos, s_in), s_in)
                if h is None:
                    continue
                a = perfil[0][1] if ponta == "inicio" else perfil[-1][1]
                sep = round(100.0 * cp.separacao_do_cabo(c), 1)
                q = casos.setdefault((tipo, round(h, 1), round(a, 1), max(1, int(c.cordoalhas)), sep), [0, 0.0])
                q[0] += 1
                q[1] = max(q[1], faixa)
    ordem = {"Ativa": 0, "Passiva": 1}
    return [AncoragemNoCorte(t, h, a, n, q, f, sep) for (t, h, a, n, sep), (q, f) in
            sorted(casos.items(), key=lambda kv: (ordem[kv[0][0]], kv[0][1:]))]
