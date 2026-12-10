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
PASSO_DIAGONAL = 0.20
LARGURA_BANZOS = 0.08


def massa_trelica(nome: str) -> float:
    """kg/m da treliça `nome` (catálogo; fora dele, pelos fios: ρ·π·φ²/4 de cada fio, diagonal com o comprimento real
    no passo de 20 cm e banzos inferiores a 8 cm)."""
    t = trelica_do_nome(nome)
    return MASSA_TRELICA[t.nome] if t.nome in MASSA_TRELICA else massa_pelos_fios(t)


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
    return min((t for t in cabem if abs(t.altura - h) < 1e-9), key=lambda t: (t.phi_inferior, t.phi_superior))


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


@dataclass(frozen=True)
class SecaoVigota:
    bw: float              # m, alma (largura da nervura em cima)
    bw_inferior: float     # m, largura da nervura embaixo (negativos)
    h: float
    hf: float              # capa
    bf: float              # largura colaborante
    intereixo: float
    area_por_metro: float  # m²/m, seção T com a mesa do intereixo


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
    linha_grelha: float = 0.0   # m, a linha da grelha de onde veio o esforço
    # S.5 (22/11/2026): trecho da vigota cortada por abertura, (início, fim) do vão livre ao longo dela (m) e os apoios
    # (cm) de cada ponta; None = de face a face das vigas, apoios de b/2 nelas
    trecho: tuple | None = None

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
        return self.as_resistente >= self.as_necessaria - 1e-9 and self.v <= self.vrd1 + 1e-9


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
                       bitolas=ADICIONAIS_PADRAO, coord: float = 0.0, combinacao: str = "") -> Vigota:
    d_linha = cobrimento + tr.phi_inferior / 2000.0
    d = sec.h - d_linha
    r = fx.dimensionar_md(sec.bw, sec.h, d_linha, fck, max(md, 0.0), 500.0, sec.bf, sec.hf)
    if r.armadura_dupla or not math.isfinite(r.as_calc):
        raise ErroTrelicada(f"Md = {md:.2f} kN·m por vigota não cabe na seção T de h = {sec.h * 100:g} cm")
    as_calc = float(r.as_calc) if md > 1e-9 else 0.0
    vig = Vigota(coord, md, combinacao, abs(v), as_calc, float(r.as_min), tr.as_inferior, (0, 0.0))
    vig.adicional = escolher_adicional(vig.as_necessaria - vig.as_trelica_ca50, bitolas)
    vig.vrd1 = vrd1(sec.bw, d, vig.as_trelica + vig.as_adicional, fck)
    if vig.v > vig.vrd1 + 1e-9:
        vig.avisos.append(f"cortante V = {vig.v:.2f} kN > VRd1 = {vig.vrd1:.2f} kN na nervura (19.4.1): aumente a "
                          "altura, a nervura ou use vigotas justapostas")
    return vig


def cortantes(proc, painel, direcao: str) -> dict:
    """Maior |V| por metro (kN/m) de ELU por alinhamento das barras da `direcao` da laje na grelha (V = −Vz,
    `vigas.leitura`), entre as faces das vigas de apoio (o trecho dentro da viga fica de fora: VSd na face)."""
    from estructo.analitico import combinacoes as cm
    from estructo.fundacoes.blocos import cargas as cb
    from estructo.lajes import esforcos as es
    snap = proc.snapshot
    barras = [b for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == painel.laje_id
              and es._direcao(b) == direcao and (b.largura_tributaria or 0) > 0]
    elu = [c for c in proc.combinacoes if c.finalidade == cb.ELU]
    casos = sorted({caso for c in elu for caso, _f in c.parcelas})
    res: dict = {}
    f0, f1 = painel.faces(direcao)
    k = 0 if direcao == "x" else 1
    for b in barras:
        t = es._alinhamento(snap, b, direcao, painel)
        larg = float(b.largura_tributaria)
        for e in cm.estacoes(snap, b.id):
            if not f0 - 1e-6 <= cm.ponto_da_estacao(snap, e)[k] <= f1 + 1e-6:     # VSd na face do apoio
                continue
            vz = {caso: float(cm.esforcos_na_estacao(snap, proc.resultados[caso], e)[2]) for caso in casos}
            for c in elu:
                v = abs(sum(f * vz[caso] for caso, f in c.parcelas)) / larg      # por metro
                if v > res.get(t, 0.0):
                    res[t] = v
    return res


