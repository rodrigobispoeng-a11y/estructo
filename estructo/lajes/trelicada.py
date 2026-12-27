"""Laje treliçada unidirecional (fatia 5 de lajes, 22/11/2026): vigotas em seção T com a capa, treliça do catálogo,
armadura adicional, cortante nas nervuras e negativos na capa. Sem Qt; kN, m (áreas em cm²).

Cadeia (como a maciça, `lajes.processamento`): grelha do pavimento com uma linha por vigota (S.5a1, D-190) →
`esforcos.momentos` (pico por alinhamento = por vigota) → `dimensionar` → `tipos` (VT1A, VT1B...) → negativos pelo
motor da maciça (`armacao.armar`). Hipóteses marcadas nas D-445 a D-448.

Treliça (D-445): designação da NBR 14862 «TR hh s d i»: altura hh em cm, banzo superior s, diagonal d e os dois fios do
banzo inferior i, em mm (o algarismo 4 é o fio de 4,2 mm). A altura escolhida é a maior do catálogo dos critérios que
não passa da altura do enchimento (a treliça fica sob a capa); entre as de mesma altura, a de banzo inferior mais leve
(a diferença vai para a adicional), como no exemplo L_3_10 do TQS (TR08644 e TR12645).

Seção da vigota (D-446), NBR 6118:2023:
- T com a mesa na capa: hf = capa, h = capa + altura do enchimento; alma bw = a largura da nervura em cima (a menor,
  conservador); largura colaborante 14.6.2.2: bf = bw + 2·b1, b1 ≤ 0,5·b2 (b2 = intereixo − bw) e b1 ≤ 0,10·a, com
  a = l (biapoiada), 0,75·l (uma ponta contínua) ou 0,60·l (duas), l = vão entre eixos das vigas; bf ≤ intereixo;
- Md por vigota = m·intereixo (m = pico por metro do alinhamento da vigota na grelha, envoltória de ELU);
- d = h − c − φ/2 (c = cobrimento da laje, Tabela 7.2; φ do banzo inferior);
- flexão e mínima pelo motor de vigas (`vigas.flexao`, 17.2 e 17.3.5.2.1 na seção T); o banzo inferior da treliça
  (CA-60) entra com a resistência do CA-50 (conservador); adicional = As − As,treliça, 1 ou 2 barras, calculada com o
  CA-50 (a de φ5 é CA-60 na tabela, como na prancha 016 do escritório: conservador);
- adicional reta do comprimento da vigota (Ltot) com uma dobra de 10φ arredondada ao cm em cada ponta (DE e DD da
  prancha 016 do escritório: φ5 → 5, φ6,3 → 6, φ8 → 8, φ10 → 10 cm; C = Ltot + DE + DD);
- cortante, 13.2.4.2 (intereixo ≤ 65 cm: nervura verificada como laje) e 19.4.1: VRd1 = τRd·k·(1,2 + 40·ρ1)·bw·d,
  τRd = 0,25·fctd, fctd = 0,7·fct,m/γc (8.2.5; D-571), k = |1,6 − d| ≥ 1, ρ1 = As/(bw·d) ≤ 0,02; V por vigota = v·intereixo.

Vigota (D-447): apoio de b/2 em cada viga (LapE e LapD; o exemplo L_3_10 do TQS tem 10 cm em vigas de 20); Liv = vão
livre entre faces; tipos por laje com o mesmo comprimento e a mesma armação (VT + número da laje + A, B, C...).

Negativos (D-448): nas vigas onde as vigotas se apoiam; Md por metro da grelha; seção resistente da nervura com a
mesa tracionada, retângulo bw (largura de baixo) × h por vigota (17.2); As por metro = As da vigota / intereixo;
mínima da Tabela 19.1 com Ac da seção T por metro (ρmín; 0,67·ρmín na borda sem continuidade); barras na capa pelo
motor da maciça (φ ≤ h/8, s ≤ mín(2h; 20 cm)). As bordas paralelas às vigotas ficam sem negativo. TR.4 (D-1435): a
largura comprimida de cada linha é a de concreto embaixo da faixa dela (`largura_comprimida`): na faixa maciça junto da
viga e nas justapostas, a faixa inteira.
"""
from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from estructo.lajes import dimensionamento as dm
from estructo.lajes import faixas as fxs
from estructo.vigas import flexao as fx
from estructo.vigas.parametros import rho_min_tabela

CATALOGO_PADRAO = ("TR08644", "TR08645", "TR12645", "TR12646", "TR16745", "TR16746", "TR20745", "TR20756",
                   "TR25856", "TR25858", "TR30856", "TR30858")
ADICIONAIS_PADRAO = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0)
GAMA_C = 1.4
# D-1394 (08/12/2026): o banzo inferior da treliça é CA-60 (NBR 14862; o catálogo do TQS grava as treliças como «60B»)
# e entra com fyd = 600/1,15; a adicional é CA-50. Antes (D-446, item 3) o banzo contava como CA-50, conservador.
FYK_BANZO = 600.0
FYK_ADICIONAL = 500.0


class ErroTrelicada(ValueError):
    pass


# kg/m das treliças pelo catálogo do fabricante: «Manual Técnico de Lajes Treliçadas», Belgo (ArcelorMittal), tabela
# «Especificações do Produto» (Treliças Belgo padronizadas), enviado pelo Eng. Rodrigo em 22/11/2026 (D-449). Fora do
# catálogo, pelos fios (estimativa, com aviso na D-449). A prancha 016 do escritório dá 0,888 para a TR12645
# (376,96 m → 335 kgf); o catálogo, 0,886 (334 kgf): vale o catálogo.
MASSA_TRELICA = {"TR08644": 0.735, "TR08645": 0.825, "TR12645": 0.886, "TR12646": 1.016, "TR16745": 1.032,
                 "TR16746": 1.168, "TR20745": 1.111, "TR20756": 1.446, "TR25856": 1.686, "TR25858": 2.024,
                 "TR30856": 1.823, "TR30858": 2.168}
# D-1441 (10/12/2026): o catálogo de treliças do escritório no TQS (ARMTRE.DAT «Armações Treliçadas Puma», o mesmo nas
# 8 obras reais) tem treliças que o Belgo não tem; a OBRA-1 e a OBRA-11 usam a TR16645 nas lajes de 16 cm, que o
# Estructo trocava pela TR16745. kg/m da coluna 7 do ARMTRE.DAT; nos nomes que os dois catálogos têm, vale o Belgo (D-449).
MASSA_TRELICA_TQS = {"TR08634": 0.627, "TR08635": 0.722, "TR16645": 0.954, "TR16646": 1.100, "TR25756": 1.602}
# CT.1 (22/12/2026, pedido do Eng. Rodrigo: «exatamente os mesmos catálogos… do TQS»): kg/m do ARMTRE.DAT da
# instalação do TQS V25 (20 treliças). É o peso padrão; o Belgo (D-449) fica como opção do critério
# `lajes_trelicas_peso`. As que saíram do catálogo na V25 ficam com o peso do catálogo das obras (D-1441).
MASSA_TRELICA_TQS_V25 = {
    "TR06644": 0.711, "TR08644": 0.735, "TR08645": 0.825, "TR08646": 0.961, "TR08844": 0.907, "TR10644": 0.762,
    "TR10646": 0.989, "TR12645": 0.890, "TR12646": 1.019, "TR16745": 1.032, "TR16747": 1.328, "TR16856": 1.436,
    "TR20745": 1.106, "TR20746": 1.242, "TR20756": 1.500, "TR25855": 1.544, "TR25856": 1.700, "TR30856": 1.830,
    "TR30857": 1.983, "TR30858": 2.168}
PESO_TQS, PESO_BELGO = "Catálogo de treliças", "Manual Belgo"
_MASSAS = {PESO_TQS: (MASSA_TRELICA_TQS_V25, MASSA_TRELICA_TQS, MASSA_TRELICA),
           PESO_BELGO: (MASSA_TRELICA, MASSA_TRELICA_TQS_V25, MASSA_TRELICA_TQS)}
CATALOGO_ESCRITORIO = CATALOGO_PADRAO + tuple(MASSA_TRELICA_TQS)
PASSO_DIAGONAL = 0.20
LARGURA_BANZOS = 0.08


def massa_trelica(nome: str, catalogo: str = PESO_TQS) -> float:
    """kg/m da treliça `nome` pelo catálogo escolhido (critério `lajes_trelicas_peso`); a que ele não tem, pelo outro; a
    que nenhum tem, pelos fios: ρ·π·φ²/4 de cada fio, diagonal com o comprimento real no passo de 20 cm e banzos
    inferiores a 8 cm."""
    t = trelica_do_nome(nome)
    for tabela in _MASSAS[catalogo]:
        if t.nome in tabela:
            return tabela[t.nome]
    return massa_pelos_fios(t)


def massa_pelos_fios(t: Trelica) -> float:
    from estructo.desenho.ferros import massa_linear
    meio = PASSO_DIAGONAL / 2
    subida = math.hypot(t.altura, LARGURA_BANZOS / 2)
    fator = math.hypot(meio, subida) / meio
    return (massa_linear(t.phi_superior) + 2 * massa_linear(t.phi_inferior)
            + 2 * fator * massa_linear(t.phi_diagonal))


def aco_adicional(phi: float) -> str:
    """O aço da adicional como na prancha 016 do escritório: φ5 em CA-60 («60B»), as demais em CA-50 («50A»)."""
    return "60B" if phi <= 5.0 + 1e-9 else "50A"


@dataclass(frozen=True)
class Trelica:
    nome: str
    altura: float          # m
    phi_superior: float    # mm
    phi_diagonal: float
    phi_inferior: float    # mm, cada um dos dois fios do banzo inferior

    @property
    def as_inferior(self) -> float:
        """cm²: os dois fios do banzo inferior."""
        return 2 * dm.area_barra(self.phi_inferior)


def _fio(algarismo: str) -> float:
    return 4.2 if algarismo == "4" else float(algarismo)


def trelica_do_nome(nome: str) -> Trelica:
    """«TR08644», «TR 08644» ou «TR 8644» (NBR 14862; a última como no catálogo Belgo): altura 8 cm, superior 6,
    diagonal 4,2, inferior 4,2 mm."""
    m = re.fullmatch(r"\s*TR\s*(\d{1,2})(\d)(\d)(\d)\s*", nome.upper())
    if not m:
        raise ErroTrelicada(f"treliça {nome!r}: use a designação TR hh s d i (ex.: TR08644)")
    hh, s, d, i = m.groups()
    return Trelica(f"TR{int(hh):02d}{s}{d}{i}", int(hh) / 100.0, _fio(s), _fio(d), _fio(i))


def escolher_trelica(nomes, altura_enchimento: float) -> Trelica:
    cat = [trelica_do_nome(n) for n in nomes]
    cabem = [t for t in cat if t.altura <= altura_enchimento + 1e-6]
    if not cabem:
        raise ErroTrelicada(f"nenhuma treliça do catálogo cabe no enchimento de {altura_enchimento * 100:g} cm")
    h = max(t.altura for t in cabem)
    # a mais alta que cabe, com o menor banzo inferior (a adicional completa a área) e, entre essas, a mais leve, como o
    # TQS (D-1441: TR16645 0,954 kg/m e não TR16745 1,028 nas lajes de 16 cm da OBRA-1 e da OBRA-11)
    return min((t for t in cabem if abs(t.altura - h) < 1e-9),
               key=lambda t: (t.phi_inferior, massa_trelica(t.nome), t.phi_superior))


def largura_colaborante(bw: float, intereixo: float, a: float) -> float:
    """NBR 6118:2023 14.6.2.2: bf = bw + 2·b1, b1 ≤ 0,5·b2 e ≤ 0,10·a; limitada ao intereixo."""
    b2 = max(intereixo - bw, 0.0)
    b1 = min(0.5 * b2, 0.10 * a)
    return min(bw + 2 * b1, intereixo)


def distancia_a(l: float, continuas: int) -> float:
    """14.6.2.2: a = l (biapoiada), 0,75·l (uma ponta contínua) e 0,60·l (duas)."""
    return l * (1.0, 0.75, 0.60)[min(max(continuas, 0), 2)]


def fctd(fck: float) -> float:
    """MPa: fctk,inf/γc = 0,7·fct,m/γc (8.2.5), com o fct,m da NBR 6118:2023 também acima de 50 MPa
    (`concreto.ancoragem.fctm`). D-571 (revisão de 23/11/2026): antes usava 0,3·fck^(2/3) para qualquer fck, o que em
    C55 e C60 superestimava τRd (3 % e 5,6 %), contra a segurança."""
    from estructo.concreto.ancoragem import fctm
    return 0.7 * fctm(fck) / GAMA_C


def vrd1(bw: float, d: float, as_cm2: float, fck: float) -> float:
    """kN, 19.4.1 sem protensão: τRd·k·(1,2 + 40·ρ1)·bw·d; τRd = 0,25·fctd (MPa → kN/m² × 1000)."""
    trd = 0.25 * fctd(min(fck, 60.0)) * 1000.0
    k = max(1.0, 1.6 - d)
    rho1 = min(as_cm2 * 1e-4 / (bw * d), 0.02)
    return trd * k * (1.2 + 40 * rho1) * bw * d


# TR.5b (D-1451): geometria das sinusoides da treliça (NBR 14862): passo de 20 cm; base (distância entre os dois fios
# do banzo inferior) de 8 cm, hipótese pelos catálogos (Belgo/Gerdau: 8 a 9 cm; a menor deixa a diagonal mais em pé)
PASSO_SINUSOIDE = 0.20
BASE_TRELICA = 0.08


def fywd_laje(h: float) -> float:
    """MPa, 19.4.2: tensão na armadura transversal da laje: 250 MPa até h = 15 cm, 435 MPa a partir de 35 cm,
    interpolada entre os dois."""
    return 250.0 + (435.0 - 250.0) * min(max((h - 0.15) / 0.20, 0.0), 1.0)


def asw_trelica(tr: Trelica) -> tuple[float, float]:
    """(Asw/s em m²/m, α em graus) das diagonais que trabalham num sentido do cortante: uma diagonal de cada uma das
    duas sinusoides por passo. A diagonal vai de um nó do banzo superior (no meio da base) a um do inferior: meio passo
    ao longo da vigota, meia base para o lado e a altura entre eixos dos banzos. A componente lateral não resiste ao
    cortante: a área entra projetada no plano vertical da vigota (fator L_plano/L)."""
    dx, dy = PASSO_SINUSOIDE / 2, BASE_TRELICA / 2
    dz = tr.altura - (tr.phi_superior + tr.phi_inferior) / 2000.0
    l_plano = math.hypot(dx, dz)
    fator = l_plano / math.sqrt(dx * dx + dy * dy + dz * dz)
    a = dm.area_barra(tr.phi_diagonal) * 1e-4
    return 2 * a * fator / PASSO_SINUSOIDE, math.degrees(math.atan2(dz, dx))


