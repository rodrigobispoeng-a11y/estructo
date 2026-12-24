"""Desenho da armadura da estaca em DXF: elevação, seção transversal, dobramento das posições,
observações, tabela de aço e resumo de aço, no padrão das pranchas de armação de estacas.

Unidades do desenho em cm, com a estaca, a armação e a seção em verdadeira grandeza (o trecho
longo de concreto simples abaixo da armadura é interrompido). A escala escolhida (1/25, 1/50
ou 1/75) dimensiona textos, cotas, hachura e a disposição para a impressão nessa escala.

Posições: N1 estribos, N2 longitudinais (com o arranque de 40·φl para a ligação com o bloco),
N3 enrijecedores em X soldados na armação principal e, no cone da ponta da armadura, N4 estribo
final (anel na ponta) e N5 estribos de comprimento variável (VAR). O cone existe em todas as
estacas moldadas in loco, inclusive com armadura integral, menos na escavada sem fluido, em que a
armadura é colocada antes da concretagem. Comprimentos sem ganchos nem traspasses.
"""

import io
import math
from dataclasses import dataclass, field
from datetime import date

import ezdxf
from ezdxf.enums import TextEntityAlignment
from ezdxf.fonts import fonts

from . import armadura as arm
from . import calculo as calc
from . import desenho_pdf
from . import parametros as pm

ESCALAS = (25, 50, 75)  # escalas de impressão oferecidas (1/25, 1/50, 1/75)
ESCALA_PADRAO = 50
ALT_TEXTO = 2.5        # alturas em mm de papel
ALT_TITULO = 4.0
Y_TOPO_ARMADURA = -45.0     # mm de papel: o topo da armadura (arranque) na elevação; o nível do fundo do bloco/viga fica
                            # `arranque` abaixo (Estructo, P.6h3: a cortina alinha o corte típico por esse nível)
ALT_COTA = 2.2         # texto das cotas, igual aos demais textos de 2,2 mm
ENTRE_QUAIS = 3.7      # entre as linhas com as estacas do detalhe
D_SECAO = 40.0         # diâmetro da seção transversal desenhada (mm de papel)
ARRANQUE_PHI = 40      # arranque para o bloco: 40·φl
X_ALTURA = 80.0        # cm: altura vencida pela diagonal do enrijecedor
X_PERNA = 20.0         # cm: pernas do enrijecedor soldadas nas barras
X_L_MIN = 400.0        # cm: estaca mais curta que isso fica sem enrijecedor em X (regra do escritório, Eng.
                       # Rodrigo em 24/11/2026)
CONE = 100.0          # cm: cone (afunilamento) da ponta da armadura (hélice contínua)
PHI_ANEL = 8.0         # mm: estribo final N4 (anel na ponta do cone)
COTA = "FUNDACALC"     # estilo de cota
ESTILO = "Standard"     # estilo de texto padrão do AutoCAD
FERRO = "FERRO"        # layer das barras (cor 160 do AutoCAD)
APP_CONJUNTO = "ESTRUCTO"   # XDATA: o conjunto do ferro («N1») de cada entidade


def conjunto_da(e) -> str:
    """A chave do conjunto gravada na entidade (`_Folha.conjunto`), ou ""."""
    try:
        return str(e.get_xdata(APP_CONJUNTO)[0].value) if e.has_xdata(APP_CONJUNTO) else ""
    except Exception:  # noqa: BLE001 — entidade sem suporte a XDATA
        return ""

TEXTO = "TEXTARM"      # textos e linhas das tabelas (cor 50)
TITULOS = "TÍTULOS"    # títulos (cor 124)
ALERTA = "ALERTA"      # tarja «VERIFICAR DIMENSIONAMENTO!» sobre a tabela de aço (cor 1, vermelho)
TARJA = "VERIFICAR DIMENSIONAMENTO!"
CAMADAS = {            # nome: cor ACI
    "CONTORNO": 8, FERRO: 160, "COTAS": 3, TEXTO: 50, TITULOS: 124, "EIXOS": 8,
    "HATCH": 253, "COTAS_N1": 1, ALERTA: 1,
}


def _n(v: float, casas: int = 1) -> str:
    """Número com vírgula decimal, sem separador de milhar; inteiros sem casas (12,5 · 1200)."""
    if abs(v - round(v)) < 1e-9:
        return f"{round(v)}"
    return f"{v:.{casas}f}".replace(".", ",")


@dataclass
class Posicao:
    pos: str
    phi_mm: float
    quant: int            # em todas as estacas
    unit_cm: int
    descricao: str = ""
    soma_cm: int | None = None   # comprimento variável (VAR): soma de todas as peças

    @property
    def variavel(self) -> bool:
        return self.soma_cm is not None

    @property
    def total_cm(self) -> int:
        return self.soma_cm if self.soma_cm is not None else self.quant * self.unit_cm


def _acima(v: float, passo: float = 5.0) -> float:
    return math.ceil(v / passo - 1e-9) * passo


@dataclass
class Detalhe:
    """Geometria da armação (cm) a partir do resultado da verificação."""
    d: float              # diâmetro da estaca
    L: float              # comprimento da estaca
    comp: float           # armadura abaixo do fundo do bloco
    arranque: float       # armadura acima do fundo do bloco (40·φl)
    r_est: float          # raio do eixo do estribo
    r_bar: float          # raio do eixo das barras
    cone: float           # altura do cone da ponta (0: sem cone)
    r_ponta: float        # raio do eixo das barras na ponta do cone
    n_estribos: int
    c_estribo: int
    c_long: int
    n_x: int              # enrijecedores em X (2 barras N3 cada)
    c_x: int
    y_x: list[float]      # centros dos X, medidos do topo da armadura (para baixo)
    z_cone: list[float] = field(default_factory=list)  # estribos N5 no cone (cm abaixo do bloco)
    z_est: list[float] = field(default_factory=list)   # estribos N1 (cm abaixo do fundo do bloco ou do topo do tubulão)

    def r_est_em(self, z: float) -> float:
        """Raio do eixo do estribo a z cm abaixo do fundo do bloco (diminui no cone)."""
        t = min(max((z - (self.comp - self.cone)) / self.cone, 0.0), 1.0) if self.cone else 0.0
        return self.r_est - (self.r_bar - self.r_ponta) * t

    @property
    def total(self) -> float:
        return self.arranque + self.comp


