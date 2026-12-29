"""Armadura da viga pré-moldada por peça (PRE.16c, D-2821), na seção real da peça. Sem Qt.

A peça trabalha biapoiada (D-2821): de cada combinação sai o diagrama do vão somado à reta que zera os momentos nos eixos
dos apoios; na viga já articulada no pórtico nada muda, na contínua o momento do vão aumenta. Verificações:
- flexão no ELU com a seção real (17.2.2 da NBR 6118), x/d ≤ 0,45 (14.6.4.3), momento mínimo e 0,15 % (17.3.5.2.1);
- saque, transporte e içamento: a peça suspensa pelas duas alças, com o fck de cada idade, peso × coeficiente dinâmico × γf;
- alças e tombamento lateral no içamento, só como aviso (`peca_icamento`, PRE.11d);
- montagem: a peça sozinha com o peso próprio, o da laje e o da capa, e a ligação dela com a capa (`peca_etapas`, PRE.11a);
- abertura de fissuras na combinação frequente (17.3.3.2), quando ela vem com os esforços;
- flecha por fases, só como aviso (`peca_flecha`, PRE.11c);
- cortante pelo modelo I (17.4.2.2) na alma, em três faixas: 20 %, 60 % e 20 % do trecho entre as pontas;
- pontas: `ponta_pre_moldada`; aba que recebe laje (T e L invertidos): `aba_de_apoio`.
"""
from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field, replace

from estructo.colisao.barra3d import diametro_envolvente
from estructo.concreto import ancoragem as anc
from estructo.geometria import secoes_pecas as sp
from estructo.geometria.secoes import _poligono
from estructo.pilares import peca_unica as pu
from estructo.vigas import capa_negativa as cn
from estructo.vigas import cortante as ct
from estructo.vigas import detalhamento as dt
from estructo.vigas import els
from estructo.vigas import flexao as fx
from estructo.vigas import gancho_na_secao as gs
from estructo.vigas import peca_etapas as pe
from estructo.vigas import peca_flecha as pf
from estructo.vigas import peca_icamento as pi
from estructo.vigas import ponta_pre_moldada as pt
from estructo.vigas.armacao import perna_minima

BITOLAS_BAIXO = (10.0, 12.5, 16.0, 20.0, 25.0)
BITOLAS_CIMA = (10.0, 12.5, 16.0, 20.0)
BITOLAS_ESTRIBO = (5.0, 6.3, 8.0, 10.0, 12.5)
ESPACAMENTOS = (30.0, 25.0, 20.0, 17.5, 15.0, 12.5, 10.0, 7.5, 5.0)      # cm
PHI_PELE = PHI_CONSTRUTIVA = 6.3
ENTRE_BARRAS_DA_MESA = 0.15                          # m, entre barras longitudinais nas mesas largas
FAIXA_DA_PONTA = 0.20                                # fração do trecho com os estribos da ponta
XD_MAX = 0.45                                        # 14.6.4.3, até C50
CAMADAS = 3
BARRA_MAXIMA_CM = 1200
PEDACO_MINIMO_CM = 350
FYD_CM2 = 50.0 / 1.15                                # kN/cm²
ESTRIBO_MINIMO = 0.03                                # m, altura do estribo fechado na mesa
S_MAX_D = 0.6                                       # 18.3.3.2: com a capa, o espaçamento também cabe na peça sozinha


class PecaNaoCoberta(ValueError):
    """A peça não tem armadura por este cálculo; a mensagem diz por quê."""


class PecaNaoAtende(ValueError):
    """A peça que nenhum arranjo deste cálculo arma: sai só a geometria, com a tarja."""


# --- esforços ---------------------------------------------------------------------------------------
def biapoiados(diagramas, x0: float, sa: float, sb: float) -> list[tuple[list, list, list]]:
    """[(x desde a ponta da peça, M, V)] de cada diagrama entre os eixos dos apoios `sa` e `sb`, com o momento zerado
    neles. `x0`: a ponta da peça no eixo da viga."""
    vao, saida = sb - sa, []
    for d in diagramas:
        ma, mb = d.valor("m", sa, "dir"), d.valor("m", sb, "esq")
        inclinacao = (mb - ma) / vao
        pontos = [(sa, "dir")] + [(x, lado) for x in sorted({x for x in d.x if sa + 1e-6 < x < sb - 1e-6})
                                  for lado in ("esq", "dir")] + [(sb, "esq")]
        saida.append(([x - x0 for x, _l in pontos],
                      [d.valor("m", x, lado) - ma - inclinacao * (x - sa) for x, lado in pontos],
                      [d.valor("v", x, lado) - inclinacao for x, lado in pontos]))
    return saida


def do_portico(diagramas, x0: float, sa: float, sb: float) -> list[tuple[list, list, list]]:
    """O mesmo de `biapoiados`, com os momentos do pórtico nas pontas: a peça com capa e engaste na ligação (PRE.11b, D-2928)."""
    saida = []
    for d in diagramas:
        pontos = [(sa, "dir")] + [(x, lado) for x in sorted({x for x in d.x if sa + 1e-6 < x < sb - 1e-6})
                                  for lado in ("esq", "dir")] + [(sb, "esq")]
        saida.append(([x - x0 for x, _l in pontos], [d.valor("m", x, lado) for x, lado in pontos],
                      [d.valor("v", x, lado) for x, lado in pontos]))
    return saida


def cortante_maximo(diagramas, de: float, ate: float) -> float:
    """|V| máximo entre `de` e `ate` (m, da ponta da peça), linear entre os pontos."""
    maior = 0.0
    for xs, _m, vs in diagramas:
        for x in (max(de, xs[0]), min(ate, xs[-1])):
            k = min(max(bisect.bisect_right(xs, x) - 1, 0), len(xs) - 2)
            dx = xs[k + 1] - xs[k]
            maior = max(maior, abs(vs[k] + (vs[k + 1] - vs[k]) * ((x - xs[k]) / dx if dx > 0.0 else 0.0)))
        maior = max([maior, *(abs(v) for x, v in zip(xs, vs) if de <= x <= ate)])
    return maior


# --- seção ------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Secao:
    """A seção do corpo da peça na caixa b × h (u da esquerda, v do fundo, em m), com a alma e as mesas."""
    contorno: tuple
    b: float
    h: float
    alma: tuple[float, float]       # u0, u1
    cima: tuple[float, float]       # mesa de cima (a alma, sem mesa)
    h_cima: float                   # altura da parte reta da mesa; h inteiro sem mesa
    baixo: tuple[float, float]
    h_baixo: float
    misula_cima: float = 0.0
    misula_baixo: float = 0.0
    forma: str = sp.RETANGULAR

    @property
    def bw(self) -> float:
        return self.alma[1] - self.alma[0]

    @property
    def aba_que_apoia(self) -> float:
        """m, a maior aba embaixo no T e no L invertidos, que recebe a laje; zero nas outras."""
        if self.forma not in (sp.T_INVERTIDO, sp.L_INVERTIDO):
            return 0.0
        return max(self.alma[0] - self.baixo[0], self.baixo[1] - self.alma[1])


