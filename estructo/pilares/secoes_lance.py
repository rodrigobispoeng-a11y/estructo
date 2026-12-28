"""Seções de verificação do lance e combinação que governa (U.9c; NBR 6118:2023 com a Emenda 1:2026, 15.8.3.3.5,
15.8.2, 11.3.3.4.3 e 15.3.2; D-226).

Sistema do núcleo de seção (ver `contrato.EsforcoPilar.no_nucleo`): N > 0 compressão; a "direção x" é a do momento
Mx (altura da seção ao longo de y), a "direção y" a do momento My. Os momentos de 1ª ordem dos extremos têm o sinal
do diagrama (mesmo sinal = mesma face tracionada), o que a convenção do contrato garante: topo e base são ambos o
esforço do trecho de cima sobre o de baixo.

Seções de cada combinação (D-226):
- topo e base: os momentos de 1ª ordem reais dos extremos, com o N de cada extremo. Com o método geral e molas de
  rotação (U.7c1), cada componente é o de maior valor absoluto entre o do método geral e o de 1ª ordem (HIPÓTESE
  CONSERVADORA da D-226: a 2ª ordem com molas pode reduzir o momento do extremo abaixo do M1 do pórtico);
- intermediária: os Md,tot das duas direções juntos (15.8.3.3.5), cada um com o sinal do M1d,A da sua direção.
  Direção com a 2ª ordem dispensada (λ < λ1): entra o M1d,A com o mínimo (HIPÓTESE CONSERVADORA: o maior momento
  de 1ª ordem do lance, junto com o Md,tot da outra direção). Verificada com o N do topo e com o N da base (o pior
  governa), porque a 2ª ordem é calculada com o maior N mas a resistência pode cair com o menor.
  Com `intermediaria_alfa_b` (D-1760, critério `pilares_intermediaria_alfa_b`, padrão como o TQS Pilar): cada direção
  leva αb·M1d,A + M2 (15.8.2 e 15.8.3.3.2/15.8.3.3.3), sem o «≥ M1d,A»; na direção dispensada, αb·M1d,A. O «≥ M1d,A»
  da 15.8.3.3.2 fica coberto pelas seções de topo e base, que levam os momentos reais de cada extremo. Sem isso, a
  seção intermediária junta o maior Mx de um extremo com o maior My do outro (LISPESP do TQS, P3 da OBRA-3: seção M
  com 0,4·M_A nas duas direções, 206 e 213 tf·cm, com 515 e 533 nos extremos);
- máximo de 1ª ordem: com carga no lance (momento no vão fora da reta entre os extremos), M1,vão + M2 na direção
  dela, com M2 = Md,tot − M1d,A (αb = 1 com carga transversal, 15.8.2 b, só nessa direção); na outra direção, o
  Md,tot dela (HIPÓTESE CONSERVADORA: o máximo da outra direção no mesmo ponto);
- envoltória mínima (11.3.3.4.3, Figura 11.3, e 15.3.2): elipse com os Md,tot calculados a partir dos M1d,mín de cada
  direção (duas flexões normais isoladas, mínimos nos dois extremos, logo αb = 1), ou os próprios M1d,mín na direção
  sem 2ª ordem, calculados com o maior N e verificados com o N do topo e o da base. A norma a define para seção
  retangular.

A combinação que governa uma seção é a de maior aproveitamento na superfície de interação com N constante (D-224);
empate fica com a primeira na ordem de entrada.
Unidades: kN, m, kN·m; fcd em kPa.
"""
from __future__ import annotations

import functools
import math
from collections import defaultdict
from dataclasses import dataclass, field, replace

from estructo.pilares.esbeltez import (
    CASO_D_MAIOR_EXTREMO,
    M1D_MIN_COEF,
    EsbeltezDirecao,
    analisar_direcao,
    envoltoria_minima,
    lambda_1,
    momento_minimo,
)
from estructo.pilares.fluencia import momento_com_fluencia
from estructo.pilares.obliqua import METODOS, DirecaoPilar, md_tot_direcao
from estructo.pilares.pilar_padrao import LAMBDA_MAX_ACOPLADO, LAMBDA_MAX_APROXIMADOS, ForaDoDominio, secante_nm1r

FLUENCIA_PHI_PADRAO = 2.5      # D-1842: φ(t∞, t0) da Tabela 8.1 (C20 a C45, U = 55 %, 2Ac/u = 20 cm, t0 = 30 dias)