def trelica_colabora(sec, tr: Trelica, cobrimento: float, m_no_v: float, x_ln: float, tol_ln: float) -> bool:
    """«Tolerância da LN» do TQS (LJT_PERCEMAXLNCIS): com momento positivo onde está o V, a treliça colabora se o eixo
    do banzo superior está acima da LN (x, profundidade a partir do topo) ou no máximo tol_ln·h abaixo dela; com
    momento negativo, só se o banzo superior está na face de cima (profundidade ≤ cobrimento + φ/2)."""
    y_inf = cobrimento + tr.phi_inferior / 2000.0
    prof_sup = sec.h - y_inf - (tr.altura - (tr.phi_superior + tr.phi_inferior) / 2000.0)
    if m_no_v >= 0.0:
        return prof_sup <= x_ln + tol_ln * sec.h + 1e-9
    return prof_sup <= cobrimento + tr.phi_superior / 2000.0 + 1e-3


def vrd_com_trelica(sec, tr: Trelica, d: float, fck: float) -> tuple[float, float]:
    """(VRd3, VRd2) em kN da nervura com as diagonais da treliça como armadura transversal (19.4.2 → 17.4.2.2, modelo
    I, flexão simples): Vc = Vc0 = 0,6·fctd·bw·d; Vsw = (Asw/s)·0,9·d·fywd·(sen α + cos α), fywd pela 19.4.2;
    VRd2 = 0,27·αv2·fcd·bw·d, αv2 = 1 − fck/250."""
    asw_s, alfa = asw_trelica(tr)
    a = math.radians(alfa)
    vc = 0.6 * fctd(min(fck, 60.0)) * 1000.0 * sec.bw * d
    vsw = asw_s * 0.9 * d * fywd_laje(sec.h) * 1000.0 * (math.sin(a) + math.cos(a))
    vrd2 = 0.27 * (1 - fck / 250.0) * fck / GAMA_C * 1000.0 * sec.bw * d
    return vc + vsw, vrd2


@dataclass(frozen=True)
class SecaoVigota:
    bw: float              # m, alma (largura da nervura em cima)
    bw_inferior: float     # m, largura da nervura embaixo (negativos)
    h: float
    hf: float              # capa
    bf: float              # largura colaborante
    intereixo: float
    area_por_metro: float  # m²/m, seção T com a mesa do intereixo
    minima_alma: bool = False   # D-2555: mínima do negativo com bw × h por nervura, sem a mesa (nervurada unidirecional)
    md_min_negativo: float = 0.0  # kN·m por nervura, D-2642: Md,mín com a mesa tracionada (nervurada bidirecional); 0: a Tabela 19.1


@dataclass
class Vigota:
    """Uma vigota (um alinhamento da grelha)."""
    coord: float           # m, coordenada transversal
    md: float              # kN·m por vigota
    combinacao: str
    v: float               # kN por vigota
    as_calc: float         # cm²
    as_min: float
    as_trelica: float
    adicional: tuple       # (n, φ mm) ou (0, 0)
    vrd1: float = 0.0
    avisos: list = field(default_factory=list)
    # TR.5b (D-1451): V > VRd1 com a treliça colaborando (VRd3 = Vc + Vsw das diagonais, limitado a VRd2); 0 = não
    vrd_trelica: float = 0.0
    vrd3: float = 0.0       # TR.5c (D-1452): as duas parcelas do vrd_trelica, kN
    vrd2: float = 0.0
    # TR.5c (D-1452): o V na face do apoio (kN por vigota); `v` é o VSd a d da face, o da 19.4.1 (VRd1). Com a treliça
    # colaborando, o V na face é o que se compara ao VRd3/VRd2, sem as reduções da 17.4.1.2.1 (conservador). None = v
    v_face: float | None = None
    # TR.5c (D-1452): o V a d/2 da face (17.4.1.2.1 a), o que se compara ao VRd3 da treliça; None = v_face
    v_meio_d: float | None = None
    linha_grelha: float = 0.0   # m, a linha da grelha de onde veio o esforço
    # S.5 (22/11/2026): trecho da vigota cortada por abertura, (início, fim) do vão livre ao longo dela (m) e os apoios
    # (cm) de cada ponta; None = de face a face das vigas, apoios de b/2 nelas
    trecho: tuple | None = None
    estribada: bool = False     # CT.10 (D-2546): junto do shaft, com estribos onde V > VRd1 (`estribos_do_shaft`)

    @property
    def as_necessaria(self) -> float:
        return max(self.as_calc, self.as_min)

    @property
    def as_adicional(self) -> float:
        n, phi = self.adicional
        return n * dm.area_barra(phi) if n else 0.0

    @property
    def as_trelica_ca50(self) -> float:
        """cm²: o banzo inferior (CA-60) em área equivalente de CA-50, pela razão das tensões de escoamento (D-1394)."""
        return self.as_trelica * FYK_BANZO / FYK_ADICIONAL

    @property
    def as_resistente(self) -> float:
        """cm² de CA-50 equivalentes: banzo da treliça + adicional (compara com As,nec, calculado com o CA-50)."""
        return self.as_trelica_ca50 + self.as_adicional

    @property
    def ok(self) -> bool:
        return self.as_resistente >= self.as_necessaria - 1e-9 and self.cortante_ok

    @property
    def cortante_ok(self) -> bool:
        """19.4.1: VSd a d da face ≤ VRd1; senão, com a treliça colaborando (D-1451), V a d/2 ≤ VRd3 e V na face ≤
        VRd2 (17.4.1.2.1)."""
        if self.v <= self.vrd1 + 1e-9 or self.estribada:
            return True
        if self.vrd_trelica <= 0.0:
            return False
        v_face = self.v if self.v_face is None else max(self.v_face, self.v)
        v_meio = v_face if self.v_meio_d is None else max(self.v_meio_d, self.v)
        return v_meio <= self.vrd3 + 1e-9 and v_face <= self.vrd2 + 1e-9


@dataclass
class TipoVigota:
    nome: str              # VT1A
    coords: list           # m
    lap_e: int             # cm
    liv: int
    lap_d: int
    trelica: str
    adicional: tuple       # (n, φ)
    inicios: list = field(default_factory=list)   # m, início do vão livre de cada vigota (vazio = face da viga)

    @property
    def quantidade(self) -> int:
        return len(self.coords)

    @property
    def ltot(self) -> int:
        return self.lap_e + self.liv + self.lap_d

    @property
    def prolongamento(self) -> int:
        """cm, DE = DD = dobra de 10φ da adicional, arredondada ao cm mais próximo (prancha 016 do escritório:
        φ5 → 5, φ6,3 → 6, φ8 → 8, φ10 → 10 cm)."""
        n, phi = self.adicional
        return int(math.floor(phi + 0.5)) if n else 0          # 10φ em cm = φ em mm

    @property
    def aco_adicional(self) -> str:
        return aco_adicional(self.adicional[1]) if self.adicional[0] else ""

    @property
    def adicional_unit(self) -> int:
        """cm: C = Ltot + 2·10φ, arredondado só no total (prancha 016: φ6,3 em Ltot 287 → 300, com DE = DD = 6)."""
        n, phi = self.adicional
        return int(math.floor(self.ltot + 2 * phi + 0.5)) if n else 0


@dataclass
class DimensionamentoTrelicada:
    painel: object
    direcao: str           # das vigotas
    secao: SecaoVigota
    trelica: Trelica
    vigotas: list = field(default_factory=list)
    tipos: list = field(default_factory=list)
    negativos: list = field(default_factory=list)      # dm.Camada (por metro)
    avisos: list = field(default_factory=list)
    montagem: object = None                            # PRE.8e: `vigota_montagem.MontagemVigotas`, no edifício pré-moldado

    @property
    def ok(self) -> bool:
        return all(v.ok for v in self.vigotas) and all(c.ok for c in self.negativos)


def escolher_adicional(as_falta: float, bitolas=ADICIONAIS_PADRAO, maximo: int = 2) -> tuple:
    """(n, φ): a menor área entre 1 e `maximo` barras que cobre a falta; na mesma área, menos barras (D-1394,
    08/12/2026: o TQS arma 2 φ8 = 1,01 cm² onde 1 φ12,5 = 1,23 cm² também passaria, e 2 φ5 em vez de 1 φ8; a regra
    antiga, 1 barra antes de 2, levava a 1 φ16 onde 2 φ10 bastam). Zero se não falta aço."""
    if as_falta <= 1e-9:
        return (0, 0.0)
    cand = [(n * dm.area_barra(b), n, b) for n in range(1, maximo + 1) for b in bitolas
            if n * dm.area_barra(b) >= as_falta - 1e-9]
    if not cand:
        raise ErroTrelicada(f"adicional de {as_falta:.2f} cm² não cabe em {maximo} barras de até "
                            f"φ{max(bitolas):g}: aumente a altura da laje")
    _, n, b = min(cand, key=lambda c: (round(c[0], 6), c[1]))
    return (n, b)


def secao_da_vigota(nervura, painel, direcao: str, continuas: int) -> SecaoVigota:
    from estructo.modelo.formas_nervura import secao_da_nervura
    s = secao_da_nervura(nervura.forma, "x", nervura.capa)
    l = painel.vao_x if direcao == "x" else painel.vao_y
    bw = min(s.bw_inferior, s.bw_superior)
    bf = largura_colaborante(bw, s.largura_mesa, distancia_a(l, continuas))
    return SecaoVigota(bw, s.bw_inferior, nervura.capa + nervura.forma.altura, nervura.capa, bf, s.largura_mesa,
                       s.area_por_metro)


def dimensionar_vigota(md: float, v: float, sec: SecaoVigota, tr: Trelica, fck: float, cobrimento: float,
                       bitolas=ADICIONAIS_PADRAO, coord: float = 0.0, combinacao: str = "", m_no_v: float = 0.0,
                       tolerancia_ln: float | None = None, v_face: float | None = None,
                       v_meio_d: float | None = None, fck_minimas: float | None = None) -> Vigota:
    """`m_no_v` (kN·m por vigota, positivo = tração embaixo): o momento onde está o V; `tolerancia_ln` (fração de h,
    None = a treliça não colabora): TR.5b, D-1451. `v` é o VSd a d da face do apoio (19.4.1) e `v_face` o V na face
    (TR.5c, D-1452; None = o próprio `v`); `v_meio_d` o V a d/2 da face (17.4.1.2.1 a; None = `v_face`). `fck_minimas` (D-3310): o fck da
    armadura mínima quando não é o da resistência."""
    d_linha = cobrimento + tr.phi_inferior / 2000.0
    d = sec.h - d_linha
    r = fx.dimensionar_md(sec.bw, sec.h, d_linha, fck, max(md, 0.0), 500.0, sec.bf, sec.hf)
    if r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ErroTrelicada(f"Md = {md:.2f} kN·m por vigota não cabe na seção T de h = {sec.h * 100:g} cm")
    as_calc = float(r.as_calc) if md > 1e-9 else 0.0
    as_min = float(r.as_min) if fck_minimas is None else max(float(r.as_min), float(
        fx.dimensionar_md(sec.bw, sec.h, d_linha, fck_minimas, max(md, 0.0), 500.0, sec.bf, sec.hf).as_min))
    vig = Vigota(coord, md, combinacao, abs(v), as_calc, as_min, tr.as_inferior, (0, 0.0))
    vig.v_face = None if v_face is None else abs(v_face)
    vig.v_meio_d = None if v_meio_d is None else abs(v_meio_d)
    vig.adicional = escolher_adicional(vig.as_necessaria - vig.as_trelica_ca50, bitolas)
    vig.vrd1 = vrd1(sec.bw, d, vig.as_trelica + vig.as_adicional, fck)
    if vig.v > vig.vrd1 + 1e-9 and tolerancia_ln is not None:
        x_ln = (float(r.x) / 100.0 if md > 1e-9 and math.isfinite(r.x) else 0.0)
        if trelica_colabora(sec, tr, cobrimento, m_no_v, x_ln, tolerancia_ln):
            vrd3, vrd2 = vrd_com_trelica(sec, tr, d, fck)
            vig.vrd_trelica, vig.vrd3, vig.vrd2 = min(vrd3, vrd2), vrd3, vrd2
    if not vig.cortante_ok:
        vig.avisos.append(f"cortante V = {vig.v:.2f} kN > VRd1 = {vig.vrd1:.2f} kN na nervura (19.4.1): aumente a "
                          "altura, a nervura ou use vigotas justapostas")
    return vig


def larguras_das_linhas(snap, laje_id: str, direcao: str, vigotas: dict) -> dict:
    """D-2545: {barra: divisor (m) do esforço por metro} das linhas da grelha em que correm as `vigotas` ({coordenada: largura
    que ela leva}, `larguras_das_vigotas`). O divisor é a largura da própria vigota, a mesma que depois multiplica: Md e V
    saem os da barra, também ao lado do shaft e na vigota da borda, onde a tributária muda por causa do maciço (o TQS dá a
    cada nervura o momento da barra dela). A linha de duas vigotas fica com a tributária, para não contar a barra duas vezes."""
    from collections import defaultdict
    from estructo.lajes import esforcos as es
    k = 1 if direcao == "x" else 0
    nos = {n.id: (n.x, n.y) for n in snap.nos}
    linhas = defaultdict(list)
    for b in snap.barras:
        if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje_id and (b.largura_tributaria or 0) > 0 \
                and es._direcao(b) == direcao:
            linhas[round((nos[b.no_i][k] + nos[b.no_j][k]) / 2, 3)].append(b.id)
    da_linha = defaultdict(list)
    for c, w in vigotas.items():
        if linhas:
            da_linha[min(linhas, key=lambda x: abs(x - c))].append(w)
    return {i: ws[0] for t, ws in da_linha.items() if len(ws) == 1 for i in linhas[t]}


def cortantes(proc, painel, direcao: str) -> dict:
    """Maior |V| por metro (kN/m) de ELU por alinhamento das barras da `direcao` da laje na grelha (V = −Vz,
    `vigas.leitura`), entre as faces das vigas de apoio (o trecho dentro da viga fica de fora: VSd na face)."""
    return {t: max(a[0] for a in apoios) for t, apoios in cortantes_e_momentos(proc, painel, direcao).items()}