def secao_da_peca(contorno, forma: str) -> Secao:
    """Lê a alma e as mesas no contorno (`secoes_pecas.contorno`), pelas larguras em cada altura."""
    if forma == sp.CALHA:
        raise PecaNaoCoberta("a seção calha ainda não tem armadura por peça")
    u0, v0 = min(u for u, _v in contorno), min(v for _u, v in contorno)
    pontos = tuple((round(u - u0, 6), round(v - v0, 6)) for u, v in contorno)
    b, h = max(u for u, _v in pontos), max(v for _u, v in pontos)
    alturas = sorted({v for _u, v in pontos})

    def largura(v):
        us = []
        for (ua, va), (ub, vb) in zip(pontos, (*pontos[1:], pontos[0])):
            if (va - v) * (vb - v) < 0.0:
                us.append(ua + (ub - ua) * (v - va) / (vb - va))
        return min(us), max(us)
    faixas = []                                     # (v0, v1, largura) das partes retas
    for va, vb in zip(alturas, alturas[1:]):
        p, q = largura(va + 1e-7), largura(vb - 1e-7)
        if abs(p[0] - q[0]) < 1e-4 and abs(p[1] - q[1]) < 1e-4:
            faixas.append((va, vb, p))
    alma = min(faixas, key=lambda x: (round(x[2][1] - x[2][0], 6), x[0] - x[1]))
    baixo, cima = faixas[0], faixas[-1]
    com_baixo, com_cima = baixo is not alma, cima is not alma
    return Secao(pontos, b, h, alma[2], cima[2], cima[1] - cima[0] if com_cima else h, baixo[2],
                 baixo[1] - baixo[0] if com_baixo else h, cima[0] - alma[1] if com_cima else 0.0,
                 alma[0] - baixo[1] if com_baixo else 0.0, forma)


def _comprimido(contorno, h: float, em_cima: bool):
    """`comprimido(y)` de `pilares.peca_unica.flexao_simples`: a parte da seção até y da face comprimida."""
    pontos = contorno if em_cima else tuple((u, h - v) for u, v in contorno)[::-1]

    def f(y):
        if y >= h:
            y = h
        faixa = sp.acima_de(pontos, h - y) if y > 1e-9 else ()
        if len(faixa) < 3:
            return 0.0, 0.0
        soma = momento = 0.0
        for (ua, va), (ub, vb) in zip(faixa, (*faixa[1:], faixa[0])):
            cruz = ua * vb - ub * va
            soma += cruz / 2.0
            momento += (va + vb) * cruz / 6.0
        return abs(soma), h - momento / soma if soma else 0.0
    return f


# --- dados e resultado --------------------------------------------------------------------------------
@dataclass(frozen=True)
class DadosViga:
    secao: Secao
    comprimento: float              # m
    dentes: tuple                   # (comprimento, altura) ou None em cada ponta
    larguras: tuple[tuple[float, float], tuple[float, float]]      # em cada ponta: no dente e na suspensão, m
    engrossada: tuple[float, float]         # até onde vale a largura da ponta, m desde ela (0 = a alma já é a da ponta)
    elu: list                       # `biapoiados`
    freq: list
    vao: float                      # m, entre os eixos dos apoios
    peso: float                     # kN/m
    alca: float                     # m, da alça à ponta
    fck: float
    fck_saque: float
    cobrimento: float
    dinamico: float = 1.5
    gama_f: float = 1.3
    gama_n: float = 1.2
    fracao_h: float = 0.20
    s_dente: float = 0.05
    wk_lim: float = 0.3
    agregado: str = "granito"
    brita: float = 19.0             # mm
    torcao: float = 0.0             # kN·m, de cálculo
    pontas_pela_norma: bool = False # D-2823: a regra adotada ou a da NBR 9062, 7.4 e 7.5
    # PRE.11a (D-2925): sem o fck do levantamento, só o saque e o uso final
    fck_levantamento: float | None = None
    montagem: list = field(default_factory=list)                    # `biapoiados` do peso próprio, sem γf
    gama_montagem: float = 1.2
    capa: pe.Capa | None = None
    # PRE.11b (D-2928): em cada ponta com engaste, (largura, altura útil, fck) da seção em que a armadura da capa trabalha
    negativas: tuple[tuple[float, float, float], tuple[float, float, float]] | None = None
    flecha: pf.DadosFlecha | None = None                            # PRE.11c (D-2929)
    fora_do_centro: float = 0.0     # m, do eixo das alças ao centro de gravidade da peça (PRE.11d, D-2970)
    origem_da_alca: str = ""

    @property
    def acima(self) -> float:
        """m, da capa sobre a peça."""
        return self.capa.altura if self.capa else 0.0

    @property
    def altura(self) -> float:
        """m, da seção que resiste no uso final."""
        return self.secao.h + self.acima


@dataclass(frozen=True)
class FaixaEstribo:
    s0: float
    s1: float
    quantidade: int
    espacamento_cm: float
    vsd: float
    asw: float                      # cm²/m necessário
    largura: float                  # m, do concreto: a da alma ou, no trecho engrossado, a da ponta


@dataclass(frozen=True)
class EstriboDaMesa:
    """Estribo da mesa de cima ou da de baixo, com um espaçamento só na peça."""
    onde: str                       # "cima" ou "baixo"
    phi: float
    espacamento_cm: float
    quantidade: int
    as_nec: float = 0.0             # cm²/m, na aba que recebe laje


@dataclass
class VigaArmada:
    dados: DadosViga
    baixo: dt.Arranjo
    cima: dt.Arranjo
    pele: dt.Pele | None
    construtivas: tuple             # ((u, v), ...) m, das mesas
    estribo_mm: float
    faixas: list[FaixaEstribo]
    mesas: list[EstriboDaMesa]
    pontas: tuple[pt.PontaArmada, pt.PontaArmada]
    d: float                        # m, na peça sozinha
    msd: float
    mrd: float
    m_saque: tuple[float, float]    # (negativo na alça, positivo no meio), de cálculo
    mrd_saque: tuple[float, float]
    wk: float | None
    avisos: list[str] = field(default_factory=list)
    etapas: tuple[pe.Etapa, ...] = ()
    ligacao: pe.LigacaoComCapa | None = None
    flecha: pf.FlechaDaPeca | None = None
    icamento: pi.Icamento | None = None
    recuo_mm: float = 0.0           # o estribo mais grosso da peça, que recua as barras e os laços (D-3623)


def _arranjo(n: int, phi: float, largura: float, c: float, phi_t: float, brita: float) -> dt.Arranjo | None:
    try:
        r = dt.arranjar(n, phi, largura * 100.0, c * 100.0, phi_t, brita)
    except dt.ErroDetalhamento:
        return None
    return r


