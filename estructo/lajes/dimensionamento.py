"""Flexão da laje maciça por metro de largura, armaduras mínimas e escolha de bitola e espaçamento (fatia 1 de lajes).
Sem Qt; kN·m/m, m, cm²/m.

- Flexão: motor de vigas (`vigas.flexao.dimensionar_md`, NBR 6118:2023 17.2, com os testes de oráculo dele) numa
  seção retangular bw = 1,00 m × h; Md da envoltória de ELU (`esforcos.momentos`).
- Altura útil por camada: positivo principal embaixo, d = h − c − φ/2; secundário por cima dele,
  d = h − c − φp − φs/2; negativos, d = h − c − φ/2 (c = cobrimento nominal da laje, Tabela 7.2).
- Mínimas, NBR 6118:2023 19.3.3.2 e Tabela 19.1 (ρs = As/(bw·h), ρmín da Tabela 17.3):
  principal de laje em uma direção ρs ≥ ρmín; secundária As/s ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín;
  positivas de laje em duas direções ρs ≥ 0,67·ρmín; negativa de borda sem continuidade ρs ≥ 0,67·ρmín.
- Detalhamento, NBR 6118:2023 20.1 (com a Emenda 1:2026): φ ≤ h/8; principal e negativos com s ≤ mín(2h; 20 cm);
  secundária com s ≤ 33 cm.
- Escolha: a menor bitola da lista dos critérios que dá s ≥ s mínimo (critério), com s = área da barra/As em cm
  inteiros para baixo, limitado ao máximo; nenhuma dá: a maior bitola permitida no s mínimo, com aviso.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from estructo.normas import materiais_6118 as pm6118
from estructo.vigas import acao_local as al
from estructo.vigas import flexao as fx
from estructo.vigas.parametros import rho_min_tabela

PRINCIPAL, SECUNDARIA, POSITIVA_2D, NEGATIVA_BORDA = ("positivo principal", "positivo secundário", "positivo",
                                                      "negativo de borda")
NEGATIVA_CONTINUIDADE = "negativo de continuidade"
NEGATIVA_PILAR = "negativo sobre pilar"       # L.7c1 (D-1031): laje lisa maciça, linha dos pilares internos
NEGATIVA_INTERNA = "negativo interno"         # D-2914: canto reentrante e junto de borda livre inclinada, na maciça recortada
# FR.5c1 (procedimento França 9501, D-1240): malha de cima corrida de viga a viga na casa de máquinas
MALHA_SUPERIOR = "malha superior"
INFERIOR, SUPERIOR = "inferior", "superior"
# D-2463: folga da camada de dentro nas faixas do TQS (m): 165 faixas maciças da EST-OP-LAJES (Cobertura h 10, Tipo h 16 e
# capitel h 26; ø5 a ø20), d em y = d em x da mesma bitola − 1,0 cm, positivos e negativos (h − c − 1,0 − φ/2)
FOLGA_CAMADA_TQS = 0.01


@dataclass(frozen=True)
class ParametrosLaje:
    fck: float                       # MPa
    cobrimento: float                # m, da laje
    fyk: float = 500.0
    bitolas: tuple = (5.0, 6.3, 8.0, 10.0, 12.5)     # mm
    espacamento_minimo: float = 0.10                  # m
    negativo_de_borda: bool = True
    # fatia 4 (22/11/2026, Eng. Rodrigo: «as faixas sempre que possível devem ser homogeneizadas»): as demais faixas
    # só ganham armadura própria quando economizam ao menos esta fração do aço da direção e são largas o bastante
    faixas_economia_minima: float = 0.10
    faixas_largura_minima: float = 1.00             # m
    # padrão de armação do escritório (prancha 016, D-960; 28/11/2026): espaçamentos só da série (cm, vazio = qualquer
    # cm inteiro) e a menor bitola do negativo (mm, 0 = a menor da lista)
    espacamentos: tuple = ()
    bitola_minima_negativo: float = 0.0
    # D-1030 (comparação de aço com o TQS, 29/11/2026): menor espaçamento das barras de ø5 (m; 0 = o geral). Nos arranjos
    # permitidos do TQS do edifício de teste (PRJ-0001.INL) o ø5 só entra a c/15 e c/20; abaixo disso vai o ø6,3
    espacamento_minimo_phi5: float = 0.0
    # D-1032 (decisão do Eng. Rodrigo, 29/11/2026): fração de ρmín da mínima do negativo de borda sem continuidade;
    # 1,0 = ρmín como o TQS (critério `lajes_negativo_borda_minima`), 0,67 = o mínimo da Tabela 19.1
    minima_borda: float = 0.67
    # FR.3b2 (procedimento França 9074, D-1163): forças do balancim, gancho e impacto da viga de borda (critérios
    # `vigas_acao_local_*`); a ação vem do apoio (`painel.Apoio.acao_local`)
    acao_local: al.ParametrosAcaoLocal = al.PADRAO
    # FR.5b (procedimento França 9503, D-1169): menor bitola do positivo (mm, 0 = a menor da lista; o processamento põe
    # o critério `lajes_garagem_bitola_minima` nas áreas de circulação de veículos) e espaçamento do positivo restrito a
    # (s_min, s_max) em m (vazio = a regra geral; critério `lajes_positivo_espacamento_franca`)
    bitola_minima_positivo: float = 0.0
    positivo_espacamento: tuple = ()
    # FR.5c1 (procedimento França 9501, D-1240): armadura mínima (cm²/m) de cada face e direção da malha dupla da casa de
    # máquinas (0 = sem malha dupla; o processamento põe o critério `lajes_conferencia_casa_maquinas_as` no pavimento
    # «Casa de Máquinas» com `lajes_casa_maquinas_malha_dupla` ligado)
    malha_dupla: float = 0.0
    # TR.5b (D-1451, critério `lajes_trelicada_tolerancia_ln` = «Tolerância da LN» do TQS, LJT_PERCEMAXLNCIS): fração da
    # altura da seção que o banzo superior da treliça pode ficar abaixo da LN e ainda colaborar no cortante (momento
    # positivo); None = a treliça não colabora (a verificação antiga, só VRd1)
    trelicada_tolerancia_ln: float | None = None
    # VI.11c2v (D-2430, critério `lajes_materiais_kgf_tqs`): o As de flexão com fck e fyk de classe em kgf/cm² como o
    # TQS (C30 = 29,42 MPa, CA-50 = 490,3 MPa; `normas.materiais_6118.fck_kgf_tqs`); ρmín, ancoragem e cortante com os
    # valores da classe
    materiais_kgf_tqs: bool = False
    # VI.11e3c (D-2463, critério `lajes_altura_util_camadas_tqs`): altura útil por DIREÇÃO das barras, como o TQS
    # grava nas faixas FAP/FAN: em x a camada de fora (d = h − c − φ/2), em y a de dentro com uma folga fixa de 1,0 cm
    # no lugar da barra da outra camada (d = h − c − 1,0 − φ/2), nos positivos e nos negativos; desligado: positivo
    # principal embaixo, secundário por cima dele e negativos com d = h − c − φ/2
    camadas_tqs: bool = False
    # D-2919: a laje ao lado de uma protendida leva o negativo de borda com a reta do de continuidade, esta fração do maior dos menores
    # vãos das duas (critério `lajes_negativo_continuidade_fracao`)
    fracao_continuidade: float = 0.25
    # VI.11e3c (D-2463, critério `lajes_minima_md_min_tqs`): mínima das maciças como o TQS grava nas faixas FAP/FAN:
    # As,mín = maior(0,15 %·b·h, D-4410; As do Md,mín = 0,8·W0·fctk,sup com o d da camada) (NBR 6118:2023 17.3.5.2.1), nos positivos de laje em duas direções (sem o 0,67·ρmín da Tabela 19.1), no principal e nos negativos
    minima_md_min_tqs: bool = False
    gama_n: float = 1.0              # D-4172: γn da laje em balanço (`balanco.gama_n`), aqui só no Md,mín; os momentos já vêm com ele
    # VI.11e3g (D-2555, critério `lajes_nervurada_uni_minima_alma`): negativo da nervurada unidirecional com a mínima da
    # nervura bw × h, sem a capa, como as faixas FAN do TQS
    uni_minima_alma: bool = True
    # VI.11e3n (D-2617, critério `lajes_nervurada_minima_bw_medio`): mínima do positivo da nervura da bidirecional com a
    # largura média da alma inclinada, como as faixas FAP do TQS; desligado: a menor largura
    nervura_minima_media: bool = False
    # VI.11e3o1 (D-2640, critério `lajes_nervurada_borda_retangular`): a nervura da bidirecional junto da viga dimensionada como a faixa
    # maciça b × h que vai da viga à primeira cubeta, como as faixas FAP do TQS; desligado: a seção T da nervura
    borda_retangular: bool = False
    # VI.11e3o (D-2641, critério `lajes_nervurada_faixas_tqs`): positivo das nervuras da bidirecional igualado por faixa de
    # nervuras, sem as faixas junto das vigas, como as faixas FAP do TQS; desligado: o agrupamento de todas as linhas da grelha
    nervuras_agrupadas_tqs: bool = False
    # VI.11e3o (D-2642, critério `lajes_nervurada_md_min_negativo`): mínima do negativo da nervura da bidirecional pelo Md,mín com a mesa
    # tracionada, na borda e na continuidade, como as faixas FAN do TQS; desligado: a Tabela 19.1 com a seção T por metro
    nervura_md_min_negativo: bool = False
    # VI.11e3r (D-2643, critério `lajes_nervurada_negativo_faixas_tqs`): negativo da bidirecional por faixa (nervuras agrupadas, cada faixa
    # maciça com o momento dela), como as faixas FAN do TQS; desligado: o maior momento por metro no lado inteiro
    nervura_negativo_faixas: bool = False
    # VI.11e3s (D-2644, critério `lajes_nervurada_linha_do_pilar_tqs`): o positivo da linha do pilar sem viga, onde faltam cubetas, armado
    # na faixa maciça dela, como as faixas FAP do TQS; desligado: metade para cada nervura vizinha
    linha_do_pilar_separada: bool = False
    # VI.11l4 (D-4330, critério `lajes_nervurada_capitel_faixas_tqs`): o negativo do capitel da nervurada pelo pico de cada linha da
    # grelha, em faixas de arranjo constante; falso, o momento médio na largura do capitel. Bitolas e largura mínima do negativo sobre o pilar
    capitel_em_faixas: bool = False
    bitolas_pilar: tuple = ()
    largura_minima_pilar: float = 0.30              # m
    negativo_percentuais: tuple | None = None    # (%M1, %M2, %C1, %C2) das faixas negativas; None: o maior momento
    # PRE.8e (D-3310): a vigota treliçada do edifício pré-moldado: cobrimento da peça (m) nas barras da vigota e o fck das mínimas, o
    # maior entre a peça e a capa (`fck` leva o menor); None = os da laje
    cobrimento_vigota: float | None = None
    fck_minimas: float | None = None

    @property
    def cobrimento_da_vigota(self) -> float:
        return self.cobrimento if self.cobrimento_vigota is None else self.cobrimento_vigota

    @property
    def fck_das_minimas(self) -> float:
        return self.fck if self.fck_minimas is None else self.fck_minimas

    def altura_util(self, h: float, phi_mm: float, direcao: str, cobrimento: float | None = None) -> float:
        """m: d de uma camada pela regra do TQS (`camadas_tqs`, D-2463): em y desce a folga da outra camada."""
        c = self.cobrimento if cobrimento is None else cobrimento
        return h - c - (FOLGA_CAMADA_TQS if direcao == "y" else 0.0) - phi_mm / 2000

    @property
    def fck_flexao(self) -> float:
        """MPa: o fck do As de flexão (D-2430)."""
        return pm6118.fck_kgf_tqs(self.fck) if self.materiais_kgf_tqs else self.fck

    @property
    def fyk_flexao(self) -> float:
        """MPa: o fyk do As de flexão (D-2430)."""
        return pm6118.fyk_kgf_tqs(self.fyk) if self.materiais_kgf_tqs else self.fyk


def _texto_minima_borda(par) -> str:
    """A origem da mínima do negativo de borda na memória (D-1032)."""
    if par.minima_borda >= 1.0 - 1e-9:
        return "ρs ≥ ρmín (como o TQS; a Tabela 19.1 permite 0,67·ρmín na borda sem continuidade, D-1032)"
    return f"Tabela 19.1: borda sem continuidade, ρs ≥ {par.minima_borda:.2f}·ρmín".replace(".", ",")


# série de espaçamentos do escritório (cm): os da prancha 016 (C/10, C/12, C/15, C/20) e, acima de 20 cm (só a
# secundária de uma direção chega lá, s ≤ 33 cm pela 20.1), os de 5 em 5 cm até o máximo (D-960, hipótese)
SERIE_ESCRITORIO = (10.0, 12.0, 15.0, 20.0, 25.0, 30.0, 33.0)


@dataclass
class Camada:
    papel: str
    direcao: str                 # direção das barras
    face: str
    lado: str = ""               # negativo de borda: o lado
    md: float = 0.0              # kN·m/m
    d: float = 0.0               # m
    as_calc: float = 0.0         # cm²/m
    as_min: float = 0.0          # cm²/m
    regra_min: str = ""
    bitola: float = 0.0          # mm
    espacamento: float = 0.0     # m
    s_max: float = 0.0           # m
    avisos: list = field(default_factory=list)
    regioes: tuple = ()          # D-2643: ((t0, t1, n), ...), m: só nestas larguras do lado; n = 0: barras pelo espaçamento
    na_viga_de_desnivel: bool = False    # D-4170: a barra ancora na viga de desnível; a camada é só desta laje, não da vizinha
    nao_coube: bool = False      # VI.10e9: o momento não coube na seção; as barras são as do maior que coube

    @property
    def as_necessaria(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def as_efetiva(self) -> float:
        """cm²/m da bitola e do espaçamento adotados."""
        return area_barra(self.bitola) / self.espacamento if self.espacamento > 0 else 0.0

    @property
    def ok(self) -> bool:
        return not self.nao_coube and self.as_efetiva >= self.as_necessaria - 1e-9


@dataclass
class DimensionamentoLaje:
    painel: object
    momentos: object
    parametros: ParametrosLaje
    camadas: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    def camada(self, papel: str, lado: str = "") -> Camada | None:
        return next((c for c in self.camadas if c.papel == papel and c.lado == lado), None)

    @property
    def ok(self) -> bool:
        return all(c.ok for c in self.camadas)


def area_barra(bitola_mm: float) -> float:
    """cm²: π·φ²/4 (φ nominal)."""
    return math.pi * (bitola_mm / 10.0) ** 2 / 4.0


def as_flexao(md: float, h: float, d: float, fck: float, fyk: float) -> float:
    """cm²/m para Md (kN·m/m) numa faixa de 1 m: motor de vigas (17.2). Md nulo: zero."""
    if md <= 1e-9:
        return 0.0
    try:
        r = fx.dimensionar_md(1.0, h, h - d, fck, md, fyk)
    except fx.ErroEntrada:                   # a comprimida cairia fora da zona comprimida: também não cabe com armadura simples
        r = None
    if r is None or r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ValueError(f"Md = {md:.2f} kN·m/m não cabe na laje de h = {h * 100:g} cm com armadura simples")
    return float(r.as_calc)


def escolher(as_nec: float, s_max: float, phi_max: float, par: ParametrosLaje,
             face: str = "") -> tuple[float, float, list]:
    """(bitola mm, espaçamento m, avisos).

    Padrão de armação do escritório (prancha 016, D-960, 28/11/2026):
    - com `par.espacamentos`, o espaçamento é o maior valor da série que não passa do calculado nem do máximo
      (arredondado para baixo: mais aço, a favor da segurança);
    - na face de cima (negativos), só bitolas de `par.bitola_minima_negativo` para cima, se alguma couber em φ ≤ h/8
      (20.1); senão volta à lista inteira; na de baixo (positivos), o mesmo com `par.bitola_minima_positivo` (FR.5b,
      garagem);
    - FR.5b (procedimento França 9503, D-1169): com `par.positivo_espacamento` = (s_min, s_max), o positivo fica entre
      os dois (cm inteiro, sem a série do escritório), na menor bitola em que cabe; se nenhuma couber, volta à regra
      geral com aviso."""
    permitidas = [b for b in sorted(par.bitolas) if b <= phi_max + 1e-9] or [min(par.bitolas)]
    if face == SUPERIOR and par.bitola_minima_negativo > 0:
        permitidas = [b for b in permitidas if b >= par.bitola_minima_negativo - 1e-9] or permitidas
    if face == INFERIOR and par.bitola_minima_positivo > 0:
        permitidas = [b for b in permitidas if b >= par.bitola_minima_positivo - 1e-9] or permitidas
    s_min_cm = round(par.espacamento_minimo * 100)
    franca = []
    if face == INFERIOR and par.positivo_espacamento:
        f_min = max(round(par.positivo_espacamento[0] * 100), s_min_cm)
        f_max = min(round(par.positivo_espacamento[1] * 100), math.floor(s_max * 100 + 1e-9))
        for b in permitidas:
            s_cm = min(math.floor(area_barra(b) / as_nec * 100 + 1e-9), f_max)
            if s_cm >= f_min:
                return b, s_cm / 100.0, []
        franca = [f"As = {as_nec:.2f} cm²/m não cabe com s de {f_min} a {f_max} cm (França 9503): regra geral"]
    for b in permitidas:
        s_cm = min(math.floor(area_barra(b) / as_nec * 100 + 1e-9), math.floor(s_max * 100 + 1e-9))
        if par.espacamentos:
            s_cm = max((v for v in par.espacamentos if v <= s_cm + 1e-9), default=0)
        # D-1030: o ø5 só a partir do espaçamento mínimo dele (como os arranjos do TQS); abaixo, a bitola seguinte
        s_min_b = max(s_min_cm, round(par.espacamento_minimo_phi5 * 100)) if abs(b - 5.0) < 1e-9 and b != permitidas[-1] \
            else s_min_cm
        if s_cm >= s_min_b:
            return b, s_cm / 100.0, franca
    b = permitidas[-1]
    return b, s_min_cm / 100.0, franca + [f"As = {as_nec:.2f} cm²/m não cabe com φ ≤ {phi_max:g} mm e s ≥ {s_min_cm} cm"]


_TEXTO_MALHA = "casa de máquinas: malha dupla, procedimento França 9501 (D-1240)"


def _com_malha(as_min: float, regra: str, par: ParametrosLaje) -> tuple[float, str]:
    """FR.5c1 (D-1240): na casa de máquinas a mínima do positivo sobe para a da malha dupla (`par.malha_dupla`)."""
    if par.malha_dupla > as_min:
        return par.malha_dupla, _TEXTO_MALHA
    return as_min, regra


def md_minimo(h: float, par: ParametrosLaje) -> float:
    """kN·m/m: Md,mín = 0,8·W0·fctk,sup numa faixa de 1 m × h (NBR 6118:2023 17.3.5.2.1; W0 = b·h²/6; fctk,sup =
    1,3·fct,m, 8.2.5). Com `materiais_kgf_tqs` (D-2430) fctk,sup em kgf/cm² convertido com g como o TQS (C30: 37,654
    kgf/cm² nos critérios do TQS = 3,6926 MPa; D-2463). Na laje em balanço, vezes `par.gama_n` (D-4172)."""
    fctk_sup = 1.3 * pm6118.resistencia_tracao_media(par.fck, "NBR 6118:2023")
    if par.materiais_kgf_tqs:
        fctk_sup *= pm6118.FATOR_KGF_TQS
    return 0.8 * (1.0 * h * h / 6.0) * fctk_sup * 1000.0 * par.gama_n


RHO_MIN_ABSOLUTA = 0.0015        # NBR 6118:2023 17.3.5.2.1: a taxa mínima que vale junto com o As do Md,mín


def rho_min(par: ParametrosLaje) -> float:
    """A taxa mínima (fração de b·h) que acompanha o Md,mín. Como o TQS (D-4410), 0,15 % em qualquer classe: acima do C30 manda o As do Md,mín,
    e não a Tabela 17.3 (0,208 % no C50). Com `minima_md_min_tqs` desligado, a Tabela 17.3."""
    return RHO_MIN_ABSOLUTA if par.minima_md_min_tqs else rho_min_tabela(par.fck)


def minima_tqs(h: float, d: float, par: ParametrosLaje) -> float:
    """cm²/m: maior(0,15 %·b·h; As do Md,mín com a altura útil `d`), 17.3.5.2.1 (D-2463, D-4410)."""
    return max(RHO_MIN_ABSOLUTA * h * 1e4, as_flexao(md_minimo(h, par), h, d, par.fck_flexao, par.fyk_flexao))


def minima_da_faixa_tqs(h: float, direcao: str, par: ParametrosLaje, d: float) -> float:
    """cm²/m: a `minima_tqs` da faixa maciça armada só com ela, com a altura útil da bitola que a cobre, como as FAP do TQS (D-4410). `d`: a
    altura útil com `camadas_tqs` desligado."""
    if not par.camadas_tqs:
        return minima_tqs(h, d, par)
    phi = min(par.bitolas)
    for _ in range(2):
        minima = minima_tqs(h, par.altura_util(h, phi, direcao), par)
        nova = escolher(minima, min(2 * h, 0.20), h * 1000 / 8, par)[0]
        if nova == phi:
            break
        phi = nova
    return minima


# D-2463: papéis com a mínima do TQS (`minima_md_min_tqs`); a secundária de uma direção fica com a Tabela 19.1
_PAPEIS_MINIMA_TQS = (POSITIVA_2D, PRINCIPAL, NEGATIVA_BORDA, NEGATIVA_CONTINUIDADE, NEGATIVA_PILAR, NEGATIVA_INTERNA)


def _camada(papel, direcao, face, md, h, d, as_min, regra, s_max, phi_max, par, lado="") -> Camada:
    if par.minima_md_min_tqs and papel in _PAPEIS_MINIMA_TQS:
        tqs = minima_tqs(h, d, par)
        if tqs > as_min:
            as_min, regra = tqs, "como o TQS: maior(0,15 %·b·h; As do Md,mín = 0,8·W0·fctk,sup), 17.3.5.2.1 (D-2463, D-4410)"
    c = Camada(papel, direcao, face, lado, md, d, as_flexao(md, h, d, par.fck_flexao, par.fyk_flexao), as_min, regra, s_max=s_max)
    c.bitola, c.espacamento, c.avisos = escolher(c.as_necessaria, s_max, phi_max, par, face)
    return c


def dimensionar(painel, mom, par: ParametrosLaje) -> DimensionamentoLaje:
    """As camadas da laje: positivo principal e secundário (uma direção) ou os dois positivos (duas direções) e os
    negativos de borda dos quatro lados (todos sem continuidade nesta fatia)."""
    h, c = painel.h, par.cobrimento
    ac = h * 1.0 * 1e4                         # cm² por metro de largura
    rho = rho_min_tabela(par.fck)
    phi_max = h * 1000 / 8                     # mm (20.1)
    s_principal = min(2 * h, 0.20)
    res = DimensionamentoLaje(painel, mom, par)
    dp, ds = painel.direcao_principal, painel.direcao_secundaria
    # 1ª estimativa da altura útil com a menor bitola; refaz com a adotada (uma volta basta: d só cresce/diminui mm)
    phi_p = phi_s = min(par.bitolas)
    for _ in range(2):
        d1 = h - c - phi_p / 2000
        d2 = h - c - phi_p / 1000 - phi_s / 2000
        if par.camadas_tqs:                    # D-2463: pela direção das barras, não pela principal
            d1, d2 = par.altura_util(h, phi_p, dp), par.altura_util(h, phi_s, ds)
        if painel.uma_direcao:
            p = _camada(PRINCIPAL, dp, INFERIOR, mom.positivo[dp], h, d1, *_com_malha(rho_min(par) * ac,
                        "Tabela 19.1: ρs ≥ ρmín", par), s_principal, phi_max, par)
            as_sec_min = max(0.2 * p.as_efetiva, 0.9, 0.5 * rho * ac)
            s = _camada(SECUNDARIA, ds, INFERIOR, mom.positivo[ds], h, d2, *_com_malha(as_sec_min,
                        "Tabela 19.1: ≥ 20 % da principal, ≥ 0,9 cm²/m e ρs ≥ 0,5·ρmín", par), 0.33, phi_max, par)
        else:
            p = _camada(POSITIVA_2D, dp, INFERIOR, mom.positivo[dp], h, d1, *_com_malha(0.67 * rho * ac,
                        "Tabela 19.1: ρs ≥ 0,67·ρmín", par), s_principal, phi_max, par)
            s = _camada(POSITIVA_2D, ds, INFERIOR, mom.positivo[ds], h, d2, *_com_malha(0.67 * rho * ac,
                        "Tabela 19.1: ρs ≥ 0,67·ρmín", par), s_principal, phi_max, par)
        if (p.bitola, s.bitola) == (phi_p, phi_s):
            break
        phi_p, phi_s = p.bitola, s.bitola
    res.camadas = [p, s]
    if s.bitola > p.bitola:
        # Manual de boas práticas (Nakajima, Martins e Martins, 2025), montagem das lajes: a bitola maior vai na camada
        # de baixo, montada primeiro; aqui a de baixo é a principal (d1)
        res.avisos.append(f"{s.papel} ø{s.bitola:g} maior que a {p.papel} ø{p.bitola:g}, que fica embaixo: conferir a "
                          "ordem das camadas (boas práticas: bitola maior montada primeiro)")
    malhas = {}
    if par.malha_dupla > 0:
        # FR.5c1 (procedimento França 9501, D-1240): malha de cima nas duas direções, corrida de viga a viga, com a
        # mínima da casa de máquinas; d da camada de cima de baixo para cima (a de cima na direção secundária)
        for direcao in (dp, ds):
            phi_m = min(par.bitolas)
            for _ in range(2):
                d_m = h - c - phi_m / 2000 if direcao == ds else h - c - phi_m / 1000 - phi_m / 2000
                m = _camada(MALHA_SUPERIOR, direcao, SUPERIOR, 0.0, h, d_m, par.malha_dupla,
                            _TEXTO_MALHA, s_principal, phi_max, par)
                if m.bitola == phi_m:
                    break
                phi_m = m.bitola
            malhas[direcao] = m
            res.camadas.append(m)
    if par.negativo_de_borda:
        for lado in ("y0", "y1", "x0", "x1"):
            if painel.apoios[lado].vizinha_id:          # com laje vizinha: negativo de continuidade (fatia 3)
                continue
            if painel.apoios[lado].livre:               # L.10n7b (D-507): borda livre, sem negativo de borda (20.2)
                continue
            direcao = "y" if lado.startswith("y") else "x"      # barras perpendiculares à borda
            phi_n = min(par.bitolas)
            md_borda, regra = mom.negativo.get(lado, 0.0), _texto_minima_borda(par)
            acao = painel.apoios[lado].acao_local
            if acao:
                # FR.3b2 (D-1163): balancim, gancho ou impacto na viga da borda; o negativo de borda leva o maior entre
                # o momento da grelha e o da ação local (verificação local, `vigas.acao_local`; na laje o gancho é F/2)
                md_borda = max(md_borda, al.momento(acao, par=par.acao_local, viga=False))
                regra += f"; {acao.lower()} na viga da borda (D-1163)"
                if h < par.acao_local.h_laje_minimo - 1e-9:
                    res.avisos.append(f"{NEGATIVA_BORDA} {lado}: {acao.lower()} com h = {h * 100:.0f} cm, menor que "
                                      f"{par.acao_local.h_laje_minimo * 100:.0f} cm (D-1163)")
            for _ in range(2):
                d_n = par.altura_util(h, phi_n, direcao) if par.camadas_tqs else h - c - phi_n / 2000   # D-2463
                n = _camada(NEGATIVA_BORDA, direcao, SUPERIOR, md_borda, h, d_n,
                            par.minima_borda * rho_min(par) * ac, regra, s_principal,
                            phi_max, par, lado=lado)
                if n.bitola == phi_n:
                    break
                phi_n = n.bitola
            m = malhas.get(direcao)
            if m is not None and m.as_efetiva >= n.as_necessaria - 1e-9:
                # FR.5c1 (D-1240): a malha de cima entra na viga com a mesma dobra do negativo de borda e já dá o As
                # dele: o negativo de borda sai (sem aço sobrando, regra 0)
                res.avisos.append((f"{NEGATIVA_BORDA} {lado}: As = {n.as_necessaria:.2f} cm²/m atendido pela "
                                   f"{MALHA_SUPERIOR} ({m.as_efetiva:.2f} cm²/m) da casa de máquinas (D-1240)")
                                  .replace(".", ","))
                continue
            res.camadas.append(n)
    for cam in res.camadas:
        res.avisos += [f"{cam.papel} {cam.lado}".strip() + f": {a}" for a in cam.avisos]
    return res


def dimensionar_no_desnivel(p, lado: str, md: float, par: ParametrosLaje) -> Camada:
    """D-4170: o negativo da laje `p` ancorado na viga de desnível do `lado` (D-1166). A barra não passa para a laje vizinha, então a
    seção é a da própria laje: Md, h, d e mínima (Tabela 19.1, ρs ≥ ρmín) dela, como as faixas FAN do TQS."""
    h, direcao, phi = p.h, lado[0], min(par.bitolas)
    for _ in range(2):
        d = par.altura_util(h, phi, direcao) if par.camadas_tqs else h - par.cobrimento - phi / 2000         # D-2463
        cam = _camada(NEGATIVA_CONTINUIDADE, direcao, SUPERIOR, md, h, d, rho_min(par) * h * 1e4,
                      "Tabela 19.1: armadura negativa, ρs ≥ ρmín", min(2 * h, 0.20), h * 1000 / 8, par, lado=lado)
        if cam.bitola == phi:
            break
        phi = cam.bitola
    cam.na_viga_de_desnivel = True
    return cam


def dimensionar_continuidade(pa, lado_a: str, ma: float, pb, lado_b: str, mb: float, par: ParametrosLaje) -> Camada:
    """Negativo sobre a viga comum às lajes `pa` (lado `lado_a`) e `pb` (lado `lado_b`), fatia 3 (22/11/2026):
    - Md = o maior dos dois negativos da grelha no apoio (hipótese conservadora da D-443; a NBR 6118:2023 14.7.6.2
      admite compatibilizar os momentos de forma aproximada);
    - d com a menor espessura das duas lajes;
    - mínima da Tabela 19.1 para armadura negativa: ρs ≥ ρmín (ρmín da Tabela 17.3) sobre a MAIOR espessura das duas
      (D-667, decisão do Eng. Rodrigo em 27/11/2026: a barra atravessa as duas lajes; como o IBRACON v. 1, B07 ex. 12);
    - s ≤ mín(2h; 20 cm) e φ ≤ h/8 (20.1)."""
    h = min(pa.h, pb.h)
    c = par.cobrimento
    # D-4410: entre lajes de espessuras diferentes a taxa da Tabela 17.3 continua na mais grossa (o Md,mín da camada é o da mais fina)
    rho = rho_min(par) if abs(pa.h - pb.h) < 1e-6 else rho_min_tabela(par.fck)
    ac = max(pa.h, pb.h) * 1.0 * 1e4           # cm² por metro, na laje mais grossa (D-667)
    phi_max = h * 1000 / 8
    s_max = min(2 * h, 0.20)
    direcao = "y" if lado_a.startswith("y") else "x"
    phi = min(par.bitolas)
    for _ in range(2):
        d_c = par.altura_util(h, phi, direcao) if par.camadas_tqs else h - c - phi / 2000         # D-2463
        cam = _camada(NEGATIVA_CONTINUIDADE, direcao, SUPERIOR, max(ma, mb), h, d_c, rho * ac,
                      "Tabela 19.1: armadura negativa, ρs ≥ ρmín na laje mais grossa (D-667)", s_max, phi_max, par, lado=lado_a)
        if cam.bitola == phi:
            break
        phi = cam.bitola
    return cam