def dimensionar(painel, mom, nervura, par: dm.ParametrosLaje, proc=None, trelicas=CATALOGO_PADRAO,
                bitolas_adicional=ADICIONAIS_PADRAO, continuas: int = 0, posicoes=None,
                trechos: dict | None = None, negativos_de_borda: bool = True,
                apoio: float = 0.0, cubetas=None) -> DimensionamentoTrelicada:
    """Vigotas e negativos da laje treliçada. `mom`: `esforcos.momentos` da laje; `proc`: a grelha resolvida (para o
    cortante; None: sem verificação de cortante, com aviso). `posicoes`: coordenadas transversais das vigotas pelos
    enchimentos da laje (`vigotas_dos_enchimentos`); sem elas, as linhas da grelha (S.5a1). Cada vigota toma o Md da
    linha da grelha mais próxima, pelo agrupamento %M1/%M2 do TQS (as do pico com Mmáx, as demais com M̄). `trechos`
    (S.5, `trechos_das_vigotas`): coordenada → trechos da vigota cortada por abertura; cada trecho é uma vigota, com o
    esforço da mesma linha da grelha. `negativos_de_borda=False` (TR.2, D-1392): a treliçada recortada faz os negativos
    por trecho de apoio (`lajes.recorte`). `cubetas` (TR.4, D-1435): os enchimentos da laje, para a largura de concreto
    embaixo de cada linha no negativo (`largura_comprimida`); sem eles, a nervura em todas as linhas."""
    if nervura is None or nervura.forma.tipo != "unidirecional":
        raise ErroTrelicada("só a treliçada unidirecional nesta versão")
    direcao = "y" if round(nervura.angulo / 90.0) % 2 == 1 else "x"
    sec = secao_da_vigota(nervura, painel, direcao, continuas)
    tr = escolher_trelica(trelicas, nervura.forma.altura)
    res = DimensionamentoTrelicada(painel, direcao, sec, tr)
    vs = cortantes(proc, painel, direcao) if proc is not None else {}
    if proc is None:
        res.avisos.append("cortante das nervuras não verificado (sem a grelha)")
    faixas = sorted(mom.faixas.get(direcao, []), key=lambda f: f.coord)
    g = mom.agrupamentos.get(direcao)
    # D-1394 (08/12/2026): as linhas das vigotas justapostas (faixa mais estreita que 3/4 do intereixo) ficam fora do
    # agrupamento e levam o próprio pico: o m por metro delas (faixa de 9 cm) fazia o Mmáx da laje e, pelo %M1, punha
    # 0,9 desse pico em todas as vigotas correntes (OBRA-3 L304: 18,4 kN·m em todas contra 15,7 no pico da grelha do TQS)
    justas = {id(f) for f in faixas if f.largura < 0.75 * sec.intereixo - 1e-9}
    if justas and g is not None and g.faixas:
        g = fxs.agrupar([f for f in faixas if f.m > 0 and id(f) not in justas], g.pm1, g.pm2, g.regra_demais)
    zona = {id(f) for f in g.zona_max} if g is not None and g.faixas else None

    def m_da_faixa(f) -> float:
        # agrupamento do TQS (%M1/%M2, D-444): a zona do máximo com Mmáx, as demais com M̄ (critério das faixas)
        if zona is None or id(f) in justas:
            return max(f.m, 0.0)
        return g.md_zona_max if id(f) in zona else g.md_demais

    coords = list(posicoes) if posicoes else [f.coord for f in faixas]
    linha = {c: min(faixas, key=lambda x: abs(x.coord - c)) for c in coords}    # a linha da grelha mais próxima (D-447)
    larguras = larguras_das_vigotas(coords, sec.intereixo)
    for c in sorted(coords):
        f = linha[c]
        # D-1391 (08/12/2026): a vigota leva o esforço da faixa que é dela: o intereixo, ou menos nas justapostas
        # (vizinhas mais perto que o intereixo, ≈ 9 cm). Com m·intereixo nas justapostas o esforço saía 5,6 vezes maior
        # e dava V > VRd1 e negativo «não cabe na nervura» falsos (LEILA L203, OBRA-3 L101/L103/L110)
        w = larguras[c]
        md = m_da_faixa(f) * w
        v = vs.get(round(f.coord, 4), 0.0) * w
        for trecho in (trechos or {}).get(round(c, 4), [None]):
            vig = dimensionar_vigota(md, v, sec, tr, par.fck, par.cobrimento, bitolas_adicional, c, f.combinacao)
            vig.linha_grelha = f.coord
            vig.trecho = trecho
            res.vigotas.append(vig)
            res.avisos += [f"vigota em {c:.2f} m: {a}" for a in vig.avisos]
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