def _na_mesa_reta(n: int, phi: float, s: Secao, mesa: tuple[float, float], reta: float, c: float, phi_t: float, brita: float) -> list[dt.Arranjo]:
    """As barras da mesa reta, sem mísula (T e L): na mesa inteira, as camadas que cabem entre os ramos do estribo dela, e as outras só na alma, dentro
    do estribo da alma e por cima do da mesa. Uma camada larga acima disso passaria pelo ramo do estribo e ficaria sem o cobrimento (PRE.23s, D-3624).
    Um arranjo por quantidade de barras na mesa, a mais cheia antes."""
    largura, saida = mesa[1] - mesa[0], []
    for k in range(n, _minimo_de_barras(largura, c) - 1, -1):
        r = _arranjo(k, phi, largura, c, phi_t, brita) if k != n - 1 else None      # nenhuma camada com uma barra só
        if r is None or _camadas_na_mesa(r, reta, c) < r.camadas:
            continue
        if k == n:
            saida.append(r)
            continue
        cima = _arranjo(n - k, phi, s.bw, c, phi_t, brita)
        if cima is None or r.camadas + cima.camadas > CAMADAS or cima.por_camada[-1] < 2:
            continue
        ultima = r.barras[-1].prof
        sobe = max(ultima + phi / 10.0 + r.av_min, (reta - c) * 100.0 + phi / 20.0) - cima.barras[0].prof
        para = (s.alma[0] - mesa[0]) * 100.0
        barras = r.barras + [replace(b, x=b.x + para, prof=b.prof + sobe) for b in cima.barras]
        saida.append(replace(r, n=n, por_camada=r.por_camada + cima.por_camada, barras=barras, ah=min(r.ah, cima.ah)))
    return saida


def _camadas_na_mesa(r: dt.Arranjo, reta: float, c: float) -> int:
    """Quantas camadas ficam entre os ramos do estribo da mesa reta."""
    limite = (reta - c) * 100.0 - r.phi_t / 10.0 - r.phi / 20.0 + 1e-9
    return sum(r.barras[sum(r.por_camada[:k])].prof <= limite for k in range(r.camadas))


def _ganchos_cabem(r: dt.Arranjo, s: Secao, mesa: tuple[float, float], reta: float, c: float, em_cima: bool) -> bool:
    """Os ganchos das camadas da mesa cabem no concreto e, postos numa ordem, nenhum encontra outra barra da camada? Os da alma sobem por ela."""
    raio, desde = r.phi / 2000.0, 0
    for k in range(_camadas_na_mesa(r, reta, c)):
        camada = [(mesa[0] + b.x / 100.0, s.h - b.prof / 100.0 if em_cima else b.prof / 100.0) for b in r.barras[desde:desde + r.por_camada[k]]]
        desde += r.por_camada[k]
        fins = [[gs.direcoes(s.contorno, u, v, perna_minima(r.phi) / 100.0 - raio, c + raio, 1.0 if u < sum(s.alma) / 2.0 else -1.0, -1.0 if em_cima else 1.0)]
                for u, v in camada]
        if not gs.ordem(camada, fins, diametro_envolvente(r.phi) / 1000.0)[1]:
            return False
    return True


def _na_mesa(r: dt.Arranjo, altura: float, inteira: float) -> bool:
    """As camadas ficam na parte reta da mesa; na alma, até a metade da altura."""
    fundo = max(b.prof + b.phi / 20.0 for b in r.barras) / 100.0
    return r.camadas <= CAMADAS and fundo <= (altura if altura < inteira - 1e-6 else inteira / 2.0) + 1e-9


def _minimo_de_barras(largura: float, c: float) -> int:
    return max(2, math.ceil((largura - 2.0 * c) / ENTRE_BARRAS_DA_MESA - 1e-6) + (1 if largura > 0.25 else 0))


def _niveis(arranjos, h: float, comprimida_em_cima: bool) -> list[tuple[float, float]]:
    """[(profundidade desde a face comprimida m, área m²)] das barras de baixo e de cima."""
    baixo, cima = arranjos
    saida = []
    for r, em_cima in ((baixo, False), (cima, True)):
        for b in r.barras:
            prof = b.prof / 100.0
            saida.append((prof if em_cima == comprimida_em_cima else h - prof, pt.area(b.phi) * 1e-4))
    return saida


def armar(d: DadosViga) -> VigaArmada:
    """A armadura mais leve que passa; o estribo mais grosso, da alma, das mesas ou das pontas, recua as barras e a conta é refeita."""
    phi_t = phi_min = BITOLAS_ESTRIBO[0]
    while True:
        r = _com_estribo(d, phi_t, phi_min)
        grosso = max(r.estribo_mm, *(m.phi for m in r.mesas), mais_grosso_das_pontas(r.pontas))
        if grosso <= phi_t + 1e-9:
            return r
        phi_t, phi_min = grosso, r.estribo_mm


def mais_grosso_das_pontas(pontas) -> float:
    """mm, o estribo mais grosso das duas pontas, contada a suspensão."""
    return max(x.phi for p in pontas for x in (p.estribos, p.suspensao) if x is not None)