# D-1842 (desempenho): barra de 8 elementos, 5 passos de carga e tolerância 1e-8 no método geral dos lances esbeltos do
# modelo (o padrão do método, 16 elementos, 10 passos e 1e-10, levava ~15 s por barra e ~80 combinações por arranjo)
MALHA_LANCE_ESBELTO = {"n_elementos": 8, "passos": 5, "tol": 1e-8}


def maior_esbeltez(lance) -> float:
    """O maior λ = ℓe/i das duas direções, com a seção bruta (15.8.2)."""
    a, ixx, iyy, _hy, _hx = _propriedades(lance.secao)
    return max(lance.le_x / math.sqrt(ixx / a), lance.le_y / math.sqrt(iyy / a))


def esbelto(lance) -> bool:
    """D-1842: alguma direção do lance com λ > 90 (λ = ℓe/i com a seção bruta, 15.8.2)."""
    try:
        return maior_esbeltez(lance) > LAMBDA_MAX_APROXIMADOS
    except (AttributeError, ValueError, ZeroDivisionError):
        return False


def metodo_geral_do_lance_esbelto(lance, esforcos, rotacao: float, *, gama_f3: float, m1d_min_coef, n_pontos_envoltoria,
                                  verificar: bool, fluencia_phi: float, minimo_so_envoltoria: bool = False,
                                  metodo_geral_tqs: tuple[bool, bool] = (False, False)):
    """D-1842 (C5, 11/12/2026): lance retangular com λ > 90 numa direção. O pilar-padrão da 15.8.3.3 (κ e curvatura
    aproximada) só vale até 90 e a 15.8.3.3.5 (oblíqua) também; o TQS Pilar faz esses lances pelo método geral
    (PILAR\\PMETOGEL.PIL da OBRA-3 R02: P9, P13, P14–P17, P19–P22, P24, P26, P33, P39). Aqui, o método geral do lance
    (`lance_metodo_geral`, 15.8.3.2) com:
    - a barra biapoiada de comprimento ℓe = máx(ℓe,x; ℓe,y) com os M1 do topo e da base do lance (D-302). Com o ℓe por
      direção (D-1841) o ℓe passa do lance porque o pilar atravessa níveis que não o travam naquela direção (não é
      balanço: os dois extremos da barra são travados);
    - a fluência (15.8.4, obrigatória acima de 90) pelo ecc somado à excentricidade de 1ª ordem na direção esbelta e a
      2ª ordem como efeito imediato, como pede a 15.8.4 (`fluencia_phi` = φ do critério `pilares_coeficiente_fluencia`;
      Nsg e Msg pela D-229). O diagrama alongado de φef (EN 1992) derrubava o P21 da OBRA-3 em qualquer arranjo;
    - as combinações de maior N primeiro: a que não acha equilíbrio recusa o arranjo sem fazer as outras (desempenho;
      as seções e a escolha não mudam); malha `MALHA_LANCE_ESBELTO`;
    - com `minimo_so_envoltoria` (D-1081, padrão, como o TQS) o M1d,mín só na envoltória mínima.
    - `metodo_geral_tqs` (D-2021, critérios `pilares_le_direcao_esbelta` e `pilares_segunda_ordem_1_10_fcd`): (ℓe da
      direção esbelta quando a outra dispensa a 2ª ordem; pico 1,10·fcd no diagrama da 2ª ordem).
    Acima de 140 recusa (γn1 da 15.8.1 ainda não entra no método geral do lance)."""
    from estructo.pilares.lance_metodo_geral import analisar_lance_metodo_geral
    nmax: dict[str, float] = {}
    for e in esforcos:
        nmax[e.combinacao] = max(nmax.get(e.combinacao, -math.inf), e.N)
    ordem = sorted(esforcos, key=lambda e: -nmax[e.combinacao])
    return analisar_lance_metodo_geral(lance, ordem, rotacao, gama_f3=gama_f3, m1d_min_coef=m1d_min_coef,
                                       fluencia_phi=fluencia_phi,
                                       n_pontos_envoltoria=n_pontos_envoltoria, verificar=verificar,
                                       le_entre_travamentos=True, minimo_so_envoltoria=minimo_so_envoltoria,
                                       le_da_direcao_esbelta=metodo_geral_tqs[0], pico_1_10_fcd=metodo_geral_tqs[1],
                                       **MALHA_LANCE_ESBELTO)