def _faces_e_vigas_da_linha(snap, barras, k: int) -> tuple[list, list]:
    """TR.5c (D-1452): as faces dos apoios ao longo de uma linha de laje da grelha (coordenada k) e os trechos dentro
    das vigas. O trecho da face ao eixo da viga é a barra «malha_<dir>_plastificada» (D-377, `grelha`); a face é o nó
    dela que a liga ao resto da linha. Vale também para a linha que apoia numa viga de recorte no meio da laje (OBRA-10
    03-SUPERIOR L202: viga do dente em y = 28,77, longe da face geral do painel)."""
    nos = {n.id: n for n in snap.nos}

    def u(nid):
        n = nos[nid]
        return n.x if k == 0 else n.y

    toco = [b for b in barras if b.origem and b.origem[0].motivo.endswith("_plastificada")]
    resto = {n for b in barras if b not in toco for n in (b.no_i, b.no_j)}
    faces = sorted({u(n) for b in toco for n in (b.no_i, b.no_j) if n in resto})
    dentro = [tuple(sorted((u(b.no_i), u(b.no_j)))) for b in toco]
    return faces, dentro


def cortantes_e_momentos(proc, painel, direcao: str, d: float = 0.0, bases: dict | None = None) -> dict:
    """TR.5b (D-1451): {alinhamento: [(|V| por metro na face, m por metro na mesma estação e combinação, |V| por metro a
    `d` da face, |V| por metro a d/2 da face), …], um por apoio}; m = −My (positivo = tração embaixo, como em
    `esforcos`). O sinal de m diz se a treliça pode colaborar no cortante ali.
    TR.5c (D-1452): a verificação é de cada apoio (cada estação conta para a face mais próxima; as faces vêm de cada
    linha, `_faces_e_vigas_da_linha`, e do painel):
    - 19.4.1: o VSd do VRd1 é o da seção a d da face;
    - com a treliça como armadura transversal (19.4.2 → 17.4.1.2.1 a), a força cortante da carga distribuída pode ser
      tomada constante da face até d/2: o V a d/2. Se outra barra chega à linha entre a face e d/2 (carga concentrada
      perto do apoio, como o travamento a 3 cm da face na OBRA-10 L202), fica o V na face, sem a redução a/(2d) da
      17.4.1.2.1 b (conservador). O VRd2 continua com o V na face (as reduções não valem para a biela).
    Apoio sem estação a d (ou d/2) da face (vão curto): o V na face (conservador).
    `bases` (`larguras_das_linhas`): o divisor de cada barra, no lugar da largura tributária (D-2545)."""
    from collections import defaultdict
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and es._direcao(b) == direcao and (b.largura_tributaria or 0) > 0]
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    f0, f1 = painel.faces(direcao)
    k = 0 if direcao == "x" else 1
    por_linha = defaultdict(list)
    for b in barras:
        por_linha[es._alinhamento(snap, b, direcao, painel)].append(b)
    grau = defaultdict(int)
    for b in snap.barras:
        grau[b.no_i] += 1
        grau[b.no_j] += 1
    nos = {n.id: n for n in snap.nos}
    res: dict = {}
    for t, linha in por_linha.items():
        faces, dentro = _faces_e_vigas_da_linha(snap, linha, k)
        faces = sorted({*faces, f0, f1})    # as do painel também (linha que chega a pilar sem o toco plastificado)
        faces = [x for i, x in enumerate(faces) if i == 0 or x - faces[i - 1] > 1e-3]    # a mesma face, uma vez
        face = {f: (0.0, 0.0) for f in faces}
        a_d = {f: 0.0 for f in faces}
        a_d2 = {f: 0.0 for f in faces}
        grau_linha = defaultdict(int)
        for b in linha:
            grau_linha[b.no_i] += 1
            grau_linha[b.no_j] += 1
        ligacoes = [n for n in grau_linha if grau[n] > grau_linha[n]]

        def uu(n):
            return nos[n].x if k == 0 else nos[n].y

        perto = {f: [n for n in ligacoes if 1e-6 < abs(uu(n) - f) < d / 2
                     and not any(a - 1e-6 <= uu(n) <= c + 1e-6 for a, c in dentro)] for f in faces}
        ponta: dict = {}                    # (barra, nó) → |V| por metro (envoltória do ELU) na ponta
        for b in linha:
            larg = float((bases or {}).get(b.id, b.largura_tributaria))
            for e in cm.estacoes(snap, b.id):
                u = cm.ponto_da_estacao(snap, e)[k]
                if not f0 - 1e-6 <= u <= f1 + 1e-6:     # VSd na face do apoio
                    continue
                if any(a + 1e-6 < u < c - 1e-6 for a, c in dentro):      # dentro da viga
                    continue
                f = min(faces, key=lambda x: abs(u - x))
                longe = abs(u - f) >= d - 1e-6
                meio = abs(u - f) >= d / 2 - 1e-6
                ef = {caso: cm.esforcos_na_estacao(snap, proc.resultados[caso], e) for caso in casos}
                no = next((n for n in (b.no_i, b.no_j) if abs(uu(n) - u) < 1e-6), None)
                for c in elu:
                    v = abs(sum(fa * float(ef[caso][2]) for caso, fa in c.parcelas)) / larg      # por metro
                    if no is not None:
                        ponta[(b.id, no)] = max(ponta.get((b.id, no), 0.0), v)
                    if v > face[f][0]:
                        face[f] = (v, -sum(fa * float(ef[caso][4]) for caso, fa in c.parcelas) / larg)
                    if longe and v > a_d[f]:
                        a_d[f] = v
                    if meio and v > a_d2[f]:
                        a_d2[f] = v

        def v_meio_d(f) -> float:
            """17.4.1.2.1: a) a cortante da carga distribuída, constante da face até d/2: o maior V a d/2 ou mais da face;
            b) a carga concentrada entre a face e d/2 (outra barra que chega à linha e aumenta o V do lado do apoio)
            soma o salto dela reduzido por a/(2d), a medido do eixo do apoio (sem o eixo: o salto inteiro). Salto que
            diminui o V do lado do apoio (a barra alivia) não soma. Sem estação a d/2: o maior V do apoio."""
            if a_d2[f] <= 0.0:
                return face[f][0]
            eixo = next((c if abs(a - f) < 1e-3 else a for a, c in dentro if min(abs(a - f), abs(c - f)) < 1e-3),
                        None)
            soma = 0.0
            for n in perto[f]:
                lado = sorted((b for b in linha if n in (b.no_i, b.no_j)),
                              key=lambda b: abs(uu(b.no_j if b.no_i == n else b.no_i) - f))
                if len(lado) != 2:
                    return face[f][0]
                salto = ponta.get((lado[0].id, n), 0.0) - ponta.get((lado[1].id, n), 0.0)
                fator = 1.0 if eixo is None or d <= 0.0 else min(abs(uu(n) - eixo) / (2 * d), 1.0)
                soma += max(salto, 0.0) * fator
            return min(a_d2[f] + soma, face[f][0])

        apoios = [(face[f][0], face[f][1], a_d[f] if a_d[f] > 0.0 else face[f][0], v_meio_d(f))
                  for f in faces if face[f][0] > 0.0]
        if apoios:
            res[t] = apoios
    return res


JUNTO_DO_SHAFT = 1.5               # intereixos: a vigota que a borda do shaft pega e a primeira inteira ao lado (hipótese da D-2545)


def dimensionar(painel, mom, nervura, par: dm.ParametrosLaje, proc=None, trelicas=CATALOGO_PADRAO,
                bitolas_adicional=ADICIONAIS_PADRAO, continuas: int = 0, posicoes=None,
                trechos: dict | None = None, negativos_de_borda: bool = True,
                apoio: float = 0.0, cubetas=None, vizinhas=(), shafts=()) -> DimensionamentoTrelicada:
    """Vigotas e negativos da laje treliçada. `mom`: `esforcos.momentos` da laje; `proc`: a grelha resolvida (para o
    cortante; None: sem verificação de cortante, com aviso). `posicoes`: coordenadas transversais das vigotas pelos
    enchimentos da laje (`vigotas_dos_enchimentos`); sem elas, as linhas da grelha (S.5a1). Cada vigota toma o Md da
    linha da grelha mais próxima, pelo agrupamento %M1/%M2 do TQS (as do pico com Mmáx, as demais com M̄). `trechos`
    (S.5, `trechos_das_vigotas`): coordenada → trechos da vigota cortada por abertura; cada trecho é uma vigota, com o
    esforço da mesma linha da grelha. `negativos_de_borda=False` (TR.2, D-1392): a treliçada recortada faz os negativos
    por trecho de apoio (`lajes.recorte`). `cubetas` (TR.4, D-1435): os enchimentos da laje, para a largura de concreto
    embaixo de cada linha no negativo (`largura_comprimida`); sem eles, a nervura em todas as linhas. `vizinhas` (TR.5d,
    D-1455): vigotas de outro retângulo da recortada ao lado destas, só para a largura (`larguras_das_vigotas`). `shafts`
    (CT.9, D-2545): os contornos dos shafts; a vigota cortada por um ou a menos de `JUNTO_DO_SHAFT` intereixos dele leva pelo menos
    o M da barra dela, como no FAP do TQS, e não os 0,8 do agrupamento. Ao lado do furo em que os
    blocos terminam (D-2735) o FAP dá a média da parte da laje entre os furos (`momentos_entre_os_furos`)."""
    if nervura is None or nervura.forma.tipo != "unidirecional":
        raise ErroTrelicada("só a treliçada unidirecional nesta versão")
    direcao = "y" if round(nervura.angulo / 90.0) % 2 == 1 else "x"
    sec = secao_da_vigota(nervura, painel, direcao, continuas)
    tr = escolher_trelica(trelicas, nervura.forma.altura)
    res = DimensionamentoTrelicada(painel, direcao, sec, tr)
    d_vigota = sec.h - (par.cobrimento_da_vigota + tr.phi_inferior / 2000.0)
    if proc is None:
        res.avisos.append("cortante das nervuras não verificado (sem a grelha)")
    faixas = sorted(mom.faixas.get(direcao, []), key=lambda f: f.coord)
    g = mom.agrupamentos.get(direcao)
    # D-1394 (08/12/2026): as linhas das vigotas justapostas (faixa mais estreita que 3/4 do intereixo) ficam fora do
    # agrupamento e levam o próprio pico: o m por metro delas (faixa de 9 cm) fazia o Mmáx da laje e, pelo %M1, punha
    # 0,9 desse pico em todas as vigotas correntes (OBRA-3 L304: 18,4 kN·m em todas contra 15,7 no pico da grelha do TQS)
    justas = {id(f) for f in faixas if f.largura < 0.75 * sec.intereixo - 1e-9}
    # D-2631: as duas partes da vigota no furo também: a cortada, em balanço, puxaria para baixo a média das correntes
    pontas = pontas_nos_furos(cubetas or (), direcao, shafts)
    partidas = vigotas_partidas(posicoes or (), pontas)
    justas |= {id(f) for f in faixas for p in partidas.values() for e, _b in (p.cortada, p.sobra) if abs(f.coord - e) <= 1e-3}
    if justas and g is not None and g.faixas:
        g = fxs.agrupar([f for f in faixas if f.m > 0 and id(f) not in justas], g.pm1, g.pm2, g.regra_demais)
    zona = {id(f) for f in g.zona_max} if g is not None and g.faixas else None
    k = 1 if direcao == "x" else 0
    faces = [(min(p[k] for p in s), max(p[k] for p in s)) for s in shafts]
    nos_blocos = [f for f in faces if any(abs(f[0] - l[0]) <= 0.01 and abs(f[1] - l[1]) <= 0.01 for *_p, l in pontas)]
    das_partes = momentos_entre_os_furos(g, nos_blocos) if nos_blocos and zona is not None else {}

    def m_da_faixa(f) -> float:
        if das_partes and id(f) not in justas:                      # D-2735; fora do agrupamento: sem momento positivo
            return das_partes.get(id(f), 0.0)
        # agrupamento do TQS (%M1/%M2, D-444): a zona do máximo com Mmáx, as demais com M̄ (critério das faixas)
        if zona is None or id(f) in justas:
            return max(f.m, 0.0)
        return g.md_zona_max if id(f) in zona else g.md_demais

    alcance = JUNTO_DO_SHAFT * sec.intereixo

    def junto_do_shaft(c: float) -> bool:
        return any(t0 - alcance < c < t1 + alcance for t0, t1 in faces if (t0, t1) not in nos_blocos)

    coords = list(posicoes) if posicoes else [f.coord for f in faixas]
    linha = {c: min(faixas, key=lambda x: abs(x.coord - c)) for c in coords}    # a linha da grelha mais próxima (D-447)
    larguras = larguras_das_vigotas(coords, sec.intereixo, vizinhas)
    vs = cortantes_e_momentos(proc, painel, direcao, d_vigota, larguras_das_linhas(
        proc.snapshot, painel.laje_id, direcao, larguras)) if proc is not None else {}
    das_sobras = momentos_das_sobras(faixas, coords, partidas)
    for c in sorted(coords):
        f = linha[c]
        # D-1391 (08/12/2026): a vigota leva o esforço da faixa que é dela: o intereixo, ou menos nas justapostas
        # (vizinhas mais perto que o intereixo, ≈ 9 cm). Com m·intereixo nas justapostas o esforço saía 5,6 vezes maior
        # e dava V > VRd1 e negativo «não cabe na nervura» falsos (OBRA-10 L203, OBRA-3 L101/L103/L110)
        w = larguras[c]
        md = max(m_da_faixa(f), f.m if junto_do_shaft(c) else 0.0) * w + das_sobras.get(c, 0.0)
        # TR.5c (D-1452): cada apoio com o VSd a d da face (19.4.1) e o V na face; fica o apoio que governa
        apoios = vs.get(round(f.coord, 4)) or [(0.0, 0.0, 0.0, 0.0)]
        for trecho in (trechos or {}).get(round(c, 4), [None]):
            vig = max((dimensionar_vigota(md, v_d * w, sec, tr, par.fck, par.cobrimento_da_vigota, bitolas_adicional, c,
                                          f.combinacao, m_v * w, getattr(par, "trelicada_tolerancia_ln", None),
                                          v_m * w, v_d2 * w, par.fck_minimas) for v_m, m_v, v_d, v_d2 in apoios),
                      key=lambda x: (not x.cortante_ok, x.v / max(x.vrd1, 1e-9)))
            vig.linha_grelha = f.coord
            vig.trecho = trecho
            res.vigotas.append(vig)
            res.avisos += [t for t in (f"vigota em {c:.2f} m: {a}" for a in vig.avisos) if t not in res.avisos]
    if not res.vigotas:
        raise ErroTrelicada(f"{painel.nome}: nenhuma vigota na grelha")
    res.tipos = tipos(painel, direcao, res.vigotas, tr, apoio)
    if par.negativo_de_borda and negativos_de_borda:
        for lado in painel.lados_da_direcao(direcao):
            if painel.apoios[lado].vizinha_id:
                continue
            m_face, faixas_face = negativo_na_face(mom, lado, cubetas, direcao)
            res.negativos.append(negativo(painel, lado, direcao, m_face, sec, par, borda=True, faixas=faixas_face))
    for c in res.negativos:
        res.avisos += [f"{c.papel} {c.lado}: {a}" for a in c.avisos]
    return res


