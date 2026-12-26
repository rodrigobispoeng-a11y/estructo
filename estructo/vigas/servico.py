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
import dataclasses
import math
from dataclasses import dataclass, field

from estructo.analitico import combinacoes as cm
from estructo.analitico import els_grelha as eg
from estructo.fundacoes.blocos import cargas as cb
from estructo.vigas import armacao as am
from estructo.vigas import detalhamento as dt
from estructo.vigas import els
from estructo.vigas import fissuracao as fs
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
                      ocorrencia: int | None = None, divisoes: int = 10, eixo=None, estacoes_de=None) -> Deformada:
    """Deformada da viga na grelha não linear resolvida (S.4c): (u, v, w) locais na estação (S.4b) levados aos eixos
    globais; a flecha é −uz. `estacoes_de`: outro snapshot da mesma grelha que dá as estações (as cargas em trecho e
    concentradas criam estações próprias), para somar ou subtrair deformadas de casos diferentes ponto a ponto."""
    snap, r = res.snapshot, res.resultado
    barras = lt.barras_da_viga(snap, viga_id, tipo, ocorrencia)
    if not barras:
        raise lt.ErroLeitura(f"Nenhuma barra «{tipo}» da viga {viga_id} no snapshot.")
    pontos, geometria = lt.estacoes_da_viga(estacoes_de or snap, r.eixos, barras, viga_id, divisoes, eixo)
    xs, ws = [], []
    locais = cm.deslocamentos_das_estacoes(snap, r, [e for _s, _b, e in pontos])       # PG.73: todas de uma vez
    for (s, b, _e), uvw in zip(pontos, locais):
        eixos = geometria[b.id][0]
        ug = lt._global(uvw, eixos)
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
    fator_modulo: float = 1.0           # D-2603: o fator do módulo já embutido nas cargas (só para a memória)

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
        vao = v.efetivo(entrada.secao_vao(v)[1])                       # D-411: a altura do vão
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

    Em cada face, a menor área das armaduras principais (`fissuracao.bitolas_tracionadas`: as que entram no MRd; na
    armação importada do TQS, todas as longitudinais da face) presentes no trecho, nas
    pontas, nas pontas das barras da face que caem dentro dele e no meio de cada par vizinho desses pontos (a armadura é
    constante por partes, então um vazio entre duas barras não escapa) (a favor da segurança: menos aço, menos
    rigidez de Branson e mais flecha); zero só quando a face não tem barra principal no trecho. Porta-estribos, As′
    e pele ficam de fora (também a favor da segurança). c (m) é a distância do CG das barras à face no arranjo real
    em camadas (`detalhamento.arranjar`), cada barra com a bitola dela (D-1030) e, com bitolas diferentes, as mais
    grossas mais perto da linha neutra (`fissuracao.armadura_de_bitolas`, D-1790)."""
    par = par or am.ParametrosArmacao()
    ent, pv = res.entrada, res.parametros
    c = pv.cobrimento
    lo, hi = max(sa, ent.s_inicio + c), min(sb, ent.s_fim - c)
    phi_t = fs.bitola_do_estribo(arm, pv)
    b_cm, h_cm = (x * 100.0 for x in ent.secao((lo + hi) / 2.0))                            # D-411: a seção do trecho
    saida = {}
    for face in (am.INFERIOR, am.SUPERIOR):
        pontos = {lo, hi, (lo + hi) / 2.0}
        pontos |= {p for b in arm.barras if b.face == face for p in (b.s0, b.s1) if lo - TOL <= p <= hi + TOL}
        # a armadura é constante por partes entre as pontas: com o ponto médio de cada par vizinho, nenhum vazio escapa
        ordem = sorted(pontos)
        pontos |= {(p + q) / 2.0 for p, q in zip(ordem, ordem[1:])}
        grupos = {g for g in (fs.bitolas_tracionadas(arm, face, x) for x in pontos) if g}
        if not grupos:
            saida[face] = (0.0, 0.0)
            continue
        phis = min(grupos, key=lambda g: (sum(pm.area_barra(p) for p in g), g))
        if len(phis) == 1:                             # uma barra não forma arranjo: no canto, na 1ª camada
            saida[face] = (pm.area_barra(phis[0]) / 1e4, c + (phi_t + phis[0] / 2.0) / 1000.0)
            continue
        arr = dt.arranjar(len(phis), phis[0], b_cm, c * 100.0, phi_t, par.brita, par.vibrador_na(face))
        a = fs.armadura_de_bitolas(phis, arr.barras, h_cm)
        saida[face] = (a.as_t / 1e4, (h_cm - a.d) / 100.0)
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


# ---------------------------------------------------------------- V.4b2c: vibração (23.3) pela grelha (D-292)

GRAVIDADE = 9.80665                   # m/s²


@dataclass(frozen=True)
class VibracaoViga:
    caso: str                         # chave de els.FREQ_CRITICA
    f_crit: float                     # Hz (Tabela 23.1)
    f_sistema: float | None           # Hz, Rayleigh na deformada da grelha (D-292, item 1)
    f_vaos: tuple[tuple[int, float], ...]   # (vão, Hz) de Dunkerley no vão solto (D-292, itens 2 e 3)
    pulados: tuple[int, ...] = ()     # vãos sem estimativa (sem flecha ou sem carga no sentido da gravidade)
    avisos: tuple[str, ...] = ()
    modal: bool = False               # V.4b2d: f_sistema é a 1ª frequência da análise modal da grelha (23.3)

    @property
    def f(self) -> float:
        valores = [v for _, v in self.f_vaos] + ([self.f_sistema] if self.f_sistema is not None else [])
        return min(valores)

    @property
    def governa(self) -> str:
        if self.modal:
            return "análise modal"
        if self.f_sistema is not None and all(self.f_sistema <= v for _, v in self.f_vaos):
            return "grelha"
        return f"vão {min(self.f_vaos, key=lambda p: p[1])[0]}"

    @property
    def f_min(self) -> float:
        """23.3: f > 1,2·fcrit; a Emenda 1:2026 acrescenta que a frequência do piso nunca fica abaixo de 3 Hz."""
        return max(1.2 * self.f_crit, F_PISO_MIN)

    @property
    def ok(self) -> bool:
        """Só com todos os vãos estimados: um vão pulado pode ser o que governa."""
        return self.passa and not self.pulados

    @property
    def passa(self) -> bool:
        """f > 1,2·fcrit (23.3) e f ≥ 3 Hz (Emenda 1:2026: só abaixo de 3 Hz é vedado)."""
        return self.f > 1.2 * self.f_crit and self.f >= F_PISO_MIN


F_PISO_MIN = 3.0                      # Hz, 23.3 com a Emenda 1:2026
AVISO_MODAL = ("vibração (23.3): a NBR 6118 pede as frequências naturais por análise modal; a frequência dada é a "
               "estimativa por Rayleigh e Dunkerley sobre a deformada da grelha (D-292) até a análise modal da grelha.")


def vibracao_modal(modal, caso: str = "escritorio") -> VibracaoViga:
    """V.4b2d: verificação de 23.3 com a análise modal da grelha do pavimento (`analitico.modal`, S.10, D-365), como
    pede a norma: fn > 1,2·fcrit (Tabela 23.1) e fn ≥ 3 Hz (Emenda 1:2026). `modal`: o `ResultadoModal` da combinação
    frequente (massas de 11.8.3.1); com a rigidez fissurada, o do `snapshot.modos_snapshot` sobre o snapshot do
    `els_grelha.resolver` (D-365). fn é a 1ª frequência do pavimento, qualquer que seja o modo (a favor da segurança:
    um modo local de outra peça também conta para a viga)."""
    if caso not in els.FREQ_CRITICA:
        raise ValueError(f"Caso de vibração desconhecido: {caso!r} (Tabela 23.1: {', '.join(els.FREQ_CRITICA)}).")
    if not modal.frequencias:
        raise ValueError("Vibração: a análise modal não achou modo com massa (" +
                         "; ".join(getattr(a, "mensagem", str(a)) for a in modal.avisos) + ").")
    herdados = tuple(f"análise modal: {getattr(a, 'mensagem', a)}" for a in modal.avisos)
    vib = VibracaoViga(caso, els.FREQ_CRITICA[caso][0], float(modal.frequencias[0]), (), avisos=herdados, modal=True)
    if not vib.passa:
        rotulo = "1,2·fcrit" if vib.f_min > F_PISO_MIN else "3 Hz (Emenda 1:2026)"
        vib = dataclasses.replace(vib, avisos=herdados + (
            f"Frequência natural de {_br(vib.f)} Hz (análise modal do pavimento, combinação {modal.caso}) abaixo de "
            f"{rotulo} = {_br(vib.f_min)} Hz (23.3, Tabela 23.1, {els.FREQ_CRITICA[caso][1]}): aumente a rigidez.",))
    return vib


def vibracao_fissurada(snap, combinacao, projeto, edificio, armaduras=None, caso: str = "escritorio",
                       n_modos: int = 6) -> VibracaoViga:
    """V.4b2d com a rigidez fissurada (decisão do Eng. Rodrigo na D-365, 15/11/2026: «use a inércia fissurada»): a
    grelha não linear da combinação frequente com a rigidez de Branson por barra e a armadura real da viga
    (`els_grelha.resolver`, S.4c; `armaduras_da_grelha`) e a análise modal sobre o snapshot com esses fatores de
    inércia (`snapshot.modos_snapshot`), que vai à `vibracao_modal`."""
    from estructo.analitico import els_grelha as eg
    from estructo.analitico.solver import snapshot as ss
    r = eg.resolver_pelo_criterio(snap, combinacao, projeto, edificio, armaduras)
    vib = vibracao_modal(ss.modos_snapshot(r.snapshot, combinacao.nome, n_modos), caso)
    return dataclasses.replace(vib, avisos=tuple(f"grelha fissurada: {a}" for a in r.avisos) + vib.avisos)


def _br(v: float) -> str:
    return f"{v:.2f}".replace(".", ",")


def _amostras(a: float, b: float, extras, n: int = 400) -> list[float]:
    xs = {a + (b - a) * i / n for i in range(n + 1)} | {x for x in extras if a < x < b}
    return sorted(xs)


def _integral(f, a: float, b: float, extras) -> float:
    pts = _amostras(a, b, extras)
    return sum(0.5 * (f(x0) + f(x1)) * (x1 - x0) for x0, x1 in zip(pts, pts[1:]))


def vibracao(deformada: Deformada, esforco, entrada: VigaEntrada, caso: str = "escritorio") -> VibracaoViga:
    """1ª frequência natural da viga pela grelha (hipótese da D-292) e a verificação de 23.3, f > 1,2·fcrit
    (Tabela 23.1). `deformada`: a da combinação frequente na grelha (`deformada_da_viga`, flecha para baixo positiva,
    m); `esforco`: o `EsforcoViga` com o diagrama ELS-FREQ da mesma combinação (M em kN·m, V em kN). Massas: as
    cargas do diagrama, p·ds = −dV em cada trecho (um salto de V é uma carga concentrada); os saltos nos centros dos
    apoios são reações e ficam de fora.

    1. Rayleigh na deformada absoluta da grelha: ω² = g·Σ p·w / Σ |p|·w² (com o recalque dos apoios em outras vigas).
    2. Vão entre apoios, solto da continuidade (biapoiado): EI equivalente pelo trabalho virtual, EI = ∫M·m̄ ds / δ,
       com δ = w(meio) − média de w nos centros dos apoios e m̄ o momento da carga unitária no meio do vão biapoiado;
       frequência de Dunkerley com as massas reais do vão, 1/ω² = Σ (|p|·ds/g)·(ξ − a)²(b − ξ)²/(3·EI·ℓ) (a
       flexibilidade do vão biapoiado no ponto da massa). Soltar restrições e Dunkerley só baixam a frequência: é
       limite inferior do modo da viga sobre apoios rígidos (na carga uniforme, ω² = 90·EI/(m·ℓ⁴), contra π⁴ do modo
       exato).
    3. Balanço: EI equivalente pelo trabalho virtual na ponta e no meio, eliminando o giro da raiz
       (w(x) − w(raiz) − θ·x = ∫M·m̄/EI nos dois pontos), e Dunkerley do balanço engastado, flexibilidade (ξ − s_raiz)³/(3·EI).
       A raiz real gira: não é limite inferior
       (registrado na D-292)."""
    from estructo.vigas.esforcos import ELS_FREQ
    if caso not in els.FREQ_CRITICA:
        raise ValueError(f"Caso de vibração desconhecido: {caso}.")
    diags = esforco.do_tipo(ELS_FREQ)
    if len(diags) != 1:
        raise ValueError("A vibração usa um diagrama ELS-FREQ (o da combinação da deformada).")
    d = diags[0]
    if not d.v:
        raise ValueError(f"{d.nome}: o diagrama frequente não traz V; as massas da vibração saem de −dV/ds.")
    xs, vs = d.x, d.v
    centros = [a.centro for a in entrada.apoios]
    cargas = []                                       # (ξ, p·ds em kN) de cada trecho do diagrama
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        if x1 - x0 <= TOL and any(abs(x0 - c) <= 1e-6 for c in centros):
            continue                                  # reação do apoio
        cargas.append((0.5 * (x0 + x1), -(vs[i + 1] - vs[i])))
    avisos: list[str] = []
    num = sum(c * deformada.valor(x) for x, c in cargas)
    den = sum(abs(c) * deformada.valor(x) ** 2 for x, c in cargas)
    f_sis = math.sqrt(GRAVIDADE * num / den) / (2.0 * math.pi) if den > 0 and num > 0 else None
    if f_sis is None:
        avisos.append("Sem massa ou sem deformada no sentido das cargas: Rayleigh da grelha não calculado.")
    f_vaos, pulados = [], []
    for v in entrada.vaos:
        if not v.balanco:
            a, b = v.apoio_esq.centro, v.apoio_dir.centro
            ell, meio = b - a, 0.5 * (a + b)
            delta = deformada.valor(meio) - 0.5 * (deformada.valor(a) + deformada.valor(b))
            trab = _integral(lambda x: d.valor("m", x) * ((x - a) / 2.0 if x <= meio else (b - x) / 2.0), a, b,
                             list(xs) + [meio])

            def flex(x, a=a, b=b, ell=ell):
                return (x - a) ** 2 * (b - x) ** 2 / (3.0 * ell)
        else:
            raiz = v.apoio_esq.centro if v.apoio_esq is not None else v.apoio_dir.centro
            ponta = entrada.s_fim if v.apoio_esq is not None else entrada.s_inicio
            sentido = 1.0 if ponta > raiz else -1.0
            a, b = sorted((raiz, ponta))
            ell = abs(ponta - raiz)
            meio = raiz + sentido * ell / 2.0

            def trabalho(alvo):
                # M do balanço com tração em cima (negativo no diagrama); m̄ = distância até o ponto da carga unitária
                return _integral(lambda x: -d.valor("m", x) * max(abs(alvo - raiz) - abs(x - raiz), 0.0), a, b,
                                 list(xs) + [meio])
            # w(x) − w(raiz) − θ·x = ∫M·m̄/EI na ponta e no meio: θ (giro da raiz, desconhecido) se elimina
            u_p, u_m = deformada.valor(ponta) - deformada.valor(raiz), deformada.valor(meio) - deformada.valor(raiz)
            delta = u_p / ell - u_m / (ell / 2.0)
            trab = trabalho(ponta) / ell - trabalho(meio) / (ell / 2.0)

            def flex(x, raiz=raiz):
                return abs(x - raiz) ** 3 / 3.0
        massa = [(x, c) for x, c in cargas if a + 1e-6 < x < b - 1e-6]
        if delta <= 0 or trab <= 0 or not massa:
            pulados.append(v.indice)
            avisos.append(f"Vão {v.indice}: sem flecha ou sem carga no sentido da gravidade; a frequência do vão não "
                          "foi estimada e a vibração não fica verificada.")
            continue
        ei = trab / delta
        inv = sum(abs(c) / GRAVIDADE * flex(x) / ei for x, c in massa)          # 1/ω² (Dunkerley)
        f_vaos.append((v.indice, 1.0 / math.sqrt(inv) / (2.0 * math.pi)))
    if f_sis is None and not f_vaos:
        raise ValueError("Vibração: nem o Rayleigh da grelha nem os vãos puderam ser calculados.")
    vib = VibracaoViga(caso, els.FREQ_CRITICA[caso][0], f_sis, tuple(f_vaos), tuple(pulados), tuple(avisos))
    if not vib.passa:
        rotulo = "1,2·fcrit" if vib.f_min > F_PISO_MIN else "3 Hz (Emenda 1:2026)"
        avisos.append(f"Frequência natural de {_br(vib.f)} Hz ({vib.governa}) abaixo de {rotulo} = "
                      f"{_br(vib.f_min)} Hz (23.3, Tabela 23.1, {els.FREQ_CRITICA[caso][1]}): aumente a rigidez.")
        vib = dataclasses.replace(vib, avisos=tuple(avisos))
    return vib


__all__ = ["Deformada", "FlechaVao", "deformada_da_viga", "flechas", "armadura_no_trecho", "armaduras_da_grelha",
           "VibracaoViga", "vibracao", "vibracao_modal", "vibracao_fissurada", "AVISO_MODAL", "F_PISO_MIN"]