def _com_estribo(d: DadosViga, phi_t: float, phi_min: float) -> VigaArmada:
    """`phi_t` recua as barras; os estribos da alma começam em `phi_min`."""
    s, c = d.secao, d.cobrimento
    area, _uc, vc, inercia, *_ = _poligono(list(s.contorno))
    fctk_sup = 1.3 * anc.fctm(d.fck) * 1000.0
    # Md,mín, com a fibra de baixo tracionada
    minimo = 0.8 * fctk_sup * (pe.modulo_inferior((area, vc, inercia), s.h, d.capa) if d.capa else inercia / vc)
    msd = max((max(m) for _x, m, _v in d.elu), default=0.0)
    negativo, positivo = (d.dinamico * d.gama_f * m for m in pu.momentos_no_saque(d.peso, d.comprimento, d.alca))
    em_cima, em_baixo = _comprimido(s.contorno, s.h, True), _comprimido(s.contorno, s.h, False)
    no_final, fck_final = em_cima, d.fck
    if d.capa:
        no_final, fck_final = pe.comprimido_composto(em_cima, s.h, d.capa), min(d.fck, d.capa.fck)
    H, acima = d.altura, d.acima
    na_montagem = d.gama_montagem * max((max(m) for _x, m, _v in d.montagem), default=0.0)
    as_min = 0.0015 * (area + (d.capa.area if d.capa else 0.0)) * 1e4      # 17.3.5.2.1, na seção que resiste
    m_freq = max((max(m) for _x, m, _v in d.freq), default=None) if d.freq else None

    def candidatos(mesa, altura, misula, bitolas):
        saida, largura = [], mesa[1] - mesa[0]
        com_aba = altura < s.h - 1e-6 and misula < 1e-6
        for phi in bitolas:
            for n in range(_minimo_de_barras(largura, c), 25):
                if com_aba:
                    saida += [r for r in _na_mesa_reta(n, phi, s, mesa, altura, c, phi_t, d.brita) if _na_mesa(r, s.h, s.h)]
                    continue
                r = _arranjo(n, phi, largura, c, phi_t, d.brita)
                if r is None or not _na_mesa(r, altura, s.h):
                    break
                saida.append(r)
        return sorted(saida, key=lambda r: (round(r.area, 4), r.n))
    vistos: dict[tuple, bool] = {}

    def cabem(r, mesa, altura, misula, em_cima):
        if altura >= s.h - 1e-6 or misula >= 1e-6:                      # só na mesa reta, sem a mísula que dá lugar ao gancho
            return True
        chave = (em_cima, r.phi, *r.por_camada[:_camadas_na_mesa(r, altura, c)])
        if chave not in vistos:
            vistos[chave] = _ganchos_cabem(r, s, mesa, altura, c, em_cima)
        return vistos[chave]
    de_baixo = [r for r in candidatos(s.baixo, s.h_baixo, s.misula_baixo, BITOLAS_BAIXO) if r.area >= as_min]
    melhor, motivo = None, "as barras de baixo não cabem na seção"
    conferiu = resistiu = False                                         # algum arranjo: chegou à conta da flexão; passou nela
    for cima in candidatos(s.cima, s.h_cima, s.misula_cima, BITOLAS_CIMA):
        if melhor is not None and cima.area + (de_baixo[0].area if de_baixo else 0.0) >= melhor[0]:
            break
        if not cabem(cima, s.cima, s.h_cima, s.misula_cima, True):
            if not conferiu:                                            # o que reprovou os que cabem diz mais (PRE.23s)
                motivo = "os ganchos das barras de cima não cabem na mesa"
            continue
        for baixo in de_baixo:
            if melhor is not None and cima.area + baixo.area >= melhor[0]:
                break
            if (baixo.area + cima.area) * FYD_CM2 * H < max(msd, minimo):     # nem com o braço de h inteiro
                continue
            arranjos = (baixo, cima)
            compressao, tracao_cima = _niveis(arranjos, s.h, True), _niveis(arranjos, s.h, False)
            conferiu = True
            mrd, x = pu.flexao_simples(no_final, H, [(prof + acima, a) for prof, a in compressao], fck_final)
            if mrd < max(msd, minimo):
                motivo = motivo if resistiu else f"MSd = {max(msd, minimo):.0f} kN·m não cabe na seção"
                continue
            util = H - baixo.prof_cg / 100.0
            if msd > 0.0 and _x_do_momento(no_final, util, fck_final, msd, x) > XD_MAX * util:
                motivo = motivo if resistiu else "a linha neutra passa de 0,45·d"
                continue
            resistiu = True
            saque_p = pu.flexao_simples(em_cima, s.h, compressao, d.fck_saque)[0]
            saque_n = pu.flexao_simples(em_baixo, s.h, tracao_cima, d.fck_saque)[0]
            if saque_n < negativo:
                motivo = "o içamento pede mais armadura em cima"
                break                                # é a armadura de cima que falta
            if saque_p < positivo:
                motivo = "o saque pede mais armadura embaixo"
                continue
            if d.fck_levantamento is not None:
                i_n = pu.flexao_simples(em_baixo, s.h, tracao_cima, d.fck_levantamento)[0]
                if i_n < negativo:                  # só com o fck do levantamento menor que o do saque
                    motivo = "o içamento pede mais armadura em cima"
                    break
                i_p = pu.flexao_simples(em_cima, s.h, compressao, d.fck_levantamento)[0]
                if i_p < max(positivo, na_montagem):
                    motivo = f"a peça sozinha na montagem não resiste a MSd = {max(positivo, na_montagem):.0f} kN·m"
                    continue
            wk = _fissuras(d, baixo, cima, m_freq)
            if wk is not None and wk > d.wk_lim + 1e-9:
                motivo = f"abertura de fissuras maior que {d.wk_lim:.1f} mm"
                continue
            if not cabem(baixo, s.baixo, s.h_baixo, s.misula_baixo, False):
                motivo = "as barras de baixo, com os ganchos, não cabem na aba: aumente a largura ou a altura da peça"
                continue
            melhor = (cima.area + baixo.area, baixo, cima, mrd, (saque_n, saque_p), wk)
            break
    if melhor is None:
        raise PecaNaoAtende(motivo)
    _a, baixo, cima, mrd, saque, wk = melhor
    util = s.h - baixo.prof_cg / 100.0
    avisos = [] if m_freq is not None else ["sem combinação frequente: a abertura de fissuras não foi verificada"]
    apoio = aba_de_apoio(d) if s.aba_que_apoia > 0.0 else None
    ligacao = _ligacao_com_a_capa(d, no_final, fck_final, baixo) if d.capa else None
    da_capa, sem_costura = ligacao.asw if ligacao else 0.0, None
    if ligacao is not None and ligacao.sem_armadura:
        da_capa, sem_costura = pe.estribo_inteiro(cortante_maximo(d.elu, 0.0, d.comprimento), util + d.acima), d.acima
    pontas = _pontas(d, baixo, util, phi_t, apoio, da_capa, sem_costura, cima)
    adotado, faixas = _estribos(d, util, pontas, phi_min, apoio, ligacao)
    mesas = _estribos_das_mesas(d, pontas, apoio)
    area_pele = dt.armadura_pele(s.bw * 100.0, H * 100.0)
    pele = None
    if area_pele is not None:
        recuo = lambda r, m, mis: max(max(b.prof for b in r.barras), (m + mis) * 100.0 if m < s.h - 1e-6 else 0.0)      # noqa: E731
        pele = dt.armar_pele(area_pele, PHI_PELE, s.bw * 100.0, c * 100.0, phi_t, recuo(cima, s.h_cima, s.misula_cima),
                             s.h * 100.0 - recuo(baixo, s.h_baixo, s.misula_baixo))
    etapas = _etapas(d, baixo, cima, em_cima, em_baixo, negativo, positivo, saque, na_montagem)
    flecha = pf.calcular(d, baixo, cima)
    icamento = _icamento(d, baixo, cima)
    avisos += pf.avisos(flecha) + pi.avisos(icamento) + _da_montagem(d, ligacao) + _tirantes_da_norma(pontas) + _dobra_dos_lacos(pontas) + _torcao(d, util, apoio) + _emendas(d, baixo, cima)
    return VigaArmada(d, baixo, cima, pele, _construtivas(d, phi_t), adotado, faixas, mesas, pontas, util, max(msd, minimo),
                      mrd, (negativo, positivo), saque, wk, avisos, etapas, ligacao, flecha, icamento, phi_t)


def _etapas(d: DadosViga, baixo, cima, em_cima, em_baixo, negativo, positivo, saque, na_montagem) -> tuple:
    """A peça sozinha em cada fase, com a armadura escolhida (PRE.11a)."""
    s = d.secao
    v_alcas = d.dinamico * d.gama_f * pe.cortante_suspensa(d.peso, d.comprimento, d.alca, 0.0, d.comprimento)

    saida = [pe.Etapa(pe.SAQUE, d.fck_saque, (negativo, positivo), saque, v_alcas)]
    if d.fck_levantamento is not None:
        mrd = (pu.flexao_simples(em_baixo, s.h, _niveis((baixo, cima), s.h, False), d.fck_levantamento)[0],
               pu.flexao_simples(em_cima, s.h, _niveis((baixo, cima), s.h, True), d.fck_levantamento)[0])
        saida.append(pe.Etapa(pe.ICAMENTO, d.fck_levantamento, (negativo, positivo), mrd, v_alcas))
        if d.montagem:
            saida.append(pe.Etapa(pe.MONTAGEM, d.fck_levantamento, (0.0, na_montagem), mrd,
                                  d.gama_montagem * cortante_maximo(d.montagem, 0.0, d.comprimento)))
    return tuple(saida)