def momentos_entre_os_furos(g, faces) -> dict:
    """D-2735: {id(faixa): m por metro} do agrupamento `g` da laje com furos em que os blocos terminam, de bordas `faces` ([(t0, t1)] na transversal das vigotas),
    como o FAP do TQS e a D-2465 da maciça: as bordas dos furos dividem a laje ao longo das vigotas e cada parte tem a média e o pico só
    dela. Sem isso, a vigota cortada, quase sem momento, baixava a média das inteiras, e levava ela mesma o momento da laje."""
    partes: dict = {}
    n, antes = 0, None
    for f in g.faixas:
        # antes, dentro ou depois de cada furo: as partes não se juntam quando a vigota cortada, sem momento, não está em `g`
        chave = tuple((f.coord > t0 - 1e-6) + (f.coord > t1 + 1e-6) for t0, t1 in faces)
        n += chave != antes
        partes.setdefault(n, []).append(f)
        antes = chave
    if not faces:
        return {}
    saida = {}
    for fs in partes.values():
        p = fxs.agrupar(fs, g.pm1, g.pm2, g.regra_demais)
        pico = {id(f) for f in p.zona_max} if not p.unica else ()
        saida.update({id(f): p.md_zona_max if id(f) in pico else p.m_barra_media for f in fs})
    return saida


def balancos_no_furo(mom, painel, direcao: str, pontas, minimo: float = 0.50) -> dict:
    """D-2735: {lado: [(faixa da face do apoio, m do balanço)]} das vigotas cortadas por um furo em que os blocos terminam (`pontas`, de
    `pontas_nos_furos`) e que ficam em balanço da viga do `lado` até ele: sem tração embaixo (até 5 % do negativo) em toda a linha. Só com
    mais de `minimo` de balanço."""
    embaixo = {round(f.coord, 4): f.m for f in mom.faixas.get(direcao, [])}
    l0, l1 = painel.lados_da_direcao(direcao)
    f0, f1 = painel.faces(direcao)
    saida: dict = {}
    for borda, sentido, _meio, _t0, _t1, _vao, (t0, t1) in pontas:
        lado, vao = (l0, borda - f0) if sentido > 0 else (l1, f1 - borda)
        for f in mom.faixas_face.get(lado, []) if vao > minimo else ():
            if t0 - 1e-6 <= f.coord <= t1 + 1e-6 and f.m > 0 and embaixo.get(round(f.coord, 4), 0.0) <= 0.05 * f.m \
                    and all(f is not q for q, _v in saida.get(lado, ())):
                saida.setdefault(lado, []).append((f, vao))
    return saida


def balancos_no_recorte(contorno, painel, direcao: str, pontas, minimo: float = 0.50) -> list[str]:
    """D-2735: avisos das vigotas em balanço que nascem numa viga do recorte (`contorno` da laje recortada; None: retangular), e não na face
    da caixa dela: ali o ferro de cima até o furo ainda não é detalhado."""
    if not contorno:
        return []
    k = 0 if direcao == "x" else 1
    e0, e1 = painel.eixos(direcao)
    avisos = []
    for borda, sentido, _meio, t0, t1, *_r in pontas:
        t = (t0 + t1) / 2
        cruza = [a[k] + (t - a[1 - k]) * (b[k] - a[k]) / (b[1 - k] - a[1 - k])
                 for a, b in zip(contorno, [*contorno[1:], contorno[0]]) if (a[1 - k] - t) * (b[1 - k] - t) < 0]
        apoio = max((c for c in cruza if c < borda), default=e0) if sentido > 0 else min((c for c in cruza if c > borda), default=e1)
        if abs(apoio - (e0 if sentido > 0 else e1)) > 0.05 and abs(borda - apoio) > minimo:
            texto = (f"vigota cortada pelo furo em balanço da viga do recorte ({direcao} = {apoio:.2f} m) até ele: conferir e detalhar à mão "
                     f"o ferro de cima ({abs(borda - apoio):.2f} m)")
            if texto not in avisos:
                avisos.append(texto)
    return avisos


def larguras_das_vigotas(coords, intereixo: float, vizinhas=()) -> dict:
    """D-1391: {c: largura (m) que a vigota em c leva}: metade da distância a cada vizinha (sem vizinha de um lado, metade
    do intereixo), no máximo o intereixo. Nas vigotas correntes dá o intereixo (como antes); nas justapostas, a largura
    da barra da grelha delas (OBRA-3 L103: 0,0875 e 0,288 m).
    TR.5d (D-1455): `vizinhas` são vigotas que não entram na saída mas contam como vizinhas (as do retângulo ao lado na
    treliçada recortada). Sem elas, a vigota da borda de um retângulo levava meio intereixo do lado do outro retângulo,
    onde a vizinha está bem mais perto (OBRA-9 Superior L210, justaposta em −0,078: 0,303 m em vez de 0,117 m, com V e
    Md 2,6 vezes maiores que os da barra da grelha)."""
    cs = sorted(set(coords))
    todas = sorted(set(cs) | {float(v) for v in vizinhas})
    saida = {}
    for c in cs:
        i = todas.index(c)
        esq = c - todas[i - 1] if i > 0 else intereixo
        dir_ = todas[i + 1] - c if i + 1 < len(todas) else intereixo
        saida[c] = min(intereixo, (esq + dir_) / 2)
    return saida


def negativo_na_face(mom, lado: str, cubetas=None, direcao: str | None = None) -> tuple[float, list]:
    """D-1390: (m por metro na face do apoio do `lado`, [(m, b)] por linha da grelha) do negativo da treliçada; sem os
    valores da face (momentos antigos), o pico da região do eixo, por metro, com o intereixo. Com os enchimentos
    (`cubetas`) e a `direcao` das vigotas (TR.4, D-1435): [(m, b, bw)], bw = largura de concreto embaixo da faixa da
    linha (`largura_comprimida`). As linhas da tira maciça ao lado do shaft que chega ao apoio (`mom.tiras`, CT.9) entram
    juntas (`_juntar_na_tira`)."""
    faixas = getattr(mom, "faixas_face", {}).get(lado)
    if faixas is None:
        return mom.negativo.get(lado, 0.0), None
    if getattr(mom, "tiras", None):
        juntas = _juntar_na_tira(faixas, mom.tiras)
        if len(juntas) < len(faixas):
            return max(f.m for f in juntas), [
                (f.m, f.largura, largura_comprimida(cubetas or (), direcao, f.coord, f.largura)) for f in juntas if f.m > 0]
    if cubetas and direcao in ("x", "y"):
        linhas = [(f.m, f.largura, largura_comprimida(cubetas, direcao, f.coord, f.largura)) for f in faixas if f.m > 0]
    else:
        linhas = [(f.m, f.largura) for f in faixas if f.m > 0]
    return mom.negativo_face.get(lado, 0.0), linhas


def _juntar_na_tira(faixas, tiras) -> list:
    """CT.9 (D-2545): no apoio, as linhas de cada tira maciça e a da vigota encostada nela do lado do shaft (a de menor largura
    tributária) são um maciço só: o momento delas somado, na largura somada. Sozinha, a vigota espremida entre a tira e o
    shaft fica com 7 cm de tributária, e o m por metro dela (40 kN·m/m) armava a viga inteira."""
    import dataclasses
    restam, saida = sorted(faixas, key=lambda f: f.coord), []
    for t0, t1 in sorted(set(tiras)):
        grupo = [f for f in restam if t0 < f.coord < t1]
        if not grupo:
            continue
        ao_lado = [f for f in restam if f not in grupo and t0 - 0.06 <= f.coord <= t1 + 0.06]
        if ao_lado:
            grupo.append(min(ao_lado, key=lambda f: f.largura))
        largura = sum(f.largura for f in grupo)
        soma = sum(max(f.m * f.largura, f.m_barra_max, 0.0) for f in grupo)
        restam = [f for f in restam if f not in grupo]
        saida.append(dataclasses.replace(max(grupo, key=lambda f: f.m), m=soma / largura, largura=largura, m_barra_max=soma, coord=sum(
            f.coord * f.largura for f in grupo) / largura))
    return sorted([*restam, *saida], key=lambda f: f.coord)


def largura_comprimida(cubetas, direcao: str, coord: float, largura: float) -> float:
    """TR.4 (D-1435, 10/12/2026): largura de concreto embaixo da faixa da linha da grelha que corre na `direcao` das
    vigotas, na coordenada transversal `coord`, com a `largura` tributária: a faixa [coord − b/2, coord + b/2] menos o
    que os enchimentos ocupam dela na transversal (união das larguras dos blocos que a cortam, em qualquer ponto ao
    longo da vigota: CONSERVADOR, o bloco mais perto da face governa). Na vigota corrente sobra a nervura
    (intereixo − bloco = 9 cm); na faixa maciça junto da viga paralela às vigotas (da face à primeira fileira) e nas
    justapostas sobra a faixa inteira, que é concreto maciço na altura toda. Antes toda linha conferia com a nervura de
    9 cm e o pico de canto da faixa maciça recusava a laje (OBRA-11 L111, OBRA-9 L203)."""
    k = 1 if direcao == "x" else 0                 # coordenada transversal das vigotas
    a, b = coord - largura / 2, coord + largura / 2
    trechos = []
    for c in cubetas:
        t = [q[k] for q in c.contorno]
        t0, t1 = max(min(t), a), min(max(t), b)
        if t1 > t0 + 1e-9:
            trechos.append((t0, t1))
    ocupado, fim = 0.0, a
    for t0, t1 in sorted(trechos):                 # união dos intervalos (fileiras sobrepostas contam uma vez)
        t0 = max(t0, fim)
        if t1 > t0:
            ocupado += t1 - t0
            fim = t1
    return max(largura - ocupado, 0.0)


def barras_do_macico(vao: float, largura: float) -> int:
    """Em quantas barras o TQS V26 divide um vão maciço de largura `vao` (m), com vigotas de `largura` (13 cm): as que cabem com
    mais de 11,5 cm cada (largura − 1,5 cm), e nenhuma com mais de 21,6 cm. Mede: 1 até 21,2 cm, 2 de 22 a 34,5, 3 de 35 a 46 e
    4 de 48 a 55 (tiras de shaft, D-2545; vãos entre blocos do EST-OP-LAJES-JUSS, D-2632) e 12 na faixa de 147 cm da OBRA-12
    (D-3135; o inteiro(vão / largura + 1/3) de antes, igual até 57 cm, dava 11)."""
    if largura <= 0:
        return 1
    k = largura / LARGURA_VIGOTA_TQS
    return max(1, math.ceil(vao / (MENOR_BARRA_MACICO * k) - 1e-6) - 1, math.ceil(vao / (MAIOR_BARRA_MACICO * k) - 1e-6))


LARGURA_VIGOTA_TQS, MENOR_BARRA_MACICO, MAIOR_BARRA_MACICO = 0.13, 0.115, 0.2166      # m (D-3135)


def vaos_entre_fileiras(cubetas, direcao: str) -> list:
    """[(início, fim)] na transversal dos vãos maciços entre duas fileiras vizinhas de enchimentos."""
    k = 1 if direcao == "x" else 0
    fileiras = _fileiras(cubetas, k)
    return [(b0, a1) for (_a0, b0), (a1, _b1) in zip(fileiras, fileiras[1:])]


def _fileiras(cubetas, k: int) -> list:
    """[(início, fim)] das fileiras de enchimentos na coordenada `k`, as sobrepostas juntas."""
    faixas = []
    for c in cubetas:
        t = [q[k] for q in c.contorno]
        faixas.append((min(t), max(t)))
    fileiras: list = []
    for a, b in sorted(faixas):
        if fileiras and a < fileiras[-1][1] - 1e-3:          # a mesma fileira (ou sobreposta)
            fileiras[-1] = (min(fileiras[-1][0], a), max(fileiras[-1][1], b))
        else:
            fileiras.append((a, b))
    return fileiras


def vigotas_dos_enchimentos(cubetas, direcao: str, faces: tuple, base: float, largura: float | None = None) -> list:
    """Coordenadas transversais das vigotas entre as fileiras de enchimentos (D-447): uma no meio de cada intervalo
    entre duas fileiras vizinhas (n lado a lado onde o intervalo é de n bases: vigotas justapostas) e uma encostada por fora em cada fileira das pontas, quando o centro dela cai entre as
    faces das vigas laterais. `faces`: (início, fim) do vão livre na transversal; `base`: largura da vigota (m).
    `largura` (D-1395, critério `lajes_trelicada_largura_vigota`): a largura da base da vigota de fábrica que conta as
    justapostas (`barras_do_macico`, D-2632); o TQS conta com 13 cm (vão de 35 cm entre blocos → 3 justapostas a
    11,67 cm, OBRA-3 e OBRA-10; com a base de 9 cm do intereixo − bloco saíam 4). None: a `base`."""
    fileiras = _fileiras(cubetas, 1 if direcao == "x" else 0)
    if not fileiras:
        return []
    # entre duas fileiras: uma vigota por base que cabe no intervalo (vigotas justapostas sob alvenaria, P.14e: o grupo de
    # 2 ou 3 ocupa quantidade · base e os blocos encostam nele; pedido de 22/11/2026), lado a lado e centradas
    saida = []
    for (_a0, b0), (a1, _b1) in zip(fileiras, fileiras[1:]):
        vao = a1 - b0
        conta = largura if largura and largura > 0 else base
        if vao > 0.25 * base:
            n = barras_do_macico(vao, conta)
            saida += [b0 + (i + 0.5) * vao / n for i in range(n)]
    f0, f1 = faces
    primeira, ultima = fileiras[0][0] - base / 2, fileiras[-1][1] + base / 2
    if primeira >= f0 - 1e-6:
        saida.append(primeira)
    if ultima <= f1 + 1e-6:
        saida.append(ultima)
    return sorted(round(c, 4) for c in saida)