def detalhe(res: calc.Resultado, ra: arm.ResultadoArmadura) -> Detalhe:
    a = ra.armadura
    d, L = res.estaca.dimensao_cm, res.geometria.comprimento * 100
    comp = min(ra.comp_adotado * 100, L)
    arranque = _acima(ARRANQUE_PHI * a.phi_l_mm / 10)
    if getattr(res, "tubulao", None) is not None:          # Estructo (SE.6c): o pilar nasce no fuste, sem bloco: a gaiola começa no cobrimento do topo
        comp = min(comp, L - a.cobrimento_cm)              # e, armada até o fundo, para no cobrimento dele
        arranque = -a.cobrimento_cm
    total = arranque + comp
    r_est = d / 2 - a.cobrimento_cm - a.phi_t_mm / 20
    r_bar = ra.d_barras_cm / 2
    # cone na ponta sempre que a armadura é colocada no concreto fresco, inclusive com armadura
    # integral; na escavada sem fluido a armadura entra antes da concretagem e fica sem cone
    cone = CONE if res.estaca.tipo != pm.ESC_SECO and getattr(res, "tubulao", None) is None and comp >= 2 * CONE else 0.0
    r_ponta = round(0.6 * r_bar, 1)
    z0 = -arranque + a.phi_t_mm / 10 if arranque < 0 else 0.0     # Estructo: no tubulão, o 1º estribo respeita o cobrimento do topo
    n_est = int((min(comp - z0, total) - cone) // a.s_cm) + 1 if a.s_cm > 0 else 0  # fora do bloco
    z_est = [z0 + k * a.s_cm for k in range(n_est)]
    if a.n_topo:                                       # Estructo (SE.6d): a fretagem do topo do tubulão e, abaixo dela, o espaçamento da gaiola
        z_est = [z0 + k * a.s_topo_cm for k in range(a.n_topo)]
        z_est += [z_est[-1] + k * a.s_cm for k in range(1, int((comp - z_est[-1]) // a.s_cm) + 1)]
        n_est = len(z_est)
    c_est = round(2 * math.pi * r_est)
    n_x = 0 if comp < 150 or L < X_L_MIN else max(1 if comp < 300 else 2, round(comp / 450))
    c_x = round(2 * X_PERNA + math.hypot(X_ALTURA, 2 * r_bar))
    util, vao = total - cone, X_ALTURA + 2 * X_PERNA
    lo, hi = arranque + 50 + vao / 2, util - vao / 2
    if n_x == 0 or hi < lo:
        y_x = []
    elif n_x == 1:
        y_x = [round((lo + hi) / 2)]
    else:
        y_x = [round(lo + (hi - lo) * k / (n_x - 1)) for k in range(n_x)]
    # no cone, estribos (N5) continuando o espaçamento dos N1 até antes do estribo final (N4)
    z_cone = []
    if cone and a.s_cm > 0:
        z = (n_est - 1) * a.s_cm + a.s_cm
        while z < comp - a.s_cm / 2:
            z_cone.append(z)
            z += a.s_cm
    return Detalhe(d, L, comp, arranque, r_est, r_bar, cone, r_ponta, n_est, c_est,
                   round(total), len(y_x), c_x, y_x, z_cone, z_est)


def _r_anel(r_eixo_barra: float, a: arm.Armadura) -> float:
    """Raio do eixo do anel por dentro das barras."""
    return r_eixo_barra - a.phi_l_mm / 20 - PHI_ANEL / 20


def posicoes(res: calc.Resultado, ra: arm.ResultadoArmadura,
             qtd_estacas: int = 1) -> list[Posicao]:
    """Posições da armação para `qtd_estacas` estacas iguais."""
    a, dt = ra.armadura, detalhe(res, ra)
    q = qtd_estacas
    pos = [Posicao("1", a.phi_t_mm, dt.n_estribos * q, dt.c_estribo, "ESTRIBO"),
           Posicao("2", a.phi_l_mm, a.n_barras * q, dt.c_long, "LONGITUDINAL")]
    if dt.n_x:
        pos.append(Posicao("3", a.phi_l_mm, 2 * dt.n_x * q, dt.c_x, "ENRIJECEDOR"))
    if dt.cone:
        r4 = _r_anel(dt.r_ponta, a)
        pos.append(Posicao("4", PHI_ANEL, q, round(2 * math.pi * r4), f"ANEL r={_n(round(r4))}"))
        if dt.z_cone:
            cs = [round(2 * math.pi * dt.r_est_em(z)) for z in dt.z_cone]
            pos.append(Posicao("5", a.phi_t_mm, len(cs) * q, max(cs), "ESTRIBO VAR",
                               soma_cm=sum(cs) * q))
    return pos


def resumo(pos: list[Posicao]) -> list[tuple[float, float, float]]:
    """(bitola mm, comprimento m, peso kgf) por bitola, em ordem crescente de bitola."""
    comp: dict[float, float] = {}
    for p in pos:
        comp[p.phi_mm] = comp.get(p.phi_mm, 0.0) + p.total_cm / 100
    return [(phi, round(c), round(round(c) * arm.KG_POR_M_MM2 * phi ** 2))
            for phi, c in sorted(comp.items())]


class _Folha:
    """Atalhos de desenho no espaço do modelo."""

    def __init__(self, k: float) -> None:
        self.k = k                        # cm do desenho por mm de papel (escala / 10)
        self.doc = ezdxf.new("R2010", setup=True, units=ezdxf.units.CM)
        for nome, cor in CAMADAS.items():
            self.doc.layers.add(nome, color=cor)
        self.doc.layers.get("EIXOS").dxf.linetype = "DASHED"
        self.doc.header["$LTSCALE"] = 0.3 * self.k
        # estilo de cota próprio, com as medidas já na escala do desenho (DIMSCALE = 1): o
        # AutoCAD regenera a cota com os mesmos tamanhos que o arquivo traz, em qualquer escala;
        # texto sempre acima da linha de cota (DIMTAD 1) e entre as linhas de chamada (DIMTIX 1)
        k = self.k
        self.doc.dimstyles.new(COTA, dxfattribs={
            "dimscale": 1.0, "dimlfac": 1.0, "dimtxsty": ESTILO, "dimtxt": ALT_COTA * k,
            "dimasz": 1.5 * k, "dimexe": 1.0 * k, "dimexo": 0.8 * k, "dimgap": 0.6 * k,
            "dimdle": 0.0, "dimtsz": 0.0, "dimblk": "ARCHTICK", "dimtad": 1, "dimtih": 0,
            "dimtoh": 0, "dimtix": 1, "dimtmove": 0, "dimatfit": 3, "dimdec": 1, "dimzin": 8,
            "dimdsep": ord(","), "dimtfac": 1.0,
            # linhas e texto da cota na cor da layer COTAS (3) também dentro do bloco da cota
            "dimclrd": CAMADAS["COTAS"], "dimclre": CAMADAS["COTAS"], "dimclrt": CAMADAS["COTAS"]})
        self.msp = self.doc.modelspace()
        # o ferro como conjunto (pedido do Eng. Rodrigo de 23/11/2026): a entidade desenhada com `conjunto` ligado
        # («N1») leva a chave no XDATA do app ESTRUCTO; o Estructo lê a chave ao importar o detalhe (`conjunto_da`)
        self.conjunto = ""
        self.doc.appids.add(APP_CONJUNTO)

    def _x(self, e):
        if self.conjunto:
            e.set_xdata(APP_CONJUNTO, [(1000, self.conjunto)])
        return e

    # As coordenadas recebidas são em mm de papel; no arquivo, em cm (× k).
    def _p(self, p):
        return (p[0] * self.k, p[1] * self.k)

    def linha(self, p1, p2, camada="CONTORNO") -> None:
        self._x(self.msp.add_line(self._p(p1), self._p(p2), dxfattribs={"layer": camada}))

    def poli(self, pontos, camada="CONTORNO", fechada=False) -> None:
        self._x(self.msp.add_lwpolyline([self._p(p) for p in pontos], close=fechada,
                                        dxfattribs={"layer": camada}))

    def circulo(self, c, r, camada="CONTORNO") -> None:
        self._x(self.msp.add_circle(self._p(c), r * self.k, dxfattribs={"layer": camada}))

    def ponto_cheio(self, c, r, camada=FERRO) -> None:
        h = self._x(self.msp.add_hatch(color=256, dxfattribs={"layer": camada}))
        h.paths.add_edge_path().add_arc(self._p(c), r * self.k, 0, 360)
        self.circulo(c, r, camada)

    def texto(self, s, p, alt=ALT_TEXTO, alinh=TextEntityAlignment.LEFT, rot=0.0,
              camada=TEXTO) -> None:
        t = self._x(self.msp.add_text(s, height=alt * self.k, rotation=rot,
                                      dxfattribs={"layer": camada, "style": ESTILO}))
        t.set_placement(self._p(p), align=alinh)
        if alinh != TextEntityAlignment.LEFT:
            # o ezdxf grava insert = ponto de alinhamento; o AutoCAD usa o ponto de alinhamento, mas quem lê só o
            # insert (o importador de detalhes do Estructo) punha todo texto como alinhado à esquerda. Grava o insert
            # (início da linha de base) pela largura da fonte Romans (pedido do Eng. Rodrigo de 27/11/2026)
            from estructo.desenho.fonte_romans import largura_do_texto
            h = alt * self.k
            w = largura_do_texto(s, h)
            nome = alinh.name
            fx = 0.0 if nome.endswith("LEFT") else (1.0 if nome.endswith("RIGHT") else 0.5)
            fy = 0.0 if nome.startswith(("BOTTOM", "LEFT", "CENTER", "RIGHT")) else (
                1.0 if nome.startswith("TOP") else 0.5)
            ang = math.radians(rot)
            dxw, dyh = -fx * w, -fy * h
            x0, y0 = self._p(p)
            t.dxf.insert = (x0 + dxw * math.cos(ang) - dyh * math.sin(ang),
                            y0 + dxw * math.sin(ang) + dyh * math.cos(ang))

    def cota(self, p1, p2, base, texto, vertical=False, camada="COTAS", pos_texto=None) -> None:
        """Cota linear; `pos_texto` (mm de papel) tira o texto de entre as linhas de chamada."""
        if vertical and p1[1] > p2[1]:    # de baixo para cima: texto à esquerda da linha
            p1, p2 = p2, p1
        dim = self.msp.add_linear_dim(base=self._p(base), p1=self._p(p1), p2=self._p(p2),
                                      angle=90 if vertical else 0, text=texto,
                                      location=self._p(pos_texto) if pos_texto else None,
                                      dimstyle=COTA, dxfattribs={"layer": camada})
        self._x(dim.dimension)
        dim.render()

    def hachura(self, pontos, padrao="EARTH", escala=0.5, angulo=45.0,
                camada="HATCH") -> None:
        """Hachura de solo: padrão EARTH do AutoCAD a 45°, cor BYLAYER; escala do padrão
        proporcional à do desenho (1/25: 1,25 · 1/50: 2,5 · 1/75: 3,75)."""
        h = self.msp.add_hatch(color=256, dxfattribs={"layer": camada})
        h.set_pattern_fill(padrao, color=256, angle=angulo, scale=escala * self.k)
        h.paths.add_polyline_path([self._p(p) for p in pontos], is_closed=True)

    def nivel(self, x, y, rotulo: str, x_texto: float, cota_m: float, abaixo: bool = False,
              valor: str | None = None) -> None:
        """Linha de nível tracejada de x_texto a x; o rótulo em duas linhas fica sobre um traço
        que termina no lado de cima do triângulo, com o vértice tocando o nível, e o valor do
        nível (m) logo depois do triângulo. `abaixo`: o mesmo espelhado sob a linha (para um nível
        logo abaixo de outro, como a ponta da estaca 5 cm abaixo do término da armadura, D-780)."""
        self.linha((x_texto, y), (x, y), "EIXOS")
        xt = x_texto + 25                 # triângulo depois do texto, como na referência
        sg = -1.0 if abaixo else 1.0
        self.poli([(x_texto, y + sg * 2.2), (xt + 1.6, y + sg * 2.2), (xt, y), (xt - 1.6, y + sg * 2.2)],
                  TEXTO)
        linhas = rotulo.split("\n")
        for k, s in enumerate(linhas):
            # base a 2,0 mm acima do traço (y + 2,2): o texto não encosta no traço nem na linha
            # de nível (pedido do Eng. Rodrigo de 27/11/2026)
            if abaixo:
                self.texto(s, (x_texto, y - 6.4 - k * 3.6), 2.2)
            else:
                self.texto(s, (x_texto, y + 4.2 + (len(linhas) - 1 - k) * 3.6), 2.2)
        # `valor` (Estructo, 10/12/2026): o texto no lugar da cota («VAR.» na estaca agrupada de comprimentos diferentes)
        valor = (f"{cota_m:+.2f}".replace(".", ",").replace("-0,00", "+0,00") + "m") if valor is None else valor
        if abaixo:
            self.texto(f"{valor}", (xt + 2.6, y - 0.8), 2.2, TextEntityAlignment.TOP_LEFT)
        else:
            self.texto(f"{valor}", (xt + 2.6, y + 0.8), 2.2, TextEntityAlignment.BOTTOM_LEFT)

    def bytes(self) -> bytes:
        saida = io.StringIO()
        self.doc.write(saida)
        return saida.getvalue().encode(self.doc.output_encoding)


ALTURA_ROTULO_NIVEL = 11.0          # mm no papel: do nível ao topo do rótulo de duas linhas (4,2 + 3,6 + 2,2)


def volume_concreto(res: calc.Resultado) -> float:
    """Volume de concreto de uma estaca (m³): seção × comprimento, mais a base alargada
    (esfera) quando houver."""
    g = res.geometria
    base = math.pi * g.d_ponta ** 3 / 6 if g.base_alargada else 0.0
    return g.ac * g.comprimento + base


def gerar_dxf(res: calc.Resultado, ra: arm.ResultadoArmadura, par: pm.Parametros,
              qtd_estacas: int = 1, obra: str = "", escala: int = ESCALA_PADRAO,
              com_tabelas: bool = True, apoio: str = "BLOCO",
              cota_topo: float = 0.0, titulos: bool = True, enxuto: bool = False,
              ponta: str | None = None, letra: str = "", quais: tuple[str, ...] = ()) -> bytes:
    """DXF da armação da estaca verificada em `ra` (resultado de armadura.verificar), com a
    disposição da prancha de referência: níveis, seção e estribo à esquerda; elevação com
    hachura de solo; chamadas, enrijecedor e observações à direita; ponta e anéis embaixo.

    Estructo (Q.9g2): `com_tabelas=False` deixa de fora a tabela e o resumo de aço (no Estructo a tabela de ferros é
    a geral da folha, pelo módulo único `desenho.tabela_aco`); o resto do desenho não muda.

    Estructo (P.6h3, cortina de estacas): `titulos=False` deixa de fora o cabeçalho («ARMAÇÃO DAS ESTACAS…», a linha do
    FundaCalc e o bloco «ESTACAS Ø / ESCALA / x»); quem chama põe o título no padrão dos outros detalhes da prancha
    (pedido do Eng. Rodrigo, 27/11/2026: «compatibilize os tamanhos de texto dos títulos»).

    Estructo (BR.1, estaca broca): `enxuto=True` deixa de fora a indicação do espaçador plástico, as notas (fck,
    agregado, estribos, cobrimento, arranque, cotas) e a vista da ponta da estaca sem cone (pedido do Eng. Rodrigo,
    09/12/2026: «elimine a indicação de espaçador plástico e notas sobre estribos, fck, cobrimento, etc»).

    Estructo (10/12/2026, locação das estacas da OBRA-7): `ponta` = o texto do nível da ponta no lugar da cota («VAR.»,
    estacas de mesma armação e comprimentos diferentes num detalhe só, o comprimento de cada uma na tabela da locação).

    Estructo (SE.8b): com mais de uma armação no mesmo diâmetro, `letra` vai no título («ESTACAS Ø40A») e `quais`, as linhas com as estacas
    deste detalhe, embaixo da quantidade.

    Estructo (SE.6c): com `res.tubulao` (`tubuloes.Tubulao`), o fuste termina na base alargada, cotada, e a gaiola não tem arranque."""
    if not ra.aplicavel:
        raise ValueError(ra.motivo or "Estaca sem armadura a detalhar.")
    qtd_estacas = max(int(qtd_estacas), 1)
    a, dt = ra.armadura, detalhe(res, ra)
    helice = res.estaca.tipo == pm.HELICE
    fyk = par.tipos[res.estaca.tipo]["fyk"]
    aco = f"CA-{_n(fyk / 10)}"
    pos = posicoes(res, ra, qtd_estacas)
    por = {p.pos: p for p in pos}
    phi_l, phi_t = _n(a.phi_l_mm), _n(a.phi_t_mm)
    f = _Folha(escala / 10)
    A = TextEntityAlignment

    # ------------------------------------------------------------ geometria da elevação
    fx = fy = 10 / escala                 # mm de papel por cm: tudo em verdadeira grandeza
    meia = dt.d / 2 * fx
    xc = 150.0
    xe, xd = xc - meia, xc + meia
    y_ct = Y_TOPO_ARMADURA                # topo da armadura (arranque)
    y0 = y_ct - dt.arranque * fy          # fundo do bloco
    y_cb = y0 - dt.comp * fy              # término da armadura
    y_cone = y_cb + dt.cone * fy          # início do cone
    resto = dt.L - dt.comp
    tubulao = getattr(res, "tubulao", None)            # Estructo (SE.6c)
    alarga = 100 * tubulao.altura_base * fy if tubulao is not None and tubulao.alargado else 0.0     # da base, no papel
    lado = 50 * (tubulao.base - tubulao.fuste) * fx if alarga else 0.0                                # o que a base sai do fuste
    interrompe = resto * fy - alarga > 40
    desvio = lado if alarga and resto * fy < alarga else 0.0           # a gaiola entra na base: as cotas e chamadas passam por fora dela
    y_pb = y_cb - (30 + alarga if interrompe else resto * fy)   # ponta da estaca
    solo = 6.0                            # largura da faixa de hachura de solo

    # ------------------------------------------------------------ título
    nome_tipo = pm.NOME_TIPO.get(res.estaca.tipo, "").upper()
    if titulos:
        f.texto(f"ARMAÇÃO DAS ESTACAS TIPO {nome_tipo}", (xc, 14), ALT_TITULO, A.MIDDLE_CENTER,
                camada=TITULOS)
        info = f"FundaCalc v{pm.VERSAO} - {date.today():%d/%m/%Y}"
        f.texto((f"OBRA: {obra.upper()} - " if obra.strip() else "") + info, (xc, 8.5), 2.0,
                A.MIDDLE_CENTER)
        sobe = ENTRE_QUAIS * max(len(quais) - 1, 0)       # a primeira linha das estacas cabe acima das cotas do topo
        f.texto(f"ESTACAS Ø{_n(dt.d)}{letra}", (xe - solo, sobe - 18), 4.0, A.MIDDLE_LEFT, camada=TITULOS)
        f.texto(f"ESCALA 1/{escala}", (xe - solo, sobe - 23), 2.2, A.MIDDLE_LEFT, camada=TITULOS)
        f.texto(f"x{qtd_estacas}", (xe - solo, sobe - 27.5), 2.2, A.MIDDLE_LEFT, camada=TITULOS)
        for k, linha in enumerate(quais):
            f.texto(linha, (xe - solo, sobe - 31.2 - k * ENTRE_QUAIS), 2.2, A.MIDDLE_LEFT, camada=TITULOS)

    # ------------------------------------------------------------ fuste, solo e níveis
    if interrompe:                        # trecho longo de concreto simples interrompido
        y_q = y_cb - 15
        trechos = [(y0, y_q + 2), (y_q - 2, y_pb + alarga)]
        for ya, yb in trechos:
            f.linha((xe, ya), (xe, yb))
            f.linha((xd, ya), (xd, yb))
        for yq in (y_q + 2, y_q - 2):     # quebra em onda, como na referência
            f.poli([(xe, yq), (xe + meia * 0.5, yq + 1.5), (xc, yq), (xc + meia * 0.5, yq - 1.5),
                    (xd, yq)])
    else:
        trechos = [(y0, y_pb + alarga)]
        f.linha((xe, y0), (xe, y_pb + alarga))
        f.linha((xd, y0), (xd, y_pb + alarga))
    f.linha((xe - lado, y_pb), (xd + lado, y_pb))
    if alarga:                            # Estructo (SE.6c): o tronco de cone e o rodapé
        y_ro = y_pb + 100 * tubulao.rodape * fy
        for x, s in ((xe, -1.0), (xd, 1.0)):
            f.poli([(x, y_pb + alarga), (x + s * lado, y_ro), (x + s * lado, y_pb)])
            f.hachura([(x, y_pb + alarga), (x + s * solo, y_pb + alarga), (x + s * (lado + solo), y_ro), (x + s * (lado + solo), y_pb),
                       (x + s * lado, y_pb), (x + s * lado, y_ro)])
        y_c = y_pb - 9.0
        f.cota((xe - lado, y_pb), (xd + lado, y_pb), (0, y_c), _n(100 * tubulao.base))
        for ya, yb, v in ((y_ro, y_pb, tubulao.rodape), (y_pb + alarga, y_ro, tubulao.altura_base - tubulao.rodape)):
            if v > 1e-6:
                x_c = xd + lado + solo + (11 if desvio else 5)
                if ya - yb >= 7.0:
                    f.cota((xd + lado, ya), (xd + lado, yb), (x_c, 0), _n(100 * v), vertical=True)
                    continue
                # o valor não cabe entre os tiques: linhas da cota sem texto, no estilo COTA, e o valor ao lado
                f.linha((x_c, ya), (x_c, yb), "COTAS")
                for y in (ya, yb):
                    f.linha((xd + lado + 0.8, y), (x_c + 1.0, y), "COTAS")
                    f.linha((x_c - 0.75, y - 0.75), (x_c + 0.75, y + 0.75), "COTAS")
                f.texto(_n(100 * v), (x_c + 2.0, (ya + yb) / 2), ALT_COTA, A.MIDDLE_LEFT, camada="COTAS")
    for ya, yb in trechos:                # hachura de solo dos dois lados do fuste
        f.hachura([(xe - solo, ya), (xe, ya), (xe, yb), (xe - solo, yb)])
        f.hachura([(xd, ya), (xd + solo, ya), (xd + solo, yb), (xd, yb)])
    f.hachura([(xe - lado - solo, y_pb), (xd + lado + solo, y_pb), (xd + lado + solo, y_pb - 3),
               (xe - lado - solo, y_pb - 3)])
    f.linha((xc, y_cb - 2), (xc, y_pb + 2), "EIXOS")   # eixo no trecho sem armadura

    # coluna da esquerda (rótulos de nível, seção e estribo) encostada na barra N2, que fica
    # em xe - solo - 24: largura do bloco + folga para o texto da barra
    largura_esq = max(27.0 + 14, 14 + max(dt.d * fx / 2 + 3, 13))   # 14: valor do nível
    x_niv = xe - solo - 31 - largura_esq - max(lado - 24.0, desvio)
    rotulo_topo = "NÍVEL FUNDO\nDO BLOCO" if apoio == "BLOCO" else f"NÍVEL FUNDO\nDA {apoio}"
    if tubulao is not None:
        rotulo_topo = "NÍVEL TOPO\nDO TUBULÃO"
    f.nivel(xd + solo + 8, y0, rotulo_topo, x_niv, cota_topo)
    if resto > 1e-6:
        f.nivel(xd + solo + 8, y_cb, "TÉRMINO\nARMADURA", x_niv, cota_topo - dt.comp / 100)
    # ponta logo abaixo do término (armadura até o cobrimento da ponta, D-780): o rótulo da ponta vai sob a linha
    ponta_abaixo = resto > 1e-6 and y_cb - y_pb < ALTURA_ROTULO_NIVEL
    f.nivel(xd + solo + 8, y_pb, "NÍVEL PONTA\nDA ESTACA" if tubulao is None else "NÍVEL FUNDO\nDA BASE", x_niv, cota_topo - dt.L / 100, abaixo=ponta_abaixo,
            valor=ponta)

    # ------------------------------------------------------------ armação na elevação
    xs = sorted({round(dt.r_bar * math.cos(2 * math.pi * i / a.n_barras - math.pi / 2), 4)
                 for i in range(a.n_barras)})
    f.conjunto = "N2"
    for x in xs:
        pts = [(xc + x * fx, y_ct), (xc + x * fx, y_cone)]
        if dt.cone:
            pts.append((xc + x * dt.r_ponta / dt.r_bar * fx, y_cb))
        f.poli(pts, FERRO)
    # estribos em escala, do fundo do bloco para baixo (nenhum no trecho embutido no bloco)
    f.conjunto = "N1"
    for z in dt.z_est:
        y = y0 - z * fy
        f.linha((xc - dt.r_est * fx, y), (xc + dt.r_est * fx, y), FERRO)
    f.conjunto = "N3"
    # enrijecedores em X, com pontos de solda nas barras externas
    xl, xr = xc + xs[0] * fx, xc + xs[-1] * fx
    h, pe = X_ALTURA / 2 * fy, X_PERNA * fy
    r_solda = 0.45
    for yx in dt.y_x:
        ym = y_ct - yx * fy
        f.poli([(xl, ym + h + pe), (xl, ym + h), (xr, ym - h), (xr, ym - h - pe)], FERRO)
        f.poli([(xr, ym + h + pe), (xr, ym + h), (xl, ym - h), (xl, ym - h - pe)], FERRO)
        for y in (ym + h + pe, ym, ym - h - pe):
            f.ponto_cheio((xl, y), r_solda)
            f.ponto_cheio((xr, y), r_solda)
    # cone: estribos N5 (comprimento variável) no mesmo espaçamento e o estribo final N4
    f.conjunto = "N5"
    for z in dt.z_cone:
        r = dt.r_est_em(z)
        f.linha((xc - r * fx, y0 - z * fy), (xc + r * fx, y0 - z * fy), FERRO)
    z_n5 = dt.z_cone[len(dt.z_cone) // 2] if dt.z_cone else dt.comp - dt.cone / 2
    y_n5, y_n4 = y0 - z_n5 * fy, y_cb + 0.6
    f.conjunto = "N4"
    if dt.cone:
        f.linha((xc - dt.r_ponta * fx, y_n4), (xc + dt.r_ponta * fx, y_n4), FERRO)
    f.conjunto = ""
    # espaçadores tipo rolete nos níveis dos enrijecedores
    r_esp = a.cobrimento_cm / 2 * fx
    niveis_esp = [y_ct - yx * fy for yx in dt.y_x if y_ct - yx * fy > y_pb + alarga] or [(y0 + y_cone) / 2]
    for y in niveis_esp:
        f.circulo((xe + r_esp, y), r_esp * 0.9)
        f.circulo((xd - r_esp, y), r_esp * 0.9)

    # ------------------------------------------------------------ cotas da elevação
    # cobrimentos no topo
    f.cota((xe, y_ct), (xc - dt.r_est * fx, y_ct), (0, y_ct + 6), _n(a.cobrimento_cm))
    f.cota((xc + dt.r_est * fx, y_ct), (xd, y_ct), (0, y_ct + 6), _n(a.cobrimento_cm))
    # em vermelho, junto ao fuste: posições dos enrijecedores e trecho dos estribos (N1)
    x1 = xe - solo - 4 - desvio
    marcas = [0.0] + [float(v) for v in dt.y_x] + [dt.total - dt.cone]
    if dt.cone:
        marcas.append(dt.total)
    for m0, m1 in zip(marcas, marcas[1:]):
        faces = [xe - (desvio if y_ct - m * fy < y_pb + alarga else 0.0) for m in (m0, m1)]
        f.cota((faces[0], y_ct - m0 * fy), (faces[1], y_ct - m1 * fy), (x1, 0), _n(m1 - m0),
               vertical=True)
    x2 = x1 - 9
    # faixas de distribuição dos estribos: N1 no fuste e N5 (diâmetro variável) no cone, com
    # o texto encostado à esquerda da linha
    faixas = [(min(y0, y_ct), y_cone, f"N1 {dt.n_estribos} C/{_n(a.s_cm)}", 2.5)]
    if a.n_topo:                          # Estructo (SE.6d)
        y_fr = y0 - dt.z_est[a.n_topo - 1] * fy
        faixas = [(y_ct, y_fr, f"N1 {a.n_topo} C/{_n(a.s_topo_cm)}", 2.5), (y_fr, y_cone, f"N1 {dt.n_estribos - a.n_topo} C/{_n(a.s_cm)}", 2.5)]
    if dt.z_cone:
        faixas.append((y_cone, y_cb, f"N5 {len(dt.z_cone)} C/{_n(a.s_cm)}", 2.2))
    for ya, yb, txt, alt in faixas:
        f.conjunto = txt.split()[0]
        f.linha((x2, ya), (x2, yb), "COTAS_N1")
        for y in (ya, yb):
            f.linha((x2 - 0.8, y - 0.8), (x2 + 0.8, y + 0.8), "COTAS_N1")
            f.linha((x2 - 1.5, y), (x2 + 1.5, y), "COTAS_N1")
        from estructo.desenho.fonte_romans import largura_do_texto
        if largura_do_texto(txt, alt) > abs(ya - yb) - 2.0:
            # faixa curta (cone): «N5 13» à esquerda da linha e «C/7,5» à direita, para não passar dos tiques
            # da faixa nem encostar no comprimento da barra N2 (27/11/2026)
            l1, l2 = txt.rsplit(" ", 1)
            f.texto(l1, (x2 - 0.8, (ya + yb) / 2), alt, A.BOTTOM_CENTER, 90, "COTAS_N1")
            f.texto(l2, (x2 + 0.8, (ya + yb) / 2), alt, A.TOP_CENTER, 90, "COTAS_N1")
        else:
            f.texto(txt, (x2 - 0.8, (ya + yb) / 2), alt, A.BOTTOM_CENTER, 90, "COTAS_N1")
    # barra N2 fora do gabarito: texto da posição sobre a barra e trechos ao lado
    f.conjunto = "N2"
    x3 = x2 - 11
    dobra = (dt.r_bar - dt.r_ponta) * fx if dt.cone else 0.0
    f.poli([(x3, y_ct), (x3, y_cone), (x3 + dobra, y_cb)], FERRO)
    f.texto(f"{a.n_barras} N2 Ø {phi_l} C={_n(dt.c_long)}", (x3 - 0.8, (y_ct + y_cone) / 2), 2.5,
            A.BOTTOM_CENTER, 90)
    trechos_n2 = [(y_ct, y_cone, dt.total - dt.cone)] + ([(y_cone, y_cb, dt.cone)] if dt.cone
                                                         else [])
    for ya, yb, comp in trechos_n2:
        f.texto(_n(comp), (x3 + dobra + 1, (ya + yb) / 2), 2.2, A.TOP_CENTER, 90)
    for y, dxk in ((y_ct, 0.0), (y_cone, 0.0), (y_cb, dobra)):
        f.linha((x3 + dxk - 1.2, y), (x3 + dxk + 1.2, y), "COTAS")
    # à direita: arranque para o bloco
    f.conjunto = ""
    xa = xd + solo + 3
    if dt.arranque > 0:
        f.cota((xd, y_ct), (xd, y0), (xa, 0), _n(dt.arranque), vertical=True)
    # os dois textos começam 1,5 mm acima do nível do fundo do apoio, para não cruzar a linha de nível quando
    # o arranque é mais curto que o texto (27/11/2026)
    # BR.1 (broca, `enxuto`): os textos afastados do valor da cota do arranque, que ficava por cima de «ARRANQUE»
    da = 3.0 if enxuto else 0.0
    if dt.arranque > 0:
        f.texto("ARRANQUE", (xa + 4.5 + da, y0 + 1.5), 2.2, A.MIDDLE_LEFT, 90)
        f.texto(f"40Ø = {_n(dt.arranque)}", (xa + 7.5 + da, y0 + 1.5), 2.2, A.MIDDLE_LEFT, 90)

    # ------------------------------------------------------------ chamadas à direita
    x_ch = xd + solo + 4 + desvio

    def chamada(p, y_txt, txt):
        f.conjunto = txt
        f.linha(p, (x_ch, y_txt), TEXTO)
        f.texto(txt, (x_ch + 0.6, y_txt), 2.2, A.MIDDLE_LEFT)
        f.conjunto = ""

    for yx in dt.y_x:
        ym = y_ct - yx * fy
        # dentro da base (tubulão) a chamada sai na horizontal, entre as linhas da cota do alargamento
        chamada((xr - 0.6, ym - h / 2), ym - h / 2 if desvio and ym - h < y_pb + alarga else ym - h - 1, "N3")
    if dt.z_cone:
        chamada((xc + dt.r_est_em(z_n5) * fx, y_n5), y_n5 - 1, "N5")
    if dt.cone:
        chamada((xc + dt.r_ponta * fx, y_n4), y_n4 - 5, "N4")
    # espaçador e observação de solda: textos verticais, como na referência
    y_esp = niveis_esp[0]
    x_esp = xd + solo + 16
    y_txt = y_esp + 3
    if not enxuto:
        f.linha((xd - r_esp, y_esp), (x_esp, y_txt), TEXTO)
        f.texto("ESPAÇADOR PLÁSTICO", (x_esp + 1.5, y_txt), 2.2, A.BOTTOM_LEFT, 90)
        f.texto(f"TIPO ROLETE {_n(a.cobrimento_cm * 10)} mm", (x_esp + 5, y_txt), 2.2,
                A.BOTTOM_LEFT, 90)
    if dt.cone:
        x_obs = x_esp + 12
        for k, s in enumerate(("OBS.:", "SOLDAR ESTRIBOS NA ARMAÇÃO PRINCIPAL",
                               "NOS TRECHOS INDICADOS (PRIMEIRO METRO", "E CONE)")):
            f.texto(s, (x_obs + k * 3.4, y_txt), 2.2, A.BOTTOM_LEFT, 90)

    # ------------------------------------------------------------ seção e estribo à esquerda
    ds = dt.d * fx                        # seção no diâmetro real da estaca
    sc = ds / dt.d
    # bloco da seção e do estribo entre os rótulos de nível, sem sobrepor nenhum deles
    re_s = dt.r_est * sc                  # estribo no diâmetro real, igual ao da seção
    alto = ds + 2 * re_s + 27             # das cotas da seção ao texto do estribo
    topo = y0 - 4
    rotulos = sorted([y_cb] * (resto > 1e-6) + [y_pb], reverse=True)
    for y_rot in rotulos:
        sob = ALTURA_ROTULO_NIVEL if (ponta_abaixo and y_rot == y_pb) else 0.0   # rótulo da ponta sob a linha
        if topo - alto < y_rot + 11 and topo > y_rot - 3 - sob:
            topo = y_rot - 4 - sob
    cx, cy = x_niv + 14, topo - 10 - ds / 2
    f.circulo((cx, cy), ds / 2)
    f.conjunto = "N1"
    f.circulo((cx, cy), dt.r_est * sc, FERRO)
    rb = max(a.phi_l_mm / 20 * sc, 0.45)
    f.conjunto = "N2"
    for i in range(a.n_barras):
        ang = 2 * math.pi * i / a.n_barras - math.pi / 2
        f.ponto_cheio((cx + dt.r_bar * sc * math.cos(ang), cy + dt.r_bar * sc * math.sin(ang)),
                      rb)
    f.conjunto = ""
    xa_, xb_ = cx - ds / 2, cx + ds / 2
    xia, xib = cx - dt.r_est * sc, cx + dt.r_est * sc
    # cobrimentos: a cota sem texto e o valor escrito fora das linhas de chamada, à esquerda
    # e à direita, para não sobrepor o diâmetro interno em nenhuma escala (pedido do Eng.
    # Rodrigo de 27/11/2026: «4,5» sobre o «50» na seção ø60 a 1:50)
    y_c = cy + ds / 2 + 3
    f.cota((xia, cy), (xib, cy), (0, y_c), _n(round(2 * dt.r_est)))
    for x0, x1 in ((xa_, xia), (xib, xb_)):   # cotas de cobrimento sem texto, no estilo COTA
        f.linha((x0, y_c), (x1, y_c), "COTAS")
        for x in (x0, x1):
            f.linha((x, cy + 0.8), (x, y_c + 1.0), "COTAS")              # dimexo / dimexe
            f.linha((x - 0.75, y_c - 0.75), (x + 0.75, y_c + 0.75), "COTAS")  # tique 1,5 mm
    f.texto(_n(a.cobrimento_cm), (xa_ - 2.0, y_c + 0.8), ALT_COTA, A.BOTTOM_RIGHT, camada="COTAS")
    f.texto(_n(a.cobrimento_cm), (xb_ + 2.0, y_c + 0.8), ALT_COTA, A.BOTTOM_LEFT, camada="COTAS")
    f.cota((xa_, cy), (xb_, cy), (0, cy + ds / 2 + 9), _n(dt.d))
    # legenda da armadura longitudinal: a barra vista na seção (ponto cheio) colada ao texto,
    # o conjunto centrado sob a seção (o ponto ficava solto, longe do texto: pedido do Eng.
    # Rodrigo de 27/11/2026); largura do texto pela fonte Romans (≈ 0,75·h por caractere)
    rot_n2 = f"{a.n_barras} N2 Ø {phi_l}"
    larg = len(rot_n2) * 2.2 * 0.75 + 2 * rb + 1.0
    x_n2 = cx - larg / 2
    f.conjunto = "N2"
    f.ponto_cheio((x_n2 + rb, cy - ds / 2 - 3.5), rb)
    f.texto(rot_n2, (x_n2 + 2 * rb + 1.0, cy - ds / 2 - 3.5), 2.2, A.MIDDLE_LEFT)
    ce = cy - ds / 2 - 7 - re_s
    f.conjunto = "N1"
    f.circulo((cx, ce), re_s, FERRO)
    f.texto(f"{dt.n_estribos} N1 Ø {phi_t}", (cx, ce - re_s - 3), 2.2, A.MIDDLE_CENTER)
    f.texto((f"C/{_n(a.s_topo_cm)} E " if a.n_topo else "") + f"C/{_n(a.s_cm)} C={_n(dt.c_estribo)}", (cx, ce - re_s - 6.5), 2.2,
            A.MIDDLE_CENTER)
    f.conjunto = ""

    # ------------------------------------------------------------ enrijecedor e notas à direita
    xr0 = x_ch + 16 + lado - desvio
    y_en = y_esp - 12
    if dt.n_x:
        f.conjunto = "N3"
        f.texto("ENRIJECEDOR", (xr0 + 20, y_en), 2.2, A.MIDDLE_CENTER)
        f.texto(f"Ø{phi_l}-{aco} SOLDADO", (xr0 + 20, y_en - 3.5), 2.2, A.MIDDLE_CENTER)
        f.texto("NA ARMAÇÃO PRINCIPAL", (xr0 + 20, y_en - 7), 2.2, A.MIDDLE_CENTER)
        # em verdadeira grandeza, igual ao X desenhado no gabarito
        w, hh, pe = 2 * dt.r_bar * fx, X_ALTURA * fx / 2, X_PERNA * fx
        ex, ey = xr0 + 13 - w / 2, y_en - 11 - pe - hh
        f.poli([(ex, ey + hh + pe), (ex, ey + hh), (ex + w, ey - hh), (ex + w, ey - hh - pe)],
               FERRO)
        f.poli([(ex + w, ey + hh + pe), (ex + w, ey + hh), (ex, ey - hh), (ex, ey - hh - pe)],
               FERRO)
        f.texto(_n(X_PERNA), (ex - 1, ey + hh + pe / 2), 2.0, A.BOTTOM_CENTER, 90)
        # textos afastados 1 mm dos ferros (pedido do Eng. Rodrigo de 27/11/2026): a perna da
        # direita com o pé do texto a 1 mm + altura do texto da barra; a diagonal com o texto
        # deslocado na normal à barra, do lado de cima
        f.texto(_n(X_PERNA), (ex + w + 1 + 2.0, ey - hh - pe / 2), 2.0, A.BOTTOM_CENTER, 90)
        ang_r = math.atan2(2 * hh, w)
        ang = math.degrees(ang_r)
        px, py = ex + w * 0.75, ey - hh + 0.75 * 2 * hh
        f.texto(_n(round(math.hypot(X_ALTURA, 2 * dt.r_bar))),
                (px - 1.0 * math.sin(ang_r), py + 1.0 * math.cos(ang_r)), 2.0, A.BOTTOM_CENTER, ang)
        f.texto(f"{dt.n_x}x2 N3 Ø {phi_l}", (xr0 + 13, ey - hh - pe - 3.5), 2.2,
                A.MIDDLE_CENTER)
        f.texto(f"C={_n(dt.c_x)}", (xr0 + 13, ey - hh - pe - 7), 2.2, A.MIDDLE_CENTER)
        y_not = ey - hh - pe - 15
        f.conjunto = ""
    else:
        y_not = y_en
    notas = [f"CONCRETO fck > {_n(ra.fck)} MPa"]
    if helice:
        notas += ["CONSUMO DE CIMENTO > 400 kg/m3", "AGREGADO: AREIA E PEDRISCO",
                  "SLUMP: 22 +/- 3cm", "FATOR ÁGUA/CIMENTO < 0,60"]
    else:
        notas += [f"AGREGADO dmáx = {_n(a.dmax_mm)} mm"]
    notas += ["", "ESTRIBOS NORMAIS OU HELICOIDAIS", "AMARRADOS NA ARMADURA",
              "LONGITUDINAL.  PERMITIDO", "FECHAMENTO DO ESTRIBO POR", "TRASPASSE SOLDADO",
              "", f"COBRIMENTO NOMINAL {_n(a.cobrimento_cm)} cm",
              *([f"ARRANQUE 40Ø = {_n(dt.arranque)} cm " + ("NO BLOCO" if apoio == "BLOCO" else f"NA {apoio}")] if dt.arranque > 0 else []),
                            "COTAS EM cm, SEM GANCHOS E TRASPASSES"]
    if enxuto:
        notas = []
    for k, s in enumerate(notas):
        if s:
            f.texto(s, (xr0, y_not - k * 3.6), 2.2)
    y_notas = y_not - len(notas) * 3.6

    # ------------------------------------------------------------ ponta da armadura e anéis
    yp = min(y_pb - 8, y_notas - 4) - ds / 2   # abaixo da hachura da ponta e das notas
    if tubulao is None and not (enxuto and not dt.cone):
        f.circulo((xc, yp), ds / 2)
    if dt.cone:
        dp = 2 * dt.r_ponta * sc
        f.conjunto = "N2"                     # a gaiola na ponta: as barras N2 cortadas
        f.circulo((xc, yp), dp / 2, FERRO)
        for i in range(a.n_barras):
            ang = 2 * math.pi * i / a.n_barras - math.pi / 2
            f.ponto_cheio((xc + dt.r_ponta * sc * math.cos(ang),
                           yp + dt.r_ponta * sc * math.sin(ang)), rb)
        f.conjunto = ""
        f.cota((xc - dp / 2, yp), (xc + dp / 2, yp), (0, yp - ds / 2 - 4.5),
               _n(round(2 * dt.r_ponta)))
        f.cota((xc - ds / 2, yp), (xc + ds / 2, yp), (0, yp - ds / 2 - 10), _n(dt.d))
        # estribo final N4 (por dentro das barras) e estribos N5 do cone, no diâmetro real
        xk = xc + ds / 2
        detalhes = [("4", [_r_anel(dt.r_ponta, a)], f"1 N4 Ø {_n(PHI_ANEL)}")]
        if dt.z_cone:                    # N5 variável: um círculo, o maior, com C=VAR
            detalhes.append(("5", [dt.r_est_em(dt.z_cone[0])], f"{len(dt.z_cone)} N5 Ø {phi_t}"))
        for n, raios, rotulo in detalhes:
            p, rk = por[n], raios[0] * sc
            f.conjunto = f"N{n}"
            xk += max(rk + 6, 13)
            for r in raios:
                f.circulo((xk, yp), r * sc, FERRO)
            f.texto(rotulo, (xk, yp - rk - 3), 2.2, A.MIDDLE_CENTER)
            f.texto("C=VAR" if p.variavel else f"C={_n(p.unit_cm)}", (xk, yp - rk - 6.5), 2.2,
                    A.MIDDLE_CENTER)
            xk += max(rk, 13)
            f.conjunto = ""
    elif not enxuto and tubulao is None:
        f.cota((xc - ds / 2, yp), (xc + ds / 2, yp), (0, yp - ds / 2 - 4), _n(dt.d))

    if not com_tabelas:                     # Estructo (Q.9g2): tabela geral da folha
        return f.bytes()

    # ------------------------------------------------------------ tabela de aço
    # formato da prancha de referência: cabeçalho com unidades, linhas de dados sem divisórias
    # horizontais, aço como "50A" e decimais com ponto
    def num(v):
        return _n(v).replace(",", ".")

    def cel(s, x0, x1, y, alinh, alt=2.2):
        if alinh == "e":
            f.texto(s, (x0 + 1.2, y), alt, A.MIDDLE_LEFT)
        elif alinh == "d":
            f.texto(s, (x1 - 1.2, y), alt, A.MIDDLE_RIGHT)
        else:
            f.texto(s, ((x0 + x1) / 2, y), alt, A.MIDDLE_CENTER)

    def hor(x0, x1, y):
        f.linha((x0, y), (x1, y), TEXTO)

    def ver(x, ya, yb):
        f.linha((x, ya), (x, yb), TEXTO)

    aco_t = f"{num(fyk / 10)}A"
    h = 4.5
    x_tab, y_tab = x_niv, yp - ds / 2 - 22
    xs = [x_tab]
    for w in (10, 16, 13, 14, 18, 16, 18):      # (aço: recuo + classe) pos bit quant unit total
        xs.append(xs[-1] + w)
    x_fim = xs[-1]
    y1, y2, y3 = y_tab - h, y_tab - 2 * h, y_tab - 3 * h
    hor(x_tab, x_fim, y_tab)
    cel("AÇO", xs[0], xs[2], y_tab - h / 2, "c", 2.2)
    for k, s in ((2, "POS"), (3, "BIT"), (4, "QUANT")):
        cel(s, xs[k], xs[k + 1], y_tab - h / 2, "c", 2.2)
    cel("COMPRIMENTO", xs[5], xs[7], y_tab - h / 2, "c", 2.2)
    hor(xs[5], x_fim, y1)
    cel("UNIT", xs[5], xs[6], y1 - h / 2, "c", 2.2)
    cel("TOTAL", xs[6], xs[7], y1 - h / 2, "c", 2.2)
    for k, s in ((3, "mm"), (5, "cm"), (6, "cm")):
        cel(s, xs[k], xs[k + 1], y2 - h / 2, "c", 1.8)
    hor(x_tab, x_fim, y3)
    for x in (xs[0], xs[2], xs[3], xs[4], xs[5], xs[7]):
        ver(x, y_tab, y3)
    ver(xs[6], y1, y3)
    cel(f"ESTACAS Ø{_n(dt.d)}", xs[0], xs[2], y3 - h / 2, "e", 2.5)
    cel(f"(X{qtd_estacas})", xs[2], xs[3], y3 - h / 2, "e", 2.5)
    y4 = y3 - h
    hor(x_tab, x_fim, y4)
    ver(xs[0], y3, y4)
    ver(x_fim, y3, y4)
    y = y4
    for p in pos:
        for k, s in ((1, aco_t), (2, p.pos), (3, num(p.phi_mm)), (4, num(p.quant)),
                     (5, "VAR" if p.variavel else num(p.unit_cm)), (6, num(p.total_cm))):
            cel(s, xs[k], xs[k + 1], y - h / 2, "d")
        y -= h
    for x in xs:
        ver(x, y4, y)
    hor(x_tab, x_fim, y)

    # ------------------------------------------------------------ resumo de aço
    res_aco = resumo(pos)
    total = sum(p for _, _, p in res_aco)
    xr = [x_tab]
    for w in (22, 14, 26, 24):                  # aço bit compr peso
        xr.append(xr[-1] + w)
    xr_fim = xr[-1]
    y0r = y - 10
    hor(x_tab, xr_fim, y0r)
    cel("RESUMO DE AÇO", x_tab, xr_fim, y0r - h / 2, "c", 2.2)
    ya = y0r - h
    hor(x_tab, xr_fim, ya)
    ver(x_tab, y0r, ya)
    ver(xr_fim, y0r, ya)
    for k, (s, u) in enumerate((("AÇO", ""), ("BIT", "mm"), ("COMPR", "m"), ("PESO", "kgf"))):
        cel(s, xr[k], xr[k + 1], ya - h / 2, "c", 2.2)
        if u:
            cel(u, xr[k], xr[k + 1], ya - 3 * h / 2, "c", 1.8)
    yb = ya - 2 * h
    hor(x_tab, xr_fim, yb)
    y = yb
    for phi, c, peso in res_aco:
        for k, s in enumerate((aco_t, num(phi), num(c), num(peso))):
            cel(s, xr[k], xr[k + 1], y - h / 2, "d")
        y -= h
    for x in xr:
        ver(x, ya, y)
    hor(x_tab, xr_fim, y)
    cel("Peso Total", xr[0], xr[2], y - h / 2, "e", 2.5)
    cel(f"{aco_t} =", xr[2], xr[3], y - h / 2, "c", 2.5)
    cel(f"{num(total)} kgf", xr[3], xr[4], y - h / 2, "d", 2.5)
    ver(x_tab, y, y - h)
    ver(xr_fim, y, y - h)
    hor(x_tab, xr_fim, y - h)
    vol = f"{volume_concreto(res):.2f}".replace(".", ",")
    cel(f"VOLUME DE CONCRETO UNITÁRIO = {vol} m3", x_tab, xr_fim, y - h - 5, "e", 2.5)
    if not ra.ok:
        # armadura que não atende a alguma verificação: tarja a 45° sobre as tabelas de aço,
        # como no SapataCalc, para a prancha não ir para a obra sem revisão
        tarja(f, (x_tab, y - h, max(x_fim, xr_fim), y_tab))
    return f.bytes()


def tarja(f: "_Folha", caixa: tuple) -> None:
    """A tarja TARJA a 45°, centrada na caixa (x0, y0, x1, y1) em mm de papel: «VERIFICAR» e
    «DIMENSIONAMENTO!» em duas linhas, a maior com 80 % da diagonal, dentro de um retângulo."""
    x0, y0, x1, y1 = caixa
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    linhas = TARJA.split(" ", 1)
    from estructo.desenho.fonte_romans import registrar_no_ezdxf
    registrar_no_ezdxf()
    fonte = fonts.make_font(desenho_pdf.FONTE_TELA, 1.0)   # a mesma fonte do desenho na tela

    def largura(alt: float) -> float:
        return max(fonte.text_width(l) for l in linhas) * alt
    diag = math.hypot(x1 - x0, y1 - y0)
    alt = 0.8 * diag / largura(1.0)
    u, v = (math.sqrt(.5), math.sqrt(.5)), (-math.sqrt(.5), math.sqrt(.5))   # ao longo e normal

    def ponto(a, b):
        return (cx + a * u[0] + b * v[0], cy + a * u[1] + b * v[1])
    for k, linha in zip((1, -1), linhas):
        f.texto(linha, ponto(0.0, k * 0.8 * alt), alt, TextEntityAlignment.MIDDLE_CENTER, 45.0, ALERTA)
    meia = largura(alt) / 2 + 0.6 * alt
    alto = 1.6 * alt
    f.poli([ponto(-meia, -alto), ponto(meia, -alto), ponto(meia, alto), ponto(-meia, alto)],
           ALERTA, fechada=True)