def larguras_das_vigotas(coords, intereixo: float) -> dict:
    """D-1391: {c: largura (m) que a vigota em c leva}: metade da distância a cada vizinha (sem vizinha de um lado, metade
    do intereixo), no máximo o intereixo. Nas vigotas correntes dá o intereixo (como antes); nas justapostas, a largura
    da barra da grelha delas (OBRA-3 L103: 0,0875 e 0,288 m)."""
    cs = sorted(set(coords))
    saida = {}
    for i, c in enumerate(cs):
        esq = c - cs[i - 1] if i > 0 else intereixo
        dir_ = cs[i + 1] - c if i + 1 < len(cs) else intereixo
        saida[c] = min(intereixo, (esq + dir_) / 2)
    return saida


def negativo_na_face(mom, lado: str, cubetas=None, direcao: str | None = None) -> tuple[float, list]:
    """D-1390: (m por metro na face do apoio do `lado`, [(m, b)] por linha da grelha) do negativo da treliçada; sem os
    valores da face (momentos antigos), o pico da região do eixo, por metro, com o intereixo. Com os enchimentos
    (`cubetas`) e a `direcao` das vigotas (TR.4, D-1435): [(m, b, bw)], bw = largura de concreto embaixo da faixa da
    linha (`largura_comprimida`)."""
    faixas = getattr(mom, "faixas_face", {}).get(lado)
    if faixas is None:
        return mom.negativo.get(lado, 0.0), None
    if cubetas and direcao in ("x", "y"):
        linhas = [(f.m, f.largura, largura_comprimida(cubetas, direcao, f.coord, f.largura)) for f in faixas if f.m > 0]
    else:
        linhas = [(f.m, f.largura) for f in faixas if f.m > 0]
    return mom.negativo_face.get(lado, 0.0), linhas


def largura_comprimida(cubetas, direcao: str, coord: float, largura: float) -> float:
    """TR.4 (D-1435, 10/12/2026): largura de concreto embaixo da faixa da linha da grelha que corre na `direcao` das
    vigotas, na coordenada transversal `coord`, com a `largura` tributária: a faixa [coord − b/2, coord + b/2] menos o
    que os enchimentos ocupam dela na transversal (união das larguras dos blocos que a cortam, em qualquer ponto ao
    longo da vigota: CONSERVADOR, o bloco mais perto da face governa). Na vigota corrente sobra a nervura
    (intereixo − bloco = 9 cm); na faixa maciça junto da viga paralela às vigotas (da face à primeira fileira) e nas
    justapostas sobra a faixa inteira, que é concreto maciço na altura toda. Antes toda linha conferia com a nervura de
    9 cm e o pico de canto da faixa maciça recusava a laje (RAQUEL L111, FERNANDO L203)."""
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