def macicos_dos_enchimentos(cubetas, direcao: str, vigotas: Sequence[float] = (), largura: float = 0.13,
                            pilares: Sequence = (), cortes_dos_blocos: bool = False) -> list:
    """VI.3d (D-1413, hipótese pelo .GRE do TQS V26, OBRA-10 Cobertura L305 junto dos P305–P307 que nascem nela): o
    bloco que falta no meio de uma coluna de blocos (os blocos das duas colunas vizinhas cobrem o buraco) é região
    maciça, e o TQS a discretiza como as justapostas: n = `barras_do_macico` barras retangulares
    ao longo da vigota (vão / n × h, seção 25 do FOR0007M.GRE: 3 × 13,33 cm no vão de 40 cm), e na transversal uma
    barra no meio de cada faixa do buraco (largura = a faixa), com as faces do pilar que cai no buraco dividindo as
    faixas (no TQS, 22,115 e 22,2268 de cada lado da face 22,144 do P305) e uma faixa de 4/3 · `largura` em cada ponta
    (quando a da ponta passa de 1,5 vez isso). As longitudinais vão da primeira à última
    transversal; as transversais, da vigota antes à vigota depois do buraco e do pilar.

    Devolve [{"longitudinais": [t...], "b": vão / n, "limite": (s0, s1), "transversais": [(c, b, (t0, t1))],
    "buraco": (s0, s1, t0, t1)}]: s ao longo da vigota, t na transversal. `pilares`: contornos dos pilares da planta.

    `cortes_dos_blocos` (D-2949, resolve a D-1413; FOR0007M.GRE da OBRA-10 limpa, TQS V26): o que divide o buraco em
    faixas são as pontas dos blocos das outras colunas que caem nele, não as faces do pilar nem as faixas de 4/3 · `largura`.
    L305, buraco de 21,3093 a 22,3093: pontas de blocos recortados em 21,4832, 22,0856 e 22,1443 → faixas de 0,1739,
    0,6024, 0,0587 e 0,1650, exatas. L302, buraco de 32,0511 a 33,0511: nenhuma ponta dentro → uma faixa só de 1,00, que é
    travamento, sem longitudinais. As transversais terminam na vigota do meio do vão (`_vigota_do_meio`)."""
    k = 0 if direcao == "x" else 1                 # coordenada ao longo da vigota
    kt = 1 - k
    colunas: list = []                             # [t0, t1, [(s0, s1), ...]]
    for c in cubetas:
        s = [q[k] for q in c.contorno]
        t = [q[kt] for q in c.contorno]
        t0, t1, s0, s1 = min(t), max(t), min(s), max(s)
        for col in colunas:
            if t0 < col[1] - 1e-3 and t1 > col[0] + 1e-3:
                col[0], col[1] = min(col[0], t0), max(col[1], t1)
                col[2].append((s0, s1))
                break
        else:
            colunas.append([t0, t1, [(s0, s1)]])
    colunas.sort(key=lambda col: col[0])

    def coberto(blocos, a, b):
        tot, fim = 0.0, a
        for s0, s1 in sorted(blocos):
            lo, hi = max(s0, fim), min(s1, b)
            if hi > lo:
                tot += hi - lo
                fim = hi
        return tot

    saida = []
    for i, (t0, t1, blocos) in enumerate(colunas):
        if i == 0 or i == len(colunas) - 1:
            continue
        w = t1 - t0
        ordem = sorted(blocos)
        fim = ordem[0][1]
        for s0, s1 in ordem[1:]:
            a, b = fim, s0
            fim = max(fim, s1)
            if b - a < max(w, 0.05) - 1e-9:        # faixa estreita: é nervura de travamento (D-1280), não buraco
                continue
            if any(coberto(colunas[j][2], a, b) < 0.5 * (b - a) for j in (i - 1, i + 1)):
                continue                           # a faixa atravessa as colunas: travamento (D-1280)
            n = barras_do_macico(w, largura)
            cortes, lo_t, hi_t = {a, b}, t0, t1
            if cortes_dos_blocos:                  # D-2949
                pontas = sorted(v for col in colunas for q in col[2] for v in q if a + 1e-3 < v < b - 1e-3)
                pontas = [v for v, u in zip(pontas, [-math.inf, *pontas]) if v - u > 1e-3]
                if not pontas:
                    continue
                cortes |= set(pontas)
            for poli in pilares if not cortes_dos_blocos else ():
                ps = [q[k] for q in poli]
                pt = [q[kt] for q in poli]
                if min(pt) < t1 - 1e-6 and max(pt) > t0 + 1e-6 and min(ps) < b - 1e-6 and max(ps) > a + 1e-6:
                    cortes |= {v for v in (min(ps), max(ps)) if a + 1e-6 < v < b - 1e-6}
                    lo_t, hi_t = min(lo_t, min(pt)), max(hi_t, max(pt))
            cortes = sorted(cortes)
            # faixa da ponta do buraco: no TQS a primeira transversal fica a 2/3 de `largura` da ponta (21,3963 com o
            # buraco a 21,309: faixa de 17,39 cm, seção 33); a faixa longa da ponta se divide ali
            d = 4.0 / 3.0 * largura
            if not cortes_dos_blocos and cortes[1] - cortes[0] > 1.5 * d:
                cortes.insert(1, cortes[0] + d)
            if not cortes_dos_blocos and cortes[-1] - cortes[-2] > 1.5 * d:
                cortes.insert(-1, cortes[-1] - d)
            antes = [v for v in vigotas if v <= lo_t + 1e-6]
            depois = [v for v in vigotas if v >= hi_t - 1e-6]
            lim_t = (max(antes) if antes else lo_t, min(depois) if depois else hi_t)
            if cortes_dos_blocos:
                lim_t = _ate_o_meio(lim_t, vigotas, colunas, i, i)
            transv = [(round((p + q) / 2, 9), q - p, lim_t) for p, q in zip(cortes, cortes[1:])]
            saida.append({"longitudinais": [round(t0 + (j + 0.5) * w / n, 9) for j in range(n)], "b": w / n,
                          "limite": (transv[0][0], transv[-1][0]), "transversais": transv, "buraco": (a, b, t0, t1)})
    return saida


def tiras_dos_shafts(cubetas, direcao: str, furos, largura: float = 0.13, junto: float = 0.25,
                     tol: float = 0.01, nos_blocos=()) -> list:
    """CT.9 (D-2545): as tiras maciças ao longo das vigotas em volta dos shafts (`furos`, contornos), como o .GRE do TQS V26 do
    EST-OP-TRE-SHAFT. Na coluna de blocos que o shaft corta de lado, ou que ele encosta a menos de `junto`, o vão entre os blocos
    inteiros antes e depois do shaft se divide, na transversal, nas bordas do shaft e dos blocos recortados. Cada pedaço é
    uma tira que corre o vão todo e só para onde há shaft ou bloco recortado: a que passa ao lado do shaft é contínua. A coluna
    inteira dentro do shaft não tem tira (as vigotas e o travamento bastam ali). Sem bloco inteiro de um lado, vai à viga.

    A tira larga se divide em barras: 1 até 20,5 cm, 2 de 23,5 a 34,5 e 3 em 40 (as justapostas de 35 cm da OBRA-3 dão 3):
    `barras_do_macico`, que reproduz as seis medidas. D-2735: junto do furo em que os blocos terminam (`nos_blocos`: os
    (s0, s1, t0, t1) dele, de `pontas_nos_furos`), a tira é uma barra só (medidas de 8,5, 28,5 e 31 cm) e sai com "no_bloco".

    Devolve [{"eixo": t, "b": largura da barra, "vao": (s0, s1), "tira": (t0, t1), "ao_lado": passa ao lado do shaft}], com
    ±inf no `vao` que vai até a viga."""
    k = 0 if direcao == "x" else 1
    caixas = [(min(q[k] for q in f), max(q[k] for q in f), min(q[1 - k] for q in f), max(q[1 - k] for q in f))
              for f in furos if len(f) >= 3]
    colunas: list = []                             # [t0, t1, [(s0, s1, t0, t1), ...]]
    for c in cubetas if caixas else ():
        s, t = [q[k] for q in c.contorno], [q[1 - k] for q in c.contorno]
        bloco = (min(s), max(s), min(t), max(t))
        col = next((q for q in colunas if bloco[2] < q[1] - 1e-3 and bloco[3] > q[0] + 1e-3), None)
        if col is None:
            colunas.append(col := [bloco[2], bloco[3], []])
        col[0], col[1] = min(col[0], bloco[2]), max(col[1], bloco[3])
        col[2].append(bloco)
    saida, feitos = [], set()
    for i, (t0, t1, blocos) in enumerate(colunas):
        inteiros = [q for q in blocos if q[3] - q[2] > t1 - t0 - 2 * tol]
        for f0, f1, ft0, ft1 in caixas:
            if (ft0 <= t0 + tol and ft1 >= t1 - tol) or ft0 > t1 + junto or ft1 < t0 - junto \
                    or any(q[0] < f1 - tol and q[1] > f0 + tol for q in inteiros):
                continue
            s0 = max((q[1] for q in inteiros if q[1] <= f0 + tol), default=-math.inf)
            s1 = min((q[0] for q in inteiros if q[0] >= f1 - tol), default=math.inf)
            if (i, s0, s1) in feitos:
                continue                           # o outro shaft do mesmo vão já entrou
            feitos.add((i, s0, s1))
            barreiras = [q for q in (*caixas, *(q for q in blocos if q not in inteiros))
                         if q[0] < s1 - tol and q[1] > s0 + tol and q[2] < t1 - tol and q[3] > t0 + tol]
            cortes = [t0]
            for v in sorted(v for q in barreiras for v in q[2:] if t0 + tol < v < t1 - tol):
                if v - cortes[-1] > tol:
                    cortes.append(v)
            cortes.append(t1)
            no_bloco = any(all(abs(u - v) <= tol for u, v in zip(q, (f0, f1, ft0, ft1))) for q in nos_blocos)
            for a, z in zip(cortes, cortes[1:]):
                n = 1 if no_bloco else barras_do_macico(z - a, largura)
                livres, ini = [], s0
                for q in sorted(q for q in barreiras if q[2] < (a + z) / 2 < q[3]):
                    if q[0] - ini > tol:
                        livres.append((ini, q[0]))
                    ini = max(ini, q[1])
                if s1 - ini > tol:
                    livres.append((ini, s1))
                saida += [{"eixo": round(a + (j + 0.5) * (z - a) / n, 9), "b": (z - a) / n, "vao": v, "tira": (a, z),
                           "ao_lado": any(v[0] < f[0] + tol and v[1] > f[1] - tol for f in caixas), "no_bloco": no_bloco}
                          for v in livres for j in range(n)]
    return saida


def na_tira(buraco, tiras) -> bool:
    """CT.9: o `buraco` (s0, s1, t0, t1) da D-1413 é o vão de alguma das `tiras_dos_shafts`."""
    a, b, t0, t1 = buraco
    return any(x["tira"][0] < t1 - 1e-6 and x["tira"][1] > t0 + 1e-6 and x["vao"][0] < b - 1e-6 and x["vao"][1] > a + 1e-6
               for x in tiras)


def limites_das_tiras(tiras, transversais, borda: tuple, junto: float = 0.05, minimo: float = 0.30,
                      blocos: tuple = (-math.inf, math.inf)) -> list:
    """CT.9: o trecho de cada tira de `tiras_dos_shafts` na grelha, da primeira à última das `transversais` ([(c, (t0, t1) ou
    None)]) que a cruzam no vão dela (ou até a viga; `borda`: o começo e o fim da laje ao longo dela). A tira cruzada por menos de duas, sem viga na ponta, fica sem barra;
    a que não passa ao lado do shaft, também com menos de `minimo` (hipótese: o TQS as tem de 58 cm e não as faz de 14 e 23).
    D-2735: junto do furo em que os blocos terminam, só fica a tira que chega à viga, até o meio entre o bloco e a ponta da distribuição
    dos `blocos`. A que fica entre dois blocos não toca em barra nenhuma (o TQS acusa «barra hipostática» na de 50 cm e a amarra com uma
    diagonal; as de 30 ele não faz)."""
    saida = []
    for x in tiras:
        s0, s1 = x["vao"]
        if x.get("no_bloco"):
            if math.isinf(s0) != math.isinf(s1):
                a, z = (s0, (s1 + blocos[0]) / 2) if math.isinf(s0) else ((s0 + blocos[1]) / 2, s1)
                if min(z, borda[1]) - max(a, borda[0]) > minimo:
                    saida.append({**x, "limite": (a, z)})
            continue
        cs = [c for c, lim in transversais if s0 - junto <= c <= s1 + junto
              and (lim is None or lim[0] - 1e-6 <= x["eixo"] <= lim[1] + 1e-6)]
        a = s0 if math.isinf(s0) else min(cs, default=None)
        z = s1 if math.isinf(s1) else max(cs, default=None)
        if cs and z is not None and \
                min(z, borda[1]) - max(a, borda[0]) > (1e-6 if x["ao_lado"] else minimo):
            saida.append({**x, "limite": (a, z)})
    return saida


def trecho_da_laje(contorno, k: int, transversal: float, vao: tuple) -> tuple:
    """CT.9: onde a laje do `contorno` começa e acaba, na coordenada `k`, na linha `transversal`: o pedaço que tem o `vao` da tira
    (na recortada, não é a caixa da laje inteira)."""
    corta = []
    for p, q in zip(contorno, [*contorno[1:], contorno[0]]):
        a, b = p[1 - k], q[1 - k]
        if min(a, b) <= transversal < max(a, b):
            corta.append(p[k] + (q[k] - p[k]) * (transversal - a) / (b - a))
    corta.sort()
    pares = list(zip(corta[::2], corta[1::2]))
    dentro = [(a, b) for a, b in pares if vao[0] < b - 1e-6 and vao[1] > a + 1e-6]
    finito = next((s for s in vao if not math.isinf(s)), None)
    if finito is not None:
        dentro = [(a, b) for a, b in dentro if a - 0.05 <= finito <= b + 0.05] or dentro
    return dentro[0] if dentro else (min(p[k] for p in contorno), max(p[k] for p in contorno))