TOPO, BASE, INTERMEDIARIA, MAXIMO_1A_ORDEM, ENVOLTORIA_MINIMA = (
    "topo", "base", "intermediaria", "max_1a_ordem", "envoltoria_minima")
ESTACOES_VERIFICACAO = (TOPO, BASE, INTERMEDIARIA, MAXIMO_1A_ORDEM, ENVOLTORIA_MINIMA)


@dataclass(frozen=True)
class DirecaoLance:
    """Uma direção de flexão do lance numa combinação. `m1d_a` e `md_tot` em valor absoluto (`md_tot` = `m1d_a`
    quando a 2ª ordem é dispensada); `m_vao`: maior momento de 1ª ordem ao longo do lance, com sinal, quando há carga
    no lance; `m_topo_geral`/`m_base_geral`: momentos do método geral nos extremos (com molas)."""
    m_topo: float
    m_base: float
    m1d_a: float
    md_tot: float
    m_vao: float | None = None
    m_topo_geral: float | None = None
    m_base_geral: float | None = None
    # passo a passo da 15.8.2 para o memorial (U.15b): a análise de esbeltez da direção, o Nd e o h com que foi feita;
    # fora da comparação, para o resultado continuar igual ao de antes
    esbeltez: EsbeltezDirecao | None = field(default=None, compare=False, repr=False)
    nd: float = field(default=0.0, compare=False, repr=False)
    h: float = field(default=0.0, compare=False, repr=False)
    # D-1760: momento da seção intermediária (αb·M1d,A + M2, sem o «≥ M1d,A»); None = o `md_tot` (comportamento antigo)
    md_meio: float | None = None

    def no_meio(self) -> float:
        """|M| da seção intermediária: `md_meio` quando calculado (D-1760), senão o `md_tot`."""
        return self.md_tot if self.md_meio is None else self.md_meio

    def sinal(self) -> float:
        """Sinal do M1d,A (o do extremo de maior valor absoluto); positivo sem momento."""
        m = self.m_topo if abs(self.m_topo) >= abs(self.m_base) else self.m_base
        return -1.0 if m < 0.0 else 1.0

    def extremo(self, qual: str) -> float:
        m1, mg = (self.m_topo, self.m_topo_geral) if qual == TOPO else (self.m_base, self.m_base_geral)
        if mg is not None and abs(mg) > abs(m1):
            return mg
        return m1


class EsbeltezExcessiva(ValueError):
    """λ > 200 sem a exceção da 15.8.1 (U.10d)."""


@dataclass(frozen=True)
class SecaoLance:
    combinacao: str
    estacao: str
    n: float
    mx: float
    my: float
    porque: str
    # (direção x, direção y) da combinação nas seções que levam a 2ª ordem (intermediária e máximo de 1ª ordem), para o
    # memorial escrever αb, λ1, M1d,mín e M2 (U.15b); vazio no método geral
    direcoes: tuple[DirecaoLance, ...] = field(default=(), compare=False, repr=False)
    # D-3131: por quanto o As do equilíbrio é multiplicado nesta seção (pilar tracionado, como o TQS Pilar); 1 = nada
    fator_as: float = 1.0


def secoes_da_combinacao(combinacao: str, *, n_topo: float, n_base: float, dir_x: DirecaoLance,
                         dir_y: DirecaoLance) -> tuple[SecaoLance, ...]:
    """Topo, base, intermediária (com o N do topo e o da base) e, com carga no lance, o máximo de 1ª ordem."""
    out = [
        SecaoLance(combinacao, TOPO, n_topo, dir_x.extremo(TOPO), dir_y.extremo(TOPO), "1ª ordem no topo"),
        SecaoLance(combinacao, BASE, n_base, dir_x.extremo(BASE), dir_y.extremo(BASE), "1ª ordem na base"),
    ]
    sx, sy = dir_x.sinal(), dir_y.sinal()
    ns = [(n_topo, "N do topo")] + ([(n_base, "N da base")] if n_base != n_topo else [])
    for n, rot in ns:
        meio = dir_x.md_meio is not None or dir_y.md_meio is not None
        out.append(SecaoLance(combinacao, INTERMEDIARIA, n, sx * dir_x.no_meio(), sy * dir_y.no_meio(),
                              ("αb·M1d,A + M2 das duas direções juntos (15.8.3.3.5; D-1760)" if meio else
                               "Md,tot das duas direções juntos (15.8.3.3.5)") + f", {rot}", (dir_x, dir_y)))
    if dir_x.m_vao is not None or dir_y.m_vao is not None:
        def no_vao(d: DirecaoLance, s: float) -> float:
            # D-1760: com o `md_meio`, a outra direção leva o mesmo αb·M1d,A + M2 da seção intermediária e o M2 da
            # direção carregada (αb = 1) sai inteiro, sem o «≥ M1d,A» a escondê-lo
            if d.m_vao is None:
                return s * d.no_meio()
            return d.m_vao + math.copysign(max(0.0, d.no_meio() - d.m1d_a), d.m_vao if d.m_vao != 0.0 else s)
        for n, rot in ns:
            out.append(SecaoLance(combinacao, MAXIMO_1A_ORDEM, n, no_vao(dir_x, sx), no_vao(dir_y, sy),
                                  f"máximo de 1ª ordem no vão + M2 (D-226), {rot}", (dir_x, dir_y)))
    return tuple(out)