def _icamento(d: DadosViga, baixo, cima) -> pi.Icamento:
    """PRE.11d (D-2970): as alças e o tombamento lateral, com a armadura escolhida e o menor fck entre o saque e o levantamento."""
    s, fck = d.secao, min(d.fck_saque, d.fck_levantamento or d.fck_saque)
    niveis = [_niveis((baixo, cima), s.h, em_cima) for em_cima in (False, True)]
    mrd = tuple(pu.flexao_simples(_comprimido(s.contorno, s.h, em_cima), s.h, n, fck)[0] for em_cima, n in zip((False, True), niveis))
    deitada = tuple((v, u) for u, v in s.contorno)                       # flexão de lado: a largura vira a altura
    barras = [(mesa[0] + b.x / 100.0, pt.area(b.phi) * 1e-4) for r, mesa in ((baixo, s.baixo), (cima, s.cima)) for b in r.barras]
    de_lado = min(pu.flexao_simples(_comprimido(deitada, s.b, True), s.b, [(s.b - u, a) for u, a in barras], fck)[0],
                  pu.flexao_simples(_comprimido(deitada, s.b, False), s.b, barras, fck)[0])
    largura = s.cima[1] - s.cima[0]

    def com(alca):                              # no balanço, a norma vale com o vão equivalente, o dobro dele
        lateral = pi.tombar(s.contorno, d.comprimento, alca, d.peso, fck, d.dinamico, d.fora_do_centro, mrd, de_lado)
        msd = tuple(d.dinamico * d.gama_f * m for m in pu.momentos_no_saque(d.peso, d.comprimento, alca))
        return pi.Icamento(alca, d.comprimento, fck, msd, mrd, lateral, d.fora_do_centro,
                           pe.tombamento(max(d.comprimento - 2.0 * alca, 2.0 * alca), largura, s.h), d.origem_da_alca)
    r = com(d.alca)
    if r.atende or r.dispensa:
        return r
    posicoes = (k * pi.PASSO for k in range(1, int(pi.MAIS_LONGE * d.comprimento / pi.PASSO) + 1))
    for alca in sorted(posicoes, key=lambda x: abs(x - d.alca)):
        outra = com(alca)
        if outra.atende and all(m <= mr for m, mr in zip(outra.msd, mrd)):
            return replace(r, outra=round(alca, 2))
    return r


def _ligacao_com_a_capa(d: DadosViga, no_final, fck: float, baixo) -> pe.LigacaoComCapa:
    """A combinação que mais pede da junta: a compressão da capa no maior momento, na distância até o momento nulo ou a ponta da peça; com
    engaste, também a tração das barras da capa no trecho negativo."""
    if d.capa.altura - d.cobrimento < pe.ESTRIBO_NA_CAPA - 1e-9:
        raise PecaNaoCoberta("a capa é fina demais para receber os estribos da peça")
    meio = sum(d.secao.alma) / 2.0                  # os estribos das pontas têm a largura da parte engrossada
    maior = max(d.secao.bw, *(b for par in d.larguras for b in par))
    u0, u1 = meio - maior / 2.0, meio + maior / 2.0
    if any(f[0] > u0 + 1e-6 or f[1] < u1 - 1e-6 for f in d.capa.faixas):
        raise PecaNaoCoberta("a capa é mais estreita que a alma ou que a parte engrossada das pontas, e os estribos da peça sairiam dela")
    util, b, pior = d.altura - baixo.prof_cg / 100.0, d.capa.contato(d.secao.cima), None
    for xs, ms, _vs in d.elu:
        m, av = pe.distancia_ao_momento_nulo(xs, ms, d.comprimento)
        if m <= 0.0 or av <= 0.0:
            continue
        x = _x_do_momento(no_final, util, fck, m, util)
        area = no_final(min(pu.LAMBDA * x, d.capa.altura))[0]
        r = pe.ligar(area * 0.85 * min(fck, 50.0) / anc.GAMA_C * 1000.0, av, b, fck)
        if pior is None or r.tau_sd > pior.tau_sd:
            pior = r
    for final, na_ponta in zip((False, True), d.negativas or ()):
        for xs, ms, _vs in d.elu:
            t = cn.tracao_na_ponta(xs, ms, d.comprimento, final, *na_ponta)
            if t is not None and (pior is None or pe.ligar(*t, b, fck).tau_sd > pior.tau_sd):
                pior = pe.ligar(*t, b, fck)
    if pior is None:
        pior = pe.ligar(0.0, d.vao / 2.0, b, fck)
    if not pior.atende:
        raise PecaNaoAtende(f"ligação com a capa: τSd = {pior.tau_sd:.2f} MPa, maior que 0,25·fcd = {pior.limite:.2f} MPa")
    # 6.3.5: só a junta larga e sem tração, de peça sem engaste, fica sem armadura contada (D-3347)
    larga = b >= pe.MESA_LARGA * maior - 1e-9           # `maior`: a alma, contada a parte engrossada das pontas
    return pior if larga and not d.negativas else pior.com_a_minima()


def _da_montagem(d: DadosViga, ligacao) -> list[str]:
    if d.fck_levantamento is None:
        return []
    saida, esbelta = [], pe.tombamento(d.vao, d.secao.cima[1] - d.secao.cima[0], d.secao.h)
    if esbelta:
        saida.append(f"peça esbelta na montagem, {esbelta}: trave a peça até a laje ou a capa segurar a face de cima")
    if not d.montagem:
        saida.append("sem o caso do peso próprio: a peça sozinha na montagem não foi verificada")
    if ligacao is not None and d.negativas is None:
        saida.append("a armadura da capa não sai no desenho da peça")
    return saida


def _tirantes_da_norma(pontas) -> list[str]:
    """D-2823: a regra adotada pode dar menos tirante que a NBR 9062 (7.3.4, 7.4 e 7.5)."""
    faltas = [f"ponta {nome}, {x.tirante.area:.2f} cm² de {x.necessarias['tirante_norma']:.2f}".replace(".", ",")
              for x, nome in zip(pontas, ("inicial", "final")) if x.tirante.area < x.necessarias["tirante_norma"] - 1e-9]
    return [f"tirante do apoio menor que o da NBR 9062:2017 ({'; '.join(faltas)}); o critério «pontas da viga pela NBR 9062» usa o "
            "da norma"] if faltas else []


def _dobra_dos_lacos(pontas) -> list[str]:
    """O laço mais estreito que a dobra da bitola dele (D-3623)."""
    faltas = dict.fromkeys(f"ø {x.phi:g} com {x.largura_cm} cm de largura, e a dobra pede {preciso} cm".replace(".", ",") for p in pontas
                           for x in (p.costura, p.tirante, p.adicionais) if x is not None and (preciso := pt.largura_da_dobra(x)))
    return [f"laço da ponta {'; '.join(faltas)}: alargue a alma ou a ponta"] if faltas else []


