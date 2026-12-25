"""V.6c4a: furos que atravessam a viga na direção da largura (NBR 6118:2023 com a Emenda 1:2026, 13.2.5.1).

Porte de `furos.verificar` do VigaCalc (D35), sobre o `ResultadoViga` do Estructo:

- sempre: a distância do furo à face mais próxima da viga é de no mínimo 5 cm e 2c (13.2.5.1, condição geral);
- a verificação da seção com o furo fica dispensada quando valem juntas:
  a) furo na zona tracionada e a 2h ou mais da face do apoio;
  b) dimensão até 12 cm × 12 cm (retangular) ou 12,5 cm (circular), as duas limitadas a h/3 (redação da Emenda 1);
  c) 2h ou mais entre as faces de furos do mesmo tramo;
  d) cobrimentos suficientes, sem cortar as armaduras longitudinais (Seção 7).

Zona tracionada (D35 do VigaCalc): pelo sinal da envoltória de ELU nas bordas e no centro do furo (se muda de sinal, a
zona alterna e não serve) e pela linha neutra da seção dimensionada para o maior |Md| do furo; o furo inteiro tem de
ficar do lado tracionado da linha neutra. Sem momento (|Md| desprezível) não há zona tracionada definida: fica como
não dispensada, a favor da segurança. d) HIPÓTESE CONSERVADORA PROVISÓRIA: a armação sai depois do dimensionamento,
então a folga é medida até o lado de dentro de DUAS camadas da bitola estimada `phi_long`, c + φt + φ + av + φ, com
av = máx(2 cm; φ; 0,5·dmáx da brita 1) (18.3.2.2). Depois da armação, `conferir` mede de novo contra as barras e camadas
reais que passam no furo (V.6c4b2): a folga real tem de ser de pelo menos o cobrimento c (D-2700).

Medidas: s em m ao longo do eixo; alturas, folgas e distâncias em cm (como no VigaCalc e no desenho).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.vigas import cortante as ct
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm
from estructo.vigas.entrada import FuroNaViga

TRACIONADA, COMPRIMIDA, ALTERNA, SEM_MOMENTO = "tracionada", "comprimida", "alterna", "sem momento"
CM = 100.0
B_RET = 12.0                          # cm, 13.2.5.1 b) com a Emenda 1: retangular até 12 cm × 12 cm
B_CIRC = 12.5                         # cm, circular até 12,5 cm
FOLGA_TOL = 1e-3                      # cm, as posições do corte vêm arredondadas a 0,001 cm
M_DESPREZIVEL = 1e-3                  # kN·m
BRITA_1 = 1.9                         # cm, dmáx da brita 1 (o padrão da armação)


def _n(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


@dataclass(frozen=True)
class VerifFuro:
    furo: FuroNaViga
    vao: int | None                   # índice do vão; None sobre um apoio
    h: float                          # cm
    borda: float                      # cm, do furo à face (de cima ou de baixo) mais próxima
    borda_min: float                  # cm, máx(5; 2c)
    dist_apoio: float                 # cm, da borda do furo à face de apoio mais próxima (inf sem apoio)
    zona: str
    dist_furo: float                  # cm, entre faces até o furo vizinho do mesmo vão (inf sem vizinho)
    folga_armadura: float             # cm, do furo ao lado de dentro das barras longitudinais (< 0 corta)
    md: float                         # kN·m, maior |Md| do furo, com sinal (+ traciona embaixo)
    x_ln: float                       # cm, linha neutra a partir da fibra comprimida (inf se não dimensiona)
    armadura: "ArmaduraFuro | None" = None      # V.6c4b1: só nos que não dispensam e respeitam as faces
    # V.6c4b2 (D-2700): folga até a barra real mais próxima (None: armação ainda não conferida) e a que ela tem de ter
    folga_real: float | None = None
    cobrimento: float = 0.0           # cm
    # P.12e5: momento que muda de sinal no trecho: a mesma verificação com o maior |Md| do outro sinal, em que o banzo
    # tracionado e o comprimido trocam de lugar
    oposta: "ArmaduraFuro | None" = None

    @property
    def armaduras(self) -> "tuple[ArmaduraFuro, ...]":
        """As verificações pelo modelo de dois banzos: a do maior |Md| e, se o momento muda de sinal, a do outro."""
        return tuple(a for a in (self.armadura, self.oposta) if a is not None)

    @property
    def resiste(self) -> bool:
        """A seção com o furo resiste com os dois sinais do momento (verdadeiro também sem armadura calculada)."""
        return all(a.ok for a in self.armaduras)

    @property
    def dimensao(self) -> float:
        """cm, a maior dimensão do furo (a do tubo, ou o maior lado da abertura)."""
        return max(self.furo.largura, self.furo.altura) * CM

    @property
    def grande(self) -> bool:
        """Furo grande (procedimento França 9452, D-1067): o comprimento ao longo da viga passa de h/4. Só classifica,
        para a memória: a verificação é a mesma."""
        return self.furo.largura * CM > 0.25 * self.h + 1e-9

    @property
    def b_lim(self) -> float:
        return min(B_CIRC if self.furo.circular else B_RET, self.h / 3.0)

    @property
    def ok_borda(self) -> bool:
        return self.borda >= self.borda_min - 1e-9

    @property
    def a_ok(self) -> bool:
        return self.zona == TRACIONADA and self.dist_apoio >= 2.0 * self.h - 1e-9

    @property
    def b_ok(self) -> bool:
        return self.dimensao <= self.b_lim + 1e-9

    @property
    def c_ok(self) -> bool:
        return self.dist_furo >= 2.0 * self.h - 1e-9

    @property
    def d_ok(self) -> bool:
        if self.folga_real is not None:
            return self.folga_real >= self.cobrimento - FOLGA_TOL
        return self.folga_armadura >= -1e-9

    @property
    def corta_barra(self) -> bool:
        """O furo atravessa uma barra da armação (só depois de `conferir`)."""
        return self.folga_real is not None and self.folga_real < -FOLGA_TOL

    @property
    def dispensa(self) -> bool:
        return self.ok_borda and self.a_ok and self.b_ok and self.c_ok and self.d_ok

    def condicoes(self) -> list[tuple[str, str, bool]]:
        """(condição, valor, atende), para a tela e a memória de cálculo."""
        h = self.h
        apoio = "sem apoio" if math.isinf(self.dist_apoio) else f"{_n(self.dist_apoio, 0)} cm"
        vizinho = "sem vizinho" if math.isinf(self.dist_furo) else f"{_n(self.dist_furo, 0)} cm"
        forma = "circular" if self.furo.circular else "retangular"
        return [
            ("Distância às faces ≥ máx(5 cm; 2c)", f"{_n(self.borda)} ≥ {_n(self.borda_min)} cm", self.ok_borda),
            ("a) zona tracionada", f"zona {self.zona}", self.zona == TRACIONADA),
            ("a) distância à face do apoio ≥ 2h", f"{apoio} ≥ {_n(2 * h, 0)} cm", self.dist_apoio >= 2 * h - 1e-9),
            (f"b) dimensão ({forma}) ≤ {_n(B_CIRC if self.furo.circular else B_RET)} cm e ≤ h/3",
             f"{_n(self.dimensao)} ≤ {_n(self.b_lim)} cm", self.b_ok),
            ("c) entre faces de furos do vão ≥ 2h", f"{vizinho} ≥ {_n(2 * h, 0)} cm", self.c_ok),
            ("d) sem cortar as armaduras longitudinais (estimadas em duas camadas)",
             f"folga {_n(self.folga_armadura)} cm", self.d_ok) if self.folga_real is None else
            ("d) folga até as barras da armação ≥ cobrimento",
             ("sem barra no furo" if math.isinf(self.folga_real) else f"{_n(self.folga_real)}")
             + f" ≥ {_n(self.cobrimento)} cm", self.d_ok),
        ]

    def aviso(self) -> str | None:
        """Texto para os avisos do dimensionamento (None quando dispensa a verificação)."""
        if self.dispensa:
            return None
        nome = self.furo.nome
        if not self.ok_borda:
            return (f"Furo {nome}: a {_n(self.borda)} cm da face da viga, menos que máx(5 cm; 2c) = "
                    f"{_n(self.borda_min)} cm (13.2.5.1); mova o furo.")
        if self.corta_barra:
            return (f"Furo {nome}: corta a armadura longitudinal da viga em {_n(-self.folga_real)} cm "
                    "(13.2.5.1 d); mova o furo.")
        falhas = "; ".join(f"{c} ({v})" for c, v, ok in self.condicoes()[1:] if not ok)
        return (f"Furo {nome}: não dispensa a verificação da seção com o furo (13.2.5.1): {falhas}. Seção "
                "verificada pelo modelo de dois banzos (armadura da região do furo na memória); confira a concretagem.")


def _interp(xs, ys, x: float) -> float:
    if x <= xs[0]:
        return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i] + 1e-12:
            x0, x1 = xs[i - 1], xs[i]
            return ys[i] if x1 - x0 < 1e-12 else ys[i - 1] + (ys[i] - ys[i - 1]) * (x - x0) / (x1 - x0)
    return ys[-1]


def _fck(ent, pv) -> float:
    """PRE.6d: com capa, o menos resistente dos dois concretos."""
    return min(pv.fck, ent.peca.fck_capa) if ent.peca is not None and ent.peca.fck_capa else pv.fck


def verificar(res) -> tuple[VerifFuro, ...]:
    """Condições de 13.2.5.1 de cada furo da viga (`ResultadoViga` do V.5, sem os furos ainda)."""
    ent, pv, env = res.entrada, res.parametros, res.envoltoria
    if not ent.furos:
        return ()
    c = pv.cobrimento * CM
    phi = pv.phi_long / 10.0
    av = max(2.0, phi, 0.5 * BRITA_1)                                 # cm, entre camadas (18.3.2.2)
    cob = c + pv.phi_estribo / 10.0 + 2.0 * phi + av                 # cm, d) com duas camadas (hipótese conservadora)
    faces = [(a.s0, a.s1) for a in ent.apoios]

    def vao_de(s: float) -> int | None:
        for v in ent.vaos:
            if v.s0 - 1e-9 <= s <= v.s1 + 1e-9:
                return v.indice
        return None

    saida = []
    for f in ent.furos:
        b_s, h_s = ent.secao(f.s)                                    # m, D-411: a seção do trecho do furo
        h = h_s * CM
        rx = f.largura / 2.0                                         # m, ao longo da viga
        z_top = f.topo * CM                                          # cm, do topo da viga ao topo do furo
        z_bot = h - z_top - f.altura * CM                            # cm, da face inferior ao fundo do furo
        borda = min(z_top, z_bot)
        dist = []
        for s0, s1 in faces:
            if f.s + rx < s0:
                dist.append((s0 - f.s - rx) * CM)
            elif f.s - rx > s1:
                dist.append((f.s - rx - s1) * CM)
            else:
                dist.append(0.0)
        vao = vao_de(f.s)
        vizinhos = [(abs(o.s - f.s) - rx - o.largura / 2.0) * CM for o in ent.furos
                    if o is not f and vao is not None and vao_de(o.s) == vao]
        # zona: sinal da envoltória nas bordas e no centro; Md com o maior |M| desses pontos
        xs = [min(max(x, env.x[0]), env.x[-1]) for x in (f.s - rx, f.s, f.s + rx)]
        mx = max(_interp(env.x, env.m_max, x) for x in xs)
        mn = min(_interp(env.x, env.m_min, x) for x in xs)
        md = mx if abs(mx) >= abs(mn) else mn
        x_ln = math.inf
        if max(abs(mx), abs(mn)) <= M_DESPREZIVEL:
            zona = SEM_MOMENTO
        elif mx > M_DESPREZIVEL and mn < -M_DESPREZIVEL:
            zona = ALTERNA
        else:
            r = fx.dimensionar_md(ent.alma(b_s), h_s, pv.d_linha, _fck(ent, pv), md, pv.fyk, crit=pv.crit)
            x_ln = r.x
            # md > 0 traciona embaixo: a fibra comprimida é a de cima, e o furo tem de começar abaixo da LN
            prof = z_top if md > 0 else z_bot
            zona = TRACIONADA if math.isfinite(x_ln) and prof >= x_ln - 1e-9 else COMPRIMIDA
        saida.append(VerifFuro(f, vao, h, borda, max(5.0, 2.0 * c), min(dist, default=math.inf), zona,
                               min(vizinhos, default=math.inf), min(z_top, z_bot) - cob, md, x_ln, cobrimento=c))
    return tuple(saida)


def conferir(res, folgas: dict[str, float | None]) -> tuple[VerifFuro, ...]:
    """V.6c4b2 (D-2700): a alínea d) contra as barras reais. `folgas`: nome do furo → folga (cm) até a barra mais
    próxima (`armacao.folgas_dos_furos`; None quando as barras não formam arranjo: fica a estimativa). O furo que muda
    de situação ganha ou perde a armadura do modelo de dois banzos."""
    from dataclasses import replace
    return armar(res, tuple(replace(v, folga_real=folgas.get(v.furo.nome), armadura=None, oposta=None)
                            for v in res.furos))


def avisos_dos_furos(verif) -> tuple[str, ...]:
    """Os avisos dos furos no dimensionamento: a condição que falha e o que não fecha no modelo de dois banzos."""
    return (tuple(a for a in (v.aviso() for v in verif) if a)
            + tuple(a for v in verif for a in dict.fromkeys(a for arm in v.armaduras for a in arm.avisos)))


# ---------------------------------------------------------------- V.6c4b1: armadura do furo que não dispensa
#
# A seção que sobra trabalha como uma viga Vierendeel de dois banzos, acima e abaixo da abertura (Leonhardt e Mönnig,
# Construções de concreto, v. 3, aberturas em vigas; Fusco, Técnica de armar as estruturas de concreto). HIPÓTESES
# CONSERVADORAS da D67 do VigaCalc (adotadas lá pela recomendação, aguardando revisão; aqui na D-295; a proibição de
# barras a 45° é do Eng. Rodrigo, 05/11/2026):
#   - o momento vira o binário N = Md/z entre os centroides dos banzos;
#   - a cortante se reparte pela rigidez dos banzos (∝ h³), e cada banzo fica com o momento secundário Mb = Vi·a/2
#     nas pontas da abertura (ponto de inflexão no meio); no tubo, a = φ (a favor da segurança);
#   - banzo tracionado: N/2 ± Mb/zt nas duas camadas, só aço (concreto fissurado);
#   - banzo comprimido: tensão elástica N/A + 6Mb/(b·h²) ≤ αc·ηc·fcd (0,85·fcd até C40; a favor da segurança);
#   - cortante de cada banzo pelo Modelo I (17.4.2.2), Vc só no banzo comprimido, com a mínima de 17.4.1.1.1;
#   - estribos de suspensão de cada lado da abertura para toda a cortante: Asw = Vd/fywd, numa faixa igual ao menor
#     banzo (≥ 10 cm);
#   - momento que muda de sinal no trecho (P.12e5): cada sinal é verificado à parte, com o maior |Md| dele e a mesma
#     cortante, e o reforço de cada banzo cobre os dois;
#   - barras horizontais acima e abaixo da abertura, ancoradas ℓb além das bordas; só barras horizontais e verticais,
#     dentro do gabarito (Eng. Rodrigo, 05/11/2026: sem barras a 45°).


@dataclass(frozen=True)
class ArmaduraFuro:
    a: float                          # cm, comprimento da abertura ao longo da viga
    hs: float                         # cm, banzo de cima
    hi: float                         # cm, banzo de baixo
    z: float                          # cm, braço entre os centroides dos banzos
    md: float                         # kN·cm (+ traciona embaixo)
    vd: float                         # kN
    n: float                          # kN
    v_sup: float                      # kN
    v_inf: float
    mb_sup: float                     # kN·cm
    mb_inf: float
    as_tracionado: float              # cm², banzo tracionado (as duas camadas somadas)
    sigma_comprimido: float           # MPa
    sigma_lim: float                  # MPa, αc·ηc·fcd (8.2.10.1)
    asw_sup: float                    # cm²/m, estribos do banzo de cima
    asw_inf: float
    vrd2_sup: float                   # kN
    vrd2_inf: float
    asw_suspensao: float              # cm², estribos de cada lado da abertura
    trecho_suspensao: float           # cm
    avisos: tuple[str, ...] = ()
    # FR.6a (procedimento França 9452, D-1241): o banzo comporta estribo (altura interna h − 2c ≥ o mínimo); o que não
    # comporta fica sem estribo e a cortante vai toda para o outro
    estribo_sup: bool = True
    estribo_inf: bool = True
    # FR.6a: cm²/m só da cortante, sem a mínima de 17.4.1.1.1 (a dispensa do França compara Asw·a com 0,4 cm²)
    asw_sup_calc: float = 0.0
    asw_inf_calc: float = 0.0

    @property
    def as_long(self) -> float:
        """cm², camada do banzo tracionado junto à abertura (a outra é a armadura principal da viga)."""
        return self.as_tracionado / 2.0

    @property
    def tracionado_embaixo(self) -> bool:
        return self.md >= 0

    @property
    def ok(self) -> bool:
        return (self.sigma_comprimido <= self.sigma_lim + 1e-9 and self.v_sup <= self.vrd2_sup + 1e-9
                and self.v_inf <= self.vrd2_inf + 1e-9 and not self.avisos)


def cabe_estribo(hb: float, c: float, h_min: float) -> bool:
    """FR.6a (procedimento França 9452, D-1241): o banzo de altura `hb` comporta estribo quando a altura interna
    hb − 2c chega a `h_min` (cm; 8 no França). `h_min` = 0 desliga a regra (todo banzo comporta)."""
    return h_min <= 0.0 or hb - 2.0 * c >= h_min - 1e-9


def dimensionar(nome: str, hs: float, hi: float, a: float, h: float, bw: float, c: float, fck: float, fyk: float,
                fywk: float, md: float, vd: float, phi_t: float, phi_l: float,
                crit: pm.Criterios = pm.PADRAO, h_estribo_min: float = 0.0) -> ArmaduraFuro:
    """Armadura da região do furo (modelo de dois banzos, ver acima). Medidas em cm, md em kN·cm, vd em kN, fck,
    fyk e fywk em MPa, φ em mm. Concreto pela classe (8.2.5 e 8.2.10.1, também acima de C50).

    FR.6a (procedimento França 9452, D-1241; D-1067 mantém os dois banzos): banzo cuja altura interna hb − 2c fica
    abaixo de `h_estribo_min` (cm) não comporta estribo; a cortante vai toda para o outro banzo (e o que não comporta
    fica só com o binário). Nenhum dos dois comporta: aviso para rever o furo (a seção não fecha)."""
    conc = fx.concreto(fck, crit)
    fcd = conc.fcd                                              # kN/cm²
    fyd = fyk / crit.gama_s / 10.0
    fyw = ct.fywd(fywk, crit)                                   # 17.4.2.2: fywd ≤ 435 MPa
    z = h - hs / 2.0 - hi / 2.0
    n = abs(md) / z
    ks, ki = hs ** 3, hi ** 3
    v_sup, v_inf = abs(vd) * ks / (ks + ki), abs(vd) * ki / (ks + ki)
    est_s, est_i = cabe_estribo(hs, c, h_estribo_min), cabe_estribo(hi, c, h_estribo_min)
    if est_s and not est_i:                                     # FR.6a: a cortante toda no banzo que comporta estribo
        v_sup, v_inf = abs(vd), 0.0
    elif est_i and not est_s:
        v_sup, v_inf = 0.0, abs(vd)
    mb_sup, mb_inf = v_sup * a / 2.0, v_inf * a / 2.0
    embaixo = md >= 0
    ht, mbt = (hi, mb_inf) if embaixo else (hs, mb_sup)
    hc, mbc = (hs, mb_sup) if embaixo else (hi, mb_inf)
    rec = c + phi_t / 10.0 + phi_l / 20.0                       # cm, da face ao eixo das barras
    avisos = []
    if not (est_s or est_i):
        avisos.append(f"Furo {nome}: nenhum banzo comporta estribo (altura interna < {_n(h_estribo_min)} cm nos dois, "
                      "procedimento França 9452); reveja o furo.")
    zt = ht - 2.0 * rec
    if zt <= 1.0:
        avisos.append(f"Furo {nome}: o banzo tracionado ({_n(ht)} cm) não comporta duas camadas de barras com os "
                      "cobrimentos.")
        zt = max(zt, 1.0)
    camada = max(n / 2.0 + mbt / zt, 0.0)                       # kN, a camada mais carregada
    as_t = 2.0 * camada / fyd
    sigma_c = (n / (bw * hc) + 6.0 * mbc / (bw * hc * hc)) * 10.0
    # HIPÓTESE CONSERVADORA (D67 do VigaCalc): tensão elástica no banzo comprimido limitada a αc·ηc·fcd (8.2.10.1;
    # 0,85·fcd até C40)
    sigma_lim = conc.sigma_cd * 10.0
    if sigma_c > sigma_lim + 1e-9:
        avisos.append(f"Furo {nome}: o banzo comprimido ({_n(hc)} cm) passa de αc·ηc·fcd ({_n(sigma_c)} > "
                      f"{_n(sigma_lim)} MPa); mova ou reduza o furo.")
    av2 = ct.alpha_v2(fck)                                      # 17.4.2.2
    f_ctd = ct.fctd(conc, crit)                                 # 8.2.5, kN/cm²
    rho_bw = ct.taxa_minima(conc, fywk) * bw                    # 17.4.1.1.1, cm²/cm

    def banzo(hb: float, v: float, comprimido: bool, com_estribo: bool) -> tuple[float, float, float]:
        d = max(hb - rec, 1.0)
        vrd2 = 0.27 * av2 * fcd * bw * d
        if not com_estribo:                                     # FR.6a: sem estribo (e sem cortante no modelo)
            return 0.0, vrd2, 0.0
        vc = 0.6 * f_ctd * bw * d if comprimido else 0.0
        calc = max((v - vc) / (0.9 * d * fyw), 0.0)
        return max(calc, rho_bw) * 100.0, vrd2, calc * 100.0

    asw_s, vrd2_s, calc_s = banzo(hs, v_sup, embaixo, est_s)
    asw_i, vrd2_i, calc_i = banzo(hi, v_inf, not embaixo, est_i)
    for lado, v, vr in (("de cima", v_sup, vrd2_s), ("de baixo", v_inf, vrd2_i)):
        if v > vr + 1e-9:
            avisos.append(f"Furo {nome}: a cortante do banzo {lado} ({_n(v)} kN) passa de VRd2 ({_n(vr)} kN).")
    return ArmaduraFuro(a, hs, hi, z, md, abs(vd), n, v_sup, v_inf, mb_sup, mb_inf, as_t, sigma_c, sigma_lim,
                        asw_s, asw_i, vrd2_s, vrd2_i, abs(vd) / fyw, max(min(hs, hi), 10.0), tuple(avisos),
                        est_s, est_i, calc_s, calc_i)


def esforcos_no_furo(res, f: FuroNaViga) -> tuple[float, float, float]:
    """Md, Md do outro sinal (kN·m, + traciona embaixo) e Vd (kN) no trecho do furo: o maior |M|, o maior |M| de sinal
    contrário (0 quando o momento não muda de sinal) e o maior |V| das bordas e do centro (envoltória de ELU), a favor da
    segurança."""
    env = res.envoltoria
    rx = f.largura / 2.0
    xs = [min(max(x, env.x[0]), env.x[-1]) for x in (f.s - rx, f.s, f.s + rx)]
    mx = max(_interp(env.x, env.m_max, x) for x in xs)
    mn = min(_interp(env.x, env.m_min, x) for x in xs)
    vv = max(max(abs(_interp(env.x, env.v_max, x)), abs(_interp(env.x, env.v_min, x))) for x in xs)
    md, outro = (mx, mn) if abs(mx) >= abs(mn) else (mn, mx)
    return md, (outro if mx > M_DESPREZIVEL and mn < -M_DESPREZIVEL else 0.0), vv


def armar(res, verif: tuple[VerifFuro, ...]) -> tuple[VerifFuro, ...]:
    """Dimensiona os furos que respeitam a distância às faces e não dispensam a verificação, com o maior |Md| do trecho
    e, se o momento muda de sinal, também com o do outro sinal (P.12e5)."""
    from dataclasses import replace
    pv, ent = res.parametros, res.entrada
    saida = []
    for v in verif:
        if v.ok_borda and not v.dispensa:
            md, outro, vd = esforcos_no_furo(res, v.furo)
            b_s, h_s = ent.secao(v.furo.s)                                   # D-411
            hs, hi = v.furo.topo * CM, (h_s - v.furo.topo - v.furo.altura) * CM
            arm, oposta = (dimensionar(v.furo.nome, hs, hi, v.furo.largura * CM, h_s * CM, ent.alma(b_s) * CM,
                                       pv.cobrimento * CM, _fck(ent, pv), pv.fyk, pv.fywk, m * CM, vd, pv.phi_estribo,
                                       pv.phi_long, pv.crit, getattr(pv, "furo_estribo_banzo_min", 0.0) * CM)
                           if m is not None else None for m in (md, outro or None))
            v = replace(v, armadura=arm, oposta=oposta)
        saida.append(v)
    return tuple(saida)


def relatorio(v: VerifFuro) -> tuple[bool, list[str]]:
    """«Verificar furo» do editor de armaduras (pedido do Eng. Rodrigo, 23/11/2026): (atende, linhas). Atende quando
    dispensa a verificação (13.2.5.1) ou quando a seção remanescente (modelo de dois banzos) resiste aos esforços
    solicitantes do trecho do furo."""
    f = v.furo
    forma = f"Ø{_n(f.largura * CM)}" if f.circular else f"{_n(f.largura * CM)} × {_n(f.altura * CM)}"
    linhas = [f"Furo {f.nome} ({forma} cm) em s = {_n(f.s, 2)} m, h = {_n(v.h, 0)} cm, zona {v.zona}, furo "
              f"{'grande' if v.grande else 'pequeno'} (comprimento {'>' if v.grande else '≤'} h/4)"]
    linhas += [f"{'✓' if ok else '✗'} {c}: {val}" for c, val, ok in v.condicoes()]
    if v.zona == COMPRIMIDA:
        linhas.append("Atenção: furo na zona comprimida da seção; prefira a zona tracionada.")
    if not v.d_ok:
        linhas.append("Atenção: o furo interrompe ou fica junto da armadura longitudinal; mova o furo.")
    if v.corta_barra:
        linhas.append(f"NÃO ATENDE: o furo corta a armadura longitudinal da viga em {_n(-v.folga_real)} cm.")
        return False, linhas
    if v.dispensa:
        linhas.append("Dispensa a verificação da seção com o furo (13.2.5.1): ATENDE.")
        return True, linhas
    if not v.ok_borda:
        linhas.append("NÃO ATENDE: o furo está perto demais da face da viga; mova o furo.")
        return False, linhas
    a = v.armadura
    if a is None:
        linhas.append("NÃO ATENDE: seção com o furo não verificada.")
        return False, linhas
    if v.oposta is not None:
        linhas.append("O momento muda de sinal no trecho do furo: a seção é verificada com os dois sinais"
                      + (" e o reforço cobre os dois." if v.resiste else "."))
    for a in v.armaduras:
        linhas += _linhas_da_armadura(a)
    linhas += list(dict.fromkeys(t for a in v.armaduras for t in a.avisos))
    linhas.append("Seção remanescente: ATENDE aos esforços solicitantes." if v.resiste else
                  "Seção remanescente: NÃO ATENDE aos esforços solicitantes; mova ou reduza o furo.")
    return v.resiste, linhas


def _linhas_da_armadura(a: ArmaduraFuro) -> list[str]:
    """As linhas do `relatorio` de uma verificação pelo modelo de dois banzos (um sinal do momento)."""
    return [
        f"Esforços no trecho do furo (ELU): Md = {_n(a.md / CM, 2)} kN·m, Vd = {_n(a.vd, 1)} kN",
        f"Banzos: superior {_n(a.hs)} cm, inferior {_n(a.hi)} cm, braço z = {_n(a.z)} cm, N = {_n(a.n, 1)} kN",
        f"{'✓' if a.sigma_comprimido <= a.sigma_lim + 1e-9 else '✗'} banzo comprimido: σ = "
        f"{_n(a.sigma_comprimido)} ≤ αc·ηc·fcd = {_n(a.sigma_lim)} MPa",
        f"{'✓' if a.v_sup <= a.vrd2_sup + 1e-9 else '✗'} cortante do banzo de cima: {_n(a.v_sup)} ≤ VRd2 = "
        f"{_n(a.vrd2_sup)} kN",
        f"{'✓' if a.v_inf <= a.vrd2_inf + 1e-9 else '✗'} cortante do banzo de baixo: {_n(a.v_inf)} ≤ VRd2 = "
        f"{_n(a.vrd2_inf)} kN",
        f"Armadura do banzo tracionado: As = {_n(a.as_tracionado, 2)} cm²; estribos: {_n(a.asw_sup, 2)} cm²/m em "
        f"cima e {_n(a.asw_inf, 2)} cm²/m embaixo; suspensão {_n(a.asw_suspensao, 2)} cm² de cada lado",
        *([f"Banzo de {'cima' if not a.estribo_sup else 'baixo'} sem altura para estribo: a cortante vai toda para o "
           "outro banzo (procedimento França 9452)"] if a.estribo_sup != a.estribo_inf else [])]