def nervuras_do_shaft_na_malha(nervuras_aberturas, calhas, direcao: str, vigotas: Sequence[float] = (), alcance: float = 0.12,
                               minimo: float = 0.005) -> list:
    """CT.10 (D-2546): as nervuras transversais dos shafts como o .GRE do TQS as põe: de eixo a eixo das vigotas que as recebem (a
    ponta na face do bloco não se liga à vigota, e a nervura ficava solta na grelha) e, onde a nervura da calha (`calhas`: [(eixo,
    largura, limite)]) pega parte da faixa dela, só com o que sobra (L3: 10 → 9,5 cm; L2: 10 → 3,5 cm), ao lado da nervura da
    calha, que segue inteira. Fica o pedaço maior; com menos de `minimo` (m) ela sai, porque a da calha está no lugar."""
    k = 0 if direcao == "x" else 1
    saida = []
    for r in nervuras_aberturas:
        s0, s1 = min(q[k] for q in r), max(q[k] for q in r)
        t0, t1 = min(q[1 - k] for q in r), max(q[1 - k] for q in r)
        t0 = max((v for v in vigotas if t0 - alcance <= v <= t0 + 1e-6), default=t0)
        t1 = min((v for v in vigotas if t1 - 1e-6 <= v <= t1 + alcance), default=t1)
        for c, b, lim in calhas:
            a, z = c - b / 2, c + b / 2
            if z <= s0 + 1e-6 or a >= s1 - 1e-6 or (lim is not None and (lim[0] > t0 + 1e-6 or lim[1] < t1 - 1e-6)):
                continue
            s0, s1 = max([(s0, min(a, s1)), (max(z, s0), s1)], key=lambda q: q[1] - q[0])
        if s1 - s0 >= minimo:
            saida.append([(s, t) if k == 0 else (t, s) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))])
    return saida


def faixas_na_nervura_do_shaft(nervuras_aberturas, travamentos, furos, direcao: str, tol: float = 1e-3) -> tuple[list, list]:
    """CT.10 (D-2546): o maciço encostado na nervura transversal do shaft é uma barra só com ela, como no .GRE do TQS (L4: 10 cm da
    nervura e 9,5 de maciço ao lado, b = 19,5 cm). A faixa de `travamentos` que passa da face do shaft se divide nela: fica
    com a nervura o pedaço do lado dela (49 → 37,5 cm) e o outro (11,5 cm) segue como faixa. Devolve (nervuras, travamentos)."""
    k = 0 if direcao == "x" else 1
    faces = {round(f(q[k] for q in v), 6) for v in furos if len(v) >= 3 for f in (min, max)}
    restam, saida = list(travamentos), []
    for r in nervuras_aberturas:
        s0, s1 = min(q[k] for q in r), max(q[k] for q in r)
        t0, t1 = min(q[1 - k] for q in r), max(q[1 - k] for q in r)
        for faixa in list(restam):
            c, b, lim = faixa
            a, z = c - b / 2, c + b / 2
            if lim is None or not (a <= s0 + tol and z >= s1 - tol and lim[0] <= t0 + tol and lim[1] >= t1 - tol) or b <= s1 - s0 + tol:
                continue
            restam.remove(faixa)
            antes = max((f for f in faces if a + tol < f <= s0 + tol), default=a)
            depois = min((f for f in faces if s1 - tol <= f < z - tol), default=z)
            restam += [(round((p + q) / 2, 9), q - p, lim) for p, q in ((a, antes), (depois, z)) if q - p > 5 * tol]
            s0, s1 = antes, depois
        saida.append([(s, t) if k == 0 else (t, s) for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))])
    return saida, restam


def nervuras_da_calha(travamentos, macicos, nervuras_aberturas, direcao: str, largura: float,
                      vigotas: Sequence[float] = (), tol: float = 0.005) -> tuple[list, list]:
    """CT.6 (D-2544): as nervuras transversais dos blocos com calha (`largura` = 2 · calha) seguem inteiras quando um
    buraco da distribuição (o entorno do shaft, D-1413) cai na linha delas em alguma fileira: fora dele os blocos estão
    lá e a nervura existe. Dentro do maciço ela continua, no lugar da transversal dele que ocuparia a mesma faixa (as
    duas lado a lado, a menos de 10 cm, trocariam momento em binário pelas vigotas e dariam nelas cortantes que não
    existem: 23 kN no edifício de teste); só para onde corre dentro da nervura transversal do shaft (`nervuras_aberturas`), nas vigotas dos dois lados dela.

    Devolve (travamentos, transversais do maciço), no formato de `travamentos_dos_enchimentos`; `travamentos` traz só as
    nervuras da calha. Muda o «limite» dos `macicos`, que vai da primeira à última transversal."""
    k = 0 if direcao == "x" else 1
    caixas = [(min(q[k] for q in r), max(q[k] for q in r), min(q[1 - k] for q in r), max(q[1 - k] for q in r))
              for r in nervuras_aberturas]
    nervuras = []
    for c, b, lim in travamentos:
        if abs(b - largura) > tol:
            continue
        trechos = [(-math.inf, math.inf) if lim is None else lim]
        for s0, s1, t0, t1 in caixas:
            if s0 >= c + b / 2 - DESALINHO or s1 <= c - b / 2 + DESALINHO:
                continue
            antes = max((v for v in vigotas if v <= t0 + 1e-6), default=t0)
            depois = min((v for v in vigotas if v >= t1 - 1e-6), default=t1)
            trechos = [q for a, f in trechos for q in ((a, min(f, antes)), (max(a, depois), f)) if q[1] - q[0] > 1e-6]
        nervuras += [(c, b, None if t == (-math.inf, math.inf) else t) for t in trechos]
    transversais = []
    for m in macicos:
        linhas = []
        for c, b, lim in m["transversais"]:
            na_faixa = [cn for cn, bn, ln in nervuras if abs(cn - c) < (b + bn) / 2 - DESALINHO
                        and (ln is None or (ln[0] <= lim[0] + 1e-6 and ln[1] >= lim[1] - 1e-6))]
            linhas += na_faixa or [c]
            if not na_faixa:
                transversais.append((c, b, lim))
        m["limite"] = (min(linhas), max(linhas))
    return nervuras, transversais


def pontas_nos_furos(cubetas, direcao: str, furos, tol: float = 0.01) -> list:
    """D-2553 (VI.11e3f): os blocos cortados na borda de um furo. Devolve [(s_borda, sentido, s_meio, t0, t1, vao, largura)]:
    s_borda = borda do furo onde o bloco termina, sentido = +1 se o furo vem depois dele (s crescente) e −1 se vem antes,
    s_meio = meio do bloco ao longo da vigota, (t0, t1) = largura da fileira, vao = (s0, s1) e largura = (t0, t1) do furo."""
    k = 0 if direcao == "x" else 1                 # coordenada ao longo da vigota
    caixas = [(min(q[k] for q in f), max(q[k] for q in f), min(q[1 - k] for q in f), max(q[1 - k] for q in f))
              for f in furos if len(f) >= 3]
    saida = []
    for c in cubetas if caixas else ():
        s, t = [q[k] for q in c.contorno], [q[1 - k] for q in c.contorno]
        s0, s1, t0, t1 = min(s), max(s), min(t), max(t)
        for f0, f1, ft0, ft1 in caixas:
            if ft0 >= t1 - 1e-6 or ft1 <= t0 + 1e-6:
                continue                           # o furo não alcança a fileira deste bloco
            if abs(s1 - f0) <= tol:
                saida.append((f0, 1, (s0 + s1) / 2, t0, t1, (f0, f1), (ft0, ft1)))
            if abs(s0 - f1) <= tol:
                saida.append((f1, -1, (s0 + s1) / 2, t0, t1, (f0, f1), (ft0, ft1)))
    return saida


def recuar_ate_o_bloco(c: float, trechos, pontas, tol: float = 0.01, borda: bool = False) -> list:
    """D-2553: a ponta da vigota `c` que chega à borda do furo recua até o meio do último bloco, quando os blocos dos
    dois lados dela terminam nessa borda com o mesmo meio (o caso medido no .GRE do TQS); senão fica na borda. D-2559: também
    quando a borda lateral do furo cai dentro da vigota, e só os blocos do lado dele são cortados. D-2735: a faixa de `borda`
    junto da viga em que o furo encosta também recua, com blocos de um lado só."""
    def recuo(s, sentido):
        do_lado = [p for p in pontas if p[1] == sentido and abs(p[0] - s) <= tol]
        antes = max((p for p in do_lado if p[4] <= c + 1e-6), key=lambda p: p[4], default=None)
        depois = min((p for p in do_lado if p[3] >= c - 1e-6), key=lambda p: p[3], default=None)
        if (antes is None) != (depois is None):               # D-2559: a borda lateral do furo dentro da vigota
            p = antes or depois
            meia = c - p[4] if depois is None else p[3] - c
            alem = p[6][1] - c if depois is None else c - p[6][0]
            return p[2] if 0 < alem < meia - 1e-6 or (borda and alem >= meia - tol) else s
        if antes is None or depois is None or abs(antes[2] - depois[2]) > tol \
                or depois[3] - antes[4] > max(antes[4] - antes[3], depois[4] - depois[3]):
            return s
        return antes[2]

    novos = [(recuo(a, -1), recuo(b, 1)) for a, b in trechos]
    return [(a, b) for a, b in novos if b - a > 1e-6]


@dataclass(frozen=True)
class VigotaPartida:
    """D-2631: a vigota com a borda lateral do furo dentro dela, na grelha, como o TQS: duas barras retangulares."""
    eixo: float                        # m, o eixo da vigota inteira
    cortada: tuple[float, float]       # (eixo, largura) da parte que o furo corta, que para no meio do último bloco
    sobra: tuple[float, float]         # (eixo, largura) da parte que passa ao lado do furo, de apoio a apoio
    furos: tuple[tuple[float, float], ...]     # (início, fim) de cada furo ao longo da vigota


def vigotas_partidas(posicoes, pontas) -> dict[float, VigotaPartida]:
    """D-2631: {eixo: `VigotaPartida`} das vigotas (o vão entre os blocos, simétrico no eixo) em que a borda lateral de um furo
    (`pontas`, `pontas_nos_furos`) passa do eixo e não chega à outra face, o caso da D-2559. Furos do mesmo lado e na mesma
    borda contam juntos; dois furos que deixam sobras diferentes na mesma vigota não foram medidos: ela segue como na D-2559."""
    posicoes, saida = list(posicoes), {}
    cortes: dict = {}
    for _s, _sentido, _meio, t0, t1, vao, (f0, f1) in pontas:
        for lado, face, borda in ((1, t0, f0), (-1, t1, f1)):       # a vigota antes (+1: o furo vem depois dela) e a depois do bloco
            c = max((x for x in posicoes if x <= face + 1e-6), default=None) if lado > 0 else \
                min((x for x in posicoes if x >= face - 1e-6), default=None)
            if c is None:
                continue
            meia, alem = lado * (face - c), lado * (c - borda)
            if 1e-6 < alem < meia - 1e-6:
                cortes.setdefault(c, {}).setdefault((lado, round(borda, 4), round(meia, 4)), set()).add(vao)
    for c, casos in cortes.items():
        if len(casos) != 1:
            continue
        ((lado, borda, meia), vaos), = casos.items()
        corta, resta = c + lado * meia, c - lado * meia
        saida[c] = VigotaPartida(c, (round((corta + borda) / 2, 6), round(abs(corta - borda), 6)),
                                 (round((resta + borda) / 2, 6), round(abs(borda - resta), 6)), tuple(sorted(vaos)))
    return saida


def partir_vigota(partida: VigotaPartida, trechos, pontas, tol: float = 0.01) -> tuple[list, list]:
    """D-2631: (trechos da parte cortada, trechos da sobra) a partir dos `trechos` da vigota, que param nas bordas do furo. A
    sobra junta os dois lados dos furos que a deixam passar; em outro furo, que corta a vigota inteira, ela também para."""
    inteiros: list = []
    for a, b in sorted(trechos):
        if inteiros and any(abs(inteiros[-1][1] - f0) <= tol and abs(a - f1) <= tol for f0, f1 in partida.furos):
            inteiros[-1] = (inteiros[-1][0], b)
        else:
            inteiros.append((a, b))
    return recuar_ate_o_bloco(partida.eixo, trechos, pontas, tol), recuar_ate_o_bloco(partida.eixo, inteiros, pontas, tol)


def momentos_das_sobras(faixas, coords, partidas: dict, tol: float = 1e-3) -> dict[float, float]:
    """D-2631: {vigota: Md (kN·m) a somar} do momento positivo que a grelha dá à sobra da vigota partida. O TQS arma a própria
    sobra (0,15 cm² em 1,5 cm); aqui não há treliça nela, e a vigota inteira do lado da sobra leva o momento."""
    saida: dict = {}
    for c, p in partidas.items():
        f = next((f for f in faixas if abs(f.coord - p.sobra[0]) <= tol), None)
        if f is None or f.m <= 0.0:
            continue                               # sem o critério (`grelha_trelicada_sobra_no_furo`) a grelha não tem a sobra
        lado = p.sobra[0] - p.cortada[0]
        vizinha = min((x for x in coords if (x - c) * lado > 1e-6), key=lambda x: abs(x - c), default=c)
        saida[vizinha] = saida.get(vizinha, 0.0) + f.m * (f.base or f.largura)
    return saida


def travamentos_nas_partidas(travamentos, partidas: dict, tol: float = 1e-3) -> list:
    """D-2631: a barra transversal que acaba no eixo de uma vigota partida vai até a barra que existe ali: a que vem do lado do
    furo até a sobra (cruza a parte cortada); a do outro lado, até a parte cortada ou, no vão do furo, até a sobra."""
    def ponta(c, t, outra):
        p = next((q for e, q in partidas.items() if abs(e - t) <= tol), None)
        if p is None:
            return t
        do_lado_do_furo = (outra - t) * (p.cortada[0] - p.eixo) > 0.0
        no_furo = any(f0 - 1e-6 < c < f1 + 1e-6 for f0, f1 in p.furos)
        return p.sobra[0] if do_lado_do_furo or no_furo else p.cortada[0]
    return [(c, b, lim if lim is None else (ponta(c, lim[0], lim[1]), ponta(c, lim[1], lim[0]))) for c, b, lim in travamentos]