def _x_do_momento(comprimido, util: float, fck: float, msd: float, x_max: float) -> float:
    """A linha neutra com o momento solicitante: o concreto comprimido sozinho equilibra MSd (CONSERVADOR: sem o aço
    comprimido), limitada à da seção na ruína."""
    fcd = 0.85 * min(fck, 50.0) / anc.GAMA_C * 1000.0
    baixo, cima = 0.0, x_max
    for _ in range(40):
        x = (baixo + cima) / 2.0
        area, centro = comprimido(pu.LAMBDA * x)
        if area * fcd * (util - centro) < msd:
            baixo = x
        else:
            cima = x
    return cima


def _fissuras(d: DadosViga, baixo, cima, m_freq: float | None) -> float | None:
    if m_freq is None:
        return None
    if m_freq <= 0.0:
        return 0.0
    s, conc, es = d.secao, fx.concreto(d.fck), 21000.0
    ae = es / (els.modulo(d.fck, d.agregado).ecs / 10.0)

    def fissuracao(mesa, h_mesa, acima, m):
        """A de `els`, com a seção até `acima` (m) do topo da peça; momento em kN·cm."""
        h = (s.h + acima) * 100.0
        sec = fx.secao(s.bw * 100.0, h, mesa * 100.0, h_mesa * 100.0) if mesa > s.bw + 1e-6 else fx.secao(s.bw * 100.0, h)
        arm = els.Armadura(baixo.area, h - baixo.prof_cg, cima.area, cima.prof_cg + acima * 100.0, baixo.phi,
                           max(b.prof for b in baixo.barras), h - min(b.prof for b in baixo.barras))
        return els.fissuracao(sec, True, arm, m, conc, ae, es, els.ETA1["CA-50"], d.wk_lim)
    da_peca = (s.cima[1] - s.cima[0], s.h_cima, 0.0)
    if d.capa is None:
        return fissuracao(*da_peca, m_freq * 100.0).wk
    # PRE.11a (D-2925): o aço guarda a tensão da montagem, com a peça sozinha, e recebe a do que veio depois, com a capa. O momento
    # equivalente é o que daria essa soma na seção composta. A mesa entra pela razão dos módulos
    largura, h_mesa = d.capa.mesa
    composta = (largura * min(1.0, _ecs(d.capa.fck, d.agregado) / _ecs(d.fck, d.agregado)), h_mesa, d.acima)
    antes = min(max((max(m) for _x, m, _v in d.montagem), default=0.0), m_freq)
    sozinha = fissuracao(*da_peca, antes * 100.0)
    unitaria = fissuracao(*composta, 100.0).sigma_s
    r = fissuracao(*composta, (sozinha.sigma_s / unitaria + m_freq - antes) * 100.0)
    return max(r.wk1, r.wk2) if sozinha.fissurada or r.fissurada else 0.0


def _ecs(fck: float, agregado: str) -> float:
    return els.modulo(fck, agregado).ecs


# --- estribos ---------------------------------------------------------------------------------------
def _pontas(d: DadosViga, baixo, util: float, phi_t: float, apoio, da_capa: float = 0.0,
            sem_costura: float | None = None, cima=None) -> tuple:
    saida, em_cima = [], max((b.prof + b.phi / 20.0 for b in cima.barras), default=0.0) / 100.0 if cima else 0.0
    for k in (0, 1):
        nome = "inicial" if k == 0 else "final"
        metade = (0.0, d.comprimento / 2.0) if k == 0 else (d.comprimento / 2.0, d.comprimento)
        reacao = max([cortante_maximo(d.elu, *metade)]
                     + [abs(v[0 if k == 0 else -1]) for _x, _m, v in d.elu])
        bw, norma = d.secao.bw, d.pontas_pela_norma
        try:
            ponta = _ponta(d, k, d.larguras[k], reacao, baixo, util, phi_t, apoio, norma, da_capa, sem_costura, em_cima)
            if (d.dentes[k] is None and ponta.suspensao is not None and max(d.larguras[k]) > bw + 1e-6
                    and ponta.suspensao.s1 > d.engrossada[k] + 1e-9):
                # os estribos da suspensão passariam da parte engrossada: a ponta sai pela norma, sem ela (D-2823)
                norma = True
                ponta = _ponta(d, k, d.larguras[k], reacao, baixo, util, phi_t, apoio, norma, da_capa, sem_costura, em_cima)
            if max(d.larguras[k]) > bw + 1e-6 and ponta.alcance > d.engrossada[k] + 1e-9:
                # os laços passam da parte engrossada: têm de caber na alma, e a ponta vale com a largura dela
                try:
                    cheia, ponta = ponta, _ponta(d, k, (bw, bw), reacao, baixo, util, phi_t, apoio, norma, da_capa, sem_costura, em_cima)
                except pt.PontaNaoAtende as erro:
                    raise pt.PontaNaoAtende(f"os laços, com {ponta.alcance * 100:.0f} cm, passam da parte engrossada e não cabem "
                                            f"na alma ({erro}); engrosse a alma até depois deles") from erro
                # os estribos acompanham o concreto: os do dente (ou apoio) com o mínimo da largura inteira
                maior = max(ponta.estribos, cheia.estribos, key=lambda v: v.area)
                ponta = replace(ponta, estribos=maior, do_concreto=d.larguras[k], necessarias={
                    **ponta.necessarias, "estribos": max(ponta.necessarias["estribos"], cheia.necessarias["estribos"])})
        except pt.PontaNaoAtende as erro:
            raise PecaNaoAtende(f"ponta {nome}: {erro}") from erro
        saida.append(ponta)
    return tuple(saida)


def _ponta(d: DadosViga, k: int, larguras: tuple[float, float], reacao: float, baixo, util: float, phi_t: float,
           apoio, pela_norma: bool, da_capa: float, sem_costura: float | None, em_cima: float) -> pt.PontaArmada:
    cort = ct.dimensionar(larguras[1] * 100.0, util * 100.0, fx.concreto(d.fck), reacao)
    if not cort.ok:                                         # sem reduzir o cortante junto do apoio (17.4.1.2.1)
        raise pt.PontaNaoAtende(f"biela da alma no apoio: VSd = {reacao:.0f} kN, maior que VRd2 = {cort.vrd2:.0f} kN")
    da_aba = 2.0 * apoio.suspensao if apoio else 0.0
    metade = d.comprimento / 2.0
    das_fases, _s = _estribo_das_fases(d, util, larguras[1], *((0.0, metade) if k == 0 else (metade, d.comprimento)))
    asw = max(max(cort.asw_calc, cort.asw_min) * 100.0, das_fases) + da_aba
    asw = max(asw, da_capa)
    return pt.dimensionar(pt.DadosPonta(
        reacao, larguras[0], larguras[1], d.secao.h, util, d.dentes[k], d.fck, d.cobrimento, phi_t, d.gama_n, d.fracao_h,
        d.s_dente, cort.a_l / cort.d, (baixo.por_camada[0], baixo.phi), da_aba, asw, pela_norma, da_capa,
        sem_costura, em_cima))