def vigotas_dos_enchimentos(cubetas, direcao: str, faces: tuple, base: float, largura: float | None = None) -> list:
    """Coordenadas transversais das vigotas entre as fileiras de enchimentos (D-447): uma no meio de cada intervalo
    entre duas fileiras vizinhas (n lado a lado onde o intervalo é de n bases: vigotas justapostas) e uma encostada por fora em cada fileira das pontas, quando o centro dela cai entre as
    faces das vigas laterais. `faces`: (início, fim) do vão livre na transversal; `base`: largura da vigota (m).
    `largura` (D-1395, critério `lajes_trelicada_largura_vigota`): a largura da base da vigota de fábrica que conta as
    justapostas, n = arredondado(vão / largura); o TQS conta com 13 cm (vão de 35 cm entre blocos → 3 justapostas a
    11,67 cm, OBRA-3 e LEILA; com a base de 9 cm do intereixo − bloco saíam 4). None: a `base`."""
    k = 1 if direcao == "x" else 0
    faixas = []
    for c in cubetas:
        t = [q[k] for q in c.contorno]
        faixas.append((min(t), max(t)))
    if not faixas:
        return []
    fileiras: list = []
    for a, b in sorted(faixas):
        if fileiras and a < fileiras[-1][1] - 1e-3:          # a mesma fileira (ou sobreposta)
            fileiras[-1] = (min(fileiras[-1][0], a), max(fileiras[-1][1], b))
        else:
            fileiras.append((a, b))
    # entre duas fileiras: uma vigota por base que cabe no intervalo (vigotas justapostas sob alvenaria, P.14e: o grupo de
    # 2 ou 3 ocupa quantidade · base e os blocos encostam nele; pedido de 22/11/2026), lado a lado e centradas
    saida = []
    for (_a0, b0), (a1, _b1) in zip(fileiras, fileiras[1:]):
        vao = a1 - b0
        conta = largura if largura and largura > 0 else base
        if vao > 0.25 * base:
            n = max(1, int(round(vao / conta))) if conta > 0 else 1
            saida += [b0 + (i + 0.5) * vao / n for i in range(n)]
    f0, f1 = faces
    primeira, ultima = fileiras[0][0] - base / 2, fileiras[-1][1] + base / 2
    if primeira >= f0 - 1e-6:
        saida.append(primeira)
    if ultima <= f1 + 1e-6:
        saida.append(ultima)
    return sorted(round(c, 4) for c in saida)