def secoes_envoltoria_minima(combinacao: str, n: float, md_min_xx: float, md_min_yy: float,
                             n_pontos: int = 24, circunscrita: bool = False) -> tuple[SecaoLance, ...]:
    """Pontos da envoltória mínima elíptica (11.3.3.4.3 e 15.3.2) com as componentes `md_min_xx` (Mx) e
    `md_min_yy` (My), já com a 2ª ordem quando houver.
    `circunscrita` (PG.19, opção do estudo rápido, D-982): os vértices do polígono de `n_pontos` lados circunscrito à
    elipse (a imagem do polígono regular circunscrito ao círculo unitário pela afinidade (Mxx, Myy): raio
    1/cos(π/n)). Com a curva Mx-My resistente convexa, os vértices dentro dela garantem a elipse inteira dentro
    (com 8 pontos os momentos verificados ficam 8,2 % acima dos da elipse; a curva do ELU não é exatamente convexa,
    D-697, e a folga entre vértices fica limitada a esse desvio). Padrão de 29/11 a 22/12/2026; desde a D-2448 o padrão
    são 8 pontos sobre a elipse (`n_pontos` = 8 sem `circunscrita`), como o TQS Pilar."""
    k = 1.0 / math.cos(math.pi / n_pontos) if circunscrita else 1.0
    # PRE.10b3: um texto só para os pontos todos (eram uma cópia por ponto, a maior parte dos textos do resultado dos pilares)
    porque = (f"envoltória mínima (11.3.3.4.3): Mxx = {md_min_xx:.2f}, Myy = {md_min_yy:.2f} kN·m"
              + (f"; polígono circunscrito de {n_pontos} lados (D-982)" if circunscrita else ""))
    return tuple(SecaoLance(combinacao, ENVOLTORIA_MINIMA, n, mx, my, porque)
                 for mx, my in envoltoria_minima(md_min_xx * k, md_min_yy * k, n_pontos))


@dataclass(frozen=True)
class SecaoVerificada:
    secao: SecaoLance
    aproveitamento: float          # superfície exata, N constante (D-224)

    @property
    def ok(self) -> bool:
        return self.aproveitamento <= 1.0 + 1e-9


@dataclass(frozen=True)
class ResultadoLance:
    verificadas: tuple[SecaoVerificada, ...]

    def governante(self, estacao: str | None = None) -> SecaoVerificada:
        """A de maior aproveitamento (na `estacao`, se dada); empate fica com a primeira."""
        cands = [v for v in self.verificadas if estacao is None or v.secao.estacao == estacao]
        if not cands:
            raise ValueError(f"nenhuma seção na estação {estacao}")
        melhor = cands[0]
        for v in cands[1:]:
            if v.aproveitamento > melhor.aproveitamento:
                melhor = v
        return melhor

    def por_estacao(self) -> dict[str, SecaoVerificada]:
        """Estação → seção governante, na ordem de `ESTACOES_VERIFICACAO`."""
        return {e: self.governante(e) for e in ESTACOES_VERIFICACAO
                if any(v.secao.estacao == e for v in self.verificadas)}

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.verificadas)