def trecho_corrente(d: DadosViga, pontas) -> tuple[float, float]:
    """(início, fim) m, entre os estribos das pontas."""
    s0, s1 = pontas[0].fim_dos_verticais, d.comprimento - pontas[1].fim_dos_verticais
    if s1 - s0 < 0.30:
        raise PecaNaoCoberta("a peça é curta demais para as armaduras das duas pontas")
    return s0, s1


def _espacamento(asw_m: float, phi: float, s_max: float) -> float | None:
    """O maior espaçamento da lista (cm) com 2 ramos, a partir de 7,5 cm."""
    return next((s for s in ESPACAMENTOS if s <= s_max + 1e-9 and s >= 7.5 and 2 * pt.area(phi) * 100.0 / s >= asw_m - 1e-9),
                None)


def _estribos(d: DadosViga, util: float, pontas, phi_min: float, apoio, ligacao=None) -> tuple[float, list[FaixaEstribo]]:
    s0, s1 = trecho_corrente(d, pontas)
    trechos = []
    # o resto da parte engrossada leva o estribo e o mínimo da largura dela
    fim_0, fim_1 = d.engrossada[0], d.comprimento - d.engrossada[1]
    if fim_0 - s0 > 0.05:
        trechos.append((s0, min(fim_0, s1), d.larguras[0][1]))
        s0 = min(fim_0, s1)
    ultimo = []
    if d.engrossada[1] > 0.0 and s1 - fim_1 > 0.05:
        ultimo = [(max(fim_1, s0), s1, d.larguras[1][1])]
        s1 = max(fim_1, s0)
    if s1 - s0 < 0.30:
        raise PecaNaoCoberta("a parte engrossada das pontas toma a peça toda: use a seção cheia")
    q, bw = FAIXA_DA_PONTA * (s1 - s0), d.secao.bw
    trechos += [(s0, s0 + q, bw), (s0 + q, s1 - q, bw), (s1 - q, s1, bw), *ultimo]
    conc, dados = fx.concreto(d.fck), []
    fraco = fx.concreto(min(d.fck, d.capa.fck)) if d.capa else conc
    for a, b, largura in trechos:
        v = cortante_maximo(d.elu, a, b)
        r = ct.dimensionar((min(largura, d.capa.largura) if d.capa else largura) * 100.0, (util + d.acima) * 100.0, fraco, v)
        if not r.ok:
            raise PecaNaoAtende(f"biela da alma: VSd = {v:.0f} kN, maior que VRd2 = {r.vrd2:.0f} kN")
        das_fases, s_fases = _estribo_das_fases(d, util, largura, a, b)
        if (largura - 2.0 * d.cobrimento) * 100.0 - phi_min / 10.0 > r.st_max + 1e-6:
            raise PecaNaoCoberta(f"a largura da alma pede estribos de mais de 2 ramos (st até {r.st_max:.0f} cm)")
        da_junta, do_cortante = ligacao.asw if ligacao else 0.0, r.asw_calc * 100.0
        if ligacao is not None and ligacao.sem_armadura:
            do_cortante = max(do_cortante, pe.estribo_inteiro(v, util + d.acima))
        # a carga da aba desce toda pelo ramo do lado dela: cada ramo leva metade do cortante e a suspensão inteira
        dados.append((a, b, v, max(max(do_cortante, das_fases) + (2.0 * apoio.suspensao if apoio else 0.0),
                                   ct.dimensionar(largura * 100.0, util * 100.0, conc, v).asw_min * 100.0, da_junta),
                      min(r.s_max, S_MAX_D * util * 100.0, s_fases) if d.capa else min(r.s_max, s_fases), largura))
    for phi in BITOLAS_ESTRIBO:
        if phi < phi_min - 1e-9:
            continue
        espacamentos = [_espacamento(asw, phi, s_max) for _a, _b, _v, asw, s_max, _l in dados]
        if all(espacamentos):
            return phi, [FaixaEstribo(a, b, math.ceil((b - a) * 100.0 / s - 1e-6), s, v, asw, largura)
                         for (a, b, v, asw, _m, largura), s in zip(dados, espacamentos)]
    raise PecaNaoAtende("os estribos da alma não cabem com 2 ramos")


def _estribo_das_fases(d: DadosViga, util: float, largura: float, de: float, ate: float) -> tuple[float, float]:
    """(cm²/m, espaçamento máximo em cm): o maior dos estribos que a peça sozinha pede entre `de` e `ate`, em cada fase (PRE.11a)."""
    if d.fck_levantamento is None:
        return 0.0, math.inf
    alcas = d.dinamico * d.gama_f * pe.cortante_suspensa(d.peso, d.comprimento, d.alca, de, ate)
    fases = [(pe.SAQUE, alcas, d.fck_saque), (pe.ICAMENTO, alcas, d.fck_levantamento)]
    if d.montagem:
        fases.append((pe.MONTAGEM, d.gama_montagem * cortante_maximo(d.montagem, de, ate), d.fck_levantamento))
    maior, s_max = 0.0, math.inf
    for nome, v, fck in fases:
        asw, vrd2 = pe.estribo_do_cortante(v, largura, util, fck)
        if v > vrd2:
            raise PecaNaoAtende(f"biela da alma, {nome}: VSd = {v:.0f} kN, maior que VRd2 = {vrd2:.0f} kN")
        maior = max(maior, asw)
        if v > 0.67 * vrd2:                                 # 18.3.3.2
            s_max = min(0.3 * util * 100.0, 20.0)
    return maior, s_max


@dataclass(frozen=True)
class AbaDeApoio:
    """A aba que recebe a laje, como consolo por metro (D-2821)."""
    carga: float                    # kN/m
    a: float
    d: float
    tirante: float                  # cm²/m
    suspensao: float                # cm²/m, na alma
    tau_wd: float
    tau_wu: float


def aba_de_apoio(d: DadosViga) -> AbaDeApoio:
    """Carga = 2·Vmáx/comprimento, com V nas pontas da peça, toda na mesma aba e a dois terços dela (CONSERVADOR); tirante no topo da aba com
    (0,1 + a/d)·Fd/fyd + Hd/fyd (NBR 9062, 7.3), no mínimo 0,15 % da aba; a mesma carga vai suspensa para a alma."""
    s = d.secao
    carga = 2.0 * cortante_maximo(d.elu, 0.0, d.comprimento) / d.comprimento * d.gama_n
    util = s.h_baixo - d.cobrimento - 0.005
    a = 2.0 / 3.0 * s.aba_que_apoia + d.cobrimento + 0.0025
    razao = max(a / util, 0.5)
    fator = 0.1 + razao if razao <= 1.0 else razao / 0.85
    para_cm2 = 10.0 / pt.FYD_MAX
    tirante = max((fator + d.fracao_h) * carga * para_cm2, 0.0015 * s.h_baixo * 1e4)
    tau_wd = carga / util / 1000.0
    tau_wu = 0.18 * pt.INDIRETA * d.fck / anc.GAMA_C / math.hypot(0.9, razao)
    if tau_wd > tau_wu:
        raise PecaNaoAtende(f"biela da aba: {tau_wd:.2f} MPa, maior que {tau_wu:.2f} MPa")
    return AbaDeApoio(carga, a, util, tirante, carga * para_cm2, tau_wd, tau_wu)


