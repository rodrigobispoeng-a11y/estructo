"""V.4b: flecha das vigas pela grelha do pavimento (D-287). Sem Qt; kN, m.

O ELS da viga é verificado na grelha do pavimento, como no TQS, e não na viga isolada (D-287). A grelha não linear da
frente Análise (S.4c, `analitico.els_grelha.resolver`) já resolve a combinação de serviço com a rigidez de Branson por
barra (17.3.2.1.1). Daqui sai:

- a deformada vertical da viga ao longo do eixo (`deformada_da_viga`), lida nas estações das barras pelo S.4b
  (`combinacoes.deslocamento_na_estacao`, Hermite) e levada aos eixos globais, com a flecha para baixo positiva;
- a flecha de cada vão (`flechas`), com a flecha diferida da fluência (17.3.2.1.2) e o limite da Tabela 13.3.

Flecha imediata do vão (hipótese conservadora, D-290): o maior entre o deslocamento absoluto da grelha no vão e o
deslocamento relativo à corda que liga os centros dos apoios (no balanço, relativo ao centro do apoio, com o giro do
apoio incluído). Fluência (17.3.2.1.2): at = ai·(1 + αf), αf = Δξ/(1 + 50ρ′), Δξ = ξ(t) − ξ(t0), ξ(t ≥ 70 meses) = 2
(Tabela 17.1; `els.xi`), aplicada à flecha imediata da combinação quase permanente inteira (hipótese, D-290). Sem a
idade t0, ξ(t0) = 0 (Δξ = 2, conservador); sem ρ′, ρ′ = 0 (conservador). Limite (13.3, Tabela 13.3): ℓ/n com ℓ o vão
efetivo (14.6.2.4) e o dobro do balanço; ℓ/500 com o teto de 10 mm. A contraflecha a0 compensa só os limites ℓ/250 e
ℓ/350 e fica limitada a ℓ/350 (Tabela 13.3, nota b), como no motor da viga (`els.Flecha`).
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.analitico import els_grelha as eg
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import armacao as am
from estructo.vigas import detalhamento as dt
from estructo.vigas import els
from estructo.vigas import parametros as pm
from estructo.vigas import leitura as lt
from estructo.vigas.entrada import VaoViga, VigaEntrada

TOL = 1e-9


@dataclass(frozen=True)
class Deformada:
    """Flecha vertical (m, para baixo positiva) ao longo do eixo da viga numa combinação de serviço."""
    viga_id: str
    combinacao: str
    s: tuple[float, ...]
    w: tuple[float, ...]
    avisos: tuple[str, ...] = ()
    finalidade: str = cb.QUASE_PERMANENTE

    def valor(self, s: float) -> float:
        """Interpolação linear entre as estações (fora do diagrama, o valor da ponta)."""
        xs = self.s
        if s <= xs[0]:
            return self.w[0]
        if s >= xs[-1]:
            return self.w[-1]
        k = bisect.bisect_right(xs, s)
        x0, x1 = xs[k - 1], xs[k]
        if x1 - x0 < TOL:
            return self.w[k]
        return self.w[k - 1] + (self.w[k] - self.w[k - 1]) * (s - x0) / (x1 - x0)


def deformada_da_viga(res: eg.ResultadoNaoLinear, viga_id: str, tipo: str = lt.GRELHA,
                      ocorrencia: int | None = None, divisoes: int = 10, eixo=None) -> Deformada:
    """Deformada da viga na grelha não linear resolvida (S.4c): (u, v, w) locais na estação (S.4b) levados aos eixos
    globais; a flecha é −uz."""
    snap, r = res.snapshot, res.resultado
    barras = lt.barras_da_viga(snap, viga_id, tipo, ocorrencia)
    if not barras:
        raise lt.ErroLeitura(f"Nenhuma barra «{tipo}» da viga {viga_id} no snapshot.")
    pontos, geometria = lt.estacoes_da_viga(snap, r.eixos, barras, viga_id, divisoes, eixo)
    xs, ws = [], []
    for s, b, e in pontos:
        eixos = geometria[b.id][0]
        ug = lt._global(cm.deslocamento_na_estacao(snap, r, e), eixos)
        xs.append(float(s))
        ws.append(float(-ug[2]))
    return Deformada(viga_id, res.combinacao.nome, tuple(xs), tuple(ws), tuple(res.avisos), res.combinacao.finalidade)


@dataclass(frozen=True)
class FlechaVao:
    indice: int
    balanco: bool
    vao: float                    # m, ℓ efetivo (14.6.2.4)
    s_ini: float                  # m, trecho examinado (centros dos apoios; ponta livre no balanço)
    s_fim: float
    ai_absoluta: float            # m, maior |deslocamento| da grelha no trecho
    ai_relativa: float            # m, maior |deslocamento| relativo à corda dos apoios
    s_max: float                  # m, posição da flecha adotada
    t0: float | None              # meses
    xi_t0: float
    rho_c: float                  # ρ′ = As′/(bw·d)
    alpha_f: float
    lim_den: int
    lim: float                    # m
    a0: float = 0.0               # m, contraflecha
    avisos: tuple[str, ...] = field(default_factory=tuple)

    @property
    def ai(self) -> float:
        """Flecha imediata adotada: a maior das duas (D-290)."""
        return max(self.ai_absoluta, self.ai_relativa)

    @property
    def at(self) -> float:
        return self.ai * (1.0 + self.alpha_f)

    @property
    def compensavel(self) -> bool:
        return self.lim_den in (250, 350)

    @property
    def a_verif(self) -> float:
        return self.at - self.a0 if self.compensavel else self.at

    @property
    def ok(self) -> bool:
        return self.a_verif <= self.lim + TOL


def _trecho(v: VaoViga, ultimo: bool, comprimento: float) -> tuple[float, float]:
    a = v.apoio_esq.centro if v.apoio_esq is not None else v.s0
    b = v.apoio_dir.centro if v.apoio_dir is not None else v.s1
    if v.apoio_esq is None and v.indice == 1:
        a = min(a, 0.0)
    if v.apoio_dir is None and ultimo:
        b = max(b, comprimento)
    return a, b


def flechas(deformada: Deformada, entrada: VigaEntrada, t0: float | None = None,
            rho_c: dict[int, float] | None = None, lim_den: int = 250,
            contraflecha: dict[int, float] | None = None) -> list[FlechaVao]:
    """Flecha de cada vão da viga (ver o cabeçalho). `rho_c` e `contraflecha` por índice do vão; `t0` em meses."""
    if lim_den not in els.LIMITES_FLECHA:
        raise ValueError(f"Limite ℓ/{lim_den} fora da Tabela 13.3: use {', '.join(map(str, els.LIMITES_FLECHA))}.")
    if t0 is not None and not 0.0 < t0 < els.T_FINAL:
        raise ValueError("A idade t0 da carga de longa duração deve ficar entre 0 e 70 meses.")
    if deformada.finalidade != cb.QUASE_PERMANENTE:
        raise ValueError(f"{deformada.combinacao}: a flecha total com a fluência usa a combinação quase permanente.")
    rho_c, contraflecha = rho_c or {}, contraflecha or {}
    x0 = 0.0 if t0 is None else els.xi(t0)
    saida = []
    for k, v in enumerate(entrada.vaos):
        a, b = _trecho(v, k == len(entrada.vaos) - 1, entrada.comprimento)
        wa, wb = deformada.valor(a), deformada.valor(b)
        # pares (s, w) como vêm, com as duas faces de cada salto (estações repetidas nas emendas)
        pares = [(a, wa)] + [(s, w) for s, w in zip(deformada.s, deformada.w) if a - TOL <= s <= b + TOL] + [(b, wb)]
        if v.balanco:
            apoio = v.apoio_dir if v.apoio_dir is not None else v.apoio_esq
            w0 = deformada.valor(apoio.centro) if apoio is not None else 0.0

            def corda(s, w0=w0):
                return w0
        else:
            def corda(s, a=a, b=b, wa=wa, wb=wb):
                return wa + (wb - wa) * (s - a) / (b - a)
        ab = max(pares, key=lambda p: abs(p[1]))
        rl = max(pares, key=lambda p: abs(p[1] - corda(p[0])))
        ai_abs, ai_rel = abs(ab[1]), abs(rl[1] - corda(rl[0]))
        rc = rho_c.get(v.indice, 0.0)
        alpha_f = (2.0 - x0) / (1.0 + 50.0 * rc)
        vao = v.efetivo(entrada.h)
        lim = els.limite_flecha((2.0 if v.balanco else 1.0) * vao * 100.0, lim_den) / 100.0   # a função é em cm
        a0 = max(contraflecha.get(v.indice, 0.0), 0.0)
        avisos = []
        if t0 is None:
            avisos.append("Sem a idade t0 da carga de longa duração: ξ(t0) = 0 (hipótese conservadora, D-290).")
        if a0 > (2.0 if v.balanco else 1.0) * vao / 350.0 + TOL:
            avisos.append("Contraflecha maior que ℓ/350 (Tabela 13.3, nota b): reduza a contraflecha.")
        at = max(ai_abs, ai_rel) * (1.0 + alpha_f)
        if lim_den in (250, 350) and a0 > at + TOL:
            avisos.append("Contraflecha maior que a flecha total: a viga fica acima da horizontal no longo prazo.")
        if a0 > 0 and lim_den == 500:
            avisos.append("O limite ℓ/500 é do deslocamento após a construção da parede: a contraflecha não entra.")
        saida.append(FlechaVao(v.indice, v.balanco, vao, a, b, ai_abs, ai_rel, (ab if ai_abs >= ai_rel else rl)[0], t0,
                               x0, rc, alpha_f, lim_den, lim, a0, tuple(avisos)))
    return saida


# ---------------------------------------------------------------- V.4b2b: armadura real para a grelha não linear


def armadura_no_trecho(arm: am.ArmacaoViga, res, sa: float, sb: float,
                       par: am.ParametrosArmacao | None = None) -> eg.ArmaduraBarra:
    """Armadura da barra da grelha que cobre o trecho [sa, sb] do eixo (m), a partir da armação do V.6.

    Em cada face, a menor das armaduras principais (as que entram no MRd, `mrd_barra > 0`) presentes no trecho, nas
    pontas, nas pontas das barras da face que caem dentro dele e no meio de cada par vizinho desses pontos (n é constante
    por partes, então um vazio entre duas barras não escapa) (a favor da segurança: menos aço, menos
    rigidez de Branson e mais flecha); zero só quando a face não tem barra principal no trecho. Porta-estribos, As′
    e pele ficam de fora (também a favor da segurança). c (m) é a distância do CG das barras à face no arranjo real
    em camadas (`detalhamento.arranjar`), com a bitola `phi_long` do V.5."""
    par = par or am.ParametrosArmacao()
    ent, pv = res.entrada, res.parametros
    c = pv.cobrimento
    lo, hi = max(sa, ent.s_inicio + c), min(sb, ent.s_fim - c)
    saida = {}
    for face in (am.INFERIOR, am.SUPERIOR):
        pontos = {lo, hi, (lo + hi) / 2.0}
        pontos |= {p for b in arm.barras if b.face == face and b.mrd_barra > 0 for p in (b.s0, b.s1)
                   if lo - TOL <= p <= hi + TOL}
        # n é constante por partes entre as pontas: com o ponto médio de cada par vizinho, nenhum vazio escapa
        ordem = sorted(pontos)
        pontos |= {(p + q) / 2.0 for p, q in zip(ordem, ordem[1:])}
        ns = [n for n in (am._n_barras(arm.barras, face, x) for x in pontos) if n > 0]
        n = min(ns) if ns else 0
        if n == 0:
            saida[face] = (0.0, 0.0)
            continue
        if n == 1:                                     # uma barra não forma arranjo: no canto, na 1ª camada
            saida[face] = (pm.area_barra(pv.phi_long) / 1e4, c + (pv.phi_estribo + pv.phi_long / 2.0) / 1000.0)
            continue
        arr = dt.arranjar(n, pv.phi_long, ent.b * 100.0, c * 100.0, pv.phi_estribo, par.brita)
        saida[face] = (arr.area / 1e4, arr.prof_cg / 100.0)
    (ai, ci), (as_, cs) = saida[am.INFERIOR], saida[am.SUPERIOR]
    return eg.ArmaduraBarra(ai, as_, ci, cs)


def armaduras_da_grelha(snap, viga_id: str, arm, res, tipo: str = lt.GRELHA, ocorrencia: int | None = None,
                        par=None) -> dict[str, eg.ArmaduraBarra]:
    """`ArmaduraBarra` de cada barra da viga na grelha (`armaduras` do `els_grelha.resolver`, S.4c) pela armação do
    V.6: o trecho de cada barra é o intervalo (sa, sb) da origem dela no eixo da viga (`armadura_no_trecho`)."""
    saida = {}
    for b in lt.barras_da_viga(snap, viga_id, tipo, ocorrencia):
        sa, sb = sorted(lt._origem(b, viga_id).intervalo)
        saida[b.id] = armadura_no_trecho(arm, res, sa, sb, par)
    return saida


__all__ = ["Deformada", "FlechaVao", "deformada_da_viga", "flechas", "armadura_no_trecho", "armaduras_da_grelha"]
