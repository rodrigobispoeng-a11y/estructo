"""V.2: flexão simples de vigas de concreto armado, seções retangular e T (motor do VigaCalc, `flexao.py` do
repositório FNSvigas, `b2f2dfd`, trazido pela D-281 com os testes).

NBR 6118:2023 com a Emenda 1 de 2026 (o app rotula «2026»; os itens são os da 2023): diagrama retangular simplificado
(17.2.2), ηc para fck > 40 MPa (8.2.10.1), domínios (17.2.2, figura 17.1), limite de ductilidade x/d (14.6.4.3),
armadura dupla, mínima por Md,mín = 0,8·W0·fctk,sup com ρ ≥ 0,15 % (17.3.5.2.1) e máxima de 4 % Ac (17.3.5.2.4).
Sem Qt.

Convenções (as do app):
- unidades internas deste módulo: kN, cm e kN/cm²; MPa só em fck e fyk. A borda em kN e m (ADR-0001) é
  `dimensionar_md` e `verificar_m`, no fim do arquivo;
- momento positivo traciona a face inferior (mesa da seção T comprimida); com momento negativo a zona comprimida fica
  na alma, embaixo, e a seção trabalha como retangular bw × h;
- d_linha é a distância da face tracionada ao centroide da armadura tracionada (d = h − d′); d_linha_comp, a da face
  comprimida ao centroide da armadura comprimida;
- profundidades (x, y) medidas a partir da fibra mais comprimida.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.concreto import ancoragem as anc
from estructo.geometria import nucleo
from estructo.normas import materiais_6118 as pm6118
from estructo.vigas import parametros as pm

EPS_SU = 10.0e-3          # alongamento máximo do aço (domínios 1 e 2)


class ErroEntrada(ValueError):
    """Dado de entrada fora do domínio de validade; a mensagem vai direto para a tela."""


def _n(v: float, casas: int = 2) -> str:
    """Número com vírgula decimal, para as mensagens."""
    return f"{v:.{casas}f}".replace(".", ",")


# ---------------------------------------------------------------- materiais


@dataclass(frozen=True)
class Concreto:
    fck: float               # MPa
    fcd: float               # kN/cm²
    lam: float               # λ, altura relativa do bloco retangular
    alpha_c: float           # αc
    eta_c: float             # ηc (8.2.10.1)
    eps_c2: float            # deformação no início do patamar plástico
    eps_cu: float            # deformação última
    xd_lim: float            # limite de ductilidade x/d (14.6.4.3)
    fctm: float              # MPa
    fctk_sup: float          # MPa
    # D-2434 (VI.11c2x): fck (MPa) do αv2 = 1 − fck/250 quando o fcd vem do fck convertido de kgf/cm² (D-2429): o TQS
    # leva o fck nominal da classe no αv2 (VRd2 do RELGER); None = o próprio `fck`
    fck_alpha_v2: float | None = None

    @property
    def fck_do_alpha_v2(self) -> float:
        return self.fck if self.fck_alpha_v2 is None else self.fck_alpha_v2

    @property
    def sigma_cd(self) -> float:
        """Tensão no bloco retangular, αc·ηc·fcd (kN/cm²)."""
        return self.alpha_c * self.eta_c * self.fcd


def concreto(fck: float, crit: pm.Criterios = pm.PADRAO) -> Concreto:
    """Parâmetros do concreto pela classe (8.2.5, 8.2.10.1 e 17.2.2)."""
    if not 20.0 <= fck <= 90.0:
        raise ErroEntrada("A NBR 6118 abrange concretos de 20 a 90 MPa.")
    classe = pm6118.fck_da_classe(fck)      # D-2431: C50 = 49,03 MPa no fcd, coeficientes de 50
    if classe <= 50.0:
        lam, alpha_c, eps_c2, eps_cu, xd_lim = 0.8, 0.85, 2.0e-3, 3.5e-3, 0.45
    else:
        lam = 0.8 - (classe - 50.0) / 400.0
        alpha_c = 0.85 * (1.0 - (classe - 50.0) / 200.0)
        eps_c2 = (2.0 + 0.085 * (classe - 50.0) ** 0.53) * 1e-3
        eps_cu = (2.6 + 35.0 * ((90.0 - classe) / 100.0) ** 4) * 1e-3
        xd_lim = 0.35
    fctm = anc.fctm(fck)                           # 8.2.5 (2023), `concreto.ancoragem` (otimização, item 5)
    eta_c = (40.0 / classe) ** (1.0 / 3.0) if classe > 40.0 else 1.0
    return Concreto(fck=fck, fcd=fck / crit.gama_c / 10.0, lam=lam, alpha_c=alpha_c,
                    eta_c=eta_c, eps_c2=eps_c2, eps_cu=eps_cu, xd_lim=xd_lim, fctm=fctm,
                    fctk_sup=1.3 * fctm)


@dataclass(frozen=True)
class Aco:
    fyk: float               # MPa
    fyd: float               # kN/cm²
    es: float                # kN/cm²
    eps_yd: float

    def tensao(self, eps: float) -> float:
        """Diagrama bilinear (8.3.6): tensão (kN/cm², com sinal) para a deformação eps."""
        return max(-self.fyd, min(self.fyd, self.es * eps))


def aco(fyk: float, crit: pm.Criterios = pm.PADRAO) -> Aco:
    if fyk <= 0:
        raise ErroEntrada("fyk deve ser positivo.")
    fyd = fyk / crit.gama_s / 10.0
    es = crit.es / 10.0
    return Aco(fyk=fyk, fyd=fyd, es=es, eps_yd=fyd / es)


# ---------------------------------------------------------------- geometria


@dataclass(frozen=True)
class Secao:
    """Seção retangular (bf = bw, hf = 0) ou T com a mesa em cima; D-3153: `bi` e `hi`, a mesa de baixo da viga invertida
    (0 = não há). Medidas em cm."""

    bw: float
    h: float
    bf: float
    hf: float
    bi: float = field(default=0.0, kw_only=True)
    hi: float = field(default=0.0, kw_only=True)

    @property
    def abas_inf(self) -> float:
        """Largura das abas de baixo além da alma (cm)."""
        return self.bi - self.bw if self.hi > 0 and self.bi > self.bw else 0.0

    @property
    def tipo(self) -> str:
        return pm.SECAO_T if self.hf > 0 and self.bf > self.bw else pm.RETANGULAR

    @property
    def area(self) -> float:
        return self.bw * self.h + (self.bf - self.bw) * self.hf + self.abas_inf * self.hi

    @property
    def y_cg(self) -> float:
        """Distância do centroide à face superior (cm)."""
        abas = (self.bf - self.bw) * self.hf
        return (self.bw * self.h ** 2 / 2.0 + abas * self.hf / 2.0 + self.abas_inf * self.hi * (self.h - self.hi / 2.0)) / self.area

    @property
    def inercia(self) -> float:
        """Momento de inércia da seção bruta em torno do eixo horizontal do centroide (cm⁴)."""
        y = self.y_cg
        abas = self.bf - self.bw
        return (self.bw * self.h ** 3 / 12.0 + self.bw * self.h * (self.h / 2.0 - y) ** 2
                + abas * self.hf ** 3 / 12.0 + abas * self.hf * (self.hf / 2.0 - y) ** 2
                + self.abas_inf * self.hi ** 3 / 12.0 + self.abas_inf * self.hi * (self.h - self.hi / 2.0 - y) ** 2)

    def w0(self, positivo: bool) -> float:
        """Módulo de resistência relativo à fibra tracionada (cm³)."""
        y_t = self.h - self.y_cg if positivo else self.y_cg
        return self.inercia / y_t


def secao(bw: float, h: float, bf: float | None = None, hf: float | None = None,
          inf: tuple[float, float] | None = None) -> Secao:
    """`inf` (D-3153): (largura total, espessura) da mesa de baixo."""
    if inf is not None:
        s = secao(bw, h, bf, hf)
        if inf[0] < bw or not (inf[1] > 0 and inf[1] + s.hf < h):
            raise ErroEntrada("A mesa de baixo deve ter a largura maior ou igual à da alma e caber na altura com a de cima.")
        return replace(s, bi=inf[0], hi=inf[1])
    if not (bw > 0 and h > 0):
        raise ErroEntrada("A largura bw e a altura h devem ser positivas.")
    if bf is None and hf is None:
        return Secao(bw, h, bw, 0.0)
    if bf is None or hf is None:
        raise ErroEntrada("Na seção T informe a largura bf e a espessura hf da mesa.")
    if bf < bw:
        raise ErroEntrada("A largura da mesa bf deve ser maior ou igual à largura da alma bw.")
    if not 0 < hf < h:
        raise ErroEntrada("A espessura da mesa hf deve ficar entre 0 e a altura h.")
    return Secao(bw, h, bf, hf)


# ---------------------------------------------------------------- bloco comprimido


@dataclass(frozen=True)
class Bloco:
    """Resultante de compressão do concreto para a linha neutra x (bloco de altura λx)."""

    x: float
    y: float                 # λx (cm)
    rc: float                # kN
    z_c: float               # profundidade da resultante, a partir da fibra comprimida (cm)
    na_alma: bool            # λx passa da mesa (T verdadeira)
    r_abas: float            # parcela das abas (kN), só na T verdadeira


def _area_minima(sec: Secao, crit: pm.Criterios) -> float:
    """Área de referência da taxa mínima absoluta (17.3.5.2.1): bw·h como o TQS (D-2251) ou a área total da T. A mesa de baixo
    entra sempre (D-3153, RELGER do TQS)."""
    if crit.peca is not None:
        return crit.peca.area
    return sec.bw * sec.h + sec.abas_inf * sec.hi if crit.as_min_t_pela_alma else sec.area


def _w0_e_fctk(sec: Secao, positivo: bool, conc: Concreto, crit: pm.Criterios) -> tuple[float, float]:
    """(W0 em cm³, fctk,sup em MPa) do Md,mín de 17.3.5.2.1; na peça pré-moldada, os da seção bruta dela."""
    if crit.peca is None:
        return sec.w0(positivo), conc.fctk_sup
    return crit.peca.w_inf if positivo else crit.peca.w_sup, max(conc.fctk_sup, crit.peca.fctk_sup)


def _larguras(sec: Secao, positivo: bool) -> tuple[float, float, float]:
    """(largura junto à fibra comprimida, espessura dessa faixa, largura abaixo dela)."""
    if positivo and sec.tipo == pm.SECAO_T:
        return sec.bf, sec.hf, sec.bw
    if not positivo and sec.abas_inf > 0:                                # D-3153
        return sec.bi, sec.hi, sec.bw
    return sec.bw, 0.0, sec.bw


def bloco(x: float, sec: Secao, positivo: bool, conc: Concreto) -> Bloco:
    b1, t1, b2 = _larguras(sec, positivo)
    y = min(conc.lam * x, sec.h)
    s = conc.sigma_cd
    if y <= t1 or t1 == 0.0:
        largura = b1 if t1 else b2
        return Bloco(x, y, s * largura * y, y / 2.0, False, 0.0)
    r_abas = s * (b1 - b2) * t1
    r_alma = s * b2 * y
    z = (r_abas * t1 / 2.0 + r_alma * y / 2.0) / (r_abas + r_alma)
    return Bloco(x, y, r_abas + r_alma, z, True, r_abas)


def _x_para_momento(m: float, d: float, sec: Secao, positivo: bool,
                    conc: Concreto) -> float:
    """Linha neutra que equilibra o momento m (kN·cm) só com o concreto; inf se não houver."""
    b1, t1, b2 = _larguras(sec, positivo)
    s = conc.sigma_cd

    def raiz(m_ret: float, largura: float) -> float:
        # m_ret = s·largura·y·(d − y/2)  →  y = d·[1 − √(1 − 2·m_ret/(s·largura·d²))]
        k = 2.0 * m_ret / (s * largura * d * d)
        return math.inf if k > 1.0 else d * (1.0 - math.sqrt(1.0 - k))

    y = raiz(m, b1 if t1 else b2)
    if t1 and y > t1:                        # T verdadeira: abas inteiras + alma
        m_abas = s * (b1 - b2) * t1 * (d - t1 / 2.0)
        y = raiz(m - m_abas, b2)
    return y / conc.lam


# ---------------------------------------------------------------- domínios


def limites_dominio(conc: Concreto, a: Aco) -> tuple[float, float]:
    """x/d nos limites entre os domínios 2-3 e 3-4."""
    return conc.eps_cu / (conc.eps_cu + EPS_SU), conc.eps_cu / (conc.eps_cu + a.eps_yd)


def deformacoes(x: float, d: float, conc: Concreto) -> tuple[float, float]:
    """(εc na fibra mais comprimida, εs na armadura tracionada), encurtamento e alongamento
    positivos. Domínio 2: aço a 10 ‰; domínios 3 e 4: concreto a εcu."""
    x23 = conc.eps_cu / (conc.eps_cu + EPS_SU)
    if x / d <= x23:
        return EPS_SU * x / (d - x), EPS_SU
    return conc.eps_cu, conc.eps_cu * (d - x) / x


def dominio(x_d: float, x23: float, x34: float) -> str:
    if x_d <= x23:
        return "2"
    if x_d <= x34:
        return "3"
    return "4"


# ---------------------------------------------------------------- resultado


@dataclass
class ResultadoFlexao:
    # dados
    sec: Secao
    conc: Concreto
    aco: Aco
    crit: pm.Criterios
    mk: float                # kN·cm, com sinal
    d_linha: float
    d_linha_comp: float
    # cálculo
    d: float
    md: float                # kN·cm, em módulo
    positivo: bool
    x_simples: float         # x com armadura simples (inf se a seção não resiste)
    x: float                 # x adotado
    x_lim: float
    x23: float
    x34: float
    bloco: Bloco
    armadura_dupla: bool
    m_lim: float             # kN·cm, momento com x = x_lim (só armadura dupla)
    dm: float                # kN·cm, parcela de As'
    eps_c: float
    eps_s: float
    eps_s_comp: float
    sigma_s_comp: float      # kN/cm²
    as_calc: float           # cm²
    as_comp: float           # cm²
    # mínimos e máximos
    w0: float
    md_min: float            # kN·cm
    as_min_md: float         # As para Md,min (cm²)
    as_min: float
    as_max: float
    avisos: list[str] = field(default_factory=list)

    @property
    def x_d(self) -> float:
        return self.x / self.d

    @property
    def x_d_simples(self) -> float:
        return self.x_simples / self.d

    @property
    def dominio(self) -> str:
        return dominio(self.x_d, self.x23, self.x34)

    @property
    def md_knm(self) -> float:
        """Md em kN·m (borda do ADR-0001; `md` fica em kN·cm, unidade do motor)."""
        return self.md / 100.0

    @property
    def as_adotada(self) -> float:
        """Armadura tracionada a detalhar, respeitada a mínima."""
        return max(self.as_calc, self.as_min)

    @property
    def excede_as_max(self) -> bool:
        return self.as_adotada + self.as_comp > self.as_max

    @property
    def ok(self) -> bool:
        return not self.excede_as_max


def _as_simples(m: float, d: float, sec: Secao, positivo: bool, conc: Concreto,
                a: Aco) -> tuple[float, Bloco]:
    x = _x_para_momento(m, d, sec, positivo, conc)
    if not math.isfinite(x):
        return math.inf, bloco(d, sec, positivo, conc)
    b = bloco(x, sec, positivo, conc)
    return b.rc / a.fyd, b


def dimensionar(bw: float, h: float, d_linha: float, fck: float, mk: float,
                fyk: float = 500.0, bf: float | None = None, hf: float | None = None,
                d_linha_comp: float | None = None,
                crit: pm.Criterios = pm.PADRAO,
                xd_lim: float | None = None, inf: tuple[float, float] | None = None) -> ResultadoFlexao:
    """Armadura longitudinal de uma viga à flexão simples; mk em kN·cm, com sinal. xd_lim
    reduz o limite de ductilidade (seção com momento redistribuído, 14.6.4.3). `inf`: a mesa de baixo de `secao`."""
    sec = secao(bw, h, bf, hf, inf)
    conc = concreto(fck, crit)
    if xd_lim is not None:
        conc = replace(conc, xd_lim=min(conc.xd_lim, xd_lim))
    a = aco(fyk, crit)
    d_linha_comp = d_linha if d_linha_comp is None else d_linha_comp
    if not 0 < d_linha < h / 2:
        raise ErroEntrada("d′ deve ser positivo e menor que a metade da altura h.")
    if not 0 < d_linha_comp < h / 2:
        raise ErroEntrada("d′ da armadura comprimida deve ser positivo e menor que h/2.")

    positivo = mk >= 0
    d = h - d_linha
    md = crit.gama_f * abs(mk)
    x23, x34 = limites_dominio(conc, a)
    x_lim = conc.xd_lim * d
    avisos: list[str] = []

    x_simples = _x_para_momento(md, d, sec, positivo, conc)
    m_lim = dm = eps_s_comp = sigma_s_comp = as_comp = 0.0
    if x_simples <= x_lim:
        dupla = False
        x = x_simples
        bl = bloco(x, sec, positivo, conc)
        as_calc = bl.rc / a.fyd
    else:
        # Armadura dupla (17.2.4.1 e 14.6.4.3): x = x_lim e o excedente vai para o binário
        # As' × (As − As,1), com braço d − d′c.
        dupla = True
        x = x_lim
        bl = bloco(x, sec, positivo, conc)
        m_lim = bl.rc * (d - bl.z_c)
        dm = md - m_lim
        eps_s_comp = conc.eps_cu * (x - d_linha_comp) / x
        if eps_s_comp <= 0:
            raise ErroEntrada("A armadura comprimida ficou fora da zona comprimida: reduza d′ da "
                              "armadura comprimida ou aumente a seção.")
        sigma_s_comp = a.tensao(eps_s_comp)
        braco = d - d_linha_comp
        as_comp = dm / (sigma_s_comp * braco)
        as_calc = bl.rc / a.fyd + dm / (a.fyd * braco)
        txt = ("a seção não resiste com armadura simples" if not math.isfinite(x_simples)
               else f"com armadura simples, x/d = {_n(x_simples / d, 3)}")
        avisos.append(f"{txt[0].upper()}{txt[1:]}, acima do limite de ductilidade "
                      f"x/d ≤ {_n(conc.xd_lim)}: adotada armadura dupla com x = x_lim.")
    eps_c, eps_s = deformacoes(x, d, conc)

    # Armadura mínima (17.3.5.2.1): As para Md,min = 0,8·W0·fctk,sup, com ρ ≥ 0,15 %.
    w0, fctk_sup = _w0_e_fctk(sec, positivo, conc, crit)
    md_min = 0.8 * w0 * fctk_sup / 10.0
    if crit.md_min:
        as_min_md, _ = _as_simples(md_min, d, sec, positivo, conc, a)
    else:
        as_min_md = pm.rho_min_tabela(fck) * sec.area
    as_min = max(as_min_md, crit.rho_min_abs * _area_minima(sec, crit))
    as_max = crit.rho_max * sec.area

    if as_calc < as_min:
        avisos.append(f"As calculada ({_n(as_calc)} cm²) menor que As,min ({_n(as_min)} cm²): "
                      "adotada As,min.")
    if max(as_calc, as_min) + as_comp > as_max:
        avisos.append(f"As + As′ = {_n(max(as_calc, as_min) + as_comp)} cm² passa de "
                      f"As,max = 4 % Ac = {_n(as_max)} cm²: aumente a seção.")
    if sec.tipo == pm.SECAO_T and not positivo and not sec.abas_inf:
        avisos.append("Momento negativo: a mesa fica tracionada e a seção trabalha como "
                      "retangular bw × h.")

    return ResultadoFlexao(
        sec=sec, conc=conc, aco=a, crit=crit, mk=mk, d_linha=d_linha,
        d_linha_comp=d_linha_comp, d=d, md=md, positivo=positivo, x_simples=x_simples, x=x,
        x_lim=x_lim, x23=x23, x34=x34, bloco=bl, armadura_dupla=dupla, m_lim=m_lim, dm=dm,
        eps_c=eps_c, eps_s=eps_s, eps_s_comp=eps_s_comp, sigma_s_comp=sigma_s_comp,
        as_calc=as_calc, as_comp=as_comp, w0=w0, md_min=md_min, as_min_md=as_min_md,
        as_min=as_min, as_max=as_max, avisos=avisos)


# ---------------------------------------------------------------- verificação


@dataclass(frozen=True)
class Camada:
    """Barras de mesma profundidade: área (cm²) e profundidade do centro a partir da fibra mais
    comprimida (cm)."""

    area: float
    y: float


@dataclass
class ResultadoVerificacao:
    sec: Secao
    conc: Concreto
    aco: Aco
    crit: pm.Criterios
    positivo: bool
    camadas: list[Camada]
    x: float
    pivo_a: bool              # domínio 2: aço mais afastado a 10 ‰
    d: float                  # centroide da armadura tracionada (cm)
    d_max: float              # camada tracionada mais afastada (cm)
    bloco: Bloco
    eps_c: float              # fibra mais comprimida, encurtamento positivo
    eps: list[float]          # por camada, encurtamento positivo
    sigma: list[float]        # kN/cm², compressão positiva
    mrd: float                # kN·cm
    md: float                 # kN·cm (0 sem esforço informado)
    x23: float
    x34: float
    as_tracao: float
    as_compressao: float
    w0: float
    md_min: float
    as_min: float
    as_max: float
    avisos: list[str] = field(default_factory=list)

    @property
    def x_d(self) -> float:
        return self.x / self.d

    @property
    def dominio(self) -> str:
        if self.pivo_a:
            return "2"
        eps_s = -self.eps[self._mais_funda]
        return "3" if eps_s >= self.aco.eps_yd - 1e-12 else "4"

    @property
    def _mais_funda(self) -> int:
        return max(range(len(self.camadas)), key=lambda i: self.camadas[i].y)

    @property
    def eps_s(self) -> float:
        """Alongamento da camada tracionada mais afastada."""
        return -self.eps[self._mais_funda]

    @property
    def mrd_knm(self) -> float:
        """MRd em kN·m (borda do ADR-0001; `mrd` fica em kN·cm, unidade do motor)."""
        return self.mrd / 100.0

    @property
    def mk_admissivel(self) -> float:
        return self.mrd / self.crit.gama_f

    @property
    def utilizacao(self) -> float:
        return self.md / self.mrd if self.mrd > 0 else math.inf

    @property
    def ductil(self) -> bool:
        return self.x_d <= self.conc.xd_lim + 1e-9

    @property
    def ok(self) -> bool:
        return (self.md <= self.mrd * (1 + 1e-9) and self.ductil
                and self.as_tracao >= self.as_min - 1e-9
                and self.as_tracao + self.as_compressao <= self.as_max + 1e-9)


def _perfil(x: float, d_max: float, conc: Concreto) -> tuple[bool, float, float]:
    """(pivô A, εc no topo, curvatura) do estado-limite último para a linha neutra x:
    ε(y) = εc − curvatura·y, encurtamento positivo."""
    x23 = conc.eps_cu / (conc.eps_cu + EPS_SU)
    if x <= x23 * d_max:
        k = EPS_SU / (d_max - x)
        return True, k * x, k
    return False, conc.eps_cu, conc.eps_cu / x


_LINHA_NEUTRA_RS = getattr(nucleo.modulo(), "flexao_linha_neutra", None)      # PG.76; None: a bissecção em Python


def _linha_neutra(resultante, d_max: float) -> float:
    """A linha neutra x que zera a `resultante(x)` das forças, por bissecção; −inf se a armadura não se equilibra."""
    lo, hi = 1e-6, d_max * (1 - 1e-9)
    if resultante(hi) < 0:
        return -math.inf
    for _ in range(200):
        meio = (lo + hi) / 2
        if resultante(meio) > 0:
            hi = meio
        else:
            lo = meio
    return (lo + hi) / 2


def verificar(sec: Secao, camadas: list[Camada], conc: Concreto, a: Aco,
              positivo: bool = True, mk: float = 0.0,
              crit: pm.Criterios = pm.PADRAO) -> ResultadoVerificacao:
    """Momento resistente MRd de uma seção com a armadura dada (17.2.2), pela posição da linha
    neutra que equilibra as forças no estado-limite último (domínios 2, 3 ou 4). As profundidades
    das camadas são medidas a partir da fibra mais comprimida; mk em kN·cm, só para comparar."""
    camadas = [c for c in camadas if c.area > 0]
    if not camadas:
        raise ErroEntrada("Informe a armadura tracionada.")
    if any(not 0 < c.y < sec.h for c in camadas):
        raise ErroEntrada("As barras devem ficar dentro da seção.")
    d_max = max(c.y for c in camadas)
    if d_max <= sec.h / 2:
        raise ErroEntrada("A armadura tracionada deve ficar na metade tracionada da seção.")

    def forcas(x: float) -> tuple[float, Bloco, bool, float, list[float], list[float]]:
        pivo_a, eps_c, k = _perfil(x, d_max, conc)
        bl = bloco(x, sec, positivo, conc)
        eps = [eps_c - k * c.y for c in camadas]
        sig = [a.tensao(e) for e in eps]
        return bl.rc + sum(c.area * s for c, s in zip(camadas, sig)), bl, pivo_a, eps_c, eps, sig

    # bissecção: a resultante cresce com x; acima de x = d_max a seção não resiste em flexão simples
    # PG.76: a mesma bissecção no núcleo compilado quando existe (nucleo/src/flexao.rs, igual bit a bit)
    b1, t1, b2 = _larguras(sec, positivo)
    x = None if _LINHA_NEUTRA_RS is None else _LINHA_NEUTRA_RS(
        [d_max, conc.eps_cu, EPS_SU, conc.lam, conc.sigma_cd, sec.h, b1, t1, b2, a.fyd, a.es],
        [c.area for c in camadas], [c.y for c in camadas])
    if x is None:
        x = _linha_neutra(lambda v: forcas(v)[0], d_max)
    if x == -math.inf:
        raise ErroEntrada("A armadura é tão grande que o concreto não a equilibra em flexão "
                          "simples (domínio 4a ou 5): aumente a seção ou reduza a armadura.")
    _, bl, pivo_a, eps_c, eps, sig = forcas(x)
    mrd = bl.rc * (d_max - bl.z_c) + sum(c.area * s * (d_max - c.y)
                                          for c, s in zip(camadas, sig))
    tracao = [(c, s) for c, s in zip(camadas, sig) if s < 0]
    as_t = sum(c.area for c, _ in tracao)
    d = sum(c.area * c.y for c, _ in tracao) / as_t if as_t else d_max
    as_c = sum(c.area for c, s in zip(camadas, sig) if s >= 0)

    x23, x34 = limites_dominio(conc, a)
    w0, fctk_sup = _w0_e_fctk(sec, positivo, conc, crit)
    md_min = 0.8 * w0 * fctk_sup / 10.0
    if crit.md_min:
        as_min_md, _ = _as_simples(md_min, d, sec, positivo, conc, a)
    else:
        as_min_md = pm.rho_min_tabela(conc.fck) * sec.area
    as_min = max(as_min_md, crit.rho_min_abs * _area_minima(sec, crit))
    as_max = crit.rho_max * sec.area
    md = crit.gama_f * abs(mk)

    r = ResultadoVerificacao(
        sec=sec, conc=conc, aco=a, crit=crit, positivo=positivo, camadas=camadas, x=x,
        pivo_a=pivo_a, d=d, d_max=d_max, bloco=bl, eps_c=eps_c, eps=eps, sigma=sig, mrd=mrd,
        md=md, x23=x23, x34=x34, as_tracao=as_t, as_compressao=as_c, w0=w0, md_min=md_min,
        as_min=as_min, as_max=as_max)
    if not r.ductil:
        r.avisos.append(f"x/d = {_n(r.x_d, 3)} acima do limite de ductilidade "
                        f"{_n(conc.xd_lim)} (14.6.4.3): a seção não atende às condições de "
                        "dutilidade; use armadura dupla ou aumente a seção.")
    if r.dominio == "4":
        r.avisos.append("Domínio 4: o aço tracionado não escoa (ruptura frágil, sem aviso).")
    if md and md > mrd:
        r.avisos.append(f"Md = {_n(md / 100)} kN·m maior que MRd = {_n(mrd / 100)} kN·m.")
    if as_t < as_min - 1e-9:
        r.avisos.append(f"Armadura tracionada ({_n(as_t)} cm²) menor que As,min "
                        f"({_n(as_min)} cm²).")
    if as_t + as_c > as_max + 1e-9:
        r.avisos.append(f"As + As′ = {_n(as_t + as_c)} cm² passa de 4 % Ac = {_n(as_max)} cm².")
    return r


# ---------------------------------------------------------------- borda em kN e m (ADR-0001)


def dimensionar_md(bw: float, h: float, d_linha: float, fck: float, md: float, fyk: float = 500.0,
                   bf: float | None = None, hf: float | None = None, d_linha_comp: float | None = None,
                   crit: pm.Criterios = pm.PADRAO, xd_lim: float | None = None,
                   inf: tuple[float, float] | None = None) -> ResultadoFlexao:
    """`dimensionar` com medidas em m e o momento de CÁLCULO Md em kN·m (com sinal), como vem da envoltória de ELU
    do `EsforcoViga`. O motor do app recebe Mk e majora por γf; aqui Mk = Md/γf, e o Md do resultado é o dado
    (`md_knm` em kN·m; os campos internos do motor ficam em kN·cm). Áreas em cm² (unidade da armadura no desenho)."""
    cm = 100.0
    return dimensionar(bw * cm, h * cm, d_linha * cm, fck, md * cm / crit.gama_f, fyk,
                       None if bf is None else bf * cm, None if hf is None else hf * cm,
                       None if d_linha_comp is None else d_linha_comp * cm, crit, xd_lim,
                       None if inf is None else (inf[0] * cm, inf[1] * cm))


def verificar_m(bw: float, h: float, camadas_m: list[tuple[float, float]], fck: float, fyk: float = 500.0,
                positivo: bool = True, bf: float | None = None, hf: float | None = None,
                crit: pm.Criterios = pm.PADRAO) -> ResultadoVerificacao:
    """`verificar` com medidas em m; camadas_m = (área em cm², profundidade em m a partir da fibra mais comprimida).
    MRd em kN·m por `mrd_knm` (o campo `mrd` do motor fica em kN·cm)."""
    cm = 100.0
    sec = secao(bw * cm, h * cm, None if bf is None else bf * cm, None if hf is None else hf * cm)
    return verificar(sec, [Camada(a, y * cm) for a, y in camadas_m], concreto(fck, crit), aco(fyk, crit),
                     positivo=positivo, crit=crit)