def _estribos_das_mesas(d: DadosViga, pontas, apoio) -> list[EstriboDaMesa]:
    s, saida = d.secao, []
    comprimento = d.comprimento - sum(x[0] for x in d.dentes if x)
    for onde, mesa, total in (("cima", s.cima, d.comprimento), ("baixo", s.baixo, comprimento)):
        if mesa[1] - mesa[0] <= s.bw + 1e-6:
            continue
        reta = s.h_cima if onde == "cima" else s.h_baixo
        if not mesa_com_misula(s, onde) and reta - 2.0 * d.cobrimento < ESTRIBO_MINIMO - 1e-9:
            raise PecaNaoCoberta("a mesa é fina demais para o estribo dela")
        nec = apoio.tirante if apoio is not None and onde == "baixo" else 0.0
        for phi in BITOLAS_ESTRIBO:
            e = next((x for x in ESPACAMENTOS if x <= 20.0 and x >= 7.5 and pt.area(phi) * 100.0 / x >= nec - 1e-9), None)
            if e is not None:
                break
        else:
            raise PecaNaoAtende("a armadura da aba que recebe a laje não cabe")
        saida.append(EstriboDaMesa(onde, phi, e, math.ceil((total - 2.0 * d.cobrimento) * 100.0 / e - 1e-6) + 1, nec))
    return saida


def mesa_com_misula(s: Secao, onde: str) -> bool:
    """A mesa simétrica com mísula leva o estribo que acompanha a mísula e cruza na alma; as outras, o retangular."""
    mesa, misula = (s.cima, s.misula_cima) if onde == "cima" else (s.baixo, s.misula_baixo)
    return misula > 1e-6 and abs((mesa[0] + mesa[1]) - (s.alma[0] + s.alma[1])) < 1e-4


def _construtivas(d: DadosViga, phi_t: float) -> tuple:
    """As barras dos cantos dos estribos das mesas que não têm barra calculada (o canto do lado de dentro, em cada aba)."""
    s, r = d.secao, d.cobrimento + phi_t / 1000.0 + PHI_CONSTRUTIVA / 2000.0
    saida = []
    for mesa, altura, em_cima in ((s.cima, s.h_cima, True), (s.baixo, s.h_baixo, False)):
        if mesa[1] - mesa[0] <= s.bw + 1e-6:
            continue
        v = s.h - altura + r if em_cima else altura - r
        limite = s.h - r if em_cima else r
        if abs(v - limite) < 0.03:                                  # mesa fina: as barras calculadas já fazem o canto
            continue
        for lado, u in ((0, mesa[0] + r), (1, mesa[1] - r)):
            if abs(mesa[lado] - s.alma[lado]) > 1e-6:
                saida.append((u, v))
    return tuple(saida)


def _torcao(d: DadosViga, util: float, apoio) -> list[str]:
    """A torção do pórtico mais a da carga na aba, fora do eixo da alma, só como aviso acima de 5 % de TRd2 (D-2821)."""
    from estructo.vigas import torcao as tc
    s, conc = d.secao, fx.concreto(d.fck)
    da_aba = 0.0
    if apoio is not None:
        braco = s.bw / 2.0 + 2.0 / 3.0 * s.aba_que_apoia
        da_aba = apoio.carga / d.gama_n * braco * d.comprimento / 2.0
    total = d.torcao + da_aba
    trd2 = tc.dimensionar(s.bw * 100.0, s.h * 100.0, conc, max(total, 1.0) * 100.0, 45.0, d.cobrimento * 100.0 + 1.5).trd2 / 100.0
    if d.torcao > 1e-6:
        # a do pórtico é da análise: com o cortante, as bielas têm de resistir (17.7.2.2)
        v = cortante_maximo(d.elu, 0.0, d.comprimento)
        vrd2 = ct.dimensionar(s.bw * 100.0, util * 100.0, conc, v).vrd2
        if d.torcao > 0.05 * trd2 and v / vrd2 + d.torcao / trd2 > 1.0:
            raise PecaNaoAtende(f"cortante com torção acima da resistência das bielas: VSd/VRd2 + TSd/TRd2 = "
                                f"{v / vrd2 + d.torcao / trd2:.2f}")
    if total <= 0.05 * trd2:
        return []
    causa = f", {da_aba:.0f} deles da laje num lado só da aba" if da_aba > 0.0 else ""
    fim = "é maior que o TRd2 da alma" if total > trd2 else "não está na armadura da peça"
    return [f"torção de cálculo de {total:.0f} kN·m{causa}: {fim} ({trd2:.0f} kN·m); trave a viga contra o giro ou confira à parte"]


# --- barras de mais de 12 m ---------------------------------------------------------------------------
def traspasse_cm(fck: float, phi: float, boa: bool) -> int:
    """Barras tracionadas emendadas na mesma seção (NBR 6118, 9.5.2.2), com α0t = 2 (CONSERVADOR: metade delas por seção)."""
    return math.ceil(2.0 * anc.lb(fck, phi, "CA-50", boa) / 10.0 - 1e-9)


def pedacos(reto: int, dobra: int, traspasse: int) -> list[int]:
    """Trechos retos (cm) da barra: um, ou o comprido e o curto. Metade das barras leva o comprido na outra ponta, para
    as emendas ficarem defasadas; se elas se encontram no meio, a peça não é coberta."""
    if reto + 2 * dobra <= BARRA_MAXIMA_CM:
        return [reto]
    comprido = BARRA_MAXIMA_CM - dobra
    curto = max(reto - comprido + traspasse, 2 * traspasse, PEDACO_MINIMO_CM)
    comprido = min(comprido, reto - curto + traspasse)
    # emendas em [comprido − traspasse, comprido] e, nas outras barras, em [reto − comprido, reto − comprido + traspasse]
    if comprido - traspasse - (reto - comprido + traspasse) < 0.2 * traspasse:
        raise PecaNaoCoberta("a peça é comprida demais para emendar as barras em seções defasadas")
    return [comprido, curto]


def _emendas(d: DadosViga, baixo, cima) -> list[str]:
    from estructo.vigas.armacao import perna_minima
    corpo = d.comprimento - sum(x[0] for x in d.dentes if x)
    emendadas = False
    for total, phi, dobra, boa in ((d.comprimento, cima.phi, perna_minima(cima.phi), False), (corpo, baixo.phi,
                                   perna_minima(baixo.phi), True), (d.comprimento, PHI_CONSTRUTIVA, 0, False)):
        reto = math.floor((total - 2.0 * d.cobrimento) * 100.0 + 1e-6)
        emendadas |= len(pedacos(reto, dobra, traspasse_cm(d.fck, phi, boa))) > 1
    return ["barras de mais de 12 m emendadas em duas seções: confira o espaço e os estribos no traspasse"] if emendadas else []