def travamentos_fora_dos_furos(travamentos, pontas, tol: float = 0.01, blocos: tuple = (-math.inf, math.inf)) -> list:
    """D-2553: sem a barra transversal da faixa sem bloco que é só o vão do furo (os blocos dos dois lados terminam nas
    bordas dele, em todas as fileiras que a barra atravessa); ficam a faixa de viga a viga, a que passa do vão do furo e a
    que alcança uma fileira não cortada por ele. D-2735: `blocos`, o começo e o fim da distribuição na transversal: da última fileira
    até a viga não há outra, e a barra que segue até ela não alcança nada."""
    def no_vao(c, b, lim):
        if lim is None:
            return False
        lados: dict = {}
        for _s, sentido, _meio, t0, t1, vao, _l in pontas:
            if t0 < lim[1] - 1e-6 and t1 > lim[0] + 1e-6 and c - b / 2 >= vao[0] - tol and c + b / 2 <= vao[1] + tol:
                lados.setdefault(vao, {}).setdefault((round(t0, 3), round(t1, 3)), set()).add(sentido)
        for fileiras in lados.values():
            cortadas = sorted(f for f, s in fileiras.items() if len(s) == 2)
            if not cortadas:
                continue
            # o que sobra entre as fileiras cortadas e as pontas da barra é só a largura das vigotas
            cortes = [max(lim[0], blocos[0]), *(v for f in cortadas for v in f), min(lim[1], blocos[1])]
            if max(cortes[i + 1] - cortes[i] for i in range(0, len(cortes), 2)) < min(f[1] - f[0] for f in cortadas) / 2:
                return True
        return False

    return [t for t in travamentos if not no_vao(*t)]


def numero_da_laje(nome: str) -> str:
    m = re.search(r"\d+", nome)
    return m.group(0) if m else nome