def macicos_dos_enchimentos(cubetas, direcao: str, vigotas: Sequence[float] = (), largura: float = 0.13,
                            pilares: Sequence = ()) -> list:
    """VI.3d (D-1413, hipótese pelo .GRE do TQS V26, OBRA-10 Cobertura L305 junto dos P305–P307 que nascem nela): o
    bloco que falta no meio de uma coluna de blocos (os blocos das duas colunas vizinhas cobrem o buraco) é região
    maciça, e o TQS a discretiza como as justapostas: n = arredondado(largura do vão / `largura`) barras retangulares
    ao longo da vigota (vão / n × h, seção 25 do FOR0007M.GRE: 3 × 13,33 cm no vão de 40 cm), e na transversal uma
    barra no meio de cada faixa do buraco (largura = a faixa), com as faces do pilar que cai no buraco dividindo as
    faixas (no TQS, 22,115 e 22,2268 de cada lado da face 22,144 do P305) e uma faixa de 4/3 · `largura` em cada ponta
    (quando a da ponta passa de 1,5 vez isso). As longitudinais vão da primeira à última
    transversal; as transversais, da vigota antes à vigota depois do buraco e do pilar.

    Devolve [{"longitudinais": [t...], "b": vão / n, "limite": (s0, s1), "transversais": [(c, b, (t0, t1))],
    "buraco": (s0, s1, t0, t1)}]: s ao longo da vigota, t na transversal. `pilares`: contornos dos pilares da planta."""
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
            n = max(1, int(round(w / largura))) if largura > 0 else 1
            cortes, lo_t, hi_t = {a, b}, t0, t1
            for poli in pilares:
                ps = [q[k] for q in poli]
                pt = [q[kt] for q in poli]
                if min(pt) < t1 - 1e-6 and max(pt) > t0 + 1e-6 and min(ps) < b - 1e-6 and max(ps) > a + 1e-6:
                    cortes |= {v for v in (min(ps), max(ps)) if a + 1e-6 < v < b - 1e-6}
                    lo_t, hi_t = min(lo_t, min(pt)), max(hi_t, max(pt))
            cortes = sorted(cortes)
            # faixa da ponta do buraco: no TQS a primeira transversal fica a 2/3 de `largura` da ponta (21,3963 com o
            # buraco a 21,309: faixa de 17,39 cm, seção 33); a faixa longa da ponta se divide ali
            d = 4.0 / 3.0 * largura
            if len(cortes) >= 2 and cortes[1] - cortes[0] > 1.5 * d:
                cortes.insert(1, cortes[0] + d)
            if len(cortes) >= 2 and cortes[-1] - cortes[-2] > 1.5 * d:
                cortes.insert(-1, cortes[-1] - d)
            antes = [v for v in vigotas if v <= lo_t + 1e-6]
            depois = [v for v in vigotas if v >= hi_t - 1e-6]
            lim_t = (max(antes) if antes else lo_t, min(depois) if depois else hi_t)
            transv = [(round((p + q) / 2, 9), q - p, lim_t) for p, q in zip(cortes, cortes[1:])]
            saida.append({"longitudinais": [round(t0 + (j + 0.5) * w / n, 9) for j in range(n)], "b": w / n,
                          "limite": (transv[0][0], transv[-1][0]), "transversais": transv, "buraco": (a, b, t0, t1)})
    return saida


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
    (LEILA, desenho 027 do TQS: 15 cm na V208 de 30 cm e na V212 de 19 cm a 45°, que a vigota cruza em 27 cm; 10 cm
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


def negativo(painel, lado: str, direcao: str, m: float, sec: SecaoVigota, par: dm.ParametrosLaje,
             borda: bool = True, papel: str = dm.NEGATIVA_BORDA, faixas=None) -> dm.Camada:
    """Negativo na capa sobre a viga do `lado`, por metro (D-448). `faixas` (D-1390/D-1391): [(m, b)] por linha da
    grelha na face do apoio; cada nervura confere com o momento da barra dela, Md = m·b (b ≤ intereixo), e a capa leva
    o maior As/b das linhas. Sem `faixas`, uma nervura com m·intereixo."""
    h, c = sec.h, par.cobrimento
    rho = rho_min_tabela(par.fck)
    ac = sec.area_por_metro * 1e4                    # cm² por metro
    fator = 0.67 if borda else 1.0
    regra = ("Tabela 19.1: borda sem continuidade, ρs ≥ 0,67·ρmín (Ac da seção T por metro)" if borda
             else "Tabela 19.1: armadura negativa, ρs ≥ ρmín (Ac da seção T por metro)")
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
        d = h - c - phi / 2000
        as_calc = 0.0
        for mi, bi, bw in linhas:
            md_v = mi * bi
            if md_v <= 1e-9:
                continue
            r = fx.dimensionar_md(bw, h, h - d, par.fck, -md_v, par.fyk)
            if r.armadura_dupla or not math.isfinite(r.as_calc):
                raise ErroTrelicada(f"negativo {lado}: Md = {md_v:.2f} kN·m por nervura não cabe na nervura "
                                    f"(compressão embaixo, bw = {bw * 100:g} cm)")
            as_calc = max(as_calc, float(r.as_calc) / bi)
        cam = dm.Camada(papel, direcao, dm.SUPERIOR, lado, m, d, as_calc, fator * rho * ac, regra, s_max=s_max)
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


def travamentos_dos_enchimentos(cubetas, direcao: str, vigotas: Sequence[float] = (), folga_min: float = 0.05,
                                contorno=None) -> list:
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
    da R02 não tem barra ali e a vigota tem 0,574 tf característico (CTNM), como as vizinhas."""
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
    a0 = min(s0 for col in colunas for s0, _ in col[2])
    a1 = max(s1 for col in colunas for _, s1 in col[2])
    faixas = []                                    # por coluna: lista de (s0, s1) descobertos
    for _t0, _t1, blocos in colunas:
        livres, fim = [], a0
        for s0, s1 in sorted(blocos):
            if s0 - fim >= folga_min - 1e-9:
                livres.append((fim, s0))
            fim = max(fim, s1)
        if a1 - fim >= folga_min - 1e-9:
            livres.append((fim, a1))
        faixas.append(livres)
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
            if s1 - s0 < folga_min - 1e-9:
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
                saida.append((c, b, lm))
    return sorted(saida, key=lambda x: (x[0], x[2] or (0.0, 0.0)))
