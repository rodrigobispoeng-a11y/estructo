"""U.12e: calculadora de pilar isolado (aba Calculadora, botão `calculadora.pilar`; P.12).

Um lance retangular b × h com uma combinação de ELU (N e momentos no topo e na base, cortantes), sem modelo nem
pórtico. Junta os motores do pilar já validados: seções do lance com a 2ª ordem local (U.9c), arranjo de menor peso
(U.10b1, detalhamento do U.10a), estribos e cortante pelo modelo I (U.10c1), torção e estribo do lance (U.10c2) e as
opções da Central de critérios (U.10e). Sem cálculo próprio e sem Qt. Unidades: kN, kN·m, m; bitolas em mm; fck em MPa.

Convenção dos esforços: a do contrato (`contrato.EsforcoPilar`), com a seção sem rotação: My > 0 comprime o lado +x e
Mx > 0 comprime o lado −y; Vx e Vy nos eixos x e y; N > 0 compressão. b é a dimensão em x e h a dimensão em y.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.pilares.obliqua import METODO_CURVATURA
from estructo.pilares.opcoes import OpcoesPilar


@dataclass(frozen=True)
class DadosPilar:
    b: float = 0.20                 # m, em x (caixa da L, da U e da vazada)
    h: float = 0.50                 # m, em y
    forma: str = "retangular"       # U.10b2e: "retangular", "L", "U" ou "vazada" (secao_avulsa.contorno_poligonal);
                                    # U.10b2l: "circular", com o diâmetro em b
    esp_x: float = 0.15             # m, L, U e vazada: espessura das pernas/paredes medida em x
    esp_y: float = 0.15             # m, medida em y
    esp_x2: float = 0.0             # m, U: aba da direita (0 = esp_x; U.10b2k)
    h2: float = 0.0                 # m, U: altura da aba da direita (0 = h)
    comprimento: float = 3.0        # m
    le_x: float = 3.0               # m, para o Mx do núcleo (flexão no plano y-z)
    le_y: float = 3.0               # m, para o My do núcleo
    # D-2280 (14/12/2026): ℓe > ℓ só pelo ℓ por direção entre travamentos (D-1841) ou pelo acréscimo da sapata, com
    # β ≤ 1: os dois extremos da barra são travados (não é balanço), e o método geral do lance da L, U, vazada e
    # circular usa a barra biapoiada de comprimento ℓe, como o retângulo da D-1842
    le_entre_travamentos: bool = False
    fck: float = 30.0               # MPa
    cobrimento: float = 0.03        # m
    estribo_mm: float | None = 5.0  # None: o de menor consumo entre as bitolas de estribo dos critérios (U.10c2)
    metodo: str = METODO_CURVATURA
    n: float = 600.0                # kN
    mx_topo: float = 0.0            # kN·m
    my_topo: float = 0.0
    mx_base: float = 0.0
    my_base: float = 0.0
    vx: float = 0.0                 # kN
    vy: float = 0.0
    t: float = 0.0                  # kN·m, momento torçor de cálculo (17.5)
    opcoes: OpcoesPilar = field(default_factory=OpcoesPilar)
    # U.10b2n: função (arranjo) → motivo da recusa ou None, da uniformização entre lances (`pilares.uniformizacao`)
    restricao: object = field(default=None, compare=False)
    # U.11b2b2: função (seção armada) → motivo da recusa ou None (faixas do pilar-parede, 15.9.3)
    restricao_secao: object = field(default=None, compare=False)


@dataclass(frozen=True)
class ResultadoPilar:
    escolha: object                 # arranjos.Escolha
    estribo: object                 # transversal.EstriboMinimo
    cortante_x: object              # transversal.Cortante (Vx; bw = h no retângulo, almas em x na L, U e vazada)
    cortante_y: object              # transversal.Cortante (Vy; bw = b no retângulo, almas em y na L, U e vazada)
    solicitacoes: tuple             # [(nome, N, Mx1, My1, Mx, My)] para o visualizador, sistema do núcleo
    taxa: float = 0.0               # As/Ac
    transversal: object = None      # transversal.EstriboLance (U.10c2)
    torcao_no_arranjo: dict = field(default_factory=dict)   # {combinação: (Asl/ue, (lx, ly))} descontado no arranjo
    dimensoes: object = None        # dimensoes.DimensoesPilar (U.10d: 13.2.3 e γn)
    localizados: object = None      # pilar_parede.DispensaLocalizados do pilar-parede do modelo (U.11a2)
    faixas: tuple = ()              # pilar_parede.DemandaFaixa verificadas no arranjo (U.11b2b2)
    # a Asl de torção (17.7.1.2) já saiu das barras das faixas (D-4531) ou o torsor já está nos esforços delas (D-4532)
    faixas_sem_torcao: bool = False
    torcao_nas_faixas: tuple = ()   # combinações cujo torsor já está nos esforços das faixas do pórtico (D-4536): sem Asl
    # R.1 (28/11/2026, relatório de pilares): λx = ℓe,x/ix e λy = ℓe,y/iy do lance (15.8.2, os mesmos ℓe e a mesma seção
    # bruta da análise de 2ª ordem, `secoes_lance.analisar_lance_pilar_padrao`) e o método de 2ª ordem local usado
    esbeltez: tuple = ()            # (λx, λy)
    metodo: str = ""                # chave de `METODOS_2A_ORDEM`

    @property
    def efeito_localizado(self) -> bool:
        """As faixas têm o efeito localizado da 15.9.3; falso com faixas só pelos esforços das lâminas (D-4530)."""
        loc = self.localizados
        return bool(self.faixas) and (loc is None or (loc.pilar_parede and not loc.dispensa))

    def destino_da_asl(self, combinacao: str) -> str:
        """Onde a Asl de torção da combinação entrou na armadura longitudinal, para a tela."""
        if combinacao in self.torcao_nas_faixas:
            return "não descontada das barras: o torsor já está nos esforços das faixas do pórtico, D-4536"
        return "descontada das barras na verificação do arranjo, 17.7.1.2"

    @property
    def pendencias(self) -> list[str]:
        """O que o cálculo ainda não cobre e impede o "atende"."""
        out = []
        if (self.localizados is not None and self.localizados.pilar_parede and not self.localizados.dispensa
                and not self.faixas):
            out.append(f"pilar-parede: {self.localizados.porque}; o processo das faixas (15.9.3) não foi aplicado")
        if self.faixas and self.torcao_no_arranjo and not self.faixas_sem_torcao:
            out.append("pilar-parede com torção: as faixas (15.9.3) foram verificadas sem o desconto da armadura "
                       "longitudinal de torção (17.7.1.2)")
        if self.transversal is not None and any(c.torcoes for c in self.transversal.combinacoes):
            # L, U e vazada (U.10b2g): {combinação: (caixas, Asl de cada parte)} descontado das barras
            falta = [c.combinacao for c in self.transversal.combinacoes
                     if c.torcoes and c.combinacao not in self.torcao_nas_faixas
                     and not _cobre_partes(self.torcao_no_arranjo.get(c.combinacao), c)]
            if falta:
                out.append("armadura longitudinal de torção do estribo adotado maior que a descontada no arranjo "
                           f"em {', '.join(falta)} (17.7.1.2; D-303)")
        elif self.transversal is not None and self.transversal.asl_torcao > 0.0:
            falta = [c.combinacao for c in self.transversal.combinacoes
                     if c.torcao is not None and c.combinacao not in self.torcao_nas_faixas
                     and not _cobre(self.torcao_no_arranjo.get(c.combinacao), c.torcao)]
            if falta:
                out.append("armadura longitudinal de torção do estribo adotado maior que a descontada no arranjo "
                           f"em {', '.join(falta)} (17.7.1.2; D-239)")
        return out

    @property
    def ok(self) -> bool:
        return (self.escolha.resultado.ok and self.cortante_x.ok_biela and self.cortante_y.ok_biela
                and (self.transversal is None or self.transversal.ok) and not self.pendencias)


def _exigida(t) -> tuple[float, tuple[float, float]]:
    """(Asl/ue com a mínima, lados de Ae) de uma `transversal.Torcao`."""
    return max(t.asl_ue, t.asl_ue_min), t.lados


def _cobre_partes(usada, comb) -> bool:
    """L, U e vazada: a Asl descontada de cada parte cobre a exigida pela `TransversalCombinacao` (17.7.1.2)."""
    if usada is None:
        return False
    exigida = tuple(t.asl_total for t in comb.torcoes)
    return len(usada[1]) == len(exigida) and all(u >= e - 1e-12 for u, e in zip(usada[1], exigida))


def _cobre(usada, t) -> bool:
    """A Asl descontada cobre a exigida em cada face: (Asl/ue)·lado, nos dois lados (17.7.1.2)."""
    if usada is None:
        return False
    a_u, (lx, ly) = usada
    a_e, (ex, ey) = _exigida(t)
    return a_u * lx >= a_e * ex - 1e-12 and a_u * ly >= a_e * ey - 1e-12


def momentos_globais(secao_lance) -> tuple[float, float]:
    """(Mx, My) de uma seção do lance na convenção da ENTRADA (global, rotação 0): Mx = −Mx do núcleo e My = My do
    núcleo (`contrato.EsforcoPilar.no_nucleo`)."""
    return -secao_lance.mx, secao_lance.my


LADOS_SECAO_CIRCULAR = 48     # polígono inscrito no círculo (área menor que a do círculo: a favor da segurança)


def contorno_circular(diametro: float) -> list[tuple[float, float]]:
    """U.10b2l: o círculo de diâmetro D como polígono regular inscrito de LADOS_SECAO_CIRCULAR lados, centro na origem;
    a área fica 0,3 % abaixo da do círculo (a favor da segurança)."""
    r, n = diametro / 2.0, LADOS_SECAO_CIRCULAR
    return [(r * math.cos(2.0 * math.pi * (k + 0.5) / n), r * math.sin(2.0 * math.pi * (k + 0.5) / n)) for k in range(n)]


def lance_e_esforcos(d: DadosPilar):
    from estructo.concreto.secao import Concreto, SecaoConcreto
    from estructo.pilares.contrato import EsforcoPilar, LancePilar

    concreto = Concreto(d.fck, fck_classe=d.opcoes.fck_classe(d.fck))                       # D-2431
    if d.forma == "retangular":
        secao = SecaoConcreto.retangular(concreto, d.b, d.h,
                                         divisoes_malha=d.opcoes.divisoes_malha)            # D-2626
    elif d.forma == "circular":
        secao = SecaoConcreto(concreto, [contorno_circular(d.b)], [])
    else:
        from estructo.pilares.secao_avulsa import DadosSecaoAvulsa, contorno_poligonal
        cont, furos = contorno_poligonal(DadosSecaoAvulsa(forma=d.forma, b=d.b, h=d.h, esp_x=d.esp_x, esp_y=d.esp_y,
                                                              esp_x2=d.esp_x2, h2=d.h2))
        secao = SecaoConcreto(concreto, cont, furos)
    lance = LancePilar("L1", d.comprimento, 0.0, d.le_x, d.le_y, secao)
    esf = [EsforcoPilar("P1", "L1", "topo", d.comprimento, "C1", N=d.n, Vx=d.vx, Vy=d.vy, Mx=d.mx_topo,
                        My=d.my_topo, T=d.t),
           EsforcoPilar("P1", "L1", "base", 0.0, "C1", N=d.n, Vx=d.vx, Vy=d.vy, Mx=d.mx_base, My=d.my_base, T=d.t)]
    return lance, esf


def calcular(d: DadosPilar) -> ResultadoPilar:
    """Arranjo de menor peso, estribos e cortante do pilar isolado. `arranjos.SemArranjo` se nada passa."""
    lance, esf = lance_e_esforcos(d)
    return dimensionar_lance(d, lance, esf)


METODO_GERAL = "geral"
# rótulos do relatório de pilares (R.1): o pilar-padrão da 15.8.3.3 na seção retangular (método escolhido nos critérios)
# e o método geral da 15.8.3.2 nas seções L, U, vazada e circular (D-302)
METODOS_2A_ORDEM = {"curvatura": "Pilar-padrão com curvatura aproximada (15.8.3.3.2)",
                    "kappa_iterativo": "Pilar-padrão com rigidez κ aproximada (15.8.3.3.3)",
                    "kappa_direto": "Pilar-padrão com rigidez κ aproximada, cálculo direto (15.8.3.3.3)",
                    "nm1r": "Pilar-padrão acoplado ao diagrama N-M-1/r (15.8.3.3.4)",
                    METODO_GERAL: "Método geral (15.8.3.2)"}


def _raios_principais(secao) -> tuple[float, float] | None:
    """(menor, maior) raio de giração principal central, em m; None se os eixos da seção já são os principais."""
    a, sx, sy, ixx, iyy, ixy = secao.momentos_de_area()
    xc, yc = sy / a, sx / a
    ix, iy, p = ixx - a * yc * yc, iyy - a * xc * xc, ixy - a * xc * yc
    if abs(p) <= 1e-6 * (ix + iy):
        return None
    c, r = (ix + iy) / 2.0, math.hypot((ix - iy) / 2.0, p)
    return math.sqrt((c - r) / a), math.sqrt((c + r) / a)


def esbeltez_do_lance(lance) -> tuple[float, float]:
    """(λx, λy) = (ℓe,x/ix, ℓe,y/iy), i = √(I/A) da seção bruta (NBR 6118:2023, 15.8.2), com os pares da análise do
    lance (`secoes_lance.analisar_lance_pilar_padrao`: ℓe,x com Ixx, ℓe,y com Iyy). PL.12: na seção com produto de
    inércia (L, poligonal girado), pelos eixos principais, como o TQS e como a 2ª ordem do método geral
    (`lance_metodo_geral.esbeltez_minima`): λx pelo menor raio de giração, com o maior dos dois ℓe."""
    from estructo.pilares.secoes_lance import _propriedades
    a, ixx, iyy, _hy, _hx = _propriedades(lance.secao)
    principais = _raios_principais(lance.secao)
    if principais is not None:
        le = max(lance.le_x, lance.le_y)
        return le / principais[0], le / principais[1]
    return lance.le_x / math.sqrt(ixx / a), lance.le_y / math.sqrt(iyy / a)


def dimensionar_lance(d: DadosPilar, lance, esf) -> ResultadoPilar:
    """O mesmo cálculo com o lance (`contrato.LancePilar`, seção sem rotação) e os `EsforcoPilar` dados, já nos eixos
    da seção (U.10b2i: lances do modelo, várias combinações). De `d` saem a forma, as dimensões, o fck, o cobrimento,
    o estribo, o método e as opções; os esforços de `d` não entram. O resultado leva λx, λy e o método de 2ª ordem
    usado (relatório de pilares, R.1)."""
    from dataclasses import replace

    from estructo.pilares.obliqua import METODO_NM1R
    from estructo.pilares.pilar_padrao import LAMBDA_MAX_ACOPLADO, LAMBDA_MAX_APROXIMADOS

    if d.forma == "circular":
        r, metodo = _calcular_circular(d, lance, esf), METODO_GERAL
    elif d.forma != "retangular":
        r, metodo = _calcular_poligonal(d, lance, esf), METODO_GERAL
    else:
        r, metodo = _calcular_retangular(d, lance, esf), d.metodo
    try:
        # PRE.10: com combinações em lances de outras medidas, o maior λ de cada direção
        esb = tuple(max(x) for x in zip(*(esbeltez_do_lance(lance.da_combinacao(m)) for m in {e.do_lance for e in esf})))
    except (AttributeError, ValueError, ZeroDivisionError):
        esb = ()
    if d.forma == "retangular" and esb and max(esb) > LAMBDA_MAX_APROXIMADOS:         # D-3510: o que o lance esbelto usou
        metodo = METODO_NM1R if d.opcoes.esbelto_nm1r and max(esb) <= LAMBDA_MAX_ACOPLADO + 1e-9 else METODO_GERAL
    return replace(r, esbeltez=esb, metodo=metodo)


def _repetir_ate_fechar(volta, feita, phi_t: float, bitolas, *args):
    """D-4538 (U.11d8): `feita` é a volta com o arranjo e o estribo só de `phi_t`; se o arranjo trocou de bitola e recusa esse
    φt, refaz-se com o que ele pede entre os maiores de `bitolas`, até o φt não mudar. O φt só sobe: no máximo uma volta por
    bitola de estribo. Sem par que feche, fica a volta recebida, com o estribo recusado. `bitolas` vazio = φt fixo.

    `volta(phi_t, bitolas_t, *args)` = (escolha, estribo do lance, ..., função que dá o estribo desse arranjo entre as bitolas
    dadas). Devolve (φt adotado, a volta dele)."""
    from estructo.pilares.arranjos import SemArranjo

    phi, atual = phi_t, feita
    while atual[1].phi_t is None:
        phi = atual[-1](tuple(t for t in bitolas if t > phi + 1e-9)).phi_t
        if phi is None:
            return phi_t, feita
        try:
            atual = volta(phi, (phi,), *args)
        except SemArranjo:
            return phi_t, feita
    return phi, atual


def _calcular_retangular(d: DadosPilar, lance, esf) -> ResultadoPilar:
    """Seção retangular: arranjo pelo pilar-padrão (`arranjos.menor_arranjo`) com o método de `d`."""
    from dataclasses import replace

    from estructo.pilares.arranjos import menor_arranjo, preferir_bitola_maior
    from estructo.pilares.dimensoes import verificar_dimensoes
    from estructo.pilares.transversal import (
        altura_util,
        cortante_modelo_i,
        estribo_18_4_3,
        estribo_do_lance,
        solicitacoes_transversais,
    )

    dim = verificar_dimensoes(min(d.b, d.h), d.b * d.h)         # 13.2.3: recusa abaixo de 14 cm ou de 360 cm²
    g = dim.gama_n
    o = d.opcoes
    phi_t = d.estribo_mm if d.estribo_mm is not None else min(o.bitolas_estribo)
    bitolas_auto = () if d.estribo_mm is not None else o.bitolas_estribo

    def arranjo_e_estribo(phi_t, bitolas_t, torcao=None, anterior=None):
        escolha = preferir_bitola_maior(
            lambda ac: menor_arranjo(lance, esf, 0.0, metodo=d.metodo, cobrimento=d.cobrimento, estribo_mm=phi_t,
                                     torcao=torcao, gama_n=g, aceita=ac, aceita_secao=d.restricao_secao,
                                     anterior=anterior, **o.kw_arranjo()),
            o.folga_bitola_maior, o.bitolas, d.restricao)     # D-2060
        # γn também nas cortantes, na torção e no N do Vc (os momentos das seções já vêm majorados)
        sol = [replace(s, n=s.n * g, vx=s.vx * g, vy=s.vy * g, t=s.t * g)
               for s in solicitacoes_transversais(escolha.resultado.verificadas, esf)]
        arr = escolha.arranjo

        def estribar(bitolas):
            return estribo_do_lance(sol, b=d.b, h=d.h, phi_l=arr.bitola_max_mm, phi_l_min=arr.bitola_min_mm,
                                    cobrimento=d.cobrimento, fck=d.fck, **{**o.kw_estribo(), "bitolas_t": bitolas})
        return escolha, estribar(bitolas_t), estribar

    # estribo automático: o arranjo sai com o menor φt e, se o estribo escolhido for outro, refaz-se com ele, até fechar
    escolha, trans, _ = arranjo_e_estribo(phi_t, (phi_t,) if d.estribo_mm is not None else o.bitolas_estribo)
    if d.estribo_mm is None and trans.phi_t is not None and trans.phi_t != phi_t:
        phi_t = trans.phi_t
        phi_t, (escolha, trans, _) = _repetir_ate_fechar(arranjo_e_estribo, arranjo_e_estribo(phi_t, (phi_t,)), phi_t, bitolas_auto)
    # U.10b2a: a Asl de torção (17.7.1.2) sai das barras na verificação do arranjo. A Asl depende de Ae, que depende
    # de φℓ; repete-se até a Asl descontada cobrir a do estribo final (no máximo 4 vezes; senão fica a pendência).
    torcao, nas_faixas = {}, getattr(d.restricao_secao, "torcao_nas_faixas", ())        # D-4536
    for _ in range(4):
        exigida = {c.combinacao: c.torcao for c in trans.combinacoes if c.torcao is not None and c.combinacao not in nas_faixas}
        if all(_cobre(torcao.get(k), t) for k, t in exigida.items()):
            break
        for k, t in exigida.items():
            # o maior já exigido em Asl/ue e em cada lado de Ae: a Asl por face nunca diminui entre as voltas
            a_e, (ex, ey) = _exigida(t)
            a_u, (lx, ly) = torcao.get(k, (0.0, (0.0, 0.0)))
            torcao[k] = (max(a_e, a_u), (max(lx, ex), max(ly, ey)))
        # a Asl descontada também pode trocar a barra por uma mais grossa, que pede φt maior (D-4538)
        phi_t, (escolha, trans, _) = _repetir_ate_fechar(
            arranjo_e_estribo, arranjo_e_estribo(phi_t, (phi_t,), torcao, anterior=escolha), phi_t, bitolas_auto, torcao)   # PG.20
    phi_l = escolha.arranjo.bitola_max_mm         # d e φt ≥ φℓ/4 com a maior; s ≤ 12φℓ com a menor (U.10b2b)
    estribo = estribo_18_4_3(phi_l, min(d.b, d.h), phi_t_mm=phi_t, phi_long_min_mm=escolha.arranjo.bitola_min_mm)
    # cortante em x: plano x-z, altura b, largura h, momento My; em y: plano y-z, altura h, largura b, momento Mx.
    # MSd,máx (17.4.2.2) = o maior das seções verificadas do lance, com a 2ª ordem local e o M1d,mín (11.3.3.4.3).
    verificadas = escolha.resultado.verificadas
    m_y = max(abs(v.secao.my) for v in verificadas)
    m_x = max(abs(v.secao.mx) for v in verificadas)
    # várias combinações (lance do modelo): a maior cortante com o menor N do lance (o Vc cai com N; envoltória a
    # favor da segurança para o quadro; o estribo sai por combinação em `trans`)
    kw = dict(fck=d.fck, **o.kw_cortante())
    n_min = min(e.N for e in esf)
    v_x, v_y = max((e.Vx for e in esf), key=abs), max((e.Vy for e in esf), key=abs)   # com o sinal, como antes
    cx = cortante_modelo_i(vsd=v_x * g, n_sd=n_min * g, m_sd=m_y, bw=d.h, h=d.b,
                           d=altura_util(d.b, d.cobrimento, phi_t, phi_l), **kw)
    cy = cortante_modelo_i(vsd=v_y * g, n_sd=n_min * g, m_sd=m_x, bw=d.b, h=d.h,
                           d=altura_util(d.h, d.cobrimento, phi_t, phi_l), **kw)
    # Mx1/My1 = Md,tot: o visualizador não mostra a parcela de 1ª ordem das seções do lance (simplificação; nos
    # extremos as duas coincidem)
    sol = tuple((f"{v.secao.estacao} ({v.secao.combinacao})", v.secao.n, v.secao.mx, v.secao.my, v.secao.mx,
                 v.secao.my) for v in verificadas)
    return ResultadoPilar(escolha, estribo, cx, cy, sol, escolha.arranjo.area / (d.b * d.h), trans, torcao, dim,
                          torcao_nas_faixas=nas_faixas)


def _kw_travamentos(d: DadosPilar) -> dict:
    """D-2280: `le_entre_travamentos` do método geral do lance só quando ligado (sem ele, os argumentos e a memória
    dos arranjos já avaliados ficam como antes). D-3131: idem o fator do As na tração."""
    return {**({"le_entre_travamentos": True} if d.le_entre_travamentos else {}), **d.opcoes.kw_tracao()}


def _calcular_poligonal(d: DadosPilar, lance, esf) -> ResultadoPilar:
    """U.10b2e/f: L, U ou vazada. Armadura longitudinal pelo `arranjo_poligonal.menor_arranjo_poligonal` (2ª ordem pelo
    método geral, D-302; detalhamento com a D-301); estribo do lance com a cortante pelas almas de cada direção e a
    torção pelos retângulos (L, U) ou pela parede real (vazada) (`transversal_poligonal`, D-303). U.10b2g: a Asl de
    torção de cada parte sai das barras dela na verificação do arranjo (17.7.1.2), repetindo até cobrir a do estribo
    final (no máximo 4 vezes, como no retângulo; senão fica a pendência)."""
    from dataclasses import replace

    from estructo.pilares.arranjo_poligonal import (
        menor_arranjo_poligonal,
        menor_espessura,
    )
    from estructo.pilares.arranjos import preferir_bitola_maior
    from estructo.pilares.dimensoes import verificar_dimensoes
    from estructo.pilares.transversal import (
        estribo_18_4_3,
        estribo_do_lance,
        solicitacoes_transversais,
    )
    from estructo.pilares.transversal_poligonal import (
        geometria_transversal,
        secao_sem_torcao_poligonal,
        transversal_poligonal,
    )

    sec = lance.secao
    bmin = menor_espessura(sec)
    dim = verificar_dimensoes(bmin, sec.area)                  # 13.2.3 com a menor espessura (D-301)
    g = dim.gama_n
    o = d.opcoes
    geo = geometria_transversal(d.forma, d.b, d.h, d.esp_x, d.esp_y, d.esp_x2, d.h2)
    phi_t = d.estribo_mm if d.estribo_mm is not None else min(o.bitolas_estribo)
    bitolas_auto = () if d.estribo_mm is not None else o.bitolas_estribo

    faixas_sem_torcao = getattr(d.restricao_secao, "desconta_torcao", False)            # D-4531

    def arranjo_e_estribo(phi_t, bitolas_t, torcao=None):
        aceita_secao = (d.restricao_secao.com_torcao(torcao, secao_sem_torcao_poligonal) if torcao and faixas_sem_torcao
                        else d.restricao_secao)
        escolha = preferir_bitola_maior(
            lambda ac: menor_arranjo_poligonal(lance, esf, 0.0, bitolas=o.bitolas, cobrimento=d.cobrimento,
                                               estribo_mm=phi_t, emenda_traspasse=o.emenda_traspasse,
                                               taxa_maxima=o.taxa_maxima,
                                               fator_vertice=o.fator_vertice, gama_n=g, torcao=torcao,
                                               m1d_min_coef=o.m1d_min_coef, aceita=ac,
                                               aceita_secao=aceita_secao, aco=o.aco_calculo(),
                                               **_kw_travamentos(d)),
            o.folga_bitola_maior, o.bitolas, d.restricao)     # D-2060
        sol = [replace(s, n=s.n * g, vx=s.vx * g, vy=s.vy * g, t=s.t * g)
               for s in solicitacoes_transversais(escolha.resultado.verificadas, esf)]
        arr = escolha.arranjo
        kw_t = o.kw_cortante()

        def trans_comb(s, phi):
            return transversal_poligonal(s, geo, phi_t=phi, phi_l=arr.bitola_max_mm, cobrimento=d.cobrimento,
                                         fck=d.fck, **kw_t)

        def estribar(bitolas):
            return estribo_do_lance(sol, b=d.b, h=d.h, phi_l=arr.bitola_max_mm, phi_l_min=arr.bitola_min_mm,
                                    cobrimento=d.cobrimento, fck=d.fck, menor_dimensao=bmin, transversal=trans_comb,
                                    **{**o.kw_estribo(), "bitolas_t": bitolas})
        return escolha, estribar(bitolas_t), sol, trans_comb, estribar

    escolha, trans, sol_t, trans_comb, _ = arranjo_e_estribo(
        phi_t, (phi_t,) if d.estribo_mm is not None else o.bitolas_estribo)
    if d.estribo_mm is None and trans.phi_t is not None and trans.phi_t != phi_t:
        phi_t = trans.phi_t
        phi_t, (escolha, trans, sol_t, trans_comb, _) = _repetir_ate_fechar(
            arranjo_e_estribo, arranjo_e_estribo(phi_t, (phi_t,)), phi_t, bitolas_auto)                  # D-4538
    torcao, nas_faixas = {}, getattr(d.restricao_secao, "torcao_nas_faixas", ())        # D-4536
    for _ in range(4):
        com_asl = [c for c in trans.combinacoes if c.torcoes and c.combinacao not in nas_faixas]
        exigida = {c.combinacao: tuple(t.asl_total for t in c.torcoes) for c in com_asl}
        if all(_cobre_partes(torcao.get(c.combinacao), c) for c in com_asl):
            break
        for k, e in exigida.items():
            # o maior já exigido em cada parte: a Asl descontada nunca diminui entre as voltas
            u = torcao.get(k, (geo.caixas, (0.0,) * len(e)))[1]
            torcao[k] = (geo.caixas, tuple(max(a, b) for a, b in zip(u, e)))
        phi_t, (escolha, trans, sol_t, trans_comb, _) = _repetir_ate_fechar(
            arranjo_e_estribo, arranjo_e_estribo(phi_t, (phi_t,), torcao), phi_t, bitolas_auto, torcao)
    arr = escolha.arranjo
    estribo = estribo_18_4_3(arr.bitola_max_mm, bmin, phi_t_mm=phi_t, phi_long_min_mm=arr.bitola_min_mm)
    # cortantes da combinação de maior interação (as do φt adotado; sem estribo possível, as do φt pedido)
    combs = trans.combinacoes or tuple(trans_comb(s, phi_t) for s in sol_t)
    pior = max(combs, key=lambda c: max(c.interacao_x, c.interacao_y))
    sol = tuple((f"{v.secao.estacao} ({v.secao.combinacao})", v.secao.n, v.secao.mx, v.secao.my, v.secao.mx,
                 v.secao.my) for v in escolha.resultado.verificadas)
    return ResultadoPilar(escolha, estribo, pior.cortante_x, pior.cortante_y, sol, arr.area / sec.area, trans, torcao,
                          dim,
                          faixas_sem_torcao=faixas_sem_torcao, torcao_nas_faixas=nas_faixas)


def _calcular_circular(d: DadosPilar, lance, esf) -> ResultadoPilar:
    """U.10b2l: seção circular de diâmetro D = `d.b`. Armadura longitudinal pelo `menor_arranjo_poligonal` com o
    `catalogo_circular` (2ª ordem pelo método geral, como na L e na U; seis barras no mínimo, 18.4.2.2); dimensões da
    13.2.3 com bmín = D. Cortante e torção (17.4, 17.5) no quadrado inscrito de lado a = D/√2 (D-305, HIPÓTESE
    CONSERVADORA: a NBR 6118 não dá bw nem d da seção circular; o quadrado cabe no círculo); a Asl de torção não é
    descontada das barras (com T ≠ 0 fica a pendência da 17.7.1.2 e o lance não sai "atende")."""
    from dataclasses import replace

    from estructo.pilares.arranjo_poligonal import (
        catalogo_circular,
        menor_arranjo_poligonal,
    )
    from estructo.pilares.arranjos import preferir_bitola_maior
    from estructo.pilares.dimensoes import verificar_dimensoes
    from estructo.pilares.transversal import (
        altura_util,
        cortante_modelo_i,
        estribo_18_4_3,
        estribo_do_lance,
        solicitacoes_transversais,
    )

    diam = d.b
    sec = lance.secao
    dim = verificar_dimensoes(diam, sec.area)
    g = dim.gama_n
    o = d.opcoes
    a = diam / math.sqrt(2.0)                                     # D-305: quadrado inscrito
    phi_t = d.estribo_mm if d.estribo_mm is not None else min(o.bitolas_estribo)
    bitolas_auto = () if d.estribo_mm is not None else o.bitolas_estribo

    def arranjo_e_estribo(phi_t, bitolas_t):
        cat = catalogo_circular(diam, bitolas=o.bitolas, cobrimento=d.cobrimento, estribo_mm=phi_t)
        escolha = preferir_bitola_maior(
            lambda ac: menor_arranjo_poligonal(
                lance, esf, 0.0, bitolas=o.bitolas, cobrimento=d.cobrimento, estribo_mm=phi_t,
                emenda_traspasse=o.emenda_traspasse, fator_vertice=o.fator_vertice, gama_n=g, catalogo=cat,
                taxa_maxima=o.taxa_maxima,
                circular=True, m1d_min_coef=o.m1d_min_coef, aceita=ac, aceita_secao=d.restricao_secao,
                aco=o.aco_calculo(),
                pilar_padrao=({"metodo": METODO_CURVATURA, "caso_d": o.caso_d, "altera_mb_tqs": o.altera_mb_tqs,
                               **o.kw_tracao()}
                              if o.circular_curvatura else None), **_kw_travamentos(d)),
            o.folga_bitola_maior, o.bitolas, d.restricao)     # D-2060
        sol = [replace(s, n=s.n * g, vx=s.vx * g, vy=s.vy * g, t=s.t * g)
               for s in solicitacoes_transversais(escolha.resultado.verificadas, esf)]
        arr = escolha.arranjo

        def estribar(bitolas):
            return estribo_do_lance(sol, b=a, h=a, phi_l=arr.bitola_max_mm, phi_l_min=arr.bitola_min_mm,
                                    cobrimento=d.cobrimento, fck=d.fck, menor_dimensao=diam,
                                    **{**o.kw_estribo(), "bitolas_t": bitolas})
        return escolha, estribar(bitolas_t), estribar

    escolha, trans, _ = arranjo_e_estribo(phi_t, (phi_t,) if d.estribo_mm is not None else o.bitolas_estribo)
    if d.estribo_mm is None and trans.phi_t is not None and trans.phi_t != phi_t:
        phi_t = trans.phi_t
        phi_t, (escolha, trans, _) = _repetir_ate_fechar(arranjo_e_estribo, arranjo_e_estribo(phi_t, (phi_t,)), phi_t, bitolas_auto)
    arr = escolha.arranjo
    phi_l = arr.bitola_max_mm
    estribo = estribo_18_4_3(phi_l, diam, phi_t_mm=phi_t, phi_long_min_mm=arr.bitola_min_mm)
    verificadas = escolha.resultado.verificadas
    m_y = max(abs(v.secao.my) for v in verificadas)
    m_x = max(abs(v.secao.mx) for v in verificadas)
    kw = dict(fck=d.fck, **o.kw_cortante())
    n_min = min(e.N for e in esf)
    v_x, v_y = max((e.Vx for e in esf), key=abs), max((e.Vy for e in esf), key=abs)
    dd = altura_util(a, d.cobrimento, phi_t, phi_l)
    cx = cortante_modelo_i(vsd=v_x * g, n_sd=n_min * g, m_sd=m_y, bw=a, h=a, d=dd, **kw)
    cy = cortante_modelo_i(vsd=v_y * g, n_sd=n_min * g, m_sd=m_x, bw=a, h=a, d=dd, **kw)
    sol = tuple((f"{v.secao.estacao} ({v.secao.combinacao})", v.secao.n, v.secao.mx, v.secao.my, v.secao.mx,
                 v.secao.my) for v in verificadas)
    return ResultadoPilar(escolha, estribo, cx, cy, sol, arr.area / sec.area, trans, {}, dim)