def _letra(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _cm_acima_do_meio(m: float) -> int:
    """cm inteiros, meio centímetro para cima (D-1393: OBRA-3 L305, vão livre 425,5 cm → 426 como no TQS; o round do
    Python ia ao par e o float 4,255 m ficava em 425,4999)."""
    return int(math.floor(m * 100 + 0.5 + 1e-6))


def apoio_na_viga(b: float, apoio: float = 0.0, pela_largura: bool = True) -> int:
    """cm de apoio da vigota numa viga de largura `b` (m). D-1393 (08/12/2026): o TQS apoia a vigota um comprimento
    fixo em cada viga (critério `lajes_trelicada_apoio_vigota`, padrão 10 cm: OBRA-3 Cobertura, tabela de vigotas da
    entrega com LapE = LapD = 10 em vigas de 14 e de 19 cm, e TREFER.LST = vão livre + 20 em todas as lajes), nunca
    além da face de fora da viga. `apoio` = 0: metade da largura (a regra antiga, D-447 item 2).
    D-1398 (09/12/2026): viga mais larga que o dobro do apoio: metade da largura arredondada para cima de 5 em 5 cm
    (OBRA-10, desenho 027 do TQS: 15 cm na V208 de 30 cm e na V212 de 19 cm a 45°, que a vigota cruza em 27 cm; 10 cm
    nas de 14 e 19 cm retas). `pela_largura` = False (apoio em pilar, TR.2b): só o fixo."""
    if apoio <= 0:
        return int(round(b / 2 * 100))
    a = int(round(apoio * 100))
    meia = b / 2 * 100
    if pela_largura and meia > a + 1e-6:
        a = int(math.ceil(meia / 5 - 1e-6) * 5)
    return min(a, int(round(b * 100)))


def tipos(painel, direcao: str, vigotas: list, tr: Trelica, apoio: float = 0.0) -> list:
    """Tipos de vigota: mesma armação e mesmos apoio + vão livre + apoio (a vigota cortada por abertura, S.5, é tipo
    próprio). Coordenadas e inícios na ordem da coordenada e depois do início."""
    la, lb = painel.lados_da_direcao(direcao)
    f0, f1 = painel.faces(direcao)
    lap_e = apoio_na_viga(painel.apoios[la].b, apoio)
    lap_d = apoio_na_viga(painel.apoios[lb].b, apoio)
    liv = _cm_acima_do_meio(f1 - f0)
    grupos: dict = {}
    for v in vigotas:
        if v.trecho is None:
            chave, inicio = (lap_e, liv, lap_d), f0
        else:
            u0, u1, e, d = v.trecho
            chave, inicio = (e, _cm_acima_do_meio(u1 - u0), d), u0
        grupos.setdefault((v.adicional, chave), []).append((v.coord, inicio))
    num = numero_da_laje(painel.nome)
    # o tipo A é o mais numeroso (como no TQS: VT1A é a vigota corrente), depois pela armação e pelo comprimento
    ordem = sorted(grupos.items(), key=lambda kv: (-len(kv[1]), kv[0][0], -kv[0][1][1]))
    saida = []
    for i, ((adic, (e, livre, d)), cs) in enumerate(ordem):
        cs = sorted(cs)
        saida.append(TipoVigota(f"VT{num}{_letra(i)}", [c for c, _ in cs], e, livre, d, tr.nome, adic,
                                [u for _, u in cs]))
    return saida


def trechos_das_vigotas(painel, direcao: str, coords, aberturas, nervuras,
                        apoio: float = 0.0) -> tuple[dict, list]:
    """S.5 (22/11/2026): trechos das vigotas cortadas por abertura (shaft). Para cada coordenada transversal c, as
    aberturas cuja largura transversal contém c cortam a vigota ao longo dela; cada pedaço entre a face da viga e a
    abertura (ou entre duas aberturas) é uma vigota. Na ponta junto da abertura a vigota apoia na nervura transversal
    da face dela (P.14f): o vão livre vai até a face da nervura do lado da vigota e o apoio é metade da largura dela,
    como nas vigas (D-447 item 2; hipótese, D-447 item 5). Sem a nervura (opção desligada): a vigota acaba na face da
    abertura sem apoio, com aviso. Devolve ({c arredondada: [(início, fim, apoio_e, apoio_d)]}, avisos); só as
    coordenadas cortadas entram."""
    f0, f1 = painel.faces(direcao)
    la, lb = painel.lados_da_direcao(direcao)
    lap_viga = (apoio_na_viga(painel.apoios[la].b, apoio), apoio_na_viga(painel.apoios[lb].b, apoio))
    k_ao, k_tr = (0, 1) if direcao == "x" else (1, 0)          # coordenada ao longo e transversal
    tol = 1e-6

    def faixa(poli, k):
        return min(q[k] for q in poli), max(q[k] for q in poli)

    saida, avisos = {}, []
    for c in coords:
        cortes = sorted(faixa(a, k_ao) for a in aberturas
                        if faixa(a, k_tr)[0] + tol < c < faixa(a, k_tr)[1] - tol
                        and faixa(a, k_ao)[1] > f0 + tol and faixa(a, k_ao)[0] < f1 - tol)
        if not cortes:
            continue
        pontas = [(f0, None)]
        for a0, a1 in cortes:
            pontas += [(a0, "fim"), (a1, "inicio")]
        pontas.append((f1, None))
        trechos = []
        for (u0, t0), (u1, t1) in zip(pontas[::2], pontas[1::2]):
            u0, u1 = max(u0, f0), min(u1, f1)
            if u1 - u0 < 0.05:
                continue
            e, d = lap_viga[0] if t0 is None else 0, lap_viga[1] if t1 is None else 0
            for lado, face in (("inicio", u0), ("fim", u1)):
                if (lado == "inicio" and t0 is None) or (lado == "fim" and t1 is None):
                    continue
                nerv = next((n for n in nervuras if faixa(n, k_tr)[0] - tol <= c <= faixa(n, k_tr)[1] + tol
                             and abs((faixa(n, k_ao)[1] if lado == "fim" else faixa(n, k_ao)[0]) - face) < 1e-3), None)
                if nerv is None:
                    avisos.append(f"vigota em {c:.2f} m: sem nervura transversal na face da abertura (apoio nulo)")
                    continue
                b = faixa(nerv, k_ao)[1] - faixa(nerv, k_ao)[0]
                if lado == "fim":
                    u1, d = u1 - b, int(round(b / 2 * 100))
                else:
                    u0, e = u0 + b, int(round(b / 2 * 100))
            trechos.append((round(u0, 4), round(u1, 4), e, d))
        saida[round(c, 4)] = trechos
    return saida, avisos


def as_do_md_min_negativo(sec: SecaoVigota, d: float, par: dm.ParametrosLaje) -> float:
    """cm² por nervura: o aço do Md,mín do negativo (17.3.5.2.1), a compressão embaixo na `bw_inferior`, e pelo menos 0,15 %·bw·h dela
    (Tabela 17.3)."""
    r = fx.dimensionar_md(sec.bw_inferior, sec.h, sec.h - d, par.fck, -sec.md_min_negativo, par.fyk)
    if r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ErroTrelicada(f"negativo: Md,mín = {sec.md_min_negativo:.2f} kN·m por nervura não cabe na nervura")
    return max(float(r.as_calc), rho_min_tabela(par.fck) * sec.bw_inferior * sec.h * 1e4)


def negativo(painel, lado: str, direcao: str, m: float, sec: SecaoVigota, par: dm.ParametrosLaje,
             borda: bool = True, papel: str = dm.NEGATIVA_BORDA, faixas=None, minimas: Sequence[SecaoVigota] = (),
             materiais: tuple | None = None) -> dm.Camada:
    """Negativo na capa sobre a viga do `lado`, por metro (D-448). `faixas` (D-1390/D-1391): [(m, b)] por linha da
    grelha na face do apoio; cada nervura confere com o momento da barra dela, Md = m·b (b ≤ intereixo), e a capa leva
    o maior As/b das linhas. Sem `faixas`, uma nervura com m·intereixo. `minimas` (D-2642): as seções das nervuradas bidirecionais que chegam ao
    apoio, cada uma com o Md,mín dela por metro (sem elas, a `sec`); vale a maior mínima, nunca menos que a da Tabela 19.1.
    `materiais`: (fck, fyk) do cálculo do momento, os da flexão do TQS (D-2430, D-2643); sem eles, os nominais."""
    h, c = sec.h, par.cobrimento
    rho = rho_min_tabela(par.fck_das_minimas)
    ac = sec.area_por_metro * 1e4                    # cm² por metro
    fator = 0.67 if borda else 1.0
    regra = ("Tabela 19.1: borda sem continuidade, ρs ≥ 0,67·ρmín (Ac da seção T por metro)" if borda
             else "Tabela 19.1: armadura negativa, ρs ≥ ρmín (Ac da seção T por metro)")
    if sec.minima_alma:
        ac, fator = sec.bw * h / sec.intereixo * 1e4, 1.0
        regra = "D-2555: ρs ≥ ρmín·bw·h por nervura, sem a mesa (como o TQS)"
    minimas = [s for s in (minimas or (sec,)) if s.md_min_negativo]
    phi_max = h * 1000 / 8
    s_max = min(2 * h, 0.20)
    phi = min(par.bitolas)
    linhas = []
    for linha in (faixas or [(m, sec.intereixo)]):
        mi, bi = float(linha[0]), float(linha[1])
        if bi <= 0:
            continue
        b_nerv = min(bi, sec.intereixo)
        # TR.4 (D-1435): a largura comprimida embaixo é a de concreto da faixa da linha (maciça junto da viga e
        # justapostas: a faixa inteira, até o intereixo); nunca menos que a nervura
        bw = sec.bw_inferior if len(linha) < 3 else min(max(float(linha[2]), sec.bw_inferior), b_nerv)
        linhas.append((mi, b_nerv, bw))
    for _ in range(2):
        d = par.altura_util(h, phi, direcao) if minimas and par.camadas_tqs else h - c - phi / 2000
        as_calc = 0.0
        for mi, bi, bw in linhas:
            md_v = mi * bi
            if md_v <= 1e-9:
                continue
            fck, fyk = materiais or (par.fck, par.fyk)
            r = fx.dimensionar_md(bw, h, h - d, fck, -md_v, fyk)
            if r.armadura_dupla or not math.isfinite(r.as_calc):
                raise ErroTrelicada(f"negativo {lado}: Md = {md_v:.2f} kN·m por nervura não cabe na nervura "
                                    f"(compressão embaixo, bw = {bw * 100:g} cm)")
            as_calc = max(as_calc, float(r.as_calc) / bi)
        as_min = fator * rho * ac
        regra_min = regra
        for s in minimas:
            do_md_min = as_do_md_min_negativo(s, s.h - (h - d), par) / s.intereixo
            if do_md_min > as_min:
                as_min = do_md_min
                regra_min = f"D-2642: As do Md,mín = {s.md_min_negativo:.2f} kN·m por nervura, com a mesa tracionada (como o TQS)"
        cam = dm.Camada(papel, direcao, dm.SUPERIOR, lado, m, d, as_calc, as_min, regra_min, s_max=s_max)
        cam.bitola, cam.espacamento, cam.avisos = dm.escolher(cam.as_necessaria, s_max, phi_max, par, dm.SUPERIOR)
        if cam.bitola == phi:
            break
        phi = cam.bitola
    return cam


def _fora_da_borda(contorno, k: int, s0: float, s1: float, lim, vigotas, tol: float = 0.005) -> list:
    """TR.5 (D-1450): os limites (na transversal) da faixa sem bloco s0–s1 depois de tirar os trechos em que um lado do
    `contorno` da laje paralelo a ela passa por dentro dela (ali a faixa é a sobra até a viga desse lado, não nervura de
    travamento). `lim` None = de viga a viga. Fica só o trecho que liga duas vigotas, ou uma vigota e a viga da ponta
    da faixa inteira: o toco que sobra entre a viga do degrau e a primeira vigota não trava nada. Sem lado por dentro,
    [lim] como veio."""
    pts = [tuple(map(float, q)) for q in contorno]
    lo0, hi0 = lim if lim is not None else (-math.inf, math.inf)
    cortes = sorted((min(a[1 - k], b[1 - k]), max(a[1 - k], b[1 - k])) for a, b in zip(pts, pts[1:] + pts[:1])
                    if abs(a[k] - b[k]) <= 1e-3 and s0 + tol < a[k] < s1 - tol)
    cortes = [(a, z) for a, z in cortes if min(z, hi0) - max(a, lo0) > tol]
    if not cortes:
        return [lim]
    pedacos, ini = [], lo0
    for a, z in cortes:
        if a > ini:
            pedacos.append((ini, a))
        ini = max(ini, z)
    if hi0 > ini:
        pedacos.append((ini, hi0))
    from shapely.geometry import Polygon, box
    laje = Polygon(pts)
    saida = []
    for a, z in pedacos:
        pontas = sum(1 for v in vigotas if a - 1e-6 <= v <= z + 1e-6) + (a == -math.inf) + (z == math.inf)
        fa, fz = max(a, -1e6), min(z, 1e6)
        faixa = box(s0, fa, s1, fz) if k == 0 else box(fa, s0, fz, s1)
        if pontas >= 2 and z - a > tol and laje.intersection(faixa).area > tol * (s1 - s0):   # e dentro da laje
            saida.append((a, z))
    return saida


def _vigota_do_meio(vigotas: Sequence[float], a: float, b: float, encosta: float) -> float:
    """D-2949: a vigota do vão entre duas colunas de blocos (`a` a `b`) em que a transversal termina: a do meio do vão, mesmo
    quando há vigotas justapostas nele (FOR0007M.GRE da OBRA-10 limpa: de 23,152, 29,782 e 36,412, a do meio de três, até a
    vigota do outro lado, no travamento de 1,00 da L302 e nas transversais dos buracos da L305). `encosta`: a vigota
    encostada nos blocos da transversal, que vale no empate e quando não há outra no vão."""
    dentro = [v for v in vigotas if a - 1e-6 <= v <= b + 1e-6]
    return min(dentro, key=lambda v: (round(abs(v - (a + b) / 2), 3), abs(v - encosta)), default=encosta)


def _ate_o_meio(lim: tuple, vigotas: Sequence[float], colunas, i: int, j: int) -> tuple:
    """D-2949: o limite `lim` da transversal das `colunas` i a j, levado da vigota encostada à do meio do vão vizinho
    (`_vigota_do_meio`). A ponta que não está numa vigota (face de bloco, viga, degrau do contorno) fica onde está."""
    lo, hi = colunas[i][0], colunas[j][1]
    a, b = lim
    if i > 0 and a == max((v for v in vigotas if v <= lo + 1e-6), default=None):
        a = _vigota_do_meio(vigotas, colunas[i - 1][1], lo, a)
    if j < len(colunas) - 1 and b == min((v for v in vigotas if v >= hi - 1e-6), default=None):
        b = _vigota_do_meio(vigotas, hi, colunas[j + 1][0], b)
    return a, b


def travamentos_dos_enchimentos(cubetas, direcao: str, vigotas: Sequence[float] = (), folga_min: float = 0.05,
                                contorno=None, degraus: bool = False, pontas: bool = False,
                                ate_a_viga: bool = False, ate_o_meio: bool = False) -> list:
    """VI.10b9 (achado C12, D-1280): nervuras de travamento da treliçada pelo desenho dos blocos, como o .GRE do TQS
    (as 53 treliçadas das três obras reais, V22): cada faixa sem bloco ao longo da vigota vira uma barra transversal na
    linha do meio dela, com a largura da faixa. `direcao`: a das vigotas («x» ou «y»). Por coluna de blocos (fileira
    entre duas vigotas), as faixas descobertas entre o início e o fim dos blocos da laje toda (a sobra até a face da viga
    é a transversal de borda, S.5d5) com pelo menos `folga_min`; colunas vizinhas com a mesma faixa se juntam.

    Devolve [(c, b, limite)]: c = coordenada da linha ao longo da vigota (meio da faixa), b = largura, limite = None
    quando a faixa atravessa todas as colunas (linha de viga a viga) ou (t0, t1) na transversal, de vigota a vigota
    (as `vigotas` vizinhas das colunas da ponta; sem vigota, a face do bloco).

    TR.5 (D-1450): com o `contorno` da laje, onde um lado do contorno paralelo à faixa passa por dentro dela a faixa não
    é nervura de travamento, é a sobra até a viga desse lado (`_fora_da_borda`): na treliçada recortada (degrau do
    contorno), o bloco de canto da fileira do degrau, juntado à coluna do retângulo vizinho, deixava uma «faixa» sobre
    a viga do canto reentrante. Na OBRA-3 L309 essa barra (x = 2,075, de y = −2,524 a −2,36) apoiava a vigota de
    y = −2,36 no nó do canto das vigas e dava V = 18,8 kN na ponta dela (ELU), contra 8 kN das vizinhas; o .GRE do TQS
    da R02 não tem barra ali e a vigota tem 0,574 tf característico (CTNM), como as vizinhas.

    `ate_o_meio` (D-2949): entre vigotas justapostas, a transversal termina na do meio (`_vigota_do_meio`)."""
    k = 0 if direcao == "x" else 1                 # coordenada ao longo da vigota
    kt = 1 - k
    colunas: list = []                             # [(t0, t1, [(s0, s1), ...])]
    for c in cubetas:
        s = [q[k] for q in c.contorno]
        t = [q[kt] for q in c.contorno]
        t0, t1, s0, s1 = min(t), max(t), min(s), max(s)
        for col in colunas:
            if t0 < col[1] - 1e-3 and t1 > col[0] + 1e-3:
                col[0], col[1] = min(col[0], t0), max(col[1], t1)
                col[2].append((s0, s1))
                break
        else:
            colunas.append([t0, t1, [(s0, s1)]])
    if not colunas:
        return []
    colunas.sort(key=lambda col: col[0])
    _alinhar_pontas(colunas)
    a0 = min(s0 for col in colunas for s0, _ in col[2])
    a1 = max(s1 for col in colunas for _, s1 in col[2])
    faixas = []                                    # por coluna: lista de (s0, s1) descobertos
    for _t0, _t1, blocos in colunas:
        livres, fim = [], a0
        for s0, s1 in sorted(blocos):
            if s0 - fim >= folga_min - DESALINHO:
                livres.append((fim, s0))
            fim = max(fim, s1)
        if a1 - fim >= folga_min - DESALINHO:
            livres.append((fim, a1))
        faixas.append(livres)
    if degraus:
        return _travamentos_em_degraus(colunas, faixas, a0, a1, vigotas, contorno, k, pontas, ate_a_viga, ate_o_meio)
    saida, usados = [], set()
    for i, livres in enumerate(faixas):
        for f in livres:
            if (i, f) in usados:
                continue
            grupo, s0, s1 = [i], f[0], f[1]
            usados.add((i, f))
            j = i + 1
            while j < len(faixas):                 # a mesma faixa (sobreposição de pelo menos metade) na coluna vizinha
                par = next((g for g in faixas[j] if (j, g) not in usados and
                            min(s1, g[1]) - max(s0, g[0]) >= 0.5 * min(s1 - s0, g[1] - g[0]) - 1e-9), None)
                if par is None:
                    break
                s0, s1 = max(s0, par[0]), min(s1, par[1])
                usados.add((j, par))
                grupo.append(j)
                j += 1
            if s1 - s0 < folga_min - DESALINHO:
                continue
            c, b = round((s0 + s1) / 2, 9), s1 - s0
            if grupo[0] == 0 and grupo[-1] == len(colunas) - 1:
                lim = None
            else:
                lo, hi = colunas[grupo[0]][0], colunas[grupo[-1]][1]
                antes = [v for v in vigotas if v <= lo + 1e-6]
                depois = [v for v in vigotas if v >= hi - 1e-6]
                lim = (max(antes) if antes else lo, min(depois) if depois else hi)
            for lm in (_fora_da_borda(contorno, k, s0, s1, lim, vigotas) if contorno is not None else [lim]):
                saida.append((c, b, _ate_o_meio(lm, vigotas, colunas, grupo[0], grupo[-1]) if ate_o_meio and lm else lm))
    return sorted(saida, key=lambda x: (x[0], x[2] or (0.0, 0.0)))


def transversais_da_faixa_larga(cubetas, direcao: str, largas, largura: float, travamentos: Sequence = ()) -> list:
    """D-3136 (VI.11f4j): transversais da faixa maciça larga de borda da treliçada (FOR*M.GRE das OBRA-9 e OBRA-12). As pontas de todos os
    blocos da laje dividem o comprimento em trechos, e cada trecho é uma barra no meio dele, com b = o trecho. O trecho
    que já tem travamento até a viga não se repete. `largas`: [(lado, vigotas)], com `lado` 0 na faixa antes dos blocos e
    1 na de depois, e as vigotas da faixa da mais perto dos blocos à mais longe.

    A barra começa na primeira vigota com o centro a mais de meia `largura` do último bloco. Medido: não começa na que está a 6,5 cm
    (vigota de 13 cm, OBRA-12), começa na que está a 8,25 cm (OBRA-9).

    Devolve [(c, b, (t0, t1))], como `travamentos_dos_enchimentos`."""
    k = 0 if direcao == "x" else 1
    kt = 1 - k
    pontas: list = []
    for v in sorted(q[k] for c in cubetas for q in c.contorno):
        if not pontas or v - pontas[-1] > DESALINHO:
            pontas.append(v)
    saida = []
    for lado, vigotas in largas:
        bloco = (max if lado else min)(q[kt] for c in cubetas for q in c.contorno)
        inicio = next((v for v in vigotas if abs(v - bloco) > largura / 2 + DESALINHO), None)
        if inicio is None:
            continue
        limite = (inicio, math.inf) if lado else (-math.inf, inicio)

        def tem(c, limite=limite):
            return any(abs(c0 - c) <= b0 / 2 and (lim is None or (lim[1] >= limite[1] if limite[1] == math.inf else lim[0] <= limite[0]))
                       for c0, b0, lim in travamentos)
        saida += [(round((a + b) / 2, 9), b - a, limite) for a, b in zip(pontas, pontas[1:]) if not tem((a + b) / 2)]
    return saida


DESALINHO = 1e-3                    # m: pontas de blocos a menos disto são a mesma (o menor degrau medido no TQS tem 2,5 cm)


def _alinhar_pontas(colunas) -> None:
    """D-2334, correção de 24/12/2026: as pontas dos blocos que diferem só do erro de coordenada do desenho importado (4 a 26 µm na
    OBRA-2) ficam iguais nas `colunas` todas. Sem isso cada diferença vira uma faixa sem bloco de micrômetros, que o TQS não
    tem, e duas delas nos mesmos nós duplicam barras e a grelha não fecha o equilíbrio."""
    igual, ref = {}, None
    for v in sorted({v for _t0, _t1, blocos in colunas for b in blocos for v in b}):
        if ref is None or v - ref > DESALINHO:
            ref = v
        igual[v] = ref
    for col in colunas:
        col[2] = [(igual[s0], igual[s1]) for s0, s1 in col[2]]


def _travamentos_em_degraus(colunas, faixas, a0, a1, vigotas, contorno, k, pontas: bool = False,
                            ate_a_viga: bool = False, ate_o_meio: bool = False) -> list:
    """VI.11z10 (D-2334): a faixa sem bloco (com a folga mínima) se parte nos inícios e fins de bloco de TODAS as
    colunas que caem dentro dela, e cada degrau segue em toda coluna em que está livre, mesmo estreito, como o
    FOR0004M.GRE do TQS V26 (obra-padrão, Piso 2, L1): a faixa de 0,075 a 0,325 da coluna y = 0,40 vira as transversais
    de 0,025 (x = 0,0875) e de 0,225 (x = 0,2125); a de 0,025 também corre entre as vigotas y = 3,97 e 4,81, onde as
    fileiras começam em 0,10 (face do P6), e chega à face do pilar. Colunas vizinhas livres no degrau se juntam. Com
    `pontas` (D-2359), também o degrau da ponta de uma coluna mais curta que as outras, mesmo mais estreito que a folga;
    com `ate_a_viga`, o degrau da coluna da ponta sem vigota segue até a viga."""
    bordas = sorted({round(v, 9) for _t0, _t1, blocos in colunas for b in blocos for v in b} | {a0, a1})

    def livres_da_coluna(blocos):
        out, fim = [], a0
        for s0, s1 in sorted(blocos):
            if s0 - fim > 1e-6:
                out.append((fim, s0))
            fim = max(fim, s1)
        if a1 - fim > 1e-6:
            out.append((fim, a1))
        return out
    livres = [livres_da_coluna(blocos) for _t0, _t1, blocos in colunas]
    degraus = set()
    if pontas:
        # VI.11z31 (D-2359): a coluna que termina antes das outras (o bloco cortado pela face de um pilar) deixa, na
        # ponta, um degrau mais estreito que a folga mínima, encostado na faixa de borda até a viga: o TQS o faz nervura
        # de travamento como os outros degraus (FOR0004M.GRE da obra-padrão, Piso 2, L1: a fileira y = 4,60 termina em
        # x = 4,85, face do P7, as outras em 4,875; barra x = 4,8625 de b = 0,025 da vigota y = 4,39 à face do P7)
        for lista in livres:
            for s0, s1 in lista:
                if s1 - s0 > 1e-6 and (abs(s0 - a0) <= 1e-6 or abs(s1 - a1) <= 1e-6):
                    faixas = [*faixas, [(s0, s1)]]
    for lista in faixas:
        for s0, s1 in lista:
            cortes = [s0] + [b for b in bordas if s0 + 1e-6 < b < s1 - 1e-6] + [s1]
            degraus |= {(round(x, 9), round(y, 9)) for x, y in zip(cortes, cortes[1:])}
    saida = []
    for s0, s1 in sorted(degraus):
        livre = [any(l0 - 1e-6 <= s0 and s1 <= l1 + 1e-6 for l0, l1 in livres[i]) for i in range(len(colunas))]
        i = 0
        while i < len(colunas):
            if not livre[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(colunas) and livre[j + 1]:
                j += 1
            c, b = round((s0 + s1) / 2, 9), s1 - s0
            if i == 0 and j == len(colunas) - 1:
                lim = None
            else:
                lo, hi = colunas[i][0], colunas[j][1]
                antes = [v for v in vigotas if v <= lo + 1e-6]
                depois = [v for v in vigotas if v >= hi - 1e-6]
                if ate_a_viga:
                    # D-2359: na coluna da ponta sem vigota antes (ou depois), o degrau segue pela faixa de borda até a
                    # viga (TQS, obra-padrão, Piso 2, L1: x = 0,0875 e 0,2125 de y = 0,075, face da V1, à vigota 0,61)
                    lo = lo if i > 0 else -math.inf
                    hi = hi if j < len(colunas) - 1 else math.inf
                lim = (max(antes) if antes else lo, min(depois) if depois else hi)
            for lm in (_fora_da_borda(contorno, k, s0, s1, lim, vigotas) if contorno is not None else [lim]):
                saida.append((c, b, _ate_o_meio(lm, vigotas, colunas, i, j) if ate_o_meio and lm else lm))
            i = j + 1
    return sorted(saida, key=lambda x: (x[0], x[2] or (0.0, 0.0)))