def verificar_secoes_lance(secao, secoes) -> ResultadoLance:
    """Aproveitamento de cada seção (uma varredura da curva Mx-My por valor de N)."""
    from estructo.concreto.secao.elu import aproveitamentos_n_constante
    from estructo.pilares.tracao import secao_resistente

    secoes = list(secoes)
    grupos = defaultdict(list)
    for k, s in enumerate(secoes):
        grupos[s.n, s.fator_as].append(k)
    u = [0.0] * len(secoes)
    resistente = {f: secao_resistente(secao, f) for f in {f for _n, f in grupos}}          # D-3131
    for (n, f), ks in grupos.items():
        for k, a in zip(ks, aproveitamentos_n_constante(resistente[f], n, [(secoes[k].mx, secoes[k].my) for k in ks])):
            u[k] = a
    return ResultadoLance(tuple(SecaoVerificada(s, a) for s, a in zip(secoes, u)))


# --- lance com o pilar-padrão ----------------------------------------------------------------------------------
def _propriedades(secao):
    """(A, Ixx, Iyy centrais, altura em y, largura em x) da seção bruta."""
    a, sx, sy, ixx, iyy, _ = secao.momentos_de_area()
    xc, yc = sy / a, sx / a
    ext = secao.extremos()
    return (a, ixx - a * yc * yc, iyy - a * xc * xc, float(ext[:, 1].max() - ext[:, 1].min()),
            float(ext[:, 0].max() - ext[:, 0].min()))


def _retangulo_simetrico(secao) -> tuple[bool, bool]:
    """(retângulo de lados paralelos aos eixos centrado na origem, armadura simétrica nos dois eixos)."""
    import numpy as np

    ret = False
    if len(secao.contornos) == 1 and not secao.furos and len(secao.contornos[0]) == 4:
        c = np.asarray(secao.contornos[0])
        ret = (len(set(np.round(c[:, 0], 9))) == 2 and len(set(np.round(c[:, 1], 9))) == 2
               and abs(c[:, 0].max() + c[:, 0].min()) < 1e-9 and abs(c[:, 1].max() + c[:, 1].min()) < 1e-9)
    chaves = {(round(b.x, 6), round(b.y, 6), b.bitola_mm) for b in secao.barras}
    sim = all((sx * x, sy * y, f) in chaves for x, y, f in chaves for sx, sy in ((-1, 1), (1, -1)))
    return ret, sim


def _tem_carga_no_vao(m_t: float, m_b: float, m_v: float, frac: float) -> bool:
    """O momento do vão se afasta da reta entre base e topo (carga transversal nesta direção)."""
    lin = m_b + (m_t - m_b) * frac
    return abs(m_v - lin) > 1e-6 * max(1.0, abs(m_t), abs(m_b), abs(m_v))


def por_comprimento(analise):
    """PRE.10 (D-3615): as combinações que agem num lance com outras medidas (`EsforcoPilar.do_lance`) são analisadas com ele, à parte das
    outras; as seções saem juntas. Sem nenhuma, é a chamada de sempre."""
    @functools.wraps(analise)
    def com_grupos(lance, esforcos, rotacao, *, verificar: bool = True, **kw):
        if all(e.do_lance is None for e in esforcos):
            return analise(lance, esforcos, rotacao, verificar=verificar, **kw)
        grupos: dict = {}
        for e in esforcos:
            if e.estado_limite == "ELU" and e.lance == lance.id:
                grupos.setdefault(e.do_lance, []).append(e)
        secoes: tuple = ()
        for medidas, es in grupos.items():
            la = lance.da_combinacao(medidas)
            k = la.comprimento / lance.comprimento                       # a estação do vão fica na mesma fração do lance
            es = [replace(e, do_lance=None, cota=lance.cota_base + k * (e.cota - lance.cota_base)) for e in es]
            secoes += tuple(analise(la, es, rotacao, verificar=False, **kw)[0])
        return secoes, (verificar_secoes_lance(lance.secao, secoes) if verificar else None)
    return com_grupos


