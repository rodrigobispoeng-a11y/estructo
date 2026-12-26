"""V.4b2a: abertura de fissuras da viga com os esforços frequentes e a armadura do V.6. Sem Qt; kN, m.

O momento é o da combinação frequente (11.8.3.1, ψ1) que chega à viga pelos diagramas `ELS-FREQ` do `EsforcoViga`
(D-287: no edifício, os da grelha do pavimento; aqui a viga só lê o diagrama). A armadura é a que o V.6 colocou
(`armacao.ArmacaoViga`): em cada ponto, as barras principais da face tracionada que passam ali (as que entram no MRd,
`mrd_barra > 0`), no arranjo real em camadas junto com o As′ e os porta-estribos do ponto (`armacao.arranjo_misto`, V.6c3b: as
principais nas posições de menor d, a favor da segurança), cada uma com a bitola dela (D-1030: a bitola muda por seção).

Cálculo da seção (17.3.3.2), pelo motor do VigaCalc (`els.fissuracao`, sem mudar o cálculo):
- Mr = α·fct·Ic/yt, fct = fctk,inf = 0,7·fctm, α = 1,5 na seção retangular e 1,2 na T com a mesa comprimida
  (17.3.1); abaixo de Mr, wk = 0;
- estádio II (concreto à tração desprezado, aço homogeneizado por αe = Es/Ecs, 8.2.8 e 8.3.5);
- σs = αe·M·(d1 − x)/I2 na camada mais afastada da linha neutra;
- wk = mín(wk1; wk2), wk1 = φ/(12,5·η1)·σs/Es·(4/ρr + 45), wk2 = φ/(12,5·η1)·σs/Es·3σs/fctm, ρr = As/Acr com
  Acr = bw·mín(prof + 7,5φ; h − x) (a área de envolvimento de todas as barras da face, como no VigaCalc);
- limite wk,lim da Tabela 13.4 pela classe de agressividade (CAA I 0,4 mm; II e III 0,3 mm; IV 0,2 mm).

Seção T (VT.2, D-1680): com a mesa colaborante na entrada (`VigaEntrada.mesas`, a mesma da grelha e do ELU, D-1630),
o momento positivo (mesa comprimida) usa a T no Mr (α = 1,2, Ic e yt da T) e no estádio II (a linha neutra pode
cortar a mesa ou cair na alma); a mesa é a menor do vão (`VigaEntrada.mesa_vao`) e, sobre um apoio, a menor dos
vãos vizinhos (menos mesa, Mr menor e σs maior: a favor da segurança). No negativo (mesa tracionada) a mesa é
desprezada e a seção fica retangular (HIPÓTESE CONSERVADORA da D-1680, como a calculadora de fissuras do TQS, que
desconsidera a mesa pelo sinal do momento): a mesa tracionada só subiria o Mr (α = 1,3 da T invertida) e o estádio II
não muda, porque o concreto tracionado não conta. Acr segue com a largura da alma bw (ρr menor, wk1 maior).

Hipóteses (a favor da segurança): As′ não entra no estádio II (sem ela a linha neutra sobe e σs cresce); os
porta-estribos e a pele também não. Nos apoios, como no ELU (D-288, `dimensionamento.momento_no_apoio`), entram as
faces e o centro: com trecho rígido o diagrama para na face; sem ele, vale o pico no centro, sem o arredondamento de
14.6.3. αe = Es/Ecs, como no motor do VigaCalc e no Bastos (D-291, decidido pelo Eng. Rodrigo em 14/11/2026: αe = Es/Ecs em todo o Estructo). Os pontos
verificados são os do diagrama, as faces e os centros dos apoios e as pontas das barras principais (logo depois do
corte o número de barras cai). Em cada trecho (positivo de cada vão, negativo de cada apoio, negativo no meio de um
vão, positivo sobre um apoio), fica a seção de maior wk/wk,lim; se nenhuma fissura, a de maior |M|.

Armadura importada do TQS (VT.2b, D-1790): a `armacao_importada` não marca o MRd das barras; entram todas as barras
longitudinais da face tracionada que passam no ponto (a pele não; o TQS não separa porta-estribo de negativo), cada
uma com a bitola dela, no arranjo da maior bitola com o estribo do TQS. Bitolas diferentes (HIPÓTESE CONSERVADORA): as
mais grossas nas posições mais internas (menor d), σs na camada mais afastada e a maior bitola no wk.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.vigas import armacao as am
from estructo.vigas import detalhamento as dt
from estructo.vigas import els
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm
from estructo.vigas.dimensionamento import ResultadoViga
from estructo.vigas.esforcos import ELS_FREQ, EsforcoViga

CM = 100.0
TOL = 1e-9
ACO = {500.0: "CA-50", 600.0: "CA-60"}


@dataclass(frozen=True)
class ParametrosServico:
    """Escolhas do ELS da viga (vão para a Central de critérios com os demais critérios das vigas)."""
    caa: str = "II"                   # classe de agressividade ambiental (Tabela 6.1): wk,lim da Tabela 13.4
    agregado: str = "granito"         # αE do módulo de elasticidade (8.2.8)


@dataclass(frozen=True)
class FissuracaoSecao:
    rotulo: str                       # «Vão 1», «Apoio P2», «Vão 2 (negativo)»
    face: str                         # face tracionada: armacao.INFERIOR ou armacao.SUPERIOR
    s: float                          # m
    m_freq: float                     # kN·m, com sinal (negativo traciona em cima)
    combinacao: str
    n: int                            # barras principais da face que passam em s
    phi: float                        # mm
    resultado: els.Fissuracao | None  # None: sem barras que caibam na seção (vai para os avisos)

    @property
    def wk(self) -> float:
        return self.resultado.wk if self.resultado is not None else 0.0

    @property
    def ok(self) -> bool:
        return self.resultado is not None and self.resultado.ok


@dataclass
class FissuracaoViga:
    viga: str
    secoes: list[FissuracaoSecao]
    avisos: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(s.ok for s in self.secoes)

    @property
    def excedidas(self) -> list[FissuracaoSecao]:
        return [s for s in self.secoes if s.resultado is not None and not s.resultado.ok]


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


PASSO_CORTE = 1e-3                    # m: a seção logo depois da ponta de uma barra cortada


def _pontos(esforco: EsforcoViga, res: ResultadoViga, arm: am.ArmacaoViga) -> list[float]:
    """x dos diagramas frequentes, faces e centros dos apoios (D-288) e as pontas das barras principais (com a seção
    logo depois de cada uma), sem os do cobrimento das pontas da viga (lá não há barra)."""
    ent, c = res.entrada, res.parametros.cobrimento
    ini, fim = ent.s_inicio + c, ent.s_fim - c
    xs = {x for d in esforco.do_tipo(ELS_FREQ) for x in d.x}
    xs |= {f for a in ent.apoios for f in (a.s0, a.centro, a.s1)}
    for b in arm.barras:
        if b.mrd_barra > 0 or (_importada(arm) and b.papel == am.PRINCIPAL):
            xs |= {b.s0, b.s1, b.s0 - PASSO_CORTE, b.s1 + PASSO_CORTE}
    return sorted(x for x in xs if ini - TOL <= x <= fim + TOL)


def _importada(arm: am.ArmacaoViga) -> bool:
    """VT.2b (D-1790): armação com as posições do TQS (`tqs.armadura_vigas.armacao_importada`)."""
    return getattr(arm, "origem", "") == "TQS"


def bitolas_tracionadas(arm: am.ArmacaoViga, face: str, x: float) -> tuple[float, ...]:
    """As bitolas (mm), uma por barra e da maior para a menor, das barras da face tracionada que entram no serviço
    (abertura de fissuras e grelha não linear das flechas) em x, cada uma com a bitola dela. Na armação do Estructo, as
    principais (`mrd_barra > 0`); na importada do TQS (VT.2b, D-1790), que não marca o MRd das barras, todas as barras
    longitudinais da face que passam em x (o TQS não separa porta-estribo de negativo; a pele fica de fora).
    AUD (24/12/2026): na do Estructo contavam todas com a `phi_long` do V.5 (16 mm), e com a bitola por seção (D-1030, o
    padrão) 4 ø12,5 entravam como 4 ø16: As 64 % maior que a real, wk e flecha menores (contra a segurança)."""
    importada = _importada(arm)
    return tuple(sorted((b.phi for b in arm.barras
                         if b.face == face and (b.papel == am.PRINCIPAL if importada else b.mrd_barra > 0)
                         and b.s0 - 1e-6 <= x <= b.s1 + 1e-6 for _ in range(b.qtd)), reverse=True))


def bitola_do_estribo(arm: am.ArmacaoViga, pv) -> float:
    """mm, o estribo que põe as barras no arranjo do serviço: na armação importada, o maior do TQS (VT.2b); na do
    Estructo, o do V.5."""
    return max((e.phi for e in arm.estribos), default=pv.phi_estribo) if _importada(arm) else pv.phi_estribo


PONTA_TQS = 0.03     # m: folga, na ponta da viga, entre a barra do TQS e o cobrimento do Estructo (VT.2c)


def _alem_da_ponta(arm: am.ArmacaoViga, face: str, x: float) -> bool:
    """VT.2c (D-1791): x fica antes da primeira ou depois da última barra longitudinal da face, a menos de `PONTA_TQS`.
    O TQS termina as barras com o cobrimento dele na ponta da viga (OBRA-2 V17, V38, V42: 1 a 3 cm antes do cobrimento
    do Estructo, pela geometria de cada um); ali não há seção de concreto armado a verificar. Mais longe que isso, a
    falta de barra continua com o aviso."""
    da_face = [b for b in arm.barras if b.face == face and b.papel == am.PRINCIPAL]
    if not da_face:
        return False
    ini, fim = min(b.s0 for b in da_face), max(b.s1 for b in da_face)
    return ini - PONTA_TQS - 1e-9 <= x < ini or fim < x <= fim + PONTA_TQS + 1e-9


def armadura_de_bitolas(phis: tuple[float, ...], posicoes: list, h: float) -> els.Armadura:
    """Estádio II de barras de bitolas diferentes (VT.2b, D-1790), `posicoes` = as do arranjo com a MAIOR bitola
    (`armacao.arranjo_misto`). HIPÓTESE CONSERVADORA: as barras mais grossas nas posições mais perto da linha neutra
    (maior profundidade a partir da face tracionada), o que dá o menor d do centroide; σs na camada mais afastada
    (d1) e a maior bitola no wk (wk cresce com φ, 17.3.3.2). Com uma bitola só, d é a média das posições, como antes."""
    profs = sorted((b.prof for b in posicoes), reverse=True)
    areas = [pm.area_barra(p) for p in phis]                   # phis da maior para a menor
    area = sum(areas)
    d = h - sum(a * p for a, p in zip(areas, profs)) / area
    return els.Armadura(area, d, 0.0, 0.0, max(phis), max(profs), h - min(profs))


def _trecho(res: ResultadoViga, face: str, x: float) -> str:
    """Rótulo do trecho de x: sobre um apoio (faces incluídas), «Apoio P» no negativo e «Apoio P (positivo)»; no
    vão, «Vão k» no positivo e «Vão k (negativo)»."""
    ent = res.entrada
    for a in ent.apoios:
        if a.s0 - TOL <= x <= a.s1 + TOL:
            return f"Apoio {a.nome}" if face == am.SUPERIOR else f"Apoio {a.nome} (positivo)"
    for v in ent.vaos:
        if v.s0 - TOL <= x <= v.s1 + TOL:
            return f"Vão {v.indice}" if face == am.INFERIOR else f"Vão {v.indice} (negativo)"
    return "Ponta"


def mesa_fissuracao(ent, x: float) -> tuple[float, float, float] | None:
    """(abas, hf, maior aba) em m da mesa comprimida do positivo em x (D-1680): a menor do vão que contém x; sobre um
    apoio (faces incluídas), a menor dos vãos vizinhos (um vizinho sem mesa: retangular). None: retangular."""
    if not ent.mesas:
        return None
    for a in ent.apoios:
        if a.s0 - TOL <= x <= a.s1 + TOL:
            lidas = [ent.mesa_vao(v) for v in ent.vaos if v.apoio_esq is a or v.apoio_dir is a]
            if not lidas or any(m is None for m in lidas):
                return None
            return min(lidas, key=lambda m: (m[0], m[1]))
    v = next((v for v in ent.vaos if v.s0 - TOL <= x <= v.s1 + TOL), None)
    if v is None:
        v = min(ent.vaos, key=lambda w: min(abs(x - w.s0), abs(x - w.s1)))
    return ent.mesa_vao(v)


def mesa_inf_fissuracao(ent, x: float) -> tuple[float, float] | None:
    """D-3153: (abas, hf) em m da mesa de baixo, comprimida no negativo em x; sobre um apoio, a menor dos vãos vizinhos."""
    if not ent.mesas_inf:
        return None
    ap = next((a for a in ent.apoios if a.s0 - TOL <= x <= a.s1 + TOL), None)
    vaos = [ent.vao_em(x)] if ap is None else [v for v in ent.vaos if v.apoio_esq is ap or v.apoio_dir is ap]
    lidas = [ent.mesa_inf_vao(v) for v in vaos]
    return None if not lidas or any(m is None for m in lidas) else min(lidas)[:2]


def secao_fissuracao(ent, x: float, bw: float, h: float, positivo: bool) -> fx.Secao:
    """Seção do motor (cm) em x: a T com a mesa comprimida no positivo; retangular no negativo e sem mesa (D-1680), fora
    a mesa de baixo da viga invertida (D-3153). Com abas de espessuras diferentes, a menor hf (como o ELU, D-1630)."""
    if not positivo:
        inf = mesa_inf_fissuracao(ent, x)
        return fx.secao(bw, h, inf=(bw + inf[0] * CM, inf[1] * CM)) if inf is not None and 0.0 < inf[1] * CM < h else fx.secao(bw, h)
    mesa = mesa_fissuracao(ent, x)
    if mesa is None or not 0.0 < mesa[1] * CM < h or mesa[0] <= 0.0:
        return fx.secao(bw, h)
    return fx.secao(bw, h, bw + mesa[0] * CM, mesa[1] * CM)


def verificar_fissuracao(res: ResultadoViga, arm: am.ArmacaoViga, esforco: EsforcoViga,
                         ps: ParametrosServico = ParametrosServico(),
                         par: am.ParametrosArmacao = am.ParametrosArmacao()) -> FissuracaoViga:
    """Abertura de fissuras ao longo da viga (ver o cabeçalho): a pior seção de cada trecho e os avisos."""
    ent, pv = res.entrada, res.parametros
    nome = ent.nome or ent.viga_id
    diags = esforco.do_tipo(ELS_FREQ)
    if not diags:
        return FissuracaoViga(nome, [], ["Sem combinação frequente (ELS-FREQ): a abertura de fissuras não foi "
                                         "verificada."])
    caixa, h = am.secao_minima(ent)                               # D-411: com variação, a menor (conservadora)
    bw = ent.alma(caixa / CM) * CM
    conc = fx.concreto(pv.fck, pv.crit)
    conc_topo = fx.concreto(am.fck_das_barras(ent, pv, True), pv.crit)       # PRE.6d: o negativo na capa
    secoes_t: dict[tuple, fx.Secao] = {}

    def secao(x: float, positivo: bool) -> fx.Secao:
        m = mesa_fissuracao(ent, x) if positivo else mesa_inf_fissuracao(ent, x)
        if (m, positivo) not in secoes_t:
            secoes_t[(m, positivo)] = secao_fissuracao(ent, x, bw, h, positivo)
        return secoes_t[(m, positivo)]
    es = pv.crit.es / 10.0                                         # kN/cm²
    ae = es / (els.modulo(pv.fck, ps.agregado).ecs / 10.0)         # αe = Es/Ecs (8.2.8, 8.3.5)
    eta1 = els.ETA1[ACO[pv.fyk]]
    wk_lim = els.CAA[ps.caa]
    phi = pv.phi_long

    armaduras: dict[tuple, els.Armadura | None] = {}
    importada = _importada(arm)
    phi_t = bitola_do_estribo(arm, pv)

    def armadura(phis: tuple[float, ...], outros: tuple[int, float], face: str) -> els.Armadura | None:
        """As barras `phis` no arranjo com o As′ e os porta-estribos do ponto (V.6c3b, `armacao.arranjo_misto`: as
        principais nas posições de menor d, a favor da segurança); bitolas diferentes, `armadura_de_bitolas`."""
        chave = (phis, outros, face)
        if chave not in armaduras:
            try:
                _, princ = am.arranjo_misto(len(phis), max(phis), outros, ent.largura_das_barras(caixa / CM, face == am.INFERIOR) * CM,
                                            pv.cobrimento * CM, phi_t, par.brita, par.vibrador_na(face))
                armaduras[chave] = armadura_de_bitolas(phis, princ, h)
            except dt.ErroDetalhamento:
                armaduras[chave] = None
        return armaduras[chave]

    piores: dict[tuple[str, str], tuple[float, FissuracaoSecao]] = {}
    avisos: list[str] = []
    sem_barra: set[tuple] = set()
    for x in _pontos(esforco, res, arm):
        for d in diags:
            for lado in ("esq", "dir"):
                m = d.valor("m", x, lado)
                if abs(m) <= TOL:
                    continue
                face = am.INFERIOR if m > 0 else am.SUPERIOR
                positivo = m > 0
                phis = bitolas_tracionadas(arm, face, x)
                n = len(phis)
                if not phis and importada and _alem_da_ponta(arm, face, x):
                    continue                     # VT.2c: entre a ponta da barra do TQS e o cobrimento, não há barra
                phi_x = max(phis, default=phi)
                sec = secao(x, positivo)
                conc_x = conc if positivo else conc_topo
                mr = els.momento_fissuracao(sec, positivo, 0.7 * conc_x.fctm) / CM
                rotulo = _trecho(res, face, x)
                if n < 2:
                    if abs(m) > mr + TOL and (rotulo, face) not in sem_barra:
                        sem_barra.add((rotulo, face))
                        avisos.append(f"Menos de 2 barras principais ({n}) na face {face} em {rotulo}, s = {_n(x)} m, "
                                      f"com M frequente de {_n(m)} kN·m acima de Mr = {_n(mr)} kN·m ({d.nome}): "
                                      "fissuração não verificada.")
                    continue
                outros = (0, 0.0) if importada else am.outros_na_face(arm.barras, face, x)
                a = armadura(phis, outros, face)
                r = None if a is None else els.fissuracao(sec, positivo, a, m * CM, conc_x, ae, es, eta1, wk_lim, pv.crit.wk_maior,
                                                          tuple(x * CM for x in ent.envolvimento(caixa / CM, positivo)))
                if r is None and (rotulo, face, n) not in sem_barra:
                    sem_barra.add((rotulo, face, n))
                    avisos.append(f"{n} Ø{am._b(phi_x)} {face} em {rotulo}, s = {_n(x)} m, não cabem na seção: fissuração "
                                  "não verificada.")
                sec_f = FissuracaoSecao(rotulo, face, x, m, d.nome, n, phi_x, r)
                # pior seção do trecho: maior wk/wk,lim; sem fissura, maior |M| (chave negativa abaixo de 0)
                chave = r.wk / wk_lim if r is not None and r.wk > 0 else -1.0 / (1.0 + abs(m))
                k = (sec_f.rotulo, face)
                if k not in piores or chave > piores[k][0] + TOL:
                    piores[k] = (chave, sec_f)
    secoes = sorted((s for _, s in piores.values()), key=lambda s: (s.s, s.face))
    for s in secoes:
        if s.resultado is not None and not s.resultado.ok:
            avisos.append(f"Abertura de fissuras de {_n(s.wk, 3)} mm acima de wk,lim = {_n(wk_lim, 1)} mm "
                          f"(17.3.3.2, Tabela 13.4, CAA {ps.caa}) em {s.rotulo}, s = {_n(s.s)} m ({s.combinacao}, "
                          f"{s.n} Ø{am._b(s.phi)}): aumente a armadura ou use barras mais finas.")
    return FissuracaoViga(nome, secoes, list(dict.fromkeys(avisos)))


__all__ = ["bitolas_tracionadas", "bitola_do_estribo", "armadura_de_bitolas", "mesa_fissuracao", "secao_fissuracao", "ParametrosServico", "FissuracaoSecao", "FissuracaoViga", "verificar_fissuracao"]