@por_comprimento
def analisar_lance_pilar_padrao(lance, esforcos, rotacao: float, *, metodo: str, gama_f3: float = 1.1, caso_d: str = CASO_D_MAIOR_EXTREMO,
                                altera_mb_tqs: bool = False, m1d_min_coef: tuple[float, float] = M1D_MIN_COEF,
                                n_pontos_envoltoria: int = 24, envoltoria_circunscrita: bool = False,
                                verificar: bool = True, circular: bool = False,
                                minimo_so_envoltoria: bool = False, intermediaria_alfa_b: bool = False,
                                fluencia_phi: float = FLUENCIA_PHI_PADRAO,
                                metodo_geral_tqs: tuple[bool, bool] = (False, False), n_da_base: bool = False,
                                envoltoria_com_2a_ordem: bool = False,
                                fator_as_tracao: float = 1.0, esbelto_nm1r: bool = False):
    """Seções de verificação de todas as combinações de ELU do `lance` (`contrato.LancePilar`) com a 2ª ordem
    local pelo pilar-padrão (`metodo` do `obliqua`), e a combinação que governa cada seção.

    Domínio da 15.8.3.3.5 (como em `obliqua.segunda_ordem_obliqua`): seção retangular e armadura simétrica nos
    dois eixos, conferidas na própria seção (recusa com ForaDoDominio); seção constante no lance por construção
    (`LancePilar` tem uma seção).
    `esforcos`: `EsforcoPilar` do lance (estações "topo" e "base" obrigatórias por combinação; "intermediaria",
    se houver, é o momento de 1ª ordem num ponto do vão: a direção em que ele sai da reta entre base e topo tem
    carga no lance, com αb = 1 (15.8.2 b) e a seção do máximo de 1ª ordem; a outra direção segue sem). Nd da 2ª ordem = o
    maior N de compressão entre topo e base. Combinação sem compressão: sem 2ª ordem nem envoltória mínima (o
    momento mínimo da 11.3.3.4.3 é de pilar comprimido). Fora do domínio do método (λ > 90 etc.) o pilar-padrão
    recusa (ForaDoDominio): fica para o método geral.
    `circular` (PG.14, opção do estudo rápido, critério `pilares_circular_segunda_ordem`): a seção circular (um
    contorno sem furo, centrado na origem) entra pelo mesmo caminho, com h = D e I = πD⁴/64 nas duas direções
    (15.8.3.3.2 e 15.8.3.3.3 valem para seção constante e armadura simétrica e constante, sem exigir retângulo). A
    flexão oblíqua segue a 15.8.3.3.5 direção a direção: cada direção leva a curvatura aproximada inteira, e a
    curvatura resultante fica até √2 vezes a da 15.8.3.3.2 (HIPÓTESE CONSERVADORA, D-981).
    `n_pontos_envoltoria` e `envoltoria_circunscrita` (PG.19, critério `pilares_envoltoria_minima_pontos`): os pontos
    da envoltória mínima (`secoes_envoltoria_minima`).
    `minimo_so_envoltoria` (D-1081, critério `pilares_minimo_so_envoltoria`): a seção intermediária leva os M1d,A reais
    (sem o piso do M1d,mín) e o mínimo fica só na envoltória mínima (11.3.3.4.3 e 15.3.2), como o TQS.
    `intermediaria_alfa_b` (D-1760, critério `pilares_intermediaria_alfa_b`): a seção intermediária leva αb·M1d,A + M2
    de cada direção, sem o «≥ M1d,A» (ver o cabeçalho do módulo), como o TQS.
    `fluencia_phi` (D-1842, critério `pilares_coeficiente_fluencia`): seção retangular com λ > 90 em alguma direção vai
    inteira pelo método geral do lance (`metodo_geral_do_lance_esbelto`), como o TQS Pilar («MÉTODO GERAL» no LISPESP).
    `metodo_geral_tqs` (D-2021): as duas opções do método geral desse lance (ver `metodo_geral_do_lance_esbelto`).
    `n_da_base` (D-2433, critério `pilares_n_da_base_no_lance`): cada combinação leva ao lance inteiro (topo, base,
    intermediária, envoltória mínima e 2ª ordem) um só Nd, o da base, como o TQS Pilar (PARTEPL.LST: «FICt» por
    combinação = FZ da base × γf, o mesmo no TOPO, no MEIO e na BASE). Só no pilar-padrão; o método geral do lance
    esbelto fica com o N de cada ponta.
    `envoltoria_com_2a_ordem` (D-3019, critério `pilares_envoltoria_minima_2a_ordem`): a envoltória mínima leva a 2ª ordem
    sempre que o próprio M1d,mín a pede (αb = 1 e λ ≥ λ1 com e1 = M1d,mín/Nd), mesmo quando os momentos reais da combinação a
    dispensam, como o TQS Pilar (PARTEPL.LST, carregamentos «COMB (0)»). Não: segue a dispensa da combinação.
    `fator_as_tracao` (D-3131, critério `pilares_fator_as_tracao`): multiplicador do As nas combinações de tração, com o
    momento mínimo delas (`tracao.secoes_na_tracao`), como o TQS Pilar; 1 = só o equilíbrio da seção.
    `esbelto_nm1r` (D-3510, critério `pilares_esbeltos_nm1r`): com 90 < λ ≤ 140 o lance fica no pilar-padrão, como no TQS
    Pilar: a direção esbelta pelo N-M-1/r com a rigidez secante (`pilar_padrao.secante_nm1r`), com a fluência da 15.8.4
    somada ao M1 real da combinação (`fluencia.momento_com_fluencia`, D-3511) e sem fluência no M1d,mín da envoltória
    mínima; a outra direção pelo `metodo`. Não: o método geral da D-1842/D-2021. Acima de 140, sempre ele.
    Devolve (secoes, ResultadoLance | None)."""
    from estructo.pilares.tracao import secoes_na_tracao
    if not circular and esbelto(lance) and not (esbelto_nm1r and maior_esbeltez(lance) <= LAMBDA_MAX_ACOPLADO + 1e-9):
        secoes, _ = metodo_geral_do_lance_esbelto(
            lance, esforcos, rotacao, gama_f3=gama_f3, m1d_min_coef=m1d_min_coef, n_pontos_envoltoria=n_pontos_envoltoria,
            verificar=False, fluencia_phi=fluencia_phi, minimo_so_envoltoria=minimo_so_envoltoria,
            metodo_geral_tqs=metodo_geral_tqs)
        secoes = secoes_na_tracao(secoes, lance, fator_as_tracao, m1d_min_coef)
        return secoes, (verificar_secoes_lance(lance.secao, secoes) if verificar else None)
    if metodo not in METODOS:
        raise ValueError(f"método desconhecido: {metodo}")
    secao = lance.secao
    ret, sim = _retangulo_simetrico(secao)
    if circular:
        ret = len(secao.contornos) == 1 and not secao.furos
    if not ret:
        raise ForaDoDominio("15.8.3.3.5 só para seção retangular" if not circular else
                            "pilar-padrão da seção circular: um contorno sem furo")
    if not sim:
        raise ForaDoDominio("armadura não simétrica nos dois eixos")
    a, ixx, iyy, h_y, h_x = _propriedades(secao)
    fcd = secao.concreto.fcd
    por_comb: dict[str, dict[str, object]] = {}
    cotas: dict[str, dict[str, float]] = {}
    n_qp: dict[str, float] = {}
    for e in esforcos:
        if e.estado_limite != "ELU" or e.lance != lance.id:
            continue
        d = por_comb.setdefault(e.combinacao, {})
        if e.estacao in d:
            raise ValueError(f"{lance.id}: estação {e.estacao} repetida na combinação {e.combinacao}")
        d[e.estacao] = e.no_nucleo(rotacao)
        cotas.setdefault(e.combinacao, {})[e.estacao] = e.cota
        if e.n_qp is not None:                   # D-3511: o maior N quase permanente das estações
            n_qp[e.combinacao] = max(n_qp.get(e.combinacao, 0.0), e.n_qp)
    secoes = []
    for comb, d in por_comb.items():
        if TOPO not in d or BASE not in d:
            raise ValueError(f"{lance.id}: combinação {comb} sem topo ou sem base")
        (n_t, mx_t, my_t), (n_b, mx_b, my_b) = d[TOPO], d[BASE]
        if n_da_base:                            # D-2433: um Nd por combinação, o da base (TQS Pilar, «FICt»)
            n_t = n_b
        vao = d.get(INTERMEDIARIA)
        cota_vao = cotas[comb].get(INTERMEDIARIA)
        frac = (cota_vao - lance.cota_base) / lance.comprimento if vao else 0.0
        nd = max(n_t, n_b)
        dirs, minimos = [], []
        for (m_t, m_b, m_v), h, inercia, le, beta_pos in (
                ((mx_t, mx_b, vao[1] if vao else None), h_y, ixx, lance.le_x, math.pi / 2.0),
                ((my_t, my_b, vao[2] if vao else None), h_x, iyy, lance.le_y, 0.0)):
            if m_v is not None and not _tem_carga_no_vao(m_t, m_b, m_v, frac):
                m_v = None                       # sem carga nesta direção: o vão está na reta dos extremos
            if nd <= 0.0:
                m_a = max(abs(m_t), abs(m_b))
                dirs.append(DirecaoLance(m_t, m_b, m_a, m_a, m_v))
                continue
            esb = analisar_direcao(nd=nd, m_topo=m_t, m_base=m_b, h=h, inercia=inercia, area=a, le=le, fcd=fcd,
                                   cargas_transversais=m_v is not None, caso_d=caso_d, altera_mb_tqs=altera_mb_tqs,
                                   m1d_min_coef=m1d_min_coef)
            if not esb.esbeltez_admissivel:      # 15.8.1 (Emenda 1:2026): λ ≤ 200, salvo Nd < 0,10·fcd·Ac
                raise EsbeltezExcessiva(f"{lance.id}: λ = {esb.lam:.0f} > 200 com Nd ≥ 0,10·fcd·Ac (15.8.1)")
            m_ref = m_t if abs(m_t) >= abs(m_b) else m_b
            beta = beta_pos if m_ref >= 0.0 else beta_pos + math.pi
            # D-1081: com `minimo_so_envoltoria` o M1d,mín não entra na seção intermediária (lá vão os M1d,A reais das
            # duas direções juntos); ele fica coberto pela envoltória mínima (11.3.3.4.3 e 15.3.2: duas flexões
            # compostas normais isoladas), como o TQS Pilar V26
            m1d_a = max(abs(m_t), abs(m_b)) if minimo_so_envoltoria else esb.m1d_a
            md_meio = None
            if esb.dispensa:
                md, md_min = m1d_a, esb.m1d_min
                if intermediaria_alfa_b:          # D-1760: 1ª ordem equivalente da 15.8.2 (αb·M1d,A)
                    md_meio = esb.alfa_b * m1d_a
                minima_com_2a = envoltoria_com_2a_ordem and esb.lam >= lambda_1(esb.m1d_min / nd / h, 1.0)     # D-3019
            elif esbelto_nm1r and esb.lam > LAMBDA_MAX_APROXIMADOS:                  # D-3510
                m1 = momento_com_fluencia(m1=esb.alfa_b * m1d_a, nd=nd, n_qp=n_qp.get(comb), phi=fluencia_phi,
                                          fck=secao.concreto.fck, ic=inercia, le=le)
                sec = {"nd": nd, "beta": beta_pos, "le": le, "lam": esb.lam, "gama_f3": gama_f3}
                meio = secante_nm1r(secao, m1=m1, **sec).md_tot
                md, md_meio = max(meio, m1d_a), (meio if intermediaria_alfa_b else None)
                md_min = secante_nm1r(secao, m1=momento_minimo(nd, h, m1d_min_coef), **sec).md_tot
                minima_com_2a = False                # já está no `md_min`
            else:
                dp = DirecaoPilar(h=h, le=le, lam=esb.lam, alfa_b=esb.alfa_b, m1d_a=m1d_a, m_topo=m_t,
                                  m_base=m_b)
                md = md_tot_direcao(metodo, dp, nd=nd, ac=a, fcd=fcd, secao=secao, beta=beta, gama_f3=gama_f3)
                if intermediaria_alfa_b:          # D-1760: αb·M1d,A + M2, o «≥ M1d,A» fica no topo e na base
                    md_meio = md_tot_direcao(metodo, dp, nd=nd, ac=a, fcd=fcd, secao=secao, beta=beta,
                                             gama_f3=gama_f3, piso_m1d_a=False)
                minima_com_2a = True
            if minima_com_2a:
                dmin = DirecaoPilar(h=h, le=le, lam=esb.lam, alfa_b=1.0, m1d_a=momento_minimo(nd, h, m1d_min_coef),
                                    m_topo=esb.m1d_min, m_base=esb.m1d_min)
                md_min = md_tot_direcao(metodo, dmin, nd=nd, ac=a, fcd=fcd, secao=secao, beta=beta_pos,
                                        gama_f3=gama_f3)
            dirs.append(DirecaoLance(m_t, m_b, m1d_a, md, m_v, esbeltez=esb, nd=nd, h=h, md_meio=md_meio))
            minimos.append(md_min)
        secoes.extend(secoes_da_combinacao(comb, n_topo=n_t, n_base=n_b, dir_x=dirs[0], dir_y=dirs[1]))
        if nd > 0.0:                             # momentos com o maior N; verificada com o N do topo e o da base
            for n in ([n_t, n_b] if n_b != n_t else [n_t]):
                if n > 0.0:
                    secoes.extend(secoes_envoltoria_minima(comb, n, minimos[0], minimos[1], n_pontos_envoltoria,
                                                            envoltoria_circunscrita))
    secoes = secoes_na_tracao(secoes, lance, fator_as_tracao, m1d_min_coef)
    return secoes, (verificar_secoes_lance(secao, secoes) if verificar else None)
